"""命令行入口：accuratejob <command>

  init                     复制 example 个人数据文件，创建 .env
  doctor                   检查环境（Ollama / API key / JobSpy / 个人数据）
  run [--sample F] [--offline] [--no-tailor] [--limit N]
                           跑一次完整夜间流水线
  style add FILE           清洗并保存写作样本
  style build | show       构建风格档案或查看习惯卡
  expand --file FILE       保留原句，按本人写法扩写
  experiment voice         对比队列求职信的写作习惯
  style ban "短语" ...       把你不想出现的说法加入禁用列表
  queue                    查看今天的待投递队列
  mark <job_id> applied|skipped
  learn <package_dir>      把你改过的回答收回预回答库
  eval metrics | blind     评估
  stats                    各状态的职位数量
  models                   列出模型 profile 及可用性（--profile NAME 可加在任何命令前临时切换）
  ats list | ats test <ats> <board|url>
                           ATS 直连：查看已知 board / 试抓一个公司的招聘页
  calibrate [--ghost-days N]
                           用 interview / rejected 结果校准打分
  experiment --jobs F --profiles a,b --retention 0.6,0.7
                           不同模型 × min_retention 的对比实验
  import-url URL… [--run]  按链接导入职位（Workday / Greenhouse / SuccessFactors / JSON-LD 职位页）
  resume import 文件… [--rules] [--save]
  resume merge [文件…] [--save]
                           解析多份简历并合并进资料（和界面同一套核对）
  ui [--port 8765] [--demo] [--no-browser] [--native]
                           打开本机界面（简历解析、答案库、流水线、后台数据可视化）
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from pathlib import Path

from .config import ROOT, load_personal, load_settings


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    for noisy in ("httpx", "urllib3", "JobSpy"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def cmd_init(args, settings) -> None:
    d = settings.data_dir
    for name in ("profile", "story_bank", "answer_bank"):
        src, dst = d / f"{name}.example.yaml", d / f"{name}.yaml"
        if dst.exists():
            print(f"已存在，跳过：{dst.relative_to(ROOT)}")
        else:
            shutil.copy(src, dst)
            print(f"已创建：{dst.relative_to(ROOT)}  ← 请填写")
    env = ROOT / ".env"
    if not env.exists():
        shutil.copy(ROOT / ".env.example", env)
        print("已创建：.env  ← 如需云端写作层，填入 ANTHROPIC_API_KEY")


def cmd_doctor(args, settings) -> None:
    from .embeddings import Embedder
    from .llm import LLMRouter

    pd = load_personal(settings)
    llm = LLMRouter(settings)
    print("模型层：", llm.describe())
    print("Embedding：", Embedder(settings).backend)
    try:
        import jobspy  # noqa: F401
        print("JobSpy：已安装")
    except ImportError:
        print("JobSpy：未安装（pip install python-jobspy）")
    print("个人数据仍为 example：", pd.using_examples or "无")
    from .tailoring.retrieval import is_placeholder
    real = [a for a in pd.answers if not is_placeholder(a.get("answer"))]
    print(f"故事库 {len(pd.stories)} 条 · 预回答库有效回答 {len(real)} 条 · 风格档案 "
          f"{'已构建' if pd.style else '未构建（accuratejob style build）'}")


def cmd_run(args, settings) -> None:
    from .pipeline import run

    s = run(settings, sample=Path(args.sample) if args.sample else None, offline=args.offline,
            tailor=not args.no_tailor, limit=args.limit, rescore=args.rescore, refresh_llm=args.refresh_llm,
            bronze_run=Path(args.bronze_run) if args.bronze_run else None, require_ollama=args.require_ollama)
    shown = {k: v for k, v in s.items() if k not in ("stale", "merged", "possible_duplicates")}
    shown["merged"] = len(s.get("merged") or [])
    shown["possible_duplicates"] = len(s.get("possible_duplicates") or [])
    print(json.dumps(shown, ensure_ascii=False, indent=2))
    print(f"\n早上从这里开始看：{s['index']}")


def cmd_discover(args, settings) -> None:
    from .discovery import collect
    jobs, path = collect(settings, sample=Path(args.sample) if args.sample else None)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(f"Bronze: {path}")
    if args.require_both and not args.sample:
        if any(manifest["coverage"].get(site, {}).get("clean", 0) == 0 or
               any(status != "ok" for status in manifest["coverage"].get(site, {}).get("search_statuses", []))
               for site in ("linkedin", "indeed")):
            sys.exit("Live verification failed: both sites must return usable rows without batch errors/empty results")
    if not jobs:
        sys.exit("No usable jobs; inspect bronze manifest")


def cmd_verify_ollama(args, settings) -> None:
    from .llm import LLMRouter
    from .embeddings import Embedder
    llm = LLMRouter(settings, require_local=True)
    emb = Embedder(settings, require_local=True)
    schema = {"type":"object", "properties":{"answer":{"type":"string", "enum":["OK"]}}, "required":["answer"]}
    result = llm.complete_json("health_json", "Return the requested JSON only.", "Answer OK.", schema)
    reply, model = llm.complete("health_text", "Respond with only OK.", "Say OK.", temperature=0)
    similarity = emb.similarity(["SQL data analysis"], ["SQL data analysis", "flower garden"])
    if result != {"answer":"OK"} or reply.strip() not in {"OK", "OK."} or similarity[0,0] < 0.99:
        raise RuntimeError(f"Ollama smoke check failed {result!r} {reply!r} {similarity!r}")
    print(json.dumps({"status":"passed", "chat_model":model, "json":result, "text":reply,
                      "embedding_model":emb.model, "similarity":similarity.tolist()}, indent=2))

def cmd_github(args, settings) -> None:
    """读取本人公开仓库的 README，列出候选句。勾选和并进资料在界面“简历与资料”里做。"""
    import json
    from .config import load_personal
    from .github_import import fetch, parse_user, suggest_project

    folder = settings.data_dir / "github"
    if args.action == "fetch":
        from .ats import Http
        user = args.user or str((load_personal(settings).profile.get("basics") or {}).get("github") or "")
        try:
            user = parse_user(user)
        except ValueError as exc:
            raise SystemExit(f"{exc}（或在 data/profile.yaml 的 basics.github 里填写）")
        rec = fetch(user, Http(min_interval_s=0.5, retries=1))
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{user}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    files = sorted(folder.glob("*.json"), key=lambda f: -f.stat().st_mtime) if folder.exists() else []
    if not files:
        raise SystemExit("还没有读取过：accuratejob github fetch <用户名>")
    rec = json.loads(files[0].read_text(encoding="utf-8"))
    projects = load_personal(settings).profile.get("projects") or []
    print(f"{rec['user']} · 读取于 {rec['fetched_at']} · {len(rec['repos'])} 个仓库")
    for r in rec["repos"]:
        hint = suggest_project(r, projects)
        print(f"\n== {r['name']}（{r['language'] or '—'}，README {r['readme_words']} 词）"
              + (f" → 可能是资料里的「{hint}」" if hint else ""))
        for i, c in enumerate(r["candidates"]):
            print(f"  [{i}] {c['text']}")
    print("\n在界面“简历与资料 → GitHub 项目”里勾选，填进表单后点“保存资料”才会写入。")


def cmd_style(args, settings) -> None:
    from .llm import LLMRouter
    from .tailoring.style import append_banned, build_style_profile

    if args.action == "add":
        from .ui.api import App
        if len(args.phrases) != 1:
            raise SystemExit("用法：accuratejob style add FILE")
        path = Path(args.phrases[0])
        workspace = "demo" if settings.data_dir.resolve() == (settings.root / "samples/demo_data").resolve() else "main"
        app = App(settings.root, workspace=workspace, probe_ollama=False, cli_settings=settings)
        try:
            print(json.dumps(app.upload_writing(path.read_bytes(), path.name), ensure_ascii=False))
        finally:
            app.tasks.close()
    elif args.action == "show":
        from .tailoring.style import style_notes
        style = load_personal(settings).style
        if not style.get("habits"):
            raise SystemExit("请先运行 accuratejob style build --offline")
        print(style_notes(style))
    elif args.action == "build":
        prof = build_style_profile(settings, load_personal(settings), LLMRouter(settings, force_offline=args.offline, require_local=args.require_ollama))
        print(f"风格档案已写入 {settings.data_dir / 'style_profile.yaml'}（{prof['corpus_docs']} 篇，{prof['corpus_words']} 词）")
        if prof.get("warning"):
            print("⚠️", prof["warning"])
        print("\n" + prof["description"])
    elif args.action == "ban":
        print("已更新：", append_banned(settings, args.phrases))


def cmd_expand(args, settings):
    from datetime import datetime
    from .llm import LLMRouter
    from .matching import evidence_units
    from .tailoring.voice import expand_text
    try:
        lo, hi = map(int, args.target.split("-"))
        if not 1 <= lo <= hi:
            raise ValueError
    except ValueError:
        raise SystemExit("--target 需要正整数范围，例如 150-230")
    pd = load_personal(settings)
    if not pd.style.get("habits"):
        raise SystemExit("请先运行 accuratejob style build --offline")
    units = [u for u in evidence_units(pd) if u[0] in {"experience", "project", "story"}]
    result = expand_text(Path(args.file).read_text(), facts=[u[2] for u in units], units=units,
                         llm=LLMRouter(settings, require_local=True), habits=pd.style["habits"], target=(lo, hi))
    dest = settings.output_dir / "expanded"
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".txt")
    path.write_text(result.text)
    print(f"待人工核对 · 贴近你的写法 {result.check.metrics['voice_score']:.2f} · {path}")
    for issue in result.check.problems:
        print(issue)


def cmd_queue(args, settings) -> None:
    from .db import JobDB
    from .report import pending_rows, queue_dir, render_index
    if getattr(args, "action", None) == "prune":
        from .queue_prune import prune
        for state, path in prune(settings, apply=args.apply):
            print(state, path)
        return
    if getattr(args, "apply", False):
        raise SystemExit("--apply 仅用于 queue prune")
    with JobDB(settings.db_path) as db:
        qdir = queue_dir(settings.output_dir)
        rows = pending_rows(db, qdir)
        print(render_index(qdir, rows, {}))


def cmd_mark(args, settings) -> None:
    from .db import JobDB

    db = JobDB(settings.db_path)
    row = db.get(args.job_id)
    if not row:
        sys.exit(f"找不到 {args.job_id}")
    db.update(args.job_id, status=args.status)
    print(f"{row['company']} · {row['title']} → {args.status}")


def cmd_learn(args, settings) -> None:
    from .learn import learn

    print(learn(settings, Path(args.package_dir)))


def cmd_eval(args, settings) -> None:
    from .evaluation import blind_test, metrics, save_metrics

    if args.kind == "voice":
        from .evaluation import voice_review
        return voice_review(settings, args.n)
    if args.kind == "metrics":
        m = metrics(settings)
        print(json.dumps(m, ensure_ascii=False, indent=2))
        print("已保存：", save_metrics(settings, m))
    else:
        blind_test(settings, n=args.n)


def cmd_stats(args, settings) -> None:
    from .db import JobDB

    print(JobDB(settings.db_path).stats())


def cmd_models(args, settings) -> None:
    from .model_profiles import availability, profiles

    active = settings.get("active_model_profile") or "（未设置：直接用 settings.yaml 的 llm / embeddings 段）"
    print("当前：", active)
    for name, p in profiles(settings).items():
        st = availability(settings, name) if args.check else {}
        flag = ("✅" if st.get("ready") else "❌") if st else "·"
        print(f"{flag} {name:8s} {p.get('description', '')}" + (f"  {st}" if st else ""))


def cmd_ats(args, settings) -> None:
    from .ats import Board, BoardRegistry, Fetcher, Http, title_matcher

    cfg = settings.get("ats", {}) or {}
    if args.action == "list":
        reg = BoardRegistry(cfg.get("boards", []) or [], settings.root / cfg.get("state_file", "output/state/ats_boards.json"))
        for b in reg.boards.values():
            print(f"{b.source:6s} {b.ats:15s} {b.board or b.url}  {b.company}")
        print(f"共 {len(reg.boards)} 个 board；ats.enabled={bool(cfg.get('enabled'))}")
        return
    if not args.target or len(args.target) != 2:
        sys.exit("用法：accuratejob ats test <ats> <board 或 url>")
    ats, target = args.target
    spec = {"ats": ats, ("url" if target.startswith("http") else "board"): target}
    kw = [] if args.all else (cfg.get("title_keywords") or [x["term"] for x in settings.get("discovery.searches", []) or []])
    f = Fetcher(Http(min_interval_s=1.0), title_ok=title_matcher(kw, [] if args.all else settings.get("filters.title_exclude", []) or []),
                max_jobs=args.n, search_terms=kw)
    rows = f.fetch(Board.from_cfg(spec))
    for r in rows:
        print(f"- {r['company']} · {r['title']} · {r['location']} · {r['date_posted']} · JD {len(r['description'])} 字符\n  {r['job_url']}")
    print(f"{len(rows)} 条（标题过滤：{'无' if args.all else kw}）")


def cmd_calibrate(args, settings) -> None:
    from .calibration import run_calibration

    path, result = run_calibration(settings, args.ghost_days)
    print(path.read_text(encoding="utf-8"))
    print("机器可读：", path.parent / "calibration.json")


def cmd_experiment(args, settings) -> None:
    from .experiments import load_jobs, run_experiment

    if args.mode == "voice":
        if args.jobs or args.bronze_run or args.publish:
            raise SystemExit("voice 实验从队列取职位，汇总固定保存到 reports/experiments/voice/")
        from .voice_experiment import run_voice
        print(run_voice(settings, args.limit, include_unwritten=args.include_unwritten,
                        sample_file=Path(args.sample_file) if args.sample_file else None))
        return
    if args.sample_file or args.include_unwritten:
        raise SystemExit("--sample-file 和 --include-unwritten 仅适用于 experiment voice")
    if not args.jobs and not args.bronze_run:
        raise SystemExit("请指定 --jobs 或 --bronze-run")
    jobs = load_jobs(Path(args.jobs) if args.jobs else None, Path(args.bronze_run) if args.bronze_run else None)
    out = run_experiment(settings, jobs, [p.strip() for p in args.profiles.split(",") if p.strip()],
                         [float(x) for x in args.retention.split(",")], limit=args.limit)
    if args.publish:
        import shutil
        dest = Path(args.publish)
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy(out / "report.md", dest / "REPORT.md")
        for name in ("results.json", "results.csv"):
            shutil.copy(out / name, dest / name)
        print("已发布到：", dest)
    print((out / "report.md").read_text(encoding="utf-8"))
    print("结果目录：", out)


def cmd_import_url(args, settings) -> None:
    """按链接导入职位：读职位页里的 JSON-LD / microdata，存成样例格式，可直接 run --sample。"""
    from .ats import fetch_job_urls, save_import

    rows, errors = fetch_job_urls(args.urls)
    for r in rows:
        print(f"- {r['company']} · {r['title']} · {r['location']} · {r['date_posted'] or '日期未知'} · {r['site']} · JD {len(r['description'])} 字符")
    for e in errors:
        print(f"! {e['url']}\n  {e['error']}")
    if not rows:
        sys.exit("没有导入任何职位")
    path = save_import(settings.output_dir, rows)
    print("已保存：", path)
    if args.run:
        from .pipeline import run
        s = run(settings, sample=path, tailor=not args.no_tailor, limit=args.limit, rescore=True)
        print(json.dumps({k: v for k, v in s.items() if k not in ("stale", "merged", "possible_duplicates")},
                         ensure_ascii=False, indent=2))
        print(f"\n队列：{s['index']}")
    else:
        print(f"下一步：accuratejob run --sample {path}")


def cmd_resume(args, settings) -> None:
    """accuratejob resume import 文件… [--rules] [--save]：与界面共用解析、核对和合并逻辑，遵守所选配置的资料目录。"""
    from .ui.api import App, ApiError

    demo = (ROOT / settings.get("paths.data_dir", "data")).resolve() == (ROOT / "samples/demo_data").resolve()
    app = App(ROOT, workspace="demo" if demo else "main", probe_ollama=False, cli_settings=settings)
    try:
        if args.save or args.action == "import":
            app._guard_write()
        _resume_action(app, args)
    except ApiError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        app.tasks.close()


def _resume_action(app, args):
    if args.action == "import" and not args.files:
        raise SystemExit("resume import 需要文件名")
    for f in args.files if args.action == "import" else []:
        path = Path(f).expanduser()
        t = app.tasks.wait(app.parse_resume(path.read_bytes(), path.name, "rules" if args.rules else "local")["task"], timeout=600)
        print(f"\n## {path.name} · {t.status}")
        print("\n".join(f"  {line}" for line in t.logs))
        if t.status != "done":
            raise SystemExit(t.error or "解析超时")
    selected = args.action == "merge" or args.only_these
    merged = app.merge_resume_library([app.resume_name(f) for f in args.files] if selected and args.files else None)
    print("\n合并：", merged["sources"], merged["counts"])
    if args.save:
        r = app.save_profile({"profile": merged["merged"]})
        print("已保存", r["saved"], "· 备份", r["backup"] or "无（第一次保存）")
    else:
        print("没有保存。确认无误后用 accuratejob resume merge [文件…] --save，或在界面“简历与资料”页查看、合并、保存。")


def cmd_ui(args, settings) -> None:
    from .ui.server import serve
    serve(port=args.port, workspace="demo" if args.demo else "main",
          open_browser=not args.no_browser, native=args.native)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="accuratejob", description="个人求职 Agent：夜间匹配 + 专属定制")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--config", help="settings.yaml 路径")
    p.add_argument("--profile", help="模型 profile：offline | local | hybrid | cloud | 自定义（见 accuratejob models）")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init").set_defaults(fn=cmd_init)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)

    r = sub.add_parser("run")
    inputs = r.add_mutually_exclusive_group()
    inputs.add_argument("--bronze-run", help="Replay verified Bronze Clean run without scraping again")
    inputs.add_argument("--sample", help="用本地 JSON 职位代替抓取，例：samples/jobs.json")
    r.add_argument("--require-ollama", action="store_true", help="Require real local chat and embedding; forbid fallback")
    r.add_argument("--offline", action="store_true", help="不调用任何模型（规则 + TF-IDF）")
    r.add_argument("--no-tailor", action="store_true", help="只打分不定制")
    r.add_argument("--limit", type=int)
    r.add_argument("--refresh-llm", action="store_true", help="重新提取岗位要求，刷新缓存并重评未完成职位")
    r.add_argument("--rescore", action="store_true", help="重新处理发现的未完成职位（保留已定制或人工状态）")
    r.set_defaults(fn=cmd_run)

    d = sub.add_parser("discover", help="Capture raw and clean Bronze data only")
    d.add_argument("--sample")
    d.add_argument("--require-both", action="store_true")
    d.set_defaults(fn=cmd_discover)
    sub.add_parser("verify-ollama").set_defaults(fn=cmd_verify_ollama)

    gh = sub.add_parser("github", help="读取本人公开 GitHub 仓库的 README，列出可补充进项目的句子")
    gh.add_argument("action", choices=["fetch", "show"])
    gh.add_argument("user", nargs="?", help="用户名或主页链接；默认用资料里的 basics.github")
    gh.set_defaults(fn=cmd_github)

    s = sub.add_parser("style")
    s.add_argument("action", choices=["build", "ban", "add", "show"])
    s.add_argument("phrases", nargs="*")
    s.add_argument("--offline", action="store_true")
    s.add_argument("--require-ollama", action="store_true")
    s.set_defaults(fn=cmd_style)
    expand = sub.add_parser("expand")
    expand.add_argument("--file", required=True)
    expand.add_argument("--target", default="150-230")
    expand.set_defaults(fn=cmd_expand)

    queue = sub.add_parser("queue")
    queue.add_argument("action", nargs="?", choices=["prune"])
    queue.add_argument("--apply", action="store_true", help="把已核验的未编辑旧稿移入备份目录")
    queue.set_defaults(fn=cmd_queue)

    m = sub.add_parser("mark")
    m.add_argument("job_id")
    m.add_argument("status", choices=["applied", "skipped", "interview", "rejected", "offer"])
    m.set_defaults(fn=cmd_mark)

    lr = sub.add_parser("learn")
    lr.add_argument("package_dir")
    lr.set_defaults(fn=cmd_learn)

    e = sub.add_parser("eval")
    e.add_argument("kind", choices=["metrics", "blind", "voice"])
    e.add_argument("-n", type=int, default=6)
    e.set_defaults(fn=cmd_eval)

    sub.add_parser("stats").set_defaults(fn=cmd_stats)

    mo = sub.add_parser("models")
    mo.add_argument("--check", action="store_true", help="实际探测每个 profile 是否可用")
    mo.set_defaults(fn=cmd_models)

    a = sub.add_parser("ats")
    a.add_argument("action", choices=["list", "test"])
    a.add_argument("target", nargs="*")
    a.add_argument("-n", type=int, default=5)
    a.add_argument("--all", action="store_true", help="不按标题关键词过滤")
    a.set_defaults(fn=cmd_ats)

    c = sub.add_parser("calibrate")
    c.add_argument("--ghost-days", type=int, default=30, help="applied 超过 N 天无回音视为未获面试；0 = 不计入")
    c.set_defaults(fn=cmd_calibrate)

    x = sub.add_parser("experiment")
    x.add_argument("mode", nargs="?", choices=["voice"])
    x.add_argument("--include-unwritten", action="store_true", help="voice 实验也包含已分档但尚未写信的职位")
    x.add_argument("--sample-file", help="voice 实验临时使用单篇样本，不修改正式风格档案")
    src = x.add_mutually_exclusive_group()
    src.add_argument("--jobs", help="sample JSON")
    src.add_argument("--bronze-run")
    x.add_argument("--profiles", default="offline,local")
    x.add_argument("--retention", default="0.6,0.7,0.8")
    x.add_argument("--limit", type=int, help="每组最多定制几个职位")
    x.add_argument("--publish", help="把 REPORT.md / results.json / results.csv 复制到这个目录（例：reports/experiments）")
    x.set_defaults(fn=cmd_experiment)

    iu = sub.add_parser("import-url", help="按链接导入职位（Workday / Greenhouse / SuccessFactors / 任何带 JSON-LD 的职位页）")
    iu.add_argument("urls", nargs="+")
    iu.add_argument("--run", action="store_true", help="导入后直接跑流水线（打分 + 定制）")
    iu.add_argument("--no-tailor", action="store_true")
    iu.add_argument("--limit", type=int)
    iu.set_defaults(fn=cmd_import_url)

    rs = sub.add_parser("resume", help="解析简历并合并进资料（正式工作区）")
    rs.add_argument("action", choices=["import", "merge"])
    rs.add_argument("files", nargs="*")
    rs.add_argument("--rules", action="store_true", help="只用规则解析，不调用本地模型")
    rs.add_argument("--only-these", action="store_true", help="只合并这次给的文件（默认合并简历库里全部已解析的版本）")
    rs.add_argument("--save", action="store_true", help="写入 data/profile.yaml（先备份）")
    rs.set_defaults(fn=cmd_resume)

    u = sub.add_parser("ui", help="打开本机界面")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--demo", action="store_true", help="以演示工作区（Alex Demo）启动")
    u.add_argument("--no-browser", action="store_true")
    u.add_argument("--native", action="store_true", help="用独立窗口打开（需要 pip install pywebview）")
    u.set_defaults(fn=cmd_ui)

    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    settings = load_settings(Path(args.config) if args.config else None)
    from .model_profiles import apply_profile
    settings = apply_profile(settings, args.profile)
    args.fn(args, settings)


if __name__ == "__main__":
    main()
