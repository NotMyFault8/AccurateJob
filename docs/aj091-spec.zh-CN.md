# AJ-091 · 云端写作与桌面退出复核

[English](aj091-spec.md) · 简体中文

**暂缓公开发布。** 自动署名跨申请复用，G07、G20 继续重开。G08 仍有重复字段导致的备份问题。按决定搁置 G13，不索取真实 key，不调用真实服务。以下仅使用虚构数据及截获的模拟请求。

复核 [PR #3](https://github.com/NotMyFault8/AccurateJob/pull/3) 的 [c5823ad](https://github.com/NotMyFault8/AccurateJob/commit/c5823addcc1ad387507c6645fc22e237a10146e2)，并在二改 [4e35c72](https://github.com/NotMyFault8/AccurateJob/commit/4e35c7239f47ad7451cabdc5d88c9ca2dd0be582) 到达后重新验收。请在临时目录用 PR 源码运行 [AJ-082 附录](https://github.com/NotMyFault8/AccurateJob/blob/31e5ea8c41cb33f7e2c853952d3d743e787854c2/docs/aj082-spec.zh-CN.md)。使用锁定依赖，导入 PR 的 `src`、`tests`，清除两个服务的 key 环境变量，禁用 dotenv。本分支只交付文档。除另有标注，源码相对 `src/accuratejob/`。

## 1. 原 14 例逐项复测

`f94c44f` 上 14 例全失败。**`c5823ad` 通过 7、失败 7。`4e35c72` 通过 14、失败 0。** 以下新增场景另计。

| # | 用例 | c5823ad | 4e35c72 |
|---|---|---|---|
| 1 | P0-01 OpenAI 原信 | 通过，姓名零命中 | 通过 |
| 2 | P0-01 Anthropic 原信 | 通过，姓名零命中 | 通过 |
| 3 | P0-01 OpenAI 事实信 | 通过，姓名零命中 | 通过 |
| 4 | P0-01 Anthropic 事实信 | 通过，姓名零命中 | 通过 |
| 5 | P0-02 夜间 `auto` | 通过，云调用为零 | 通过 |
| 6 | P0-02 夜间 `local` | 通过，云调用为零 | 通过 |
| 7 | P1-06 Anthropic SDK HTTP 503 | 通过，仅发送一次 | 通过 |
| 8 | P1-07 保存云模型 | 失败，含虚构 key 仍保存 | 通过 |
| 9 | P1-07 保存本地模型 | 失败，含虚构 key 仍保存 | 通过 |
| 10 | P1-01 启动中退出 | 失败，终止次数为 0 | 通过 |
| 11 | P1-05 `--config other.yaml` | 失败，改了默认文件 | 通过 |
| 12 | P2-02 `local` 状态 | 失败，误报云端已启用 | 通过 |
| 13 | P1-08 `must=0, nice=1` | 失败，仅必需项时除零 | 通过 |
| 14 | P1-08 `must=-1, nice=1` | 失败，负数未拒绝 | 通过 |

**通过路径。** `tailoring/rewriter.py:304–331` 分离回传草稿与本地署名正文，`tailoring/letters.py:179–185,235–264` 缩短未署名正文，`tailoring/scope.py:38–50` 过滤反馈，`llm.py:224` 禁用 SDK 内部重试。保留 `tests/test_signature.py`、`tests/test_no_cloud.py`、`tests/test_release_gate.py` 对重试、升级、本地回退、交付摘要绑定及导出的覆盖。模拟 HTTP 传输已测 408、409、429、500、503 和连接失败。

**夜间禁云通过。** `model_profiles.py:67–97`、`nightly.py:39–46` 在覆盖后落实本地路由。未明确启用时，即使自定义 local、且本地模型失败，两家服务也都没有云请求。保留用户选定的本地模型。完整夜间流程继续保留已授权云端且无风格档案的正对照。

## 2. P0 · 本地补入的署名进入下一份申请（G07、G20）

**两版均复现。** 使用 `tests/test_release_gate.py` 和虚构岗位，移除风格档案和原信模板，仅档案有 `MARKFIRST MARKLAST`。首轮从事实生成 Maple Freight Analytics 的信，只添加称呼，学习终稿并在答案库确认该条。再跑剩余岗位，Kingfisher Bikeshare 和 Cedar Lane Health Data 选中这封学习信。用户确认复用正文，未输入姓名。系统自动加入的署名进入下一轮 BASE，首发和重试都能看到。

两家替身各自首轮姓名命中 **0/7**，批准复用后第二轮 **4/16**（首发 2、重试 2），不批准的第二轮 **0/14**。未发生真实外发。`docs/network.md:20` 仅对用户自己写入的姓名作例外说明。触发条件是云写作原本可用，且已确认的学习信被选为底稿。

`learn.py:65–103` 原样存入已署名终稿，初始 `approved=False`。`ui/api.py:839–869` 确认时保留学习来源。`tailoring/retrieval.py:43–57` 只替换公司和职位。`pipeline.py:188–195` 选择底稿。`tailoring/rewriter.py:194–212,268,304–321,345–357` 在过滤重试反馈之前已把完整答案放入提示词。`tests/test_release_gate.py:103–157` 只跑一轮，导出只硬性要求简历。`tests/test_signature.py:67–71` 检查原信已有署名时的终稿去重。

## 3. Claude 二改顺序与验收

1. **P0 跨申请署名。** 保留用户终稿及确认记录。记录自动署名来源，学习和界面保存时保留标记。构建云端提示词前生成独立的未署名复用文本。覆盖历史学习条目和档案改名，来源无法判定的条目保留在本地。不要全局删除正文中的同名词。先跑附录复现再修复，覆盖双服务、仅改称呼、重试、升级、改名、旧记录、手写署名、本地回退。逐次检查序列化请求和反馈，必须实际复用，保留可正常云写作的正对照。终稿、交付摘要、DOCX 与 PDF 一致，预期署名恰好一次，人工修改保留。

2. **P1，G08。** `ui/api.py:173–182,190–213`、`privacy.py:32–42`。单个 `api_key: DUMMY-CANARY` 已拒绝。同层再写一个 `api_key: null`，或重复外层 `llm` 并将第二个值设为 `{}`，解析只保留末值，原文备份仍含先前的虚构标记。`4e35c72` 上 `tests/test_settings_files.py` 的四个保存入口对两种样本均放行（8/8）。写入前检查原文件和拟保存文本，拒绝任意层级的歧义重复键。断言原字节不变、无备份或临时副本、错误和日志无标记。干净配置仍须正常备份和保存。

3. **P1，进程清理。** `ui/api.py:292–318,444–461`、`ui/server.py:272–295,332–346`、`local_models.py:187–206`。替身子进程已创建、启动函数尚未返回时发 SIGTERM，`c5823ad` 有 3/3 次子进程活过父进程，`4e35c72` 降至 0/3。登记后正常退出通过。锁、退出标志、强杀后等待生效。剩余问题是循环前清空列表，第一个 terminate 模拟抛 `OSError` 后第二个终止次数为零。逐进程隔离异常，保留未清理句柄供重试，限制等待、汇总脱敏错误，保护外部已有服务。验收覆盖双子进程、首个异常、并发退出与 SIGTERM、迟到启动、重复清理，核对 PID 与端口。`scripts/check_app.py:85–120,153–161` 等模型就绪后才退出，还应覆盖启动中退出。

4. **P1，配置语义。** `model_profiles.py:67–87`、`tests/test_no_cloud.py:33–38`、`tests/test_model_default.py:61–85`、`CHANGELOG.md:41`。旧名 `offline` 默认回落本地；显式定义 `model_profiles.offline` 时改用自定义档。设成云端后，两任务各普通和升级一次，交互与允许云端的夜间各产生每家 4 次模拟调用，未授权夜间为零。问题在保留名称的承诺，夜间开关仍生效。建议保留自定义本地模型但强制禁云，或明确拒绝冲突配置。覆盖显式和隐式两种 `offline` 并同步双语说明。

5. **保留二改转绿的七例。** `cli.py:480–507`、`ui/api.py:335–385`、`config.py:94–105`、`skill_evidence.py:382–399`。只改指定文件，区分已保存与当前路由，拒绝非法权重。覆盖仅一种优先级和打分边界。避免新增第二套打分函数。全套测试和三项 CI 须核对同一 SHA。每个新增缺陷测试都要先在受影响版本因目标问题失败，修后再通过。

## 4. 证据与交接

`c5823ad` · [CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51709988118) 完整通过，Ubuntu 1,936 通过、2 跳过，macOS 1,935 通过、3 跳过。[应用检查](https://github.com/NotMyFault8/AccurateJob/actions/runs/51709988143) 通过。本地全套与 macOS 相同。

`4e35c72` · 本地全套 2,105 通过，可选 DSPy 跳过 3 项。[应用检查](https://github.com/NotMyFault8/AccurateJob/actions/runs/51711195603) 使用模型替身，启动、示例、DOCX/PDF 简历导出、重启保留、原生退出与 SIGTERM、子进程及端口均通过。[CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51711195601) Ubuntu 2,106 通过、2 跳过。此记录时 macOS 测试仍排队。放行须核对目标提交最终成功。

## 附录 · 跨两轮流水线的回归测试

仅在 PR 隔离快照中将下方代码存为 `tests/test_aj091.py`，使用锁定环境，移除两个 key 环境变量，运行 `python -m pytest -q tests/test_aj091.py`。`4e35c72` 上两家服务的批准用例在最后一条断言失败，两项未批准对照通过。保留正对照和学习条目确实被复用的断言。若有意将该信限制在本地，另断言此信没有进入任何服务。

```python
"""AJ-091. Run in a disposable PR snapshot with the locked test dependencies."""
import json
import pytest
import yaml
from accuratejob import config
from accuratejob.learn import learn
from accuratejob.ui.api import App
from test_release_gate import NAME, ROOT, cloud, outside, run, workspace


@pytest.mark.parametrize("approved", [False, True])
def test_learned_letter_keeps_automatic_signature_local(tmp_path, monkeypatch, cloud, outside, approved):
    monkeypatch.setattr(config, "_load_dotenv", lambda *args: None)
    sent, state = cloud
    s = workspace(tmp_path, "http://127.0.0.1:9", None, state["provider"])
    s.raw["llm"]["local"] = {"backend": "none"}
    bank = s.data_dir / "answer_bank.yaml"
    answers = yaml.safe_load(bank.read_text())
    answers["answers"] = [a for a in answers["answers"]
                          if a["question_type"] not in ("cover_letter", "letter_opening")]
    bank.write_text(yaml.safe_dump(answers))
    jobs = json.loads((ROOT / "samples/jobs.json").read_text())
    sample = tmp_path / "input.json"
    sample.write_text(json.dumps(jobs[:1]))
    run(s, sample=sample)
    marks = NAME.split()
    assert sent and not any(m in r for r in sent for m in marks)
    letter = next(s.output_dir.rglob("cover_letter.md"))
    original = letter.read_text()
    assert original.count(NAME) == 1
    letter.write_text("Dear Recruiting Team,\n\n" + original)
    assert learn(s, letter.parent)["added_to_bank"] == 1
    answers = yaml.safe_load(bank.read_text())
    item = answers["answers"][-1]
    assert item["approved"] is False and item["learned_job_id"]
    item["approved"] = approved
    app = App(tmp_path, probe_ollama=False)
    try:
        monkeypatch.setattr(app, "settings", lambda: s)
        app.save_answers(answers)
    finally:
        app.tasks.close()
    sent.clear()
    sample.write_text(json.dumps(jobs[1:]))
    run(s, sample=sample)
    packages = [json.loads(p.read_text()) for p in s.output_dir.rglob("package.json")]
    used = [p for p in packages if (p.get("cover_letter") or {}).get("base_answer_id") == item["id"]]
    assert bool(used) is approved and sent and not outside
    assert not [(i, m) for i, r in enumerate(sent) for m in marks if m in r]
```
