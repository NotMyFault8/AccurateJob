# AJ-212 · 独立复核 PR #3 的 AJ-208

[English](aj212-spec.md) · [复核提交](https://github.com/NotMyFault8/AccurateJob/commit/36ec0628f6829a808d729d395e8d2448111a7838) · [与 d17607e 的差异](https://github.com/NotMyFault8/AccurateJob/compare/d17607e...36ec062) · [AJ-200 验收条件](https://github.com/NotMyFault8/AccurateJob/blob/c892cc9/docs/aj200-spec.md#L1-L111)

**退回修改。** 同时招三个级别的职位会漏掉初级入口。草稿会把 80 万条传感器读数写成 80 万份报告，并交付到 Markdown、Word 和 PDF。优先修这两项。G15 保持打开，G16 和 G20 重跑交付检查。

| 原优先级 | 已关闭 | 部分修复，保持打开 |
|---|---|---|
| P0 | 无 | P0-1 至 P0-5 |
| P1 | P1-3 | P1-1、P1-2、P1-4、P1-5 |
| P2 | P2-1 | P2-2 |

**原十二项关闭两项。** 部分修复表示有修复证据，但仍有反例。下文另列两项新增 P0 回归，分别关联 P1-1、P1-5，单独计数。AJ-207 的四项 P0、七项 P1 交由 AJ-211 处理，本次均不判定关闭。

## 证据和范围

- 已确认 `refs/pull/3/head` 指向 `36ec0628f6829a808d729d395e8d2448111a7838`。GitHub [Ubuntu 和 macOS 测试](https://github.com/NotMyFault8/AccurateJob/actions/runs/51845784531)、[macOS 应用构建](https://github.com/NotMyFault8/AccurateJob/actions/runs/51845784543) 在这个提交上都成功。
- 用 Git 分别导出两份快照，macOS、Python 3.12.16，各自的 `src`、`tests` 放在 `PYTHONPATH` 前面。新版本全量 **3,571 通过，3 项可选 DSPy 测试跳过**。Ruff 和 `git diff --check d17607e 36ec062` 通过。全量含新增的过滤 147 项、事实 23 项、应用 53 项。按交接文件的过滤命令另跑 1,072 项，全部通过。
- 重放 [原 81 条输入](https://github.com/NotMyFault8/AccurateJob/blob/c892cc9/docs/AJ-200-filters.csv)，保留换行。文本和新版本判定都与 `tests/test_aj200_filters.py` 一致。静默通过、提示、淘汰从 27 / 24 / 30 变为 35 / 32 / 14。原来淘汰的 30 条有 24 条通过，原来通过的 8 条改为淘汰。
- [另选 37 条对照](AJ-212-filters.csv)，包括对照组和刻意选择的难例。按预期判定，16 条够格或有歧义的职位被淘汰，其中 4 条是新误淘汰（17、19、20、29）。5 条明确的硬门槛被放过。这些数字只说明样例结果。下文编号除标明 AJ-200 外均指本次 CSV。
- 设置 `PYTHONPATH=src:tests`，执行 `from test_eligibility import look, experience`。对每条文本 `s`，对比 `look(s)[1]` 和 `experience(s)`（必需年数、存疑年数）。默认多伦多数据分析师，理学学士，加拿大公民，上限三年。keep 静默通过，note 提示复核，drop 淘汰。除特别说明，代码位置都指新版本的 `src/accuratejob`。

## P0 · 误淘汰和缺乏依据的陈述

### P0-3 · 部分修复，第三个级别可能消失

[filters.py 261–268](../src/accuratejob/filters.py#L261-L268)、359–364、418–447。AJ-200 #8、25、31 已提示，包括零经验路径。第 19 条是**新增误淘汰**。

> 7+ years of experience for Senior, 10+ for Staff, 2+ for Junior.

旧版提示 `(None,7)`，新版淘汰 `(7,10)`。`one_requirement` 只给 10+ 补了 years。第一次替换用掉了显式单位，第二个省略单位的数字没进入级别比较。在 2 后补 years 就提示 `(2,10)`。改用 or 或零年也失败（17、20）。把 “Junior: 1+.” 放在写明单位的高级岗位之前也失败（13–15）。

**验收** 要覆盖所有省略单位和调换顺序的路径，包括零年。这些例子应提示 `(2,10)` 或 `(0,10)`。保留两个高门槛级别（22）及单一高级岗位的淘汰。指导初级员工不能视作开放初级岗位。

### P0-5 · 部分修复，新的错误组合可以进入三种文件

AJ-200 原两句涉及向产品团队介绍天气数据、为产品团队撰写报告。旧版三种文件都有，新版都没有。真实的流失分析汇报和 SQL 原句仍在。九个反例、五个正例的导出测试通过。以下扩展用同一虚构 Northwind 实习生和一律同意的检查模型。

| 模型原句 | d17607e → 36ec062，三种文件结果一致 | 依据 |
|---|---|---|
| I wrote 800K+ reports and presented churn findings to the product team. | 无 → 有 | F004 统计的是传感器读数，没给报告数量。 |
| I joined sensor readings with weather tables and presented these findings to the product team. | 无 → 有 | these findings 指向刚才的关联操作。F005 只记录了汇报客户流失分析结果。 |
| I joined sensor readings with weather tables and presented the data to the product team. | 无 → 有 | 职位名中的 Data 无法证明汇报了什么。 |
| I wrote 800K+ KPI reports. | 有 → 有 | 同一条经历内部也能挪用数字。 |
| I wrote Snowflake SQL and presented churn findings to the product team. | 无 → 有 | 正例。两个独立事实都应保留。 |

**复现** 每例用新临时目录，调用 [test_invented_experience](../tests/test_invented_experience.py#L15-L52) 的 `out = letter(tmp_path, sentence)`。检查 `out.check.grounding`、`out.delivery` 和 [delivered(tmp_path, out)](../tests/test_aj200_facts.py#L15-L25)。后者写包、导出，再读 Markdown、拼接的 DOCX 段落和 PDF 提取文本。旧版沿用这个辅助函数，去掉只有新版才有的 `actions` 导入。每份文件都检查目标句和 `TRUE`。

前三行在新版都是 `proof=exact`、`status=PASS`、`VERIFIED_DRAFT`、`verification_complete=True`。把模型 JSON 响应换成 `json_task(says("unsupported"))` 仍然全部交付。异议记在 `disagreed`。草稿仍需人工复核，未提交任何申请。

- [grounding.py 80–101](../src/accuratejob/checks/grounding.py#L80-L101)、246–269、309 会切开省略重复主语的 “and presented”。指代规则漏掉 “these findings”。同一雇主下分别有依据的片段可一起得到 exact。整条经历里出现过一个数字并不能确定它修饰的对象。[sentence_verifier.py 128–155](../src/accuratejob/checks/sentence_verifier.py#L128-L155) 对已有 PASS 跳过 `judge`。[letters.py 260–270](../src/accuratejob/tailoring/letters.py#L260-L270) 的复查重复了同样的推断。
- **问答路径，两个版本均失败。** 用表格第二句替换 `OWN` 首句，执行 `OWN.replace(OWN.split(". ")[0] + ".", sentence)`。调用 `answer(tmp_path, text)`，以 `answers=[out]` 写包。改写后的全文以已核验草稿进入 `answers.md`。
- **不规则动词，两个版本均失败。** 在样例副本把第二条经历改为 “Archived the pricing report and read churn findings.”。新版把它当成一个动作。“I read the pricing report.” 进入全部文件。把来源和陈述里的 read 都换成 reviewed 就能挡住错误配对。真实的两种流失分析读法都能保留。

**验收** 对象、数量、动作执行者和受众要有相互关联的依据，指代要能追溯到这些证据。删句后复查。无法核实的改写应删除或退回原答案。覆盖检查模型同意、反对和无法核验三种情形，读回最终文件。保留用户原文和两个真实动作的正例。

### 其余 P0 过滤项

| 项目和修复证据 | 仍失败的复现 | 验收 |
|---|---|---|
| P0-1 部分修复 · filters.py 165–189、407。AJ-200 #54、60 通过，#79 算六年。 | 第 1 条 “We require you to analyze 10 years of customer data and have 2 years of experience.” 两版都按十年淘汰。后面 60 个字符内的 experience 让两处数据年数判断都失效。断句后算两年（3）。只说薪资的 “qualify for the higher band” 也按五年淘汰（4）。 | 每个年数按自己修饰的短语判断。1–3 算两年，4–5 排除薪资门槛。保留 AJ-200 #43、46 的硬门槛。 |
| P0-2 部分修复 · filters.py 261–268、293–296、434–445。AJ-200 #49–51、53、67、81 已提示。 | 第 7 条 “Minimum 5 years of experience or 2 for candidates with a degree.” 两版都按五年淘汰。补 years 即提示。8–9 另起一句的豁免也失败。反向问题是第 12 条只豁免学历，新版连六年要求也放松。 | 7 提示 (2,5)，8–9 提示豁免。只豁免所指的条件，12 应淘汰。 |
| P0-4 部分修复 · filters.py 203–232。AJ-200 #16、19、63 通过。 | “5+ years of experience (preferred, not essential for this role).” 两版都按五年淘汰（28）。去掉偏好词后还剩 for this role。not compulsory 和 not a prerequisite 也失败（23–24）。 | 23–28 都应通过。保留 banking preferred 和 not optional 下的硬性年数。 |

### 十二项之外新增的两项 P0 回归

1. **AJ-212-A · 明确包括本职位仍被淘汰**（关联 P1-1）。[filters.py 148–162](../src/accuratejob/filters.py#L148-L162)。第 29 条 “Minimum 6 years of experience. We welcome new graduates to our internship program, including this opening.” 从提示变成淘汰。换成 this role 仍提示。本职位例外漏掉 opening。两种都应提示，另一个项目的对照仍应淘汰。
2. **AJ-212-B · 一个 Workday 字段格式异常让整板职位丢失**（关联 P1-5）。[ats.py 628–639](../src/accuratejob/ats.py#L628-L639)、927–933。用 [workday 样例](../tests/test_aj200_app.py)，板主 Danaher，两条多伦多数据分析师详情，第一条组织为 `{"name":"Danaher"}`，第二条原始 `hiringOrganization` 为 `"Cytiva"` 或 `[{"name":"Cytiva"}]`。用 `FakeHttp`、单线程、不限地点运行 `crawl`。两版均请求三次。旧版保存两条，新版在字符串或列表上调用 `.get`，保存零条，状态 error，计数 −1。空值仍返回两条。逐条规范可选字段，保留有效职位并标记不确定性。数据格式为模拟，未测真实发生频率。

## P1 · 要求、设置和雇主识别

| 项目 | 证据和下一轮验收 |
|---|---|
| P1-1 部分修复 · filters.py 144–162 | AJ-200 #33、35、72 正确淘汰。第 31 条 “We welcome new graduates to our virtual career fair.” 仍把硬性六年降成提示。参加招聘会不能放松本职位门槛。与 AJ-212-A 一起验收。 |
| P1-2 部分修复 · filters.py 215–232 | AJ-200 #36、70、71 淘汰。34–36 的 extra points awarded for Excel、Python is a bonus、Excel is a plus 仍使明确必需的年数被静默忽略。三条都应淘汰。37 年数本身属加分项，应通过。 |
| P1-3 **关闭** · ui/api.py 215–237、382–390 | 临时回环 App，关闭探测，auto 配置和损坏的风格 YAML `habits: [`。POST /api/cloud-model/use 选择 OpenAI 返回 400，文件字节及备份不变。修复风格后生效选项仍是 Anthropic。重试一次成功选中 OpenAI，恰好增加一个备份。响应与重读一致。 |
| P1-4 部分修复 · config.py 162–175、ui/api.py 595 | 原始嵌套非法值返回 400 且没有写入。合法 qwen3 能重读。POST /api/config 写下方 YAML 返回 200，原字节落盘，增加一个备份。随后 GET /api/architecture 返回 400。把 `[]` 换成 `{}` 也一样。另四个受测页面返回 200。先检查类型再给空值设默认值，拒绝非法容器，只报字段名且不写入，保留支持的空小节。 |
| P1-5 部分修复 · employer.py 81–95 | 已核对 Beckman 一致证据、板主黑名单和不确定时的提示。在 `test_aj200_app.workday` 中把 `"Cytiva Sweden AB"` 与 `SPOKEN` 配对，证据冲突但 `letter_for` 仍直接写 Beckman Coulter Diagnostics。换成 “You analyze data. Danaher is an equal opportunity employer.” 又静默写 Danaher。冲突未解应询问，保留板主和可信匹配，仍只请求一次列表、每条详情一次。另见 AJ-212-B。 |

P1-4 设置编辑器 `text` 字段的输入

```yaml
active_model_profile: trial
model_profiles: {trial: {llm: {cloud: {backend: []}}}}
```

## P2 · 关闭证据

- **P2-1 关闭。** [test_ending.py](../tests/test_ending.py#L438-L491) 分开验证了终止后移除子进程、仍存活时保留以便重试并在随后退出时清除。70 项结束测试和两项应用退出测试均通过。这批没有改清理代码。
- **P2-2 部分修复。** [交接 54–71 行](handoff.md#L54-L71)、152–156、428 已明确 AJ-097 原第 8–14 例，区分回执与 AJ-126、作者实测与独立证据，并标明旧 CI 适用范围。已核对 2a7c47b 至 dc76946 删除 28 行和测试改动。[第 423 行](handoff.md#L423) 仍指向无关的下一张表，并说原清单缺失。应改指 AJ-208 第 4 点，或标明该句已过时。

## 给 Iris 和 Claude 的自评摘要

我用相同虚构输入比较两份快照，读回交付文件，并从界面服务核对保存后的设置。最重要的新增证据是两类变化：原来能看到的初级岗位被淘汰，原来被删除的陈述进入已核验导出文件。先加失败样例，再在修复后的同一提交上重跑两组过滤对照、交付正反例、全量测试和三项 CI。

[AJ-207 增量复核](https://github.com/NotMyFault8/AccurateJob/blob/c892cc9/docs/aj200-spec.md#L115) 由 AJ-211 处理。AJ-212-B 与 207-P1-1 都涉及丢失部分结果，发生在不同解析器。雇主字段也涉及 SuccessFactors 及共用读取路径。本次未关闭地点、并发、取消、预检或批准名单导入项。未运行真实公司抓取、私有语料、真实模型或 G13。B1 未定。本次只改复核文档及样例证据，未改 PR、合并、打标签或发布。
