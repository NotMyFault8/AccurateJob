# AJ-082 · 发布复核与二改验收规格

[English](aj082-spec.md) · 简体中文

**暂缓公开发布。** 重开 G07、G08、G20。16 项在离线覆盖范围内通过。G13 按决定搁置，不索取真实 key，不调用真实云服务。其他门禁通过也不能作为真实模型可用的证明。

[PR #3](https://github.com/NotMyFault8/AccurateJob/pull/3) · [AJ-081 基线](https://github.com/NotMyFault8/AccurateJob/commit/f94c44fe4de226576dad2adb2e0cd2a2a7f7d712) · [AJ-038 门禁原文](https://github.com/NotMyFault8/AccurateJob/blob/890dd65189b06c29b4a85b43e1b944f5e0ad7071/docs/aj038-spec.md#L1125-L1166)

AJ-086 固化 2026-12-25 的 AJ-082 结论。文件和行号对应 `d51d003` 后的 PR 提交 `f94c44f`。规格分支从 `main` 独立建立，测试应在 PR 源码运行。原有离线套件 1,807 项通过，3 项可选 DSPy 用例跳过。附录新增的 14 例在 `f94c44f` 上均因下述缺陷失败。复现仅使用临时工作区、虚构数据和模拟服务，未发生真实对外投递或实际个人数据外发。

## 1. 两项 P0 隐私问题

### P0-01 · 本地补入的署名进入云端重试

`src/accuratejob/tailoring/rewriter.py:207–214,296–316` · `src/accuratejob/tailoring/letters.py:175–181,219–235` · `tests/test_cloud_scope.py:99–113`

仅在 `profile.basics` 放入 `MARKFIRST`、`MARKLAST`，已批准的原信不署名。替身返回超长草稿，末尾单独一行 `[Your Name]`。用 `Wire` 检查两个服务的每次序列化请求。首发干净。`sign()` 从档案补入姓名，下一轮又将草稿嵌入请求。由简历事实生成的信在缩短时也出现此现象。旧测试在原信或回复里已经写了姓名，没有设置只存在于档案中的姓名标记。

| 服务商 | 原信改写各次请求是否含档案姓名 | 简历事实生成各次请求是否含档案姓名 |
|---|---|---|
| OpenAI | 否、是、是 | 否、是 |
| Anthropic | 否、是、是 | 否、是 |

**修复与验收。** 重写、升级、反馈和缩短期间保留未补署名的草稿，最后一次可能外发的调用结束后再本地署名。交付记录须绑定最终正文。四种组合均须触发后续调用，所有请求中档案姓名标记为零。另验一份合格终稿本地正确署名一次、原信已有署名、姓名为空、本地回退以及 DOCX/PDF 实际导出。保留用户已经批准的原文。

### P0-02 · 自定义 local 配置使夜间禁云约束失效

`src/accuratejob/model_profiles.py:61–87` · `src/accuratejob/nightly.py:39–49` · `src/accuratejob/llm.py:379–391` · `tests/test_nightly.py:38–44`

设 `nightly.allow_cloud: false`，在 `model_profiles.local.llm` 中配置 `writing_tier: cloud` 和 OpenAI 云端后端。只用虚构凭据并替换 `_post`，关闭本地可用性，运行 `apply_profile → night_settings → LLMRouter.complete('rewrite', …)`。`auto` 和 `local` 起始档各产生 1 次模拟云请求，未覆盖配置时均为 0。`local` 提前返回和切换到可覆盖的同名配置两条路径都可能留下云端路由。复现覆盖实际路由链，未安装夜间任务。

**修复与验收。** 全部配置覆盖完成后再执行最终禁云约束，同时保留所选本地模型。两家服务都要覆盖 `auto`、`hybrid`、`cloud`、`local`、自定义名称和旧 `offline`。未明确授权的夜间任务及交互式 `local` 在重试、本地不可用时云请求都须为 0。已授权、无风格档案的模拟云写作应正常工作。补测一次合成材料的完整夜间流程，不安装调度任务。

## 2. 其余发现及验收

以下源码相对 `src/accuratejob/`，其他路径单独注明。严重度按本次发布影响评估。部分问题早于 AJ-081。

### 云端请求与配置保存

- **P1-06 · `llm.py:218–227`。** 锁定版本 Anthropic SDK 2.25.0 配合模拟 HTTP 传输持续返回 503，应用调用 1 次，传输层收到 3 份相同正文。替换 `messages.create` 会遮住内部重试。将 SDK 重试预算设为零，应用统一控制回退。首次临时错误只允许 1 次传输，后续本地草稿和意见不得回传。其他独立授权的草稿保留独立状态。实测的 3 次发生在本地回退之前。

- **P1-07 · `ui/api.py:167–182,300–311,331–343,1564–1584`。** 临时设置预放虚构 `api_key`，切换本地或云端模型。两个专用入口都接受了该文件，切换云服务后原文件和备份共 2 份含标记。普通编辑器已有 `has_secret` 检查。各入口在备份之前统一校验原配置和最终内容。拒绝时原文件不变、零新增备份、错误信息无标记。干净配置仍须正常保存并原子替换。

- **P1-05 · `cli.py:480–499,809–812`、`ui/api.py:300–311`。** 在临时根目录运行 `--config other.yaml setup-cloud --use openai` 后，默认 `config/settings.yaml` 被改写，指定文件没变。显式路径必须贯穿读取、保存、备份、重载与回显。断言默认文件及其备份目录不变，并覆盖对应的本地模型命令。

- **P2-02 · `cli.py:492–500`、`ui/api.py:291–311`。** 在 `local` 下保存 OpenAI，输出同时包含 `OpenAI writes in the cloud` 和 `Models now: —`。分开显示已保存偏好与实际路由。`local` 下明确云端未生效，默认 `auto` 仍应立即显示新服务。

### macOS 进程生命周期

- **P1-01 · `ui/api.py:260–277,401–410`、`ui/server.py:264–287,324–338`、`local_models.py:157–175`。** 模拟进程已创建但延迟返回，在批量登记前执行退出。停止回调看到 0 个进程、发送 0 次终止，启动返回后残留 1 个自有进程。同步启动、登记与退出，退出期间禁止新启动，强制终止后仍须等待回收，退出时避免重新探测。保留正常停止后重启功能。补测两个并发清理回调、双地址和用户已有服务不受影响。

- **P1-02 · `scripts/check_app.py:63–103,115–148`、`.github/workflows/app.yml`、`tests/test_app_ends.py`。** SIGTERM 测试通过。早期构建分别在[退出](https://github.com/NotMyFault8/AccurateJob/actions/runs/51702249176)和[替身启动](https://github.com/NotMyFault8/AccurateJob/actions/runs/51702891500)失败。`d51d003` 已取消，AJ-082 时 `f94c44f` 两项 Mac 作业待完成。须按最新 head 复核。Linux 和 Mac CI 均成功，应用检查还须完成打包、验签、窗口、4 个样例职位、两种导出、正常退出、重启保留配置和队列、SIGTERM、两次退出均无替身残留。`finally` 兜底清理不能算通过。真实键盘 Cmd+Q、关闭窗口、任务中取消退出、自有子进程和端口释放单列。CI 使用 `NSRunningApplication.terminate()` 和替身，下载隔离后的首次打开与真实 Ollama 进程树需另记。

### 抓取及发布文档

- **P1-03 · `ats.py:74–91,115–133`、`identity.py:192–194`、`tests/test_outside_requests.py`。** 文件链接、已覆盖的非公网字面地址、重定向回调通过。代码明确仅检查书面主机名。DNS 目标和规范化结果与实际连接是否一致未证实。对每一跳和实际目的地址统一执行公网限制。隔离的解析及传输替身覆盖公网对照、混合地址族、歧义编码、多跳重定向，断言受限目标零连接。未对真实目标进行测试。

- **P1-04 · `docs/network*.md:9–17`、`model_profiles.py:78–85`、`cli.py:149–153,542–548`、`ui/api.py:1244–1246,1297–1314`。** 只把 `llm.local.backend` 设为 `none`，`auto` 下聊天和向量仍为 Ollama。`ats.enabled`、`queue.check_open` 不阻止显式测试和手动检查。中英分别写清各配置档、自动运行、手动操作和状态探测的生效范围，用替身核实文档中各关闭方式的实际请求数。

- **P2-01 · `CHANGELOG*.md:34–45`、`README*.md:270`、`docs/network*.md:17–23`、`docs/handoff.md`。** 在验证前收窄 DNS 和密钥承诺。写清失败后锁定的是本份草稿及后续修改，另一份独立授权草稿仍可使用云端。更新工作交接时移除仍要求索取凭据的旧待办。公开文档保留 G13 未验证声明。

### 打分

**P1-08 · `config.py:94–107`、`skill_evidence.py:382–396`、`config/settings.yaml:53`。** `matching.skill_priority_weights` 接受 `{must: 0, nice: 1}`。只有 SQL、Python、Excel 必须项的职位触发除零。负数也可加载。校验字段、数值类型、有限性与范围，有效组权重全零时明确拒绝或定义有界回退。覆盖仅必须、仅加分、混合、空集、负数、零、非数和非有限值。合法覆盖率在 [0, 1]，最终分数在 [1, 5]。

## 3. 二十项门禁复判

| 编号 | 判定 | 范围及依据 |
|---|---|---|
| G01 | 通过 | 完整风格档案留在本地，`test_release_gate.py` |
| G02 | 通过 | 不完整风格数据隔离，`test_cloud_scope.py`、`config.usable_style` |
| G03 | 通过 | 排除其他历史示例，`rewriter.py:196–202` |
| G04 | 通过 | 个人写作始终本地，`test_personal_writing.py` |
| G05 | 通过 | 限本地任务的后端和身份检查，`test_model_identity.py`、`test_local_gate.py`。P0-02 的云端路由授权归 G20。 |
| G06 | 通过 | 向量数据隔离，`test_two_ollamas.py`、`test_local_only.py` |
| G07 | **重开** | P0-01、P1-06，核查每次重试正文及传输计数。 |
| G08 | **重开** | P1-07，补测含已有虚构凭据的专用保存及备份。 |
| G09 | 通过 | 日志、报告、界面隔离密钥，`test_privacy.py` |
| G10 | 通过 | 子进程环境过滤，`local_models._child_env` 和隐私测试 |
| G11 | 通过 | OpenAI 拒绝、空响应、不完整响应，`test_cloud_writing.py` |
| G12 | 通过 | Claude 拒绝、空响应、截断，同上 |
| G13 | **搁置** | 无真实 key、无真实调用验证，不索取。 |
| G14 | 通过 | 打分不能授予写作事实，`checks/facts.py:101`、`test_relations.py` |
| G15 | 通过 | 否定、归属、数字及动作通过现有样例，`test_invented_experience.py`、`test_sentence_verifier.py` |
| G16 | 通过 | 检查失败拦截无依据草稿，`checks/finalize.py`、`test_fact_delivery.py` |
| G17 | 通过 | 初次无响应保留原文，`rewriter.py:296–303` |
| G18 | 通过 | 不安全候选重试耗尽回退，`rewriter.py:319–332`。仅风格警告可保留已核验正文。 |
| G19 | 通过 | 两家客户端具备离线基线，`test_cloud_writing.py` |
| G20 | **重开** | P0-01、P0-02。扩展 `test_release_gate.py` 的 7 场景，覆盖双服务、夜间策略、署名、异常、终稿、日志及导出。 |

## 4. 通过项和 B1 实施边界

- AJ-081 涉及 13 个文件。默认 `setup-cloud` 回显、双语命令语法、夜间缺模型的预期错误处理及无用代码清理通过。包元数据、锁文件、构建及 ATS 版本均为 0.1.0。双语发布草案和更新日志的 241 家及云服务未实测声明一致。

- 名录 `ae79c59`、`baf56e5`、`c79c01e` 干跑均重建 241 家。后两个快照共 556 行，298 确信、258 待验证。247 条标为支持平台的确信行中，Magna 无可读招聘板，Lightspeed、Solace、Super.com、Fable、Ritual 为同名错配。其余 241 家逐字段一致，大 64、中 64、小 113。对已有文件增量为 0，无批准集时整批混合数据被拒。未重新联网核实全部招聘板。

- 未取得 AJ-012 B1 全文。先冻结现有 `MatchReport` 输出。复用 `skill_evidence.py:151–152,172–278,321–396` 的单技能取最高、分档与优先级，沿用 `matching.py:459–557,630–714` 的要求去重及统一计分。核查技能与清单间重复证据、无证据及经验上限、模型降级和排序变化。保持 `skill_permission` 独立。联动 `routing.py:150–235`、`pipeline.py:109–165`、缓存、历史校准、界面与报告。这些是复核建议，尚未批准新公式。

## 5. 修复顺序与交付证据

1. 先 P0-01，再 P0-02。双服务及反向对照通过后再更新门禁。
2. P1-06、P1-07。核实传输次数和全部设置写入路径。
3. P1-03。用离线替身核实实际抓取目的地址。
4. P1-01、P1-02。消除启动竞态并核实最新打包应用流程。
5. P1-05、P2-02。写入正确路径，分开显示路由与保存偏好。
6. P1-04、P2-01。统一中英文与联网开关实际行为。
7. P1-08 和 B1 基线。先验排名、写作许可边界，再扩展评分。

**回归规则。** 每个新增缺陷测试在旧实现和修复版上使用相同断言。记录两份 SHA、用例 ID、预期失败原因、修复后通过证据和全量跳过项。导入错误、依赖缺失、无关超时、收集失败、跳过和 xfail 都不能证明复现。原本通过的对照项单列。若实现接口变化，可使用保留行为断言的共同适配层。报告同一 head 的 CI 运行编号和尝试次数。规格不包含合并、发布、启用调度或使用真实凭据。

## Appendix

以下为可独立运行的 pytest 文档附录。将 Python 块提取到工作树外的临时 `test_aj082.py`，在 PR 源码根目录使用 Python 3.12 和锁定的 dev、ui、cloud 依赖执行 `PYTHONPATH="$PWD/src:$PWD/tests" .venv/bin/python -m pytest -q -p no:cacheprovider /path/to/test_aj082.py`。模块复用原有测试夹具，仅用虚构数据并拦截 DNS 及套接字连接。14 例包括署名 4、夜间 2、SDK 1、含凭据配置 2、退出 1、CLI 2、权重 2。其余验收条件仍需各自的证据。

```python
"""AJ-082 regression checks. Run with dev, ui and cloud dependencies from uv.lock."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock, patch

import anthropic
import httpx2
import pytest
import yaml

from accuratejob import cli, config, local_models
from accuratejob.llm import AnthropicBackend, LLMRouter, OpenAIBackend
from accuratejob.model_profiles import apply_profile
from accuratejob.nightly import night_settings
from accuratejob.skill_evidence import coverage_score
from accuratejob.ui.api import ApiError, App
from test_cloud_scope import JOB, Wire, cover_letter_from_facts, person


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(config, "_load_dotenv", lambda *_: None)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    def unexpected(*args, **kwargs):
        pytest.fail("No real network connections in this suite")

    monkeypatch.setattr("socket.getaddrinfo", unexpected)
    monkeypatch.setattr("socket.socket.connect", unexpected)


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
@pytest.mark.parametrize("kind", ["cover_letter", "facts"])
def test_signature_stays_local(provider, kind, monkeypatch, tmp_path):
    draft = ("Dear Hiring Team,\n\n" +
             "I built a weekly sales report in SQL for 12 store managers. " * 30 +
             "\n\nBest regards,\n[Your Name]")
    wire = Wire(provider, monkeypatch, tmp_path, replies=[draft] * 3, local="unused")
    pd = person()
    pd.profile["basics"] = {"first_name": "MARKFIRST", "last_name": "MARKLAST"}
    rw = wire.rewriter(pd)
    hook = "careful checks of every number"
    if kind == "facts":
        cover_letter_from_facts(JOB, wire.settings, pd, wire.llm, wire.bank, [], hook=hook)
    else:
        pd.answers.append({"id": "l", "question": "Cover letter", "question_type": kind,
                           "approved": True, "answer": "Dear Hiring Team,\nI build reports. MARKBASE\nBest regards,"})
        rw.bank.answers = pd.answers
        rw.tailor("Cover letter", kind, JOB, hook)
    assert len(wire.sent) >= 2
    hit = [any(mark in body for mark in ("MARKFIRST", "MARKLAST")) for body in wire.sent]
    assert not any(hit), hit


@pytest.mark.parametrize("profile", ["auto", "local"])
def test_night_forbids_cloud(profile, monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic")
    cfg = {"active_model_profile": profile, "nightly": {"allow_cloud": False},
           "model_profiles": {"local": {"llm": {"cloud": {"backend": "openai", "model": "dummy"},
                                                "writing_tier": "cloud"}}}}
    path = tmp_path / "other.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    effective = night_settings(apply_profile(config.load_settings(path), None))
    router = LLMRouter(effective)
    monkeypatch.setattr(router.local, "available", lambda: False)
    reply = {"status": "completed", "output": [{"type": "message", "content": [{"type": "output_text", "text": "OK"}]}]}
    with patch.object(OpenAIBackend, "_post", return_value=reply) as post:
        router.complete("rewrite", "synthetic", "synthetic")
        assert post.call_count == 0


def test_sdk_one_attempt(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic")
    sent = []

    def respond(request):
        sent.append(request.content)
        return httpx2.Response(503, json={"error": {"type": "api_error", "message": "mock"}})

    real = anthropic.Anthropic
    with httpx2.Client(transport=httpx2.MockTransport(respond), trust_env=False) as client:
        def factory(**kwargs):
            return real(**{**kwargs, "http_client": client, "base_url": "https://provider.example"})

        monkeypatch.setattr(anthropic, "Anthropic", factory)
        with patch("time.sleep"), pytest.raises(anthropic.APIStatusError):
            AnthropicBackend("fake").complete("synthetic", "synthetic")
    assert len(sent) == 1


@pytest.mark.parametrize("target", ["cloud", "local"])
def test_no_backup_of_secret(target, tmp_path):
    path = tmp_path / "config/settings.yaml"
    path.parent.mkdir()
    original = "active_model_profile: auto\nllm:\n  cloud:\n    api_key: DUMMY-CANARY\n"
    path.write_text(original, encoding="utf-8")
    app = App(tmp_path, probe_ollama=False)
    try:
        with pytest.raises(ApiError) as error:
            if target == "cloud":
                app.use_cloud_model({"backend": "openai"})
            else:
                app.use_local_model({"backend": "ollama", "model": "qwen3:8b"})
        assert "DUMMY-CANARY" not in str(error.value)
        assert path.read_text(encoding="utf-8") == original
        assert not list((path.parent / ".backups").glob("*"))
    finally:
        app.tasks.close()


def test_shutdown_owns_inflight_launch(tmp_path, monkeypatch):
    app = App(tmp_path, probe_ollama=False)
    spawned, release, stopping = Event(), Event(), Event()
    child = Mock()
    child.poll.return_value = None

    def launch(*args):
        spawned.set()
        assert release.wait(5)
        return child

    def stop():
        stopping.set()
        app.stop_ollama()

    monkeypatch.setattr(local_models, "serve_ollama", launch)
    monkeypatch.setattr(app, "ollama_status", lambda: {
        "running": release.is_set(), "servers": [{"running": False, "host": "http://localhost:11434"}]})
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(app.start_ollama)
            assert spawned.wait(5)
            last = pool.submit(stop)
            assert stopping.wait(5)
            try:
                last.result(timeout=0.5)
            except TimeoutError:
                pass  # A synchronized stop may wait for the launch to finish.
            finally:
                release.set()
            first.result(timeout=5)
            last.result(timeout=5)
        assert child.terminate.call_count == 1 and not app.ollama_procs
        child.wait.assert_called()
    finally:
        release.set()
        app.tasks.close()


@pytest.mark.parametrize("scenario", ["explicit_path", "local"])
def test_saved_choice_and_effective_profile(scenario, tmp_path, monkeypatch, capsys):
    main = tmp_path / "config/settings.yaml"
    main.parent.mkdir()
    other = tmp_path / "other.yaml"
    main.write_text("active_model_profile: local\n", encoding="utf-8")
    other.write_text("active_model_profile: auto\n", encoding="utf-8")
    original = main.read_bytes()
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "_setup_logging", lambda *_: None)

    def read(path=None):
        settings = config.load_settings(path or main)
        settings.root = tmp_path
        return settings

    monkeypatch.setattr(cli, "load_settings", read)
    prefix = ["--config", str(other)] if scenario == "explicit_path" else []
    cli.main([*prefix, "setup-cloud", "--use", "openai"])
    out = capsys.readouterr().out
    if prefix:
        assert main.read_bytes() == original
        assert read(other).get("cloud_model.backend") == "openai"
        assert not list((main.parent / ".backups").glob("*"))
    else:
        assert read(main).get("cloud_model.backend") == "openai"
        assert "OpenAI writes in the cloud" not in out
        assert "local" in out.lower() and "openai" in out.lower()


@pytest.mark.parametrize("must,nice", [(0, 1), (-1, 1)])
def test_priority_weights(must, nice, tmp_path):
    path = tmp_path / "settings.yaml"
    path.write_text(yaml.safe_dump({"matching": {"skill_priority_weights": {"must": must, "nice": nice}}}),
                    encoding="utf-8")
    try:
        settings = config.load_settings(path)
    except ValueError as exc:
        assert "skill_priority_weights" in str(exc)
        return
    assert must >= 0, "A negative priority must fail validation"
    rows = [{"priority": "must", "coverage": 1.0}] * 3
    assert 0 <= coverage_score(rows, weights=settings.get("matching.skill_priority_weights")) <= 1
```
