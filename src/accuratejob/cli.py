"""Command line entry point: accuratejob <command>

  init                     copy the example data files and create .env
  doctor                   check the environment (Ollama / API key / personal data)
  run [--sample F] [--no-tailor] [--limit N]
                           run the full pipeline once
  nightly                  the same unattended, for a schedule: local models only, optional steps may fail
  style add FILE           clean and save a writing sample
  style build | show       build the style profile or show the habits card
  expand --file FILE       keep your sentences and expand in your own style
  experiment voice         compare the writing habits of letters in the queue
  style ban "PHRASE" ...    add phrases you never want to see to the banned list
  queue                    show today's review queue
  mark <job_id> applied|skipped|interview|rejected|offer [--date YYYY-MM-DD] [--note TEXT]
  followups                applications waiting for an answer and when to follow up
  export <job_id> [--format docx|pdf|both]
                           resume and cover letter as Word / PDF files
  clean [--older-than 30] [--apply]
                           old raw batches, cached model answers, logs and backups: list, or delete with --apply
  check-open               see whether waiting jobs are still open; closed ones leave the queue
  learn <package_dir>      bring your edited answers back into the answer bank
  eval metrics | blind     evaluation
  stats                    number of jobs per status
  models                   list model profiles and availability (--profile NAME before any command switches for that run)
  setup-cloud              cloud writing with your own Claude or OpenAI API key
  setup-model              local model: what fits this computer, what is installed; --pull / --use / --install-ollama
  ats list | ats test <ats> <board|url>
                           ATS direct: list known boards / test-fetch one company's careers page
  calibrate [--ghost-days N]
                           calibrate scoring with interview / rejected outcomes
  experiment --jobs F --profiles a,b --retention 0.6,0.7
                           experiment comparing models × min_retention
  import-url URL… [--run]  import jobs by link (Workday / Greenhouse / SuccessFactors / JSON-LD job pages)
  resume import FILE… [--rules] [--save]
  resume merge [FILE…] [--save]
                           parse several resumes and merge them into the profile (same checks as the interface)
  ui [--port 8765] [--demo] [--no-browser] [--native]
                           open the local interface (resume parsing, answer bank, pipeline, backend data)
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import signal
import sys
import threading
import time
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from urllib.parse import urlsplit

from .config import ROOT, load_personal, load_settings
from .privacy import SafeFormatter, quiet_clients, redact


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    for handler in logging.getLogger().handlers:
        handler.setFormatter(SafeFormatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S"))
    quiet_clients()


def cmd_init(args, settings) -> None:
    d = settings.data_dir
    for name in ("profile", "story_bank", "answer_bank"):
        src, dst = d / f"{name}.example.yaml", d / f"{name}.yaml"
        if dst.exists():
            print(f"Already exists, skipped: {dst.relative_to(ROOT)}")
        else:
            shutil.copy(src, dst)
            print(f"Created: {dst.relative_to(ROOT)}  ← fill this in")
    env = ROOT / ".env"
    if not env.exists():
        env.touch(mode=0o600)                 # it will hold your API key
        env.write_bytes((ROOT / ".env.example").read_bytes())
        print("Created: .env  ← add your own ANTHROPIC_API_KEY or OPENAI_API_KEY if you want cloud writing (accuratejob setup-cloud)")


@contextmanager
def _ollama(settings, wanted: bool = True):
    """An installed Ollama that isn't running is started for this command and stopped after it: setup-model leaves none running either."""
    from .local_models import Started, ensure_ollama
    started = Started()
    try:
        if wanted and ensure_ollama(settings, started=started):
            print("Started Ollama for this run")
        yield
    finally:
        started.terminate()


def _with_ollama(command):
    @wraps(command)
    def run(args, settings):
        with _ollama(settings):
            command(args, settings)
    return run


@_with_ollama
def cmd_doctor(args, settings) -> None:
    from .embeddings import Embedder
    from .llm import LLMRouter

    from .model_profiles import model_mode
    pd = load_personal(settings)
    llm, emb = LLMRouter(settings), Embedder(settings)
    print("Local model:", llm.describe()["local"])
    print("Cloud model:", llm.describe()["cloud"])
    print("Embeddings: ", emb.backend)
    notice = model_mode(llm, emb).get("notice")
    if notice:
        print(f"⚠️  {notice} Set up a model: accuratejob setup-model")
    if pd.using_examples:
        print("Still using example files for:", ", ".join(pd.using_examples), "(run accuratejob init, then fill them in)")
    else:
        print("Your own data files are in use (no example files)")
    from .progress import checklist
    if todo := [c for c in checklist(settings, {"running": False}) if not c["done"] and c["id"] != "model"]:      # the model has its own lines above
        print("Still missing:")
        for c in todo:
            print(f"  - {c['label']}: {c['detail']}")
    from .tailoring.retrieval import is_placeholder
    real = [a for a in pd.answers if not is_placeholder(a.get("answer"))]
    print(f"Story bank {len(pd.stories)} · usable answers {len(real)} · style profile {"Built" if pd.style else "not built (accuratejob style build)"}")


def cmd_run(args, settings) -> None:
    from .pipeline import run

    with _ollama(settings):
        s = run(settings, sample=Path(args.sample) if args.sample else None,
                tailor=not args.no_tailor, limit=args.limit, rescore=args.rescore, refresh_llm=args.refresh_llm,
                bronze_run=Path(args.bronze_run) if args.bronze_run else None, require_ollama=args.require_ollama)
    shown = {k: v for k, v in s.items() if k not in ("stale", "merged", "possible_duplicates")}
    shown["merged"] = len(s.get("merged") or [])
    shown["possible_duplicates"] = len(s.get("possible_duplicates") or [])
    print(json.dumps(shown, ensure_ascii=False, indent=2))
    notice = (s.get("models") or {}).get("notice")
    from .report import unscored_notice
    for text in (s.get("discovery_notice"), notice, unscored_notice(s["unscored"]) if s.get("unscored") else ""):
        if text:
            print(f"\n⚠️  {text}")
    print(f"\nStart here in the morning: {s['index']}")


def cmd_nightly(args, settings) -> None:
    from .nightly import nightly
    out = nightly(settings)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if out["status"] == "failed":
        sys.exit(1)


def cmd_discover(args, settings) -> None:
    from .discovery import collect
    jobs, path = collect(settings, sample=Path(args.sample) if args.sample else None)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(f"Bronze: {path}")
    if not jobs:
        sys.exit("No usable jobs; inspect bronze manifest")


def cmd_check_open(args, settings) -> None:
    from .db import JobDB
    from .postings import review_with
    with JobDB(settings.db_path) as db:
        res = review_with(settings, db, web=True, recheck_days=0)
    for kind, label in (("closed", "Closed"), ("expired", "Dropped"), ("flagged", "Has materials, looks closed")):
        for r in res[kind]:
            print(f"{label}: {r['id'][:8]}  {r['company']} · {r['title']}  ({r['why']})")
    print(f"Checked {res['checked']} links")


def cmd_export(args, settings) -> None:
    from .db import JobDB
    from .export import FORMATS, KINDS, ExportError, export
    with JobDB(settings.db_path) as db:
        found = db.find(args.job_id)
    if len(found) != 1:
        sys.exit("No job with this id" if not found else "Several jobs start with this id; type more of it")
    if not found[0]["package_dir"]:
        sys.exit("This job has no materials yet")
    folder, profile, made = Path(found[0]["package_dir"]), load_personal(settings).profile, 0
    for kind in KINDS:
        if kind == "cover_letter" and not (folder / "cover_letter.md").exists():
            continue
        for fmt in FORMATS if args.format == "both" else [args.format]:
            try:
                out = export(folder, profile, kind, fmt, sections=settings.get("resume.sections"))
            except ExportError as exc:
                print(f"{kind} ({fmt}): {exc}")
                continue
            made += 1
            print(out["path"])
            for n in out["notices"]:
                print(f"  ⚠️  {n}")
    if not made:
        sys.exit(1)


def cmd_clean(args, settings) -> None:
    from .cleanup import clean
    try:
        out = clean(settings, args.older_than, apply=args.apply)
    except ValueError as exc:
        sys.exit(str(exc))
    for item in out["items"]:
        print(f"{item['kind']:8}  {item['bytes'] / 1e6:8.2f} MB  {item['path']}")
    print(("Deleted" if args.apply else "Can be deleted") + f": {len(out['items'])} items, {out['bytes'] / 1e6:.1f} MB older than {out['days']} days")
    if out["failed"]:
        sys.exit("Couldn't delete: " + ", ".join(out["failed"]))
    if out["items"] and not args.apply:
        print("Nothing was deleted. Add --apply to delete these for good.")


@_with_ollama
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
    """Read the READMEs of your public repositories and list candidate sentences. Ticking and merging happens under "Resume & profile" in the interface."""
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
            raise SystemExit(f"{exc} (or set basics.github in data/profile.yaml)")
        rec = fetch(user, Http(min_interval_s=0.5, retries=1))
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{user}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    files = sorted(folder.glob("*.json"), key=lambda f: -f.stat().st_mtime) if folder.exists() else []
    if not files:
        raise SystemExit("Nothing read yet: accuratejob github fetch <username>")
    rec = json.loads(files[0].read_text(encoding="utf-8"))
    projects = load_personal(settings).profile.get("projects") or []
    print(f"{rec['user']} · read {rec['fetched_at']} · {len(rec['repos'])} repositories")
    for r in rec["repos"]:
        hint = suggest_project(r, projects)
        print(f"\n== {r['name']} ({r['language'] or '—'}, README {r['readme_words']} words)"
              + (f" → may be “{hint}” in your profile" if hint else ""))
        for i, c in enumerate(r["candidates"]):
            print(f"  [{i}] {c['text']}")
    print("\nTick sentences under “Resume & profile → GitHub projects” in the interface; nothing is written until you click “Save profile”.")


def cmd_style(args, settings) -> None:
    from .llm import LLMRouter
    from .tailoring.style import append_banned, build_style_profile

    if args.action == "add":
        from .ui.api import App
        if len(args.phrases) != 1:
            raise SystemExit("Usage: accuratejob style add FILE")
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
            raise SystemExit("Run accuratejob style build --offline first")
        print(style_notes(style))
    elif args.action == "build":
        with _ollama(settings, not args.offline):
            prof = build_style_profile(settings, load_personal(settings), LLMRouter(settings, force_offline=args.offline, require_local=args.require_ollama))
        print(f"Style profile written to {settings.data_dir / 'style_profile.yaml'} ({prof['corpus_docs']} docs, {prof['corpus_words']} words)")
        if prof.get("warning"):
            print("⚠️", prof["warning"])
        print("\n" + prof["description"])
    elif args.action == "ban":
        print("Updated:", append_banned(settings, args.phrases))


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
        raise SystemExit("--target needs a positive range such as 150-230")
    pd = load_personal(settings)
    if not pd.style.get("habits"):
        raise SystemExit("Run accuratejob style build --offline first")
    units = [u for u in evidence_units(pd) if u[0] in {"experience", "project", "story"}]
    with _ollama(settings):
        result = expand_text(Path(args.file).read_text(), facts=[u[2] for u in units], units=units,
                             llm=LLMRouter(settings, require_local=True), habits=pd.style["habits"], target=(lo, hi))
    dest = settings.output_dir / "expanded"
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".txt")
    path.write_text(result.text)
    print(f"To check · close to your writing {result.check.metrics['voice_score']:.2f} · {path}")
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
        raise SystemExit("--apply only works with queue prune")
    with JobDB(settings.db_path) as db:
        qdir = queue_dir(settings.output_dir)
        rows = pending_rows(db, qdir)
        print(render_index(qdir, rows, {}))


def _past_day(text: str) -> str:
    from datetime import date
    try:
        day = date.fromisoformat(text)
    except ValueError:
        sys.exit(f"Not a date: {text} (use YYYY-MM-DD)")
    if day > date.today():
        sys.exit(f"{text} is in the future")
    return day.isoformat()


def cmd_followups(args, settings) -> None:
    from .db import JobDB

    with JobDB(settings.db_path) as db:
        rows = db.follow_ups(int(settings.get("tracking.follow_up_days", 10) or 0))
    for r in rows:
        print(f"{r['due']}  {r['id'][:8]}  {r['company']} · {r['title']}  ({r['status']}{', applied ' + r['applied_at'][:10] if r['applied_at'] else ''})")
    if not rows:
        print("Nothing to follow up")


def cmd_mark(args, settings) -> None:
    from .db import JobDB

    db = JobDB(settings.db_path)
    found = db.find(args.job_id)
    if not found:
        sys.exit(f"No job with an id starting {args.job_id!r} (accuratejob queue lists them)")
    if len(found) > 1:
        sys.exit(f"{args.job_id!r} matches several jobs; use more of the id:\n"
                 + "\n".join(f"  {r['id']}  {r['company']} · {r['title']}" for r in found))
    row = found[0]
    at = _past_day(args.date) if args.date else ""
    db.update(row["id"], status=args.status, at=at, note=args.note or "")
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
        print("Saved:", save_metrics(settings, m))
    else:
        blind_test(settings, n=args.n)


def cmd_stats(args, settings) -> None:
    from .db import JobDB

    if not settings.db_path.exists():
        sys.exit("No jobs yet: run the pipeline first (accuratejob run)")
    counts = JobDB(settings.db_path).stats()
    width = max((len(k) for k in counts), default=0)
    for status, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"{status:<{width}}  {n}")
    print(f"{'total':<{width}}  {sum(counts.values())}")


def cmd_models(args, settings) -> None:
    with _ollama(settings, args.check):
        _show_models(args, settings)


def _show_models(args, settings) -> None:
    from .model_profiles import availability, profiles

    active = settings.get("active_model_profile") or "(not set: uses the llm / embeddings sections of settings.yaml)"
    if active == "auto":
        from .embeddings import Embedder
        from .llm import LLMRouter
        from .model_profiles import model_mode
        mode = model_mode(LLMRouter(settings), Embedder(settings))
        active += f" → now {mode['mode']}" + (f": {mode['notice']}" if mode.get("notice") else "")
    print("Current:", active)
    for name, p in profiles(settings).items():
        st = availability(settings, name) if args.check else {}
        flag = ("✅" if st.get("ready") else "❌") if st else "·"
        print(f"{flag} {name:8s} {p.get('description', '')}" + (f"  {st}" if st else ""))


def cmd_setup_model(args, settings) -> None:
    """This computer, the model size that fits, what is already installed; and, when asked, install / download / switch."""
    from . import local_models as lm
    from .ui.api import ApiError, App
    app = App(settings.root, cli_settings=settings, config=args.config)
    try:
        if args.install_ollama:
            try:
                sure = args.yes or input("Download Ollama from github.com/ollama/ollama into .runtime/ (checked by SHA-256)? [y/N] ").strip().lower() in {"y", "yes"}
            except EOFError:                   # nobody can answer, as in a script
                raise SystemExit("\nNot installed. Add --yes to install without this question") from None
            if not sure:
                raise SystemExit("Not installed")
            res = lm.install_ollama(settings.root, progress=_bar("Ollama"), helpers=app.helpers)
            print(f"\nInstalled Ollama {res['version']} at {res['binary']}")
            st = app.start_ollama()
            print("Ollama works; runs and the interface start it when they need it" if st.get("running")
                  else "Installed, but it didn't start; see output/logs/ollama_ui.log")
        if args.pull:
            chat, embed = lm.chat_ollama_host(settings), lm.embedding_ollama_host(settings)
            if not all(lm.ollama_up(h) for h in (chat, embed)):
                if not lm.ollama_binary(settings.root):
                    raise SystemExit("Ollama isn't installed: run accuratejob setup-model --install-ollama, or install it from ollama.com")
                st = app.start_ollama()
                print("Started Ollama" if st.get("running") else "Ollama didn't start; see output/logs/ollama_ui.log")
            info = lm.machine(settings.root)
            model = lm.recommend(info)["model"] if args.pull == "recommended" else args.pull
            for name, host in ((model, chat), (lm.EMBED_MODEL["model"], embed)):
                print(f"Downloading {name} through Ollama at {host}…")
                lm.pull(host, name, _bar(name))
                print()
            args.use = args.use or model
        if args.use:
            r = app.use_local_model({"backend": "openai_local" if args.server else "ollama", "model": args.use,
                                     "host": args.server or lm.chat_ollama_host(settings)})
            print(f"Saved in {r['saved']}: local model {args.use}" + (f" (backup {r['backup']})" if r["backup"] else ""))
            if not (args.server or args.pull) and lm.missing(lm.chat_ollama_host(settings), args.use):
                print(f"⚠️  It isn't downloaded yet: accuratejob setup-model --pull {args.use}")
            if args.use not in lm.RECOMMENDED:
                print(f"⚠️  {lm.OTHER_MODEL_NOTICE}")
        if args.install_ollama or args.pull or args.use:
            return
        info = lm.machine(settings.root)
        print(f"This computer: {info['ram_gb'] or '?'} GB memory ({info['free_ram_gb'] if info['free_ram_gb'] is not None else '?'} GB free now), {info['free_disk_gb'] or '?'} GB free disk, "
              + ("Apple silicon" if info["apple_silicon"] else f"{info['system']} {info['arch']}"))
        print(f"Local model now: {settings.get('llm.local.model', '—')} ({settings.get('llm.local.backend', 'none')})\n")
        for o in lm.options_for(info):
            flag = "→" if o["recommended"] else (" " if o["fits"] else "×")
            need = f"{o['min_ram_gb']} GB+ memory" if o["min_ram_gb"] else "any memory"
            print(f" {flag} {o['label']:25s} {o['model']:18s} {o['download_gb']:4.1f} GB  {need:15s} {o['quality']}")
        if tight := lm.tight_now(info, lm.recommend(info)["model"]):
            print(f"\n⚠️  {tight}")
        found = lm.detect(settings.root, lm.chat_ollama_host(settings))
        ol = found["ollama"]
        print(f"\nOllama: {'running at ' + ol['host'] if ol['running'] else 'not running'}"
              + (f" · program {ol['binary']}" if ol["binary"] else " · not installed"))
        for m in ol["models"]:
            print(f"   {m['name']:28s} {m['params']:>6s} {m['quant']:8s}" + ("" if m["chat"] else " (embeddings)"))
        for sv in found["servers"]:
            print(f"{sv['name']} at {sv['host']}: " + ", ".join(m["name"] for m in sv["models"]))
        print("\nNext:")
        print("\n".join("  " + line for line in lm.guide_lines()))
    except (ApiError, lm.SetupError, OSError) as exc:
        raise SystemExit(("\n" if args.pull else "") + str(exc)) from exc         # below the line that shows the progress
    finally:
        app.end()                             # only what this command started; runs start Ollama again when needed
        app.tasks.close()


CLOUD_LINES = [
    "Cloud writing is optional. It uses YOUR OWN API key, and the provider bills you for each use.",
    "  Claude: create a key at https://platform.claude.com        → ANTHROPIC_API_KEY in .env",
    "  OpenAI: create a key at https://platform.openai.com/api-keys → OPENAI_API_KEY in .env",
    "A Claude, ChatGPT or Codex subscription is not an API key: the API is billed separately.",
    "Sent to the provider: the job posting, the one answer, or the resume bullets and education, that a draft is based on, and the stories you linked to that answer.",
    "Never sent: your other answers, your profile, your style profile and writing samples. With a style profile, your local model writes everything.",
    "Keep a local model running too: it checks what the cloud model wrote. Without it, most cloud drafts are replaced by your own text.",
]


def cmd_setup_cloud(args, settings) -> None:
    """Which cloud service writes, whether its key is set, and what using it means."""
    from .llm import CLOUD, cloud_missing
    from .model_profiles import apply_profile
    from .ui.api import ApiError, App
    if args.use:
        app = App(settings.root, cli_settings=settings, config=args.config)
        try:
            r = app.use_cloud_model({"backend": args.use, "model": args.model or "", "escalate_model": args.strong_model or ""})
        except ApiError as exc:
            raise SystemExit(str(exc)) from exc
        finally:
            settings = app.settings()
            app.tasks.close()
        settings = apply_profile(settings, args.profile)          # what is written with now, which may not be what was saved
        print(f"Saved in {r['saved']}: {CLOUD[args.use]['label']} is your cloud service")
    print("\n".join(CLOUD_LINES) + "\n")
    now = settings.get("llm.cloud.backend", "none")
    active = settings.get("llm.writing_tier") == "cloud" and now != "none"
    chosen = settings.get("cloud_model.backend") or ""
    for name, c in CLOUD.items():
        state = {"key": f"no {c['key']} in .env", "package": "key set, but the anthropic package is missing", "": "key set"}[cloud_missing(name)]
        print(f" {'→' if name == now else ' '} {name:10s} {c['label']:7s} {state}")
    name = settings.get("active_model_profile") or "your own settings"
    print(f"\nModels now: {settings.get('llm.cloud.model') or '—'}, then {settings.get('llm.cloud.escalate_model') or 'the same'} when checks fail." if active else
          f"\nNothing is written in the cloud now: the profile {name} doesn't use a cloud service."
          + (f" {CLOUD[chosen]['label']} is saved for the profiles auto, hybrid and cloud." if chosen in CLOUD else ""))
    print("Change: accuratejob setup-cloud --use anthropic|openai [--model NAME] [--strong-model NAME]")


def _bar(label: str):
    def show(status, done, total):
        if done and total:
            print(f"\r  {label}: {status} {100 * done // total:3d}% of {total / 1e9:.1f} GB", end="", flush=True)
        else:
            print(f"\r  {label}: {status}{' ' * 20}", end="", flush=True)
    return show


def cmd_ats(args, settings) -> None:
    from .ats import Board, Fetcher, Http, registry_for, title_matcher
    from .privacy import hide_link

    cfg = settings.get("ats", {}) or {}
    if args.action == "list":
        reg = registry_for(settings)
        for b in reg.boards.values():
            print(f"{b.source:9s} {b.ats:15s} {b.board or b.url}  {b.company}")
        for p in reg.problems:
            print(f"! {p['source']}: {p['entry']}: {p['error']}")
        print(f"{len(reg.boards)} boards; ats.enabled={bool(cfg.get('enabled'))}")
        return
    if args.action == "merge":
        from . import directory
        if not args.target:
            sys.exit("Usage: accuratejob ats merge FILE [FILE ...] [--approved FILE] [--dry-run] (JSON or CSV: company, careers link or ats + board, size, confidence)")
        try:
            res = directory.merge([row for f in args.target for row in directory.read_rows(Path(f))], dry_run=args.dry_run,
                                  approved=directory.read_rows(Path(args.approved)) if args.approved else None)
        except (OSError, ValueError) as exc:
            sys.exit(f"Nothing written: {exc}")
        print("\n".join([*res["problems"], *(f"! {d}" for d in res["differences"])]))
        print(f"{res['added']} added, {res['total']} companies in the directory, sizes {res['sizes']}, {len(res['problems'])} rows left out")
        if not res["ready"]:
            sys.exit("Nothing written: " + ("the rows that pass aren't exactly the approved companies" if res["differences"] else
                                            "rows were left out. Correct or remove them, or name the approved companies with --approved FILE"))
        if not res["written"]:
            print("Nothing written (dry run)")
        return
    if not args.target or len(args.target) != 2:
        sys.exit("Usage: accuratejob ats test <ats> <board or url>")
    ats, target = args.target
    spec = {"ats": ats, ("url" if target.startswith("http") else "board"): target}
    kw = [] if args.all else (cfg.get("title_keywords") or [x["term"] for x in settings.get("discovery.searches", []) or []])
    f = Fetcher(Http(min_interval_s=1.0), title_ok=title_matcher(kw, [] if args.all else settings.get("filters.title_exclude", []) or []),
                max_jobs=args.n, search_terms=kw)
    rows = f.fetch(Board.from_cfg(spec))
    for r in rows:
        print(f"- {r['company']} · {r['title']} · {r['location']} · {r['date_posted']} · JD {len(r['description'])} characters\n  {r['job_url']}")
    print(f"{len(rows)} jobs (title filter: {"None" if args.all else kw})")
    if rows.missed:
        print(f"Not everything could be read: {hide_link(str(rows.missed[0]))}")


def cmd_calibrate(args, settings) -> None:
    from .calibration import run_calibration

    path, result = run_calibration(settings, args.ghost_days)
    print(path.read_text(encoding="utf-8"))
    print("Machine-readable:", path.parent / "calibration.json")


@_with_ollama
def cmd_experiment(args, settings) -> None:
    from .experiments import load_jobs, run_experiment

    if args.mode == "voice":
        if args.jobs or args.bronze_run or args.publish:
            raise SystemExit("the voice experiment takes jobs from the queue and always saves its summary to reports/experiments/voice/")
        from .voice_experiment import run_voice
        print(run_voice(settings, args.limit, include_unwritten=args.include_unwritten,
                        sample_file=Path(args.sample_file) if args.sample_file else None))
        return
    if args.sample_file or args.include_unwritten:
        raise SystemExit("--sample-file and --include-unwritten only work with experiment voice")
    if not args.jobs and not args.bronze_run:
        raise SystemExit("Pass --jobs or --bronze-run")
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
        print("Published to:", dest)
    print((out / "report.md").read_text(encoding="utf-8"))
    print("Results folder:", out)


def cmd_import_url(args, settings) -> None:
    """Import jobs by link: read the JSON-LD / microdata on the job page and save it in the sample format for run --sample."""
    from .ats import fetch_job_urls, save_import

    if args.run:
        from .pipeline import require_own_profile
        try:
            require_own_profile(load_personal(settings))       # before visiting any page
        except ValueError as exc:
            sys.exit(str(exc))
    rows, errors = fetch_job_urls(args.urls)
    for r in rows:
        print(f"- {r['company']} · {r['title']} · {r['location']} · {r['date_posted'] or "date unknown"} · {r['site']} · JD {len(r['description'])} characters")
    for e in errors:
        print(f"! {e['url']}\n  {e['error']}")
    if not rows:
        sys.exit("No jobs imported")
    path = save_import(settings.output_dir, rows)
    print("Saved:", path)
    if args.run:
        from .pipeline import run
        with _ollama(settings):
            s = run(settings, sample=path, tailor=not args.no_tailor, limit=args.limit, rescore=True)
        print(json.dumps({k: v for k, v in s.items() if k not in ("stale", "merged", "possible_duplicates")},
                         ensure_ascii=False, indent=2))
        print(f"\nQueue: {s['index']}")
    else:
        print(f"Next: accuratejob run --sample {path}")


def cmd_resume(args, settings) -> None:
    """accuratejob resume import FILE… [--rules] [--save]: shares parsing, checking and merging with the interface and follows the data folder of the chosen settings."""
    from .ui.api import App, ApiError

    demo = (ROOT / settings.get("paths.data_dir", "data")).resolve() == (ROOT / "samples/demo_data").resolve()
    app = App(ROOT, workspace="demo" if demo else "main", probe_ollama=False, cli_settings=settings)
    try:
        if args.save or args.action == "import":
            app._guard_write()
        with _ollama(settings, args.action == "import" and not args.rules):
            _resume_action(app, args)
    except ApiError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        app.tasks.close()


def _resume_action(app, args):
    if args.action == "import" and not args.files:
        raise SystemExit("resume import needs a file name")
    for f in args.files if args.action == "import" else []:
        path = Path(f).expanduser()
        t = app.tasks.wait(app.parse_resume(path.read_bytes(), path.name, "rules" if args.rules else "local")["task"], timeout=600)
        print(f"\n## {path.name} · {t.status}")
        print("\n".join(f"  {line}" for line in t.logs))
        if t.status != "done":
            raise SystemExit(t.error or "Parsing timed out")
    selected = args.action == "merge" or args.only_these
    merged = app.merge_resume_library([app.resume_name(f) for f in args.files] if selected and args.files else None)
    print("\nMerged:", merged["sources"], merged["counts"])
    if args.save:
        r = app.save_profile({"profile": merged["merged"]})
        print("Saved", r["saved"], "· backup", r["backup"] or "none (first save)")
    else:
        print("Not saved. When it looks right, run accuratejob resume merge [FILE…] --save, or review, merge and save on the “Resume & profile” page.")


def cmd_ui(args, settings) -> None:
    from .ui.server import serve
    serve(port=args.port, workspace="demo" if args.demo else "main",
          open_browser=not args.no_browser, native=args.native, config=args.config)


def main(argv: list[str] | None = None) -> None:
    if sys.platform == "win32":               # file locks and signals it relies on don't exist there
        sys.exit("AccurateJob runs on macOS and Linux, not on Windows. The Linux version inside WSL may work, but it hasn't been tried")
    p = argparse.ArgumentParser(prog="accuratejob", description="Personal job search agent: overnight matching + tailored applications")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--config", help="path to settings.yaml")
    p.add_argument("--profile", help="model profile: auto (default) | local | hybrid | cloud | custom (see accuratejob models)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init").set_defaults(fn=cmd_init)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)

    r = sub.add_parser("run")
    inputs = r.add_mutually_exclusive_group()
    inputs.add_argument("--bronze-run", help="Replay verified Bronze Clean run without scraping again")
    inputs.add_argument("--sample", help="use jobs from a local JSON file instead of fetching, e.g. samples/jobs.json")
    r.add_argument("--require-ollama", action="store_true", help="Require real local chat and embedding; forbid fallback")
    r.add_argument("--no-tailor", action="store_true", help="Score only, no tailoring")
    r.add_argument("--limit", type=int)
    r.add_argument("--refresh-llm", action="store_true", help="re-extract requirements, refresh the cache and rescore unfinished jobs")
    r.add_argument("--rescore", action="store_true", help="reprocess discovered jobs that are unfinished (keeps tailored or manual statuses)")
    r.set_defaults(fn=cmd_run)

    sub.add_parser("nightly", help="the unattended run: start the local model, refresh the style profile, then run").set_defaults(fn=cmd_nightly)

    d = sub.add_parser("discover", help="Capture raw and clean Bronze data only")
    d.add_argument("--sample")
    d.set_defaults(fn=cmd_discover)
    sub.add_parser("verify-ollama").set_defaults(fn=cmd_verify_ollama)

    gh = sub.add_parser("github", help="read the READMEs of your public GitHub repositories and list sentences you could add to projects")
    gh.add_argument("action", choices=["fetch", "show"])
    gh.add_argument("user", nargs="?", help="username or profile link; defaults to basics.github in your profile")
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
    queue.add_argument("--apply", action="store_true", help="move verified, unedited old drafts to the backup folder")
    queue.set_defaults(fn=cmd_queue)

    m = sub.add_parser("mark", help="set a job's status; the id can be its first characters")
    m.add_argument("job_id")
    m.add_argument("status", choices=["applied", "skipped", "interview", "rejected", "offer"])
    m.add_argument("--date", help="when it happened, YYYY-MM-DD; default: today")
    m.add_argument("--note", help="a remark kept in the job's history")
    m.set_defaults(fn=cmd_mark)

    sub.add_parser("followups", help="applications waiting for an answer and when to follow up").set_defaults(fn=cmd_followups)

    ex = sub.add_parser("export", help="resume and cover letter of one job as Word / PDF files")
    ex.add_argument("job_id", help="the id or its first characters")
    ex.add_argument("--format", choices=["docx", "pdf", "both"], default="both")
    ex.set_defaults(fn=cmd_export)

    cl = sub.add_parser("clean", help="delete old raw batches, cached model answers, logs and backups (lists them first)")
    cl.add_argument("--older-than", type=int, default=30, metavar="DAYS")
    cl.add_argument("--apply", action="store_true", help="really delete; without it the command only lists")
    cl.set_defaults(fn=cmd_clean)

    sub.add_parser("check-open", help="see whether waiting jobs are still open; closed ones leave the queue").set_defaults(fn=cmd_check_open)

    lr = sub.add_parser("learn")
    lr.add_argument("package_dir")
    lr.set_defaults(fn=cmd_learn)

    e = sub.add_parser("eval")
    e.add_argument("kind", choices=["metrics", "blind", "voice"])
    e.add_argument("-n", type=int, default=6)
    e.set_defaults(fn=cmd_eval)

    sub.add_parser("stats").set_defaults(fn=cmd_stats)

    mo = sub.add_parser("models")
    mo.add_argument("--check", action="store_true", help="actually probe whether each profile works")
    sm = sub.add_parser("setup-model", help="local model: what fits this computer, what is installed; install, download or switch")
    sm.add_argument("--pull", metavar="TAG", help="download a model through Ollama (and the embedding model), then use it; 'recommended' picks by memory")
    sm.add_argument("--use", metavar="NAME", help="use a model that is already installed")
    sm.add_argument("--server", metavar="URL", help="with --use: a local server speaking the OpenAI API (LM Studio, llama.cpp), e.g. http://127.0.0.1:1234")
    sm.add_argument("--install-ollama", action="store_true", help="download Ollama from its GitHub releases into .runtime/ (no admin rights)")
    sm.add_argument("--yes", action="store_true", help="don't ask before installing")
    mo.set_defaults(fn=cmd_models)
    sm.set_defaults(fn=cmd_setup_model)
    sc = sub.add_parser("setup-cloud", help="cloud writing with your own Claude or OpenAI API key: what it means, choose the service")
    sc.add_argument("--use", choices=["anthropic", "openai"])
    sc.add_argument("--model", help="model for the first draft (default: the service's smaller model)")
    sc.add_argument("--strong-model", help="model used when checks fail, and by the cloud profile")
    sc.set_defaults(fn=cmd_setup_cloud)

    a = sub.add_parser("ats")
    a.add_argument("action", choices=["list", "test", "merge"], help="merge: add a list of companies to the directory that ships with the program")
    a.add_argument("target", nargs="*")
    a.add_argument("-n", type=int, default=5)
    a.add_argument("--all", action="store_true", help="don't filter by title keywords")
    a.add_argument("--approved", metavar="FILE", help="merge: write only if the rows that pass are exactly these companies")
    a.add_argument("--dry-run", action="store_true", help="merge: check and report, write nothing")
    a.set_defaults(fn=cmd_ats)

    c = sub.add_parser("calibrate")
    c.add_argument("--ghost-days", type=int, default=30, help="count applications with no reply after N days as no interview; 0 = leave them out")
    c.set_defaults(fn=cmd_calibrate)

    x = sub.add_parser("experiment")
    x.add_argument("mode", nargs="?", choices=["voice"])
    x.add_argument("--include-unwritten", action="store_true", help="voice experiment: also include tiered jobs without a letter yet")
    x.add_argument("--sample-file", help="voice experiment: use one sample temporarily without changing the real style profile")
    src = x.add_mutually_exclusive_group()
    src.add_argument("--jobs", help="sample JSON")
    src.add_argument("--bronze-run")
    x.add_argument("--profiles", default="baseline,local", help="model profiles to compare; baseline = no model, your own text")
    x.add_argument("--retention", default="0.6,0.7,0.8")
    x.add_argument("--limit", type=int, help="max jobs to tailor per group")
    x.add_argument("--publish", help="copy REPORT.md / results.json / results.csv to this folder (e.g. reports/experiments)")
    x.set_defaults(fn=cmd_experiment)

    iu = sub.add_parser("import-url", help="import jobs by link (Workday / Greenhouse / SuccessFactors / any job page with JSON-LD)")
    iu.add_argument("urls", nargs="+")
    iu.add_argument("--run", action="store_true", help="run the pipeline right after importing (score + tailor)")
    iu.add_argument("--no-tailor", action="store_true")
    iu.add_argument("--limit", type=int)
    iu.set_defaults(fn=cmd_import_url)

    rs = sub.add_parser("resume", help="parse resumes and merge them into your profile (main workspace)")
    rs.add_argument("action", choices=["import", "merge"])
    rs.add_argument("files", nargs="*")
    rs.add_argument("--rules", action="store_true", help="rule-based parsing only, no local model")
    rs.add_argument("--only-these", action="store_true", help="merge only the files given now (default: every parsed version in the resume library)")
    rs.add_argument("--save", action="store_true", help="write data/profile.yaml (backs it up first)")
    rs.set_defaults(fn=cmd_resume)

    u = sub.add_parser("ui", help="open the local interface")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--demo", action="store_true", help="start in the demo workspace (Alex Demo)")
    u.add_argument("--no-browser", action="store_true")
    u.add_argument("--native", action="store_true", help="open in its own window (needs pip install pywebview)")
    u.set_defaults(fn=cmd_ui)

    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    from .model_profiles import apply_profile
    try:
        settings = apply_profile(load_settings(Path(args.config) if args.config else None), args.profile)
        with _ends_cleanly():
            args.fn(args, settings)
    except Stopped:
        sys.exit(128 + signal.SIGTERM)
    except Exception as exc:
        text = "" if args.verbose else _explained(exc)
        if not text:
            raise
        sys.exit(text)


def _explained(exc: Exception) -> str:
    """What to print instead of a traceback, for an error that isn't a fault in the program; "" for the others."""
    from urllib.error import HTTPError, URLError
    from .ollama_api import OllamaError
    if isinstance(exc, OllamaError):
        return f"{redact(exc)}\nWhat is missing and what to do: accuratejob setup-model"
    if getattr(exc, "for_user", False):
        return redact(exc)
    if isinstance(exc, (FileNotFoundError, PermissionError, IsADirectoryError)):
        path = exc.filename if exc.filename is not None else exc
        return f"{'No permission to use' if isinstance(exc, PermissionError) else 'A folder, not a file:' if isinstance(exc, IsADirectoryError) else 'No such file or folder:'} {redact(path)}"
    if isinstance(exc, HTTPError):
        return f"{urlsplit(exc.url or '').hostname or 'The website'} answered HTTP {exc.code}. Try again later"
    if isinstance(exc, (URLError, TimeoutError, ConnectionError)) and not isinstance(exc, BrokenPipeError):
        return "No connection. Check the internet connection or the proxy, then try again"
    return ""


class Stopped(KeyboardInterrupt):
    """SIGTERM, sent when you log out or shut down. It ends a command the way Ctrl+C does, so that what it started is stopped as well."""


@contextmanager
def _ends_cleanly():
    """The first Ctrl+C or SIGTERM ends the command. Another one within 15 seconds must not cut the cleaning up short."""
    first = 0.0

    def stop(number, _):
        nonlocal first
        if not first or time.monotonic() - first > 15:
            first = time.monotonic()
            raise Stopped if number == signal.SIGTERM else KeyboardInterrupt
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    before = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    before = {s: h for s, h in before.items() if h in (signal.SIG_DFL, signal.default_int_handler)}        # nobody else handles them
    try:
        for s in before:
            signal.signal(s, stop)
        yield
    finally:
        for s, handler in before.items():
            signal.signal(s, handler)


if __name__ == "__main__":
    main()
