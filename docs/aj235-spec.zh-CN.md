# AJ-235 · 对 PR #3 的 AJ-228 二改独立复核

[English](aj235-spec.md) · [AJ-227 原清单](https://github.com/NotMyFault8/AccurateJob/blob/2b85bf7/docs/aj227-spec.zh-CN.md) · [94 条过滤对照](AJ-235-filters.csv) · [本次差异](https://github.com/NotMyFault8/AccurateJob/compare/9057a94...71de2e4)

**建议退回修复，暂缓合并和发布。** 原 66 条过滤判断全部符合预期，原 5 条虚构经历均未进入交付文件。另测发现三类 P0。本次新增 6 条误淘汰、1 条虚构关联进入四种文件，Greenhouse 还会把明确的加拿大地点覆盖掉。另外 6 条虚构表述在两版都能通过。

## 范围和结论口径

先抓取 origin，再分别核对 `refs/pull/3/head` 的 FETCH_HEAD 和远端实时引用，都等于 `71de2e4df93fa62e45698ce47f31db698631cfb1`。父提交为 `9057a94864a02dd1733ddb94d7aed8949c4e8bf4`。清单来自 `origin/codex/aj227-spec` 的 `2b85bf7`。下列行号均指二改，源码相对 `src/accuratejob`。原样例通过但近似输入仍出错的项目记为部分关闭。

两个版本用独立工作树。macOS、Python 3.12.16、ReportLab 4.5.1、pypdf 7.4.2，允许本机回环测试。二改全量 **4,044 通过，3 项可选 DSPy 测试跳过**（调优两项、文风一项）。Ruff 0.17.8 和 `git diff --check 9057a94 71de2e4` 通过。GitHub 的 [Ubuntu 测试](https://github.com/NotMyFault8/AccurateJob/actions/runs/51877382114/job/160425100203)和 [macOS 应用构建](https://github.com/NotMyFault8/AccurateJob/actions/runs/51877382198)成功，[macOS 测试](https://github.com/NotMyFault8/AccurateJob/actions/runs/51877382114/job/160425097954)取消。本地通过不能替代远端状态。

## P0 · 仍会误淘汰合适职位

逐条核对原 CSV 和新增测试里的文字及允许结果，包括换行。旧版 66 条判断和年限数对均复现。二改保留 23、提示 29、淘汰 14，原 13 条误淘汰和 6 条漏拦全部修复。另有 #54–58 从提示变为保留，符合允许范围。

[CSV](AJ-235-filters.csv) 另列 28 条定向样例，6 条新增误淘汰、8 条遗留误淘汰、5 条新增放宽硬门槛、9 条通过。不能据此估算实际发生率。设 `PYTHONPATH=src:tests`，对每行执行 `s = row["text"].replace("\\n", "\n")`，查看 `test_eligibility.look(s)[1]` 和 `test_eligibility.experience(s)`。默认是多伦多分析师、加拿大公民、理学学士、三年上限。年限数对依次为硬门槛和不确定年限。drop 在评分前淘汰，note 留给本人复核。

| AJ-227 项目，均部分关闭 | 原样例和剩余问题 |
|---|---|
| P0-1 数据与薪酬 | #3 提示 (2, None)，#10 保留。F12 “10 years of customer data … a year of experience” 仍按 10 年淘汰。F13–14 涉及更高起薪或签约奖金，按 5 年淘汰。应保留或提示。区分数据跨度、薪酬条件与入职条件（filters.py 176–187、512）。 |
| P0-2 豁免 | #16–18 提示 (None, 6)，#20–21 和 F23 提示 (2, 6)。F9–10 在六年门槛后写 “A degree waives this requirement.” 仍淘汰，应提示。保留 F27–28 对另一个要求的豁免。 |
| P0-3 级别 | #27、F21–22 提示 (1, 6)。F11 “Analyst I: 1–2 yrs. Analyst II must have 6+ years of experience.” 按 6 年淘汰。第 355 行识别 requires，却漏掉 must have，应提示 (1, 6)。 |
| P0-4 括号 | #32、35 保留。F8 “5 years of experience (preferred but not required for applicants with a degree).” 有学位仍按 5 年淘汰，应保留或提示。 |
| P0 回归和 P1-2 加分项 | #59、60、62、63 保留，#52–53、65–66、F25–26 仍淘汰。**F1–4 新增误淘汰**。F2 “5 years of experience and ideally a degree are preferred but not required.” 从保留变成淘汰。F7 的 SQL and Python would be a plus 也仍被淘汰。`_wish_beside` 过早拆开共同谓语，先确认可选范围（232–261 行）。 |
| AJ-212-A 和 P1-1 应届生 | #41 提示，#42–45 淘汰。**F5–6 新增误淘汰**。“Minimum 6 years of experience. We welcome new graduates to apply via our careers page.” 提示变为淘汰。换成 via our website 仍提示。应区分申请渠道和单纯订阅邀请（143–170 行）。 |

## P0 · 虚构经历进入 Markdown、Word、PDF 和问答

[虚构材料](../tests/test_invented_experience.py#L15-L54) 中，80 万多条传感器读数与天气表关联，用于每周 KPI 报告。汇报给产品团队的是客户流失分析。[可直接运行的复现代码](aj235-spec.md#file-replay) 包含全部原句。按顺序检查求职信 Markdown、DOCX 段落、PDF 提取文字、answers.md，1 表示出现该句。核查器同意、明确否定、无回复三种模式的四位结果一致。

| P0-5 / G15，部分关闭 | 9057a94 | 71de2e4 |
|---|---|---|
| 1 把读数数量写成传感器数量 | 1111 | 0000 |
| 2 把周报频率套到数据量 | 1111 | 0000 |
| 3 拼成 sensor reports 和 KPI tables | 1111 | 0000 |
| 4 把 KPI 报告当作天气表的关联输入 | 1111 | 0000 |
| 5 关联数据之后汇报 my findings | 1111 | 0000 |
| **6 新回归**。原文改为 “Presented my churn findings …”，生成 “I joined sensor readings with weather tables and presented the findings to the product team.” | 0000 | **1111** |
| 7–9 用逗号把产出放进输入列表 | 1111 | **1111** |
| 10–11 用 to KPI reports 或 using KPI reports 改变输入 | 1111 | **1111** |
| 12 “I wrote weekly SQL to join sensor readings with weather tables.” 原文只说明周报频率 | 1111 | **1111** |

二改原 15 次求职信检查均保留 TRUE，原 15 次问答均在调用核查器前恢复本人全文。额外 21 次求职信及 21 次问答全部漏过。核查器同意或否定均为 VERIFIED_DRAFT。无回复时信件标 EXTRACTIVE、问答标 VERIFIED_DRAFT，均未完成核查。

- grounding.py 342–356 允许源文中的 my 为生成句中的 the 提供依据，却未核对发现来自哪项工作。relations.py 170–220 在逗号、to 和 using 处截断输入，对技能词豁免部分相邻词检查。grounding.py 315–338 可给出 exact，sentence_verifier.py 128–155 记录异议但保留 PASS。须验证指代、完整输入、用途和频率。修后 12 条都应为 0000，同时保留 TRUE、真实的客户流失汇报、合法的双动作和输入换序，问答恢复原文。
- **P1 新增误删真话。** 只替换 `PROFILE["experience"][0]["bullets"][1]`。分别测试 “Built a dashboard to track sales.” → “I built a sales dashboard.”、“Built a report to track churn.” → “I built a churn report.” 和 “Analyzed weekly reports on customer churn.” → “I analyzed weekly churn reports.”。三种核查模式下的三种信件文件均从保留变为消失。`holds(claim, [source])` 从真变假，`mismatch` 返回 object。应保留有依据的用途和主题改写。交接文档的 “I wrote SQL for KPI reports every week” 两版都失败。

## P0 · 加拿大职位在采集时丢失

- **Greenhouse 部分关闭，有新回归。** 用 [测试职位](../tests/test_aj227.py#L188-L203)、FakeHttp、默认 PLACES、单板 Acme 和 test_aj207_sites.saved。Multiple Locations 加波士顿和多伦多，两种顺序均成功，原始和最终各 1 条。只有波士顿时为空。改为 `Canada - Multiple Locations` 和 `[{"name":"HQ"}]`，旧版 ok 1/1，二改 empty 0/0。`Toronto, ON (Multiple Locations)` 加波士顿、`Remote - Multiple Locations` 加 HQ 同样回归。ats.py 634–647 用办公室覆盖整段地点，合并时应保留明确的地点和远程信息。
- **AJ-207 P0-2 Phenom 部分关闭。** `phenom("Calgary", ld([("Calgary","AB","Canada")]))` 两次请求后保留完整地址，德州对照排除。列表写成 Calgary, AB 或 Calgary, Alberta 时，两版都读两页却返回零条。career_sites.py 88–95 看到逗号就保留简写，同城又排除了更全的详情。地址一致时应补全并保留一条。

## P1 · 门槛、雇主和采集

| 项目 | 证据与验收 |
|---|---|
| P1-1、P0-2 新放宽 | F15–19 从淘汰 (6, None) 变为提示 (None, 6)。六年门槛后写 “We welcome new graduates to our internship program. This role is part of our finance department.” 或 “Employees are exempt from the dress code.” 都放宽了。filters.py 156–166、377–395 应确认回指同一项目或年限，五条均应淘汰。 |
| P1-5 雇主部分关闭 | Workday 两次请求保留 Danaher 并提示 Beckman Coulter Diagnostics / Cytiva Sweden AB。Lever 一次请求保留 Wattpad 并提示 WEBTOON。把 test_aj227.py 263–276 的 descriptionPlain 改为 “Join WEBTOON as a Data Analyst. You analyze data with SQL.” 或 “At WEBTOON, the Data Analyst will analyze data with SQL.”，两版仍写 role at Wattpad 且无雇主提示。employer.py 78–98 依赖特定开头和代词，冲突时应询问或用中性称呼。 |
| AJ-207 P1-1 Eightfold 部分关闭 | 缺 ID 时保留 1 和 3，三次请求，partial 2/2。改为有效 ID 加 `positions[1]["locations"] = [None]`，一次请求后 error 0/0。career_sites.py 80–84、326–338 和 ats.py 595–617 应把异常隔离到单条。布尔 ID 还会与 1 重合并误报 ok。 |
| AJ-207 P1-3 Phenom 原例关闭 | 正数总量、只有 jobId 而无 jobSeqNo 时已报 Unreadable，真零仍为空。 |
| AJ-207 P1-2 加州默认修复，自定义回归 | 九条地址测试通过。安大略市邮编和洛杉矶县已排除，Regina 和加拿大 London 保留。但 `ats.location_ok({"location":"Ontario, CA, 91761"}, ["Ontario, CA"])` 从真变假。ats.py 938–950 不应抹掉用户明确指定的加州搜索目标。 |
| AJ-207 P1-5 限流部分关闭 | Clock、Transport 首次返回 429，Retry-After 为 600，下一次返回 {}。请求从 0/300 改为 0/600。3600 时同一 Http 立即重试仍只发一次。时钟推进 1 秒，按 discovery.collect 新建 Http 后却在第 1 秒再次请求，应跨运行保留未到期等待。601 秒时第 2 秒重试会在本轮等到 601，与“下次运行”不一致。设 `ats.time.time = lambda: c.now + .75`，日期为 `Thu, 01 Jan 1970 00:05:00 GMT`，墙钟 299.75 即重试，应向上取整（ats.py 186–196、214–243、299–310）。 |
| 名录 1 同名部分关闭 | 空路径 `directory.merge([test_aj227.row(name,url)], path, dry_run=True)`。Super.com（加拿大）、Solace（加拿大软件）被拦，Solace（医疗导航）、Ritual（加密 AI）保留。Super.com (Canada)、Super.com（加拿大）（软件）配 `https://boards.greenhouse.io/super`，Solace (Canadian software) 配 `https://jobs.ashbyhq.com/solace`，两版均新增 1 且 ready。directory.py 39、95、238 只去掉一个特定后缀。已知同名组合须处理英文及多重说明并核实身份。 |
| 名录 1 禁用平台关闭 | `https://jobs.smartrecruiters.com/Example` 从可导入变为拒绝。整个平台不进名录，随附零条，用户自配仍能登记。 |
| 名录 2 汇总关闭 | 0 无提示，1、75、84、150、151、1502 的失败数及分母均正确，仅后两项加强提示。模拟整轮运行，前 84 家报错，第 85 家 AppFolio 返回一条有效职位并标部分失败，余下 1417 家为空。manifest 和 discovery_notice 都显示 84/1502，另列部分失败 1 家，旧版两者都缺失。这里是模拟状态。 |

原已关闭项的测试仍通过，包括 AJ-212-B、AJ-200 P1-3/4、AJ-207 P0-1/3/4 和 P1-4/6/7。覆盖 Workday 异常字段、配置保存与重读、慢响应、Avature、拒绝访问、取消、批准清单和招聘板标识。

## 回归测试质量

[英文版给出复现命令](aj235-spec.md#regression-test-quality)。两次均使用二改的同一份测试文件，从各自工作树导入源码。

| test_aj227.py | 项数 | 旧版失败 | 二改失败 |
|---|---:|---:|---:|
| 原过滤及变体 | 109 | 34 | 0 |
| 信件、问答及事实正反例 | 44 | 25 | 0 |
| 地点和异常列表 | 22 | 17 | 0 |
| 等待、大小和雇主 | 13 | 5 | 0 |
| 名录与汇总 | 15 | 11 | 0 |
| **总计** | **203** | **92** | **0** |

旧版 111 项通过。另有 test_from_zero.py 增加零失败参数，全套净增 204 项。92 是失败参数行数，其中四项依赖新接口，151 和 1502 原本已有计数，只缺强调。雇主用例旧版在 Workday 处中断，另行验证了 Lever。优点是有正反例、实际文件提取和模拟时钟。建议断言年限数对、拆分雇主用例、验证三种核查模式的问答原文确实写入文件，并测试混合汇总、实际等待截止时间和 30 MB 边界。须安装 pypdf 以免跳过文件检查。

## P2 · 口径和文案

- 从 `0b4c90a:company-directory.csv` 和 `docs/directory-sites.csv` 读取，两份合并到空路径，用 `directory.load()` 作批准清单。1,710 + 26 − 234 = 1,502，大中小分别 186、489、827。无差异，字节相同，注册 1,502 个键，零问题。仅核实成员。
- 两种语言的更新日志已限定默认可读、事实核查和旧版 56 分钟实测的说法，下载页和说明均写明 Ollama 与 `qwen3:8b`。交接文档已区分新增 602 家和核对 601 家，修正耗时。30,000,001 字节模拟响应已明确报超 30 MB。作者的 133 + 1,285 + 84 可核平，但无本版逐板等待和字节证据。3,170 条过滤和 3,227 条雇主观察仅作者测过。本次未实扫、未调用云模型、未验证下载后首次启动。
- 汇总出现 “1 companies”，部分名单最多显示十家。建议修正单数并说明上限，使“下次运行”与实际等待一致。原根页面拒绝、历史验收记录和退出检查未见新反例。

## 给 Iris 和 Claude 的自述摘要

已核定提交、对照两版、检查交付文件、重建名录并跑通混合状态汇总。优先处理 F1–6、事实第 6 条和 Greenhouse 明确地点丢失，再逐项验收其余 P0/P1，并在修复提交上重跑全套和 CI。本分支只含复核文档和样例。未修改 PR、投递、合并、打标签或发布。G13 继续搁置，B1 保持原样。
