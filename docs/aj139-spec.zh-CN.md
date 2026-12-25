# AJ-139 · 功能验收用例

[English](aj139-spec.md) · 简体中文

以下现象记录于 `49afacc`（父提交 `2b0a9cf`），先前基线为 `b787d3c`。行号以 `49afacc` 为准，源码路径相对 `src/accuratejob/`。在其他提交上复测时请保留用例编号。

3 项 P0 涉及可能从审核队列消失的职位。4 项 P1 涉及最低要求、文件处理和退出清理。另有 2 项 P2 核对提示与名录口径。使用临时数据、离线替身和已有测试夹具。评分权重和真实云端服务不在本次验收范围内。

## 资格要求

除特别说明外，调用 `tests/test_eligibility.py` 中的 `look(text)`，使用默认的 BSc 与 `max_years_required=3`。将 `\n` 换成实际换行。同时检查 `experience(text)` 和 `apply_filters` 的最终决定及提示。`(2, 5)` 表示最低 2 年，另有 5 年路径待确认。留给用户确认的职位须通过过滤且有相关提示。

### Y1 · P0 · 替代条件从下一行开始

`filters.py:178–191,215–251,430–437`

逐条输入下表文本。四例均按要求 5 年淘汰。第一例在 `b787d3c` 上原本保留。

| 输入 | 期望下限和待确认年限 |
|---|---|
| `Master's degree with 2 yrs. or\nBachelor's degree with 5 yrs. of experience` | `(2, 5)` |
| `5 yrs. experience or\n1 yr. with a Master's.` | `(1, 5)` |
| `5 yrs. of experience or\nequivalent education.` | `(None, 5)` |
| `5 years of experience required. Alternatively, a Master's and 2 years of experience.` | `(2, 5)` |

**验收要求**　四例均保留并提示。前三例将 `or` 放到行首或单独一行，变换大小写、项目符号以及 `yr.`、`yrs.` 的句点，下限和决定应保持一致。独立的 `5+ yrs. Python experience required.` 仍应淘汰。

### Y2 · P0 · 学历与经验可互相替代

`filters.py:67–69,89,131–134,347–350,366–392`

逐条输入以下文本。前两例判为 `Requires a PhD`，后两例判为至少 5 年。

- `PhD required\nor a Bachelor's degree with 2 years of experience.`
- `PhD required.\nOr equivalent experience.`
- `5 years of experience or a BSc.`
- `5 yrs. of experience or M.S. with 2 yrs. of experience.`

**验收要求**　四例均保留，提示相关替代路径。合并成一行后决定相同。分别对照 `BSc`、`B.Sc.`、`B.S.`、`M.S.` 和对应全称。末例返回 `(2, 5)`。明确只有本科且职位单独要求 `PhD required.` 时仍淘汰。

### Y3 · P0 · 学历未填写

`filters.py:386–392`

运行 `look("PhD required.", education=False)`，职位以 `Requires a PhD` 为由被淘汰。另测缺少 `education` 字段、空列表以及学历条目中 `degree` 为空的情况。

**验收要求**　资料缺失的三种情况均保留职位并提示确认学历。填写博士时通过。明确只填了本科且博士为硬性条件时淘汰。

### Y4 · P1 · 标题边界与经验缩写

`filters.py:22–24,140–156,180–182,215–234`

1. 输入 `Minimum 5 years\nPreferred qualifications:\n- 3 years of SQL experience`，只提示 3 年。另测 `Minimum 5 years\nPreferred: 3 years in Python`。
2. 输入 `5 yr. exp. required`，静默通过。第一例和本例在 `b787d3c` 均识别为至少 5 年。
3. 分别输入 `5 yr exp`、`5 yoe`，两例均无提示。

**验收要求**　第 1、2 步保留明确的 5 年下限，优先条件的标题独立生效。第 3 步含义不够明确的简写保留并提示。单独的 `5 yrs. of experience preferred.` 仍应通过，不设硬下限。

## 用户文件

在临时根目录创建初始内容为 `{}` 的 `config/settings.yaml` 和 `data/` 目录，使用 `App(root, probe_ollama=False)`、`make_server(app, 0)` 和 `tests/test_settings_files.py` 的测试客户端。将 `M` 替换为虚构字符串 `AJ139_SAMPLE_VALUE`。逐例独立执行，检查 HTTP 错误、`SafeFormatter` 输出与任务历史。

### F1 · P1 · 配置错误提示包含输入值

`config.py:160–177`, `ui/api.py:1168,1230,1629–1646`, `ui/server.py:219–230`

1. 写入 `routing: {quick_min_score: M}`。GET `/api/overview`，再 POST `/api/config`，将相同 YAML 放入 JSON 的 `text` 字段。两个 400 响应均含 M。
2. 用 `JobDB(root / "output/jobs.sqlite")` 建立空库。写入 `tracking: {follow_up_days: M}` 后 GET `/api/overview`。响应和格式化日志均含 M。另测对干净文件提交该错误设置。

**验收要求**　两种错误设置在读取和保存时均返回 400，指出字段、所需类型或范围及修正方法。同时核对 CLI 提示。错误、格式化日志和任务历史均不包含输入值或原始异常。保存失败后文件和备份集合不变。

### F2 · P1 · YAML 根类型与故事条目

`config.py:53–63,193–196,246–255`, `ui/api.py:928–935`, `tests/test_settings_files.py:303`

1. 在 `data/story_bank.yaml` 写入 `stories: [M]`。GET `/api/overview` 返回 500 和 `AttributeError`，GET `/api/stories` 返回 400 和 `TypeError`。
2. 恢复故事库，将设置文件改为 `[]`。GET `/api/overview` 返回 200，POST `/api/config` 保存同一 YAML 却返回 400。

**验收要求**　读写时一致地报告格式错误。指出文件和应有的映射结构，故事条目还应指出字段及序号。不得返回 500 或引用值。区分空文档与空列表。损坏文件矩阵应使用实际文件 `data/story_bank.yaml`，替换未使用的 `data/stories.yaml`。

### F3 · P2 · 编码与值类型提示

`config.py:42–60`, `ui/api.py:1576–1609`, `ui/static/i18n.zh.js:365–368`

将字节 `61 3a 20 ff` 写入设置文件。比较 GET `/api/overview`、GET `/api/config` 和 POST `/api/settings/search`，后者提交 `{"changes":{"max_years_required":4}}`。仅第一处说明如何另存 UTF-8，后两处显示 `UnicodeDecodeError` 和字节。另测 `a: !!int M`，仅提示标点或缩进。

**验收要求**　各入口均有一致的中英文提示，说明如何另存 UTF-8 或更正值类型。能定位时给行号，省略原始字节、值和异常栈。

## 进程生命周期

### S1 · P1 · 模型设置在启动期间收到退出信号

`cli.py:437–460,499–501,893–913`, `ui/api.py:298–310,466–479`, `local_models.py:225–248`, `tests/test_ending.py`

1. 在隔离的 CLI 进程中用 `cli.main` 分别执行 `setup-model --install-ollama --yes` 和 `setup-model --pull recommended`。用替身模拟安装、下载和状态检查，模拟本机服务已安装但未运行。
2. 让 `serve_ollama` 启动短时休眠的 Python 子进程并记录 PID。即将返回进程句柄时，向该 CLI 进程发送 SIGTERM 或 SIGINT。四种组合各用独立进程。
3. CLI 退出 250 毫秒后检查记录的 PID。受检版本的四种组合均有子进程仍在运行。测试夹具始终负责回收测试子进程。

**验收要求**　命令退出前结束并等待自己启动的全部服务，确认 PID 消失且相应端口不再监听。覆盖两条命令、两种信号、等待就绪、第二个地址启动时和连续信号。用户原已运行的服务应继续工作。保留界面、`run`、`nightly` 与辅助进程的超时和重试测试。

## 名录计数

### D1 · P2 · 来源行与随包公司

`directory.py`, `companies.json`, `docs/handoff.md:13,71,168–174`, `README.md`, `README.zh-CN.md`, `company-directory.csv`

分别取出 `c79c01e` 和 `f1318a3` 的 `company-directory.csv`。在 `49afacc` 对每个快照运行 `accuratejob ats list` 和 `accuratejob ats merge FILE --approved src/accuratejob/companies.json --dry-run`。先按置信度分组。

- `c79c01e` 共 556 行。随包 241 家、待验证 258 行、已确认但平台不支持 51 行、排除 6 行。包括 Magna 和 5 家同名异企。
- `f1318a3` 共 556 行。原 241 家、新候选 12 家、待验证 236 行、平台不支持 60 行、排除或冲突 7 行。新增冲突是 dbt Labs 与 Fivetran 共用招聘板。对旧名录试运行显示 12 项差异。

**验收要求**　标明统计对应的来源提交，核对共用招聘板的处理。若 12 家候选全部导入，应有 253 家不同公司和 253 个不同招聘板（大 71、中 68、小 114），跳过 303 行。再次按批准名单试运行应成功，新增和差异均为 0。中英文公开数量须与实际随包名录一致。试运行后文件不变。
