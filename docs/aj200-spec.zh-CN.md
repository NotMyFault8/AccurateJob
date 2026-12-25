# AJ-200 ｜ 给 Iris 转 Claude 的独立复核与二改验收

[English](aj200-spec.md)

**建议退回二改，暂缓合并和发布。** 以下按根因列 5 项 P0、5 项 P1、2 项 P2。P0 包括误淘汰够格职位，以及未经资料支持的个人经历进入可导出材料。P1 包括漏判硬条件、保存不一致、雇主归属错误。AJ-200 当时未改项目、推送或发布。以下记录保留当时的版本与证据。

## 收尾发现 ｜ 远端已前进，D8 需由 Iris 对齐

| 版本 | 随包公司 | 大 / 中 / 小 | 到 1,000 家差额 | 验证范围 |
|---|---:|---|---:|---|
| 本单指定 dc76946 | 393 | 120 / 120 / 153 | 607 | 下文全部实测 |
| 收尾时 [b222b11](https://github.com/NotMyFault8/AccurateJob/commit/b222b1105d6c1ff7e0a49da6f9698d814c38bd3d) | 384 | 116 / 115 / 153 | 616 | GitHub 读回 companies.json 及 [增量](https://github.com/NotMyFault8/AccurateJob/compare/dc76946...b222b11)，未对新 SHA 重跑全量 |

**单独列作决策冲突，不计入指定版缺陷数。** 新提交与 handoff 的 D8 写明负责人已决定撤下 9 家 SmartRecruiters，新增 directory._CLOSED 阻止原九条随名录重入。用户手工配置仍可读取。与本次派单“未定不动”不同。请 Iris 对照 项目负责人 的最新原始决定及时间，再给 Claude 统一口径。未据此修改、恢复或批准任何条目。收尾查询时新 SHA 的 [CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51830049277) 和 [应用检查](https://github.com/NotMyFault8/AccurateJob/actions/runs/51830049276) 均排队。增量未修改下文的过滤、事实核验、界面保存或 Workday 雇主选择逻辑。

## 版本、证据与边界

- [PR #3](https://github.com/NotMyFault8/AccurateJob/pull/3) 开审时的 head 为 `dc76946bb7885ed16b78794d58ead55da1299389`。按指定的 [55705c5..dc76946](https://github.com/NotMyFault8/AccurateJob/compare/55705c5...dc76946) 复核 11 次提交、28 个文件。工作区原为 `c79c01e`，在临时独立克隆和基线快照中复核。[复核包](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/docs/handoff.md#L98-L123) 的问题逐项见下文。
- GitHub 同 SHA [Linux/macOS CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51777763749) 和 [macOS app](https://github.com/NotMyFault8/AccurateJob/actions/runs/51777763738) 均为 success。本机 macOS 26.7.3、Python 3.12、独立依赖环境，显式指定目标 src，未加载用户资料或真实 key。首次沙箱禁止绑定回环地址。允许本机测试服务后完整重跑 **3,278 通过、3 跳过**，跳过项是缺少可选 DSPy 的 test_tuning 两例、test_voice 一例。ruff 和 git diff --check 通过。
- 过滤专项 **925 通过**。把当前 test_ways_in.py 放到基线环境运行，188 失败、182 通过，当前 370 全过。另做 [81 例双版本逐行对照](AJ-200-filters.csv)，覆盖手写例句、交接线索及正反对照。keep 表示静默保留，note 表示保留并提示，drop 表示淘汰。样本有意集中在边界，不能用来推算真实误判率。CSV 中的反斜线 n 代表真实换行。
- [名录逐行对账](AJ-200-directory.csv) 对应 3484781。真实网站仅做官方公开页抽样，未复跑作者的 318 板实读或未入库的 2,346 条职位。当前机器未找到 Ollama，未复跑作者的两轮真实 Qwen，未操作下载后首次打开或手动 Cmd+Q。G13 搁置，双云端都用替身。B1 不改公式。SmartRecruiters 9 家维持原状。

## P0 ｜ 先处理会错过机会或写入不实经历的问题

过滤复现统一用 `tests/test_eligibility.py` 的 `look(text)` 和 `experience(text)`。虚构多伦多 Data Analyst，BSc，加拿大公民，经验上限 3 年。学历替代路径不确定时，至少提示并交给本人判断。文件行号以 dc76946 的 src/accuratejob 为准。

| 编号和位置 | 输入与实测 | Claude 验收 |
|---|---|---|
| P0-1 数据年限被计作工龄。本轮回归。[filters.py 147–165](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/filters.py#L147-L165) | #54 `We require you to analyze 10 years of customer data.` 从 keep 变为 drop，原因 `Requires 10+ years (limit 3)`。#2、55、56 同类。#41 的 archived transaction logs 两版都错。require 命中后没有判断年数修饰的对象。 | 数据覆盖年份不触发工龄淘汰。#42、69 保持。#43、46 的明确分析经验、行业经验仍淘汰。#79 两种年数同句只计经验。 |
| P0-2 替代路径省略 years 或带豁免条件。本轮回归及旧缺口。[filters.py 203–230、234–303](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/filters.py#L203-L303) | #50 `We require 5 years of experience or 2 with a diploma.` 从 keep 变为 5 年 drop。#51 补上 years 就得到 (2,5) 和 note。#49、67 的硕士省略式也失败。#53 `We require 5 years of experience from candidates without a degree. No experience required with a degree.` 本科也从 keep 变 drop。#11、81 同类。 | 有明确替代时取较低门槛并提示。保留跨行 OR、数字后省略单位、unless、without a degree 的条件范围。无法判定本人适用哪路时给 note。不得影响单一硬下限。 |
| P0-3 合招多级漏掉低级别。[filters.py 139–145、260–300](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/filters.py#L139-L145) | #8 `We require 5 years of experience for senior roles only. Junior roles require 1 year.` 从 keep 变 drop。#25 第一行 `Data Analyst I: no experience required.`，第二行 `Data Analyst II: 6+ years of experience.` 两版都按 6 年淘汰。#31 分号分隔、第二级只写 1+ 也误淘汰。 | 识别无经验一级、跨句和分号的级别关系，保留并提示较高要求。#26、27、29 的两个数字继续通过。只有高阶职级且有明确门槛时仍执行。 |
| P0-4 括号里的非必需项仍淘汰。旧缺口。[filters.py 169–182](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/filters.py#L169-L182) | #16 `6 years of experience (preferred but not necessary).` 两版均按 6 年淘汰。#19 `5+ years of experience (preferred, not essential).` 同样。#63 换成 preferred but not mandatory 则已修好。 | 优先、非必要修饰年数时保留。限定行业的 banking preferred 不能抹掉硬年数。加入必要、非必要、逗号、连词对照。 |
| P0-5 同一经历下不同事实被错误拼接，实际进入导出。基线和 head 均复现。[sentence_verifier.py 88–110](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/checks/sentence_verifier.py#L88-L110)、[relations.py 117 起](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/checks/relations.py#L117)、report.py 193、export.py 380–393 | 用下方仓库自带弱校验替身，未证实的汇报内容和报告对象均获 PASS、VERIFIED_DRAFT，写入 cover_letter.md 和实际 DOCX。两版 needs_review 均为真，仍可直接导出。 | 要求同一事实或有明确联系的证据支持动作、对象、受众的组合。缺证据的句子先移除或回退，重新校验成稿。断言 Markdown、Word、PDF 不含两条错句，保留真实对照。不要只改提示或屏蔽关键词。 |

### P0-5 的可复现实验

1. 使用 [test_invented_experience.py 的 PROFILE、JOB、letter](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/tests/test_invented_experience.py#L15-L46) 和 [fake_checker.agree](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/tests/fake_checker.py)。同一段实习第一条写 SQL 连接传感器与天气表做每周 KPI 报告，第二条只把客户流失分析汇报给产品团队。
2. 分别将 `I presented the weather data to the product team.` 和 `I wrote weekly reports for the product team.` 交给 `letter(tmp_path, sentence)`。第一句的行级记录为 `proof=near`、`added=['weather']`、`status=PASS`，F005 是流失分析、F004 是天气表，F003 是职称。合并同一 owner 的引用后，未证明的新关系被放行。
3. 用 `ApplicationPackage(JOB, FilterResult(True), MatchReport(4, 0.8, {}, [], []), cover_letter=out)` 调 `report.write_package`，再调用 `export(folder, PROFILE, "cover_letter", "docx")`。两句都能在原始 Markdown 和拼接后的 `test_export.docx_text` 段落中找到。对照 `I presented churn findings to the product team.` 保留，`I worked as a Data Analyst at Northwind.` 被删除。
4. 这是弱校验模型条件下可重复的交付错误。未证明真实 Qwen 会接受这两句。建议重开 G15，并把上述输出加入 G16、G20 联测。没有证据表明摘要校验本身失效。

另核复核包第 151–152 行的两条例句。#59 `You might have 5+ years, or you might be just starting out.` 本次两版均 keep，未复现手册中的淘汰说法。#60 薪资上档句 `Salary depends on experience: 5+ years of experience earns the top of the range.` 两版均误淘汰，随 P0-1 加入非入职门槛对照。

## P1 ｜ 硬条件、配置保存、共板署名

| 编号和位置 | 输入与实测 | Claude 验收 |
|---|---|---|
| P1-1 应届生提示覆盖整份招聘。本轮回归。filters.py 144–145、301–303 | #33 `Minimum 6 years of experience required for this position. New graduates are encouraged to apply for our internship program.` 从 drop 变 note。#72 `We do not typically consider recent graduates. Minimum 7 years of experience required.` 同样。 | 仅本岗位明确接受毕业生时放宽。否定、其他项目和招聘会不能覆盖硬要求。保留对本职位欢迎新人时的提示。 |
| P1-2 加分项吞掉前面的硬要求。本轮回归。filters.py 71、169–182、279–283 | #71 `Required: 5 years of experience and extra points for Excel.` 从 5 年 drop 变 (None,None) 静默 keep。#36、70 同样。#37、38 加分项作为独立标题正常。 | 按修饰对象和分句区分工龄与附加技能。硬下限仍生效，纯加分年数仍保留。 |
| P1-3 400 后配置已生效。旧问题，AJ-150 未覆盖。[ui/api.py 363–383](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/ui/api.py#L363-L383)、215–232 | 临时目录，`active_model_profile: auto`，data/style_profile.yaml 为未闭合的 `habits: [`。App(root, probe_ollama=False)，POST /api/cloud-model/use，正文 `{"backend":"openai"}`，返回 400。原配置已新增 cloud_model，备份 +1，app.settings() 的 llm.cloud.backend 变成 openai。样式正常时返回 200。基线也在保存后报错。未观察到外发。 | 先验证构造返回值所需的依赖，再提交。400 必须保持原文件逐字节不变、备份增量零、生效选择不变。修复样式后一次成功只产生一份备份。 |
| P1-4 保存 200 后系统页读不回。旧问题，AJ-150 未覆盖。[config.py 160–181](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/config.py#L160-L181)、ui/api.py 215–232、510–522、architecture | POST /api/config 的 text 为 `model_profiles: {trial: {llm: {local: qwen3}}}` 或 `model_profiles: {trial: {embeddings: ollama}}`，200 后 GET /api/system、/api/architecture 都 500，字符串无 get。另 `llm: {cloud: {backend: [openai]}}` 保存 200，cloud-model、architecture 读回 400。 | 保存前检查所有配置档和嵌套字段类型，错误只指出字段，拒绝时不写。对照 `model_profiles: {trial: {llm: {local: {model: qwen3}}}}` 保存和读回均 200。 |
| P1-5 共板去重后仍可能用错雇主。本轮新增名录暴露旧逻辑。[directory.py 184–194](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/directory.py#L184-L194)、[ats.py 519–526](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/ats.py#L519-L526) | [Danaher 官方板实际有 Beckman Coulter 职位](https://danaher.wd1.myworkdayjobs.com/en-US/DanaherJobs/job/Chaska-Minnesota-United-States/Engineering-Careers---Be-Part-of-Our-2026-Growth--Engineer-_R1301757)。取随包 Danaher Board，用假 HTTP 列表给一个 externalPath，详情 hiringOrganization.name 为 Beckman Coulter Diagnostics，描述同名。Fetcher.workday 返回 company=Danaher，因 b.company 优先。另 [BlackBerry 板有 QNX 品牌职位](https://bb.wd3.myworkdayjobs.com/en-US/BlackBerry/job/QNX--Field-Application-Engineer-Sales-Engineer_20260035)。 | 保持每板只抓一次，将板归属和职位招聘主体分别记录。若详情明确给出子公司，信件使用核对后的招聘主体。无法判明时提示确认或用中性称呼。不要把两个品牌重复计数。实测为公开职位归属加模拟详情，未宣称该线上 JSON 每次都有主体字段。 |

## P2 ｜ 复核材料和可追溯性

1. **旧附录第 10 例的进程替身过时。** [AJ-082 附录](https://github.com/NotMyFault8/AccurateJob/blob/31e5ea8/docs/aj082-spec.md) 的 `test_shutdown_owns_inflight_launch` 将 poll 永久固定为 None，即使 wait 成功也报告仍在运行。[local_models.py 191–221](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/local_models.py#L191-L221) 正确保留未退出的进程，ui/api.py 476 报 Ollama didn't stop。原样跑 13/14。只让临时替身在 wait 后返回退出码 0，14/14 通过。真实子进程和端口另验通过。建议把“成功退出”和“未退出保留重试”拆为两例，保留旧运行记录，切勿为了旧 Mock 放松清理。
2. **交接包混淆原单和后补清单。** docs/handoff.md 46–65、352–373。AJ-097 原文要求在没有新提交时重跑 AJ-091 剩余七例；回执按原附录 14 例汇总。AJ-126 的 11+3 行可作补充。另 `git diff --stat 2a7c47b..dc76946` 显示 companies.json 删 28 行、test_directory.py 也变了，不能沿用“之后只改文档”。请修正复核记录，直接引用本 SHA 的绿灯。历史的 318 板、2,346 职位和真实模型数据要附运行版本与可复核的匿名统计，继续标清作者自测范围。

## AJ-082、091、097 ｜ 原单逐项关闭情况

从同项目 AJ-094 / AJ-097 历史派单和完成回执找回原文，交叉比对 [AJ-091 原表](https://github.com/NotMyFault8/AccurateJob/blob/a859703/docs/aj091-spec.zh-CN.md#L9-L32)。AJ-097 在 AJ-096 未推时指定重跑表内 #8–14，并给 B1 规格与重叠风险。原单没有另一份独立的 14 项缺陷表。下表按原编号列此次结果。

| # | AJ-082 原用例 | dc76946 |
|---|---|---|
| 1 | OpenAI 原信重试 | 通过，自动署名零命中 |
| 2 | Anthropic 原信重试 | 通过，自动署名零命中 |
| 3 | OpenAI 事实信 | 通过，自动署名零命中 |
| 4 | Anthropic 事实信 | 通过，自动署名零命中 |
| 5 | 夜间 auto 禁云 | 通过，零调用 |
| 6 | 夜间 local 禁云 | 通过，零调用 |
| 7 | Anthropic SDK 返回 503 | 通过，模拟传输只一次 |
| 8 | 有虚构凭据时保存云模型 | 通过，原文不变、零新备份 |
| 9 | 同上保存本地模型 | 通过，原文不变、零新备份 |
| 10 | 启动登记中退出 | 旧替身失败，修正替身和真实子进程通过，见 P2-1 |
| 11 | --config 指定文件 | 通过，默认文件不变 |
| 12 | local 下已保存和已启用的区别 | 通过 |
| 13 | must=0、nice=1 | 通过，无除零 |
| 14 | must=-1、nice=1 | 通过，拒绝 |

AJ-082 其余验收中，P1-02 见同 SHA 的 macOS app 工作流，P1-03 见既有 test_where_links_lead 78 例，P1-04 见 test_off_switches 16 例，P2-01 见 test_docs 15 例、双语页面和 G13 声明。网络部分只核已有防护回归，不对未测场景作保证。

| 复核项 | 本次结果与证据 |
|---|---|
| AJ-091、097 跨申请署名 | [AJ-091 原附录](https://github.com/NotMyFault8/AccurateJob/blob/a859703/docs/aj091-spec.md#L60) 双服务 × 批准与未批准 4/4。test_reused_letters 141 例含改名、换署名、旧条目、本地回退、导出；test_signature 29、test_no_cloud 87、test_release_gate 19 通过。用户亲自写入正文的姓名仍属于发送内容。 |
| AJ-091、097 重复字段及损坏配置 | test_settings_files 322 例，含四种保存、重复内外层、注释、展示、损坏 YAML 和响应日志，test_privacy 18 例通过。G08 对原虚构凭据场景通过。P1-3、4 是额外的保存一致性问题。 |
| AJ-091、097 进程清理 | test_ending 68、test_app_ends 2 通过，涵盖一个进程异常不影响下一个、保留失败项、强杀等待、重复和并发关闭、保护用户已有进程。额外运行原 AJ-146 脚本，安装或拉取 × SIGTERM 或 SIGINT × 登记前、等待中、第二程序、双信号，16/16 均无 PID 或端口残留。 |
| AJ-091 自定义 offline | test_model_default 22 例所在套件及 test_no_cloud 通过，保留自定义本地模型，offline、local 不上云。 |
| AJ-097 补充表 | AJ-126 #1 公民与居民、#2 non-citizen、#3 身份空缺、#4 上限、#7 学生、#8 地点、#9 美国许可、#10 招聘站零请求、#11 职位名，既有资格、硬规则、来源、标题测试通过。#5 OR、#6 优先条件原测试通过，按 P0-2、3、4 重开。#12 改名、#13 备份、#14 进程见上表。 |

## AJ-099、128 与 Claude 接管工作

- **AJ-099** 旧名、干净配置提交重复字段、二次保存备份、首进程异常及登记前信号，均有上述回归证据。[B1 规格](https://github.com/NotMyFault8/AccurateJob/blob/bfc4e04/docs/b1-spec.zh-CN.md) §1、§3 现行数值、§4 类型校验与解释、§7 基线由 test_score_baseline 31 例及设置测试覆盖。本区间 matching.py、skill_evidence.py 未改，基线测试只改注释。§2、§3 A/B、零权重选择、§5 重复计分策略、§6 版本与重算待决定，不作为本次未完缺陷。
- **AJ-128** 找回当时派单的八个重点。远端未见 aj128-spec，未把中断会话当成已交付的完整报告。按原问题和 AJ-139 后续规格对照如下。

| AJ-128 原重点 | 结论 |
|---|---|
| 1 跨申请署名、旧名 | 原样例通过，见 141 例及 4/4 |
| 2 YAML 重复键进备份 | 原样例通过，设置与隐私回归见上 |
| 3 Ollama 退出与登记前 SIGTERM | 真实子进程替身 16/16，旧附录差异见 P2-1 |
| 4 setup-model 后下个命令重启 | test_from_zero 29 例通过，使用替身 |
| 5 首次运行错误 | test_first_errors 39 例通过 |
| 6 公司链接脱敏 | test_new_attacks 173 例中包含采集、导入、职位页面、日志与错误提示的虚构标记检查，整文件通过 |
| 7 真实模型信件无编造 | 作者的真实样本是历史证据。现有 test_invented_experience 72、test_sentence_verifier 156、test_relations 32、test_fact_delivery 17 通过，但新增 P0-5 复现，不能全面关闭 |
| 8 年限和学历 | test_eligibility 212、test_ways_in 370 通过。硕士 3 年或本科 6 年等原例通过。本轮新旧边界见过滤清单，仍未闭环 |

**Claude 接管复判**　AJ-106 四项旧复现、AJ-110/112 首次使用、AJ-123/126/129 职称、链接、日志、断网及资格旧例、AJ-131/136 的四条线索均已有通过项。AJ-139/143 的 Y1–Y4、F1–F3、S1、D1 原例通过。AJ-150 的缩写和保存仍有上述缺口。AJ-157/172 下载页和公开数字通过。AJ-180 过滤有新增回归。AJ-147、150、162、172、180 各批名录见下。两次真实模型演练、作者历史失败数、外部网络覆盖不计作此次独立实测。

## 名录与 1,000 家目标

| 口径 | 复核结果 |
|---|---|
| 版本演变 | 55705c5 的 253 → 9e027c6 的 288 → c901132 的 351 → a5241bd 的 396 → 3946a48 的 397 → f0b3c6e 的 397 → dc76946 的 393。净增 140。 |
| [3484781 冻结 CSV](https://github.com/NotMyFault8/AccurateJob/blob/3484781/company-directory.csv) | 619 行，617 确信、2 待验。401 可解析，减 5 同名、2 共板、1 混板，剩 393。另 216 平台不支持或已撤。未收 226。 |
| [d4f9d36 对照 CSV](https://github.com/NotMyFault8/AccurateJob/commit/d4f9d36) | Nestlé 从待验转为不支持，618 确信、1 待验，217 不支持或已撤。可解析及随包数不变。 |
| 导入 | 两份 CSV 各用 directory.merge(rows, approved=directory.load(), dry_run=True)，新增 0、差异空、ready=True、written=False。空目标重建各 393。逐行 entry 对比通过，393 个独立公司名、393 个独立 board key。大 120、中 120、小 153。 |
| 平台 | Workday 124、Greenhouse 109、Ashby 81、Lever 41、BambooHR 21、SmartRecruiters 9、Workable 8。官网链接用现有 is_job_site 分类，619 行和随包链接命中 0。 |
| 排除 | Fable、Lightspeed、Ritual、Solace、Super.com 同名。dbt Labs 和 Fivetran 共板，Beckman Coulter 和 Danaher 共板。Tim Hortons 的 RBI 混板排除。Kraft Heinz、Verizon、T-Mobile、Thermo Fisher Scientific、Zoom 已撤。Zocks 和 Trellis 改为美区。 |
| 公开口径 | dc76946 的 README、CHANGELOG、release-notes、下载页各两种语言及复核开始时 PR 正文均写 393。test_directory 95、test_download_page 11 全通过。页面静态检查无外部自动加载资源、脚本、表单。macOS 运行两页的实际 shasum 命令，模拟文件正确和改动后分别得到 OK、FAILED。未部署。 |

**官方抽样**　AJ-150 的 [Gumloop](https://jobs.ashbyhq.com/Gumloop/94b10dd5-8498-4339-8b23-01bed81b2fc2) 与 Danaher，AJ-162 的 [Geotab](https://job-boards.greenhouse.io/geotab)、[MineSense](https://jobs.lever.co/minesense)、[Open Farm](https://job-boards.greenhouse.io/openfarminc)，以及 [Magna](https://magna.wd3.myworkdayjobs.com/Magna/job/St-Thomas--Formet-Ontario-CA/Welding-Engineering-Coordinator_R00262534)、[Zocks](https://jobs.lever.co/zocks/) 的公司和板名有对应公开页面。75 家历史未读中，[NVIDIA](https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite/job/Senior-AI-Compute-Engineer---NVIS_JR2020733)、BlackBerry 有职位样本。[Nymi 官网](https://www.nymi.com/careers) 能确认公司，[BambooHR 页面](https://nymi.bamboohr.com/careers) 没有返回可核对的正文；SideFX、Trellis、Promise Robotics 的板未能直接核实。公开页抽样不等同程序抓取成功。作者的 318 实读、75 未读（58 Workday、17 BambooHR）不应改称 393 全可用。

**按 项目负责人 的 1,000 家实际导入目标**　指定版还差 607。即使 619 行全能收录，也至少缺 381 个新公司。解析器优先，先按剩余网址的实际平台、可接受访问条件和可独立识别的雇主数排序。每批交付同一 CSV SHA、空库重建、现有库增量、重复导入零新增、母子公司归属及实际读通数。拒绝项不能因新增解析器自动转成可用。按准确公司和独立板的交集计数。

## 给 Claude 的顺序与自总结

1. 先把 P0-1 至 P0-4 的正反例写入过滤回归，并按 P0-5 检查交付文件。先在受影响版本确认失败，再修。保留原 925 例、事实与署名门禁。
2. 修 P1 的硬要求、保存前校验及招聘主体。用本机临时目录验证 400 无写入、200 全部可读。补上 P2 的状态替身与记录勘误。
3. 在同一新 SHA 复跑全量、ruff、双平台和应用工作流，再由独立复核人核对。保留复核包直到二改完成。G13、评分公式、D8 均不由本次复核改动。

**自总结**　找回 AJ-097 和 AJ-128 的实际派单，复跑历史样本和当前测试，用双版本对照分清回归与遗留问题，追到错误陈述进入 Word 和配置写入后的实际状态。为 Iris 保留逐项证据、未验证范围和 Claude 的验收标准。此次只交付复核结果。

---

## AJ-207 增量深审

**建议退回二改。新增 4 项 P0、7 项 P1、2 项 P2。** 下列编号独立于 AJ-200，前批遗留另计。[dc76946 至 d17607e](https://github.com/NotMyFault8/AccurateJob/compare/dc76946...d17607e) 共 3 次提交、29 个文件。[b222b11](https://github.com/NotMyFault8/AccurateJob/commit/b222b11) 撤下 9 家，[3b36b88](https://github.com/NotMyFault8/AccurateJob/commit/3b36b88) 新增解析器、并行和预检，[d17607e](https://github.com/NotMyFault8/AccurateJob/commit/d17607e) 更新交接。下文定位均以 d17607e 的 src/accuratejob 为准。

### 环境与通过项

- 独立检出 `d17607ef453ffbc8043ff736c55587957f82372e`，Python 3.12，目标 src、tests 优先。全程离线样例，没用真实 key、招聘站请求或真实模型。[双平台 CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51833666799) 和 [macOS 应用](https://github.com/NotMyFault8/AccurateJob/actions/runs/51833666788) 成功。本机全量 **3,346 通过、3 项可选 DSPy 跳过**，ruff 和 git diff --check 通过。test_career_sites、test_directory、test_docs、test_download_page 单跑合计 189 通过。
- [AJ-200 的 81 条过滤输入](AJ-200-filters.csv) 全部重跑，81 条决定与 dc76946 一致，旧误判也保留。事实校验、界面保存、Workday 雇主选择逻辑和 B1 公式没有变化。上批问题仍需独立验收。
- 解析器复现统一使用 [test_career_sites.py 里的 Site、FEED、SF、PH、AV、page、field、results](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/tests/test_career_sites.py#L14-L153)。取随包 settings 的 ats 段作为 cfg，用 `Fetcher(site, title_ok=title_matcher(cfg["title_keywords"], []), search_terms=["data analyst"], locations_any=cfg["locations_any"])`，默认 max_jobs 40。虚构公司 Acme、职位 Data Analyst、地点 Toronto、非空描述。crawl 使用相同地点清单和临时 BronzeRun.capture，之后 finish。核对请求顺序、搜索状态、原始数和最终数。以下复现只证明相应输入下的行为，不能推算线上频率。

### AJ-207 P0

**207-P0-1　并行时误报断网并丢弃已成功的公司。** [ats.py 861–902](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L861-L902)、[930–954](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L930-L954)，discovery.py 82–88。

- 复现：注册顺序第一家 Greenhouse，假 fetch 等 120 毫秒后返回一条有效职位。之后一家 Lever、一家 Ashby、六家不同 BambooHR，均等 2 毫秒抛 URLError。单线程写入九批、一条原始职位。12 路连续三次均在八次快速失败后报 NoInternet。成功线程在关闭期间确实完成，但最终只有八批错误记录、零职位。线程均已退出。
- 原因与验收：断网阈值按先完成的结果判断，关闭生成器时等待了线程却没收回它们的结果。判断全局断网前要让首批在途结果有界地完成。成功结果按原名录顺序恰好保存一次。调换完成顺序后，1 路与 12 路成功集合一致。保留真正断网时及时退出。

**207-P0-2　Phenom 的粗略地点使符合条件的详情永远读不到。** [career_sites.py 138–153](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/career_sites.py#L138-L153)，ats.py 486–497、791–797。

- 复现：results 返回一条 jobSeqNo 为 ABC 的职位，地点 `Multiple Locations`，实际详情为 Toronto, ON, Canada 的有效 JobPosting。只请求列表一次，状态 empty。地点改为空或 Toronto 后相同详情可入库。另一组列表 Austin、详情 TELECOMMUTE，默认允许 remote 仍得零条，取消地点筛选则读到一条远程职位。
- 验收：含糊地点按未知处理。详情可能给出其他地点或远程信息时，在预算内确认再排除。合并可信地点，保留明确不匹配且只允许现场的反例。监测详情请求上限。

**207-P0-3　Avature 多个地点只保留第一项。** [career_sites.py 207–232](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/career_sites.py#L207-L232)。

- 复现：一条列表链接，详情为 `field("Location", "Boston, MA") + field("Location", "Toronto, ON") + field("", "You write SQL.")`。两页都读完，结果为空。交换地点后返回一条，只留 Toronto。重复 Location(s) 同样。facts.setdefault 保留了第一项。
- 验收：收集全部有效地点并去重，每个地址独立保留。两种顺序都应得到同一职位，含两个城市。现有单字段多地点和地址拆列样例继续通过。

**207-P0-4　招聘板发现的第二个主机缺少预检。** [ats.py 190–220](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L190-L220)、462–478、688–707。重定向路径 147–151 也应按相同契约验收。

- 复现：离线 Net 中，企业 JSON-LD 列表指向独立招聘详情主机。两个模拟主机的规则均明确拒绝该详情。同主机对照得到零条。分主机时依次读取列表主机规则、列表、详情，得到一条，未查询第二个主机的规则。未联系实际站点。
- 验收：在需要预检的采集流程里，对每个实际目标先确定适用规则。用替身记录同主机、另一主机、重定向的请求顺序，拒绝目标的正文请求必须为零。保留已公开说明的 API 例外，并区分拒绝与正常空板。

### AJ-207 P1

| 编号与文件 | 复现输入与实测 | Claude 验收 |
|---|---|---|
| 207-P1-1 Eightfold 单条失效造成整板丢失。[career_sites.py 235–256](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/career_sites.py#L235-L256)，ats.py 491–497、bronze.py 94–117 | 编号 1、2、3 的三条职位，前后详情有效，第二条返回 404。整板 error、计数 -1、原始零条，第三条没读。另两条中第一条详情为 `{"data":{}}`、第二条有效，max_jobs=1 得 ok、原始一条、最终零条，调到 2 才得到一条有效职位。 | 单条 404/410 单独跳过。满足必要字段后才占名额。保留同板有效职位，提示不完整，仍严格处理明确拒绝。 |
| 207-P1-2 SAP SuccessFactors 把加州写成加拿大。[career_sites.py 49–52、63–71、122](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/career_sites.py#L49-L71) | 把 FEED 的标题后缀和 g:location 同时改为 `San Diego, CA, 92101`，得到 San Diego, Canada, 92101，进入加拿大筛选。San Francisco, CA 也被改成 Canada。明确写 CA, US, 92101 则正确排除。 | 区分州省和国家，结合结构化地址、邮编和明确国家。含糊时保留原文。Regina, SK, CA 仍识别加拿大，加州样例不进入加拿大筛选。 |
| 207-P1-3 不认识的响应被报成空板。career_sites.py 56–86、145–161、168–193、236–245，ats.py 922–928 | SAP sitemap、Avature 搜索各给只有 Please wait 的 HTML，Phenom 给仅含 siteConfig 的 phApp.ddo，Eightfold 返回缺 data 的错误对象。四组都是 empty、0 条。SAP 的有效链接仅含 JSON-LD JobPosting 时也静默丢失，同样职位换 microdata 得一条。 | 要有可识别结构或明确零结果才能报空。未知布局、响应不完整及暂时错误分别提示。明确拒绝时停止。仅有结构化职位页时能解析或提示暂不支持。保留真实零条对照。 |
| 207-P1-4 取消未在派发前传到工作线程。[ats.py 873–902](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L873-L902)，cancel.py 17–44 | 调用线程先绑定已经置位的取消事件。Greenhouse、Lever 各一板，Http 配模拟 opener。串行发出零次，12 路连续三次均在取消前发出两次模拟请求。工作线程绑定的是另一个初始为空的事件。 | 提交前检查取消，把调用方状态传到工作线程和重试。启动前已取消应零请求。中途取消保留完成批次、停止待执行任务、无遗留线程。 |
| 207-P1-5 节流和预检共享。[ats.py 167–207](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L167-L207)、228–244，robots.py 40–43 | 模拟时钟，已接受 Crawl-delay 45，遇 429 要等 20 秒，发送时点为 0、45、75，间隔反降到 30 秒。同一 wd1 组连续三次 429，各带 Retry-After 120，时点 0、120、240，另一主机 260 就开始。两条不同地区的 Phenom 板共用主机，首查同步到达时 robots.txt 请求两次。 | 退避不能缩短已接受的最小间隔。最后一次限流也应传递完整等待时间。两个例子的下一次请求至少等到 90、360。并行首查由同一目标的调用共享结果，模拟时钟覆盖成功、失败、取消。 |
| 207-P1-6 全批准集无法按现有交接流程重建。[directory.py 209–254](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/directory.py#L209-L254)，docs/handoff.md 10、110–114、141–146 | 新 26 行在 CSV 里仍写其他。按交接用全部 410 作为 approved，现有文件也得到 26 个差异、ready=False。空目标仅能得到 384 家候选。下文附成功对照。 | 随版本提供 26 条独立映射或修正上游。仅从独立输入重建与随包内容完全相等、批准差异 0、ready=True、重复导入零新增。保持严格批准检查。 |
| 207-P1-7 Eightfold 推断域名导致公司静默合并。ats.py 386–405、800–813 | 两条虚构的 careers.alpha.co.uk 和 careers.beta.co.uk 不填 board，均得到 `eightfold:co.uk`，BoardRegistry 只保留一家且 problems 为空。明确填 alpha.co.uk 和 beta.co.uk 时保留两家。现有两家 .com 不受此例影响。 | 推断不确定时要求明确租户域名，或使用可靠的域名信息校验。冲突需要提示，不能静默丢公司。 |

### AJ-207 P2

1. **说明根路径预检的保守范围。** ats.py 471–478、career_sites.py 56–58。离线 SAP 规则明确允许 sitemap 和职位页，限制根路径。Robots.allows 判断 sitemap 可读，Fetcher 只查规则就返回 RobotsRefused。属于保守少收。说明是否额外要求根路径许可，提示实际被拒绝的范围，任何明确限制都需遵守。
2. **耗时、可达和一次成功数分开报告。** [handoff 147–154](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/docs/handoff.md#L147-L154)、ats.py 835–858、tests/test_career_sites.py 397–401。作者的 353 秒运行有 332 成功、3 家 Workable 限流、75 家不可达。改等待后 8 家 Workable 单独重跑 360 秒通过。当前名录默认估时为五分钟。千家测试是重复条目验证估时公式。请明确区分这些数字，使用同一 SHA、同一配置的一次完整重跑记录支持最终耗时。

### 名录与二改交接

- [随包 JSON](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/companies.json) 为 410 个独立公司名和 410 个板键，大 140、中 117、小 153。393 减 9 家 SmartRecruiters，加 26 家（大 24、中 2）。新增 SAP SuccessFactors 16、Phenom 5、Avature 3、Eightfold 2。其他为 Workday 124、Greenhouse 109、Ashby 81、Lever 41、BambooHR 21、Workable 8。四组双语公开材料和复核时的 PR 正文一致。距实际导入 1,000 还差 590 家。
- 使用 [d4f9d36 CSV](https://github.com/NotMyFault8/AccurateJob/blob/d4f9d36/company-directory.csv) 和 directory.read_rows。619 个原始公司名均独立，410 家都在其中。**导入器拒绝的 235 行包括已人工收录的 26 家，实际未收录 209 家。**
- 对照实验仅在内存中把随包 ats 属于 ats.SITES 的 26 条追加给源行，以 directory.load() 为批准集，临时空目标实际写入后逐项完全相等、零差异、复跑零新增。该对照依赖现成输出，独立源映射仍缺失。
- 给 Claude 的顺序为先补 P0 离线失败样例，再修逐条校验、限流、取消及批准集重建。保留 AJ-200 反例，在同一新 SHA 上复跑全量、CI 和应用工作流。上列复现无需抓取真实招聘站。

**自总结**　AJ-207 已交付 AJ-200 的原始复核证据，核对了 410 家真实随包口径，定位了异步完成顺序、地点字段和目标主机变化时的漏收与预检问题。区分了离线复现和实现者的线上记录。未改 PR #3 代码、评分或发布状态，G13 继续搁置。
