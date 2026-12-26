# AJ-295 · PR #3 独立复核（0966537）

[English](aj295-spec.md) · [AJ-289 全文](https://github.com/NotMyFault8/AccurateJob/blob/6093213/docs/aj289-spec.md) · [过滤证据](AJ-295-filters.csv) · [文件证据](AJ-295-files.csv) · [回放](aj295_replay.py) · [站点](aj295_sites.py) · [等待](aj295_waits.py)

**退回修复，PR #3 继续暂缓合并。** AJ-289 原列 P0/P1 用例全部达到目标。相邻写法仍会误淘汰职位、交付无依据的经历，其中六条假话是本轮新引入的回归，四种输出全部放行。请先看 **TC078/096、TC041/067/068、F001/072/075**。

> 原文 “Analyzed weather data for sales using SQL.” 变成了 “I analyzed sales data using SQL.” 销售部门是分析结果的使用方，分析对象是天气数据。父提交拦下这句并恢复原答案。新提交即使收到检查模型的明确否定也会交付。真话 “I analyzed weather data using SQL.” 这次也保住了。

## 范围与结果

已 fetch `codex/aj289-spec` 的 `6093213081b823161ae0acb94c4e58f4a03c5346`。`claude/quirky-planck-mnqf2g` 和另取的 PR #3 head 都指向 `0966537b081f316ebfa58ca6270d5596d3050010`。在隔离目录对照父提交 `79bba33af0ead89f01c98593b6f6469dc1053fc2`，阅读了规格全文、[交接](handoff.md#L147-L175)、[PR](https://github.com/NotMyFault8/AccurateJob/pull/3) 和[实现差异](https://github.com/NotMyFault8/AccurateJob/compare/79bba33...0966537)。

- macOS、Python 3.12.16。初始环境缺 ReportLab，使用本机已有 dev、UI、cloud 依赖（ReportLab 4.5.1、pypdf 7.4.2）后，开放本机回环的全量离线测试 **6,964 过，3 项因缺 DSPy 跳过**。Iris 派单为 6,962 过、5 跳过，总数同为 6,967，无法确认对方多跳过哪两项。Ruff 和 `git diff --check 79bba33 0966537` 通过。[Ubuntu、macOS 测试](https://github.com/NotMyFault8/AccurateJob/actions/runs/52024428610) 均通过。[应用构建](https://github.com/NotMyFault8/AccurateJob/actions/runs/52024428611) 于 2026-12-26 23:38:39 UTC 结束，工作流显示失败，[任务 160856005489](https://github.com/NotMyFault8/AccurateJob/actions/runs/52024428611/job/160856005489) 取消，执行零步。GitHub 注释确认未分到托管机器，并提示 macOS arm64 容量受限。打包尚未验证，本轮未重跑。
- 父提交完整匹配 AJ-289 快照。按目标核对有 **114 个编号不符**（27 误淘汰、13 放宽、52 假话、22 真话），站点 34/61 失败，等待提前 2+2 次，无 flock 重启后又提前一次。仅将 AJ-291 的测试模块和两份 CSV 复制到父提交，379 失败、454 通过。新提交 **833 全过**。
- 新提交回放固定规格，**90 条过滤零不符，150 条文件用例在三种检查模式下均零不符**。两个站点脚本分别 61/61、60/60 通过。逐项比对了内置编号、输入、目标和 90 + 123 + 142 组年限数对，前两代目标也全部相符。下表每个编号只计一次，包含成组变体和历史对照，不能外推真实发生率。

| 扩展检查 | 用例 | 父提交不符 | 新提交不符 | 新增回归 | 修复 |
|---|---:|---:|---:|---:|---:|
| P0 误淘汰 | 61 | 22 | 32 | 22 | 12 |
| P0 无依据改写进入文件 | 58 | 45 | 45 | 6 | 6 |
| P1 硬门槛放宽 | 58 | 31 | 20 | 6 | 17 |
| P1 真实改写被删 | 38 | 17 | 16 | 6 | 7 |
| P0/P1 站点与导入 | 70 | 48 | 32 | 3 | 19 |

等待另计，新提交扩展 8 项失败 3 项。父提交还没有备用文件机制。

## AJ-289 逐项闭环证据

过滤上限三年，数对为必需年限、待确认年限。note 保留职位。文件四位依次为 Markdown、DOCX 提取文本、PDF 提取文本、Q&A 的 `answers.md`。`own=1` 表示完整保留已批准答案。每次使用虚构 Northwind 材料和新目录。[固定的写入脚本](https://github.com/NotMyFault8/AccurateJob/blob/4ebb61f/docs/aj249_replay.py) 还确认[三种求职信](../tests/test_aj200_facts.py#L16-L22)中另一句真话一直存在。我在明确拒绝模式下对全部 150 条 TB 和 96 条 TC 另做含句末标点的四格式核对，结果不变。

| 原条目 | 0966537 实测 |
|---|---|
| P0 Z001–007、012–013、028 和 Z008–011 | 同项目、学生、豁免和本岗位全部 note (–,6)。 |
| P0 Z014–017、018–022、023–027 | 联合偏好 note (–,5)，多级别 note (1,6)，纯待遇 keep (–,–)。 |
| P1 Z029–032、033–036、037–041 | 其他职位、无效豁免 drop (6,–)，录用条件在奖金前 drop (5,–)。Z042–065 为 5 keep、19 note，Z066–090 全 drop。总计 keep/note/drop 为 10/42/38。 |
| 早期过滤 | Y001–029、060–123 所列入口与排除均保留。Y030–035/045–050 按 6 年淘汰，Y036–044/051–059 按 5 年淘汰。Y 共 12/55/56。AJ-235 为 29/42/23，X1–48 为 6/24/18，含 X3–6、X17–18、X31–48。 |
| P0 TB001–012、013–020、021–032、033–045、046–052 | 跨用途、答案邻句、他人动作、连接输入、测试用例、方法与频率全为 0000 且 own=1，含此前只漏 Q&A 的四条。 |
| P1 TB053–058、059–074 和 TB075–150 对照 | 22 条全恢复，含三模式 TB071。TB 中 93 条无依据全为 0000 且 own=1，57 条有依据全为 1111，覆盖用途、主语、多动作、频率和输入换序。 |
| 早期文件 | TA01–47/76–80 为 0000 且 own=1，TA48–72 为 1111。AJ-249 拦截并恢复 33 条，保留 20 条。另 8 条只观察，C15–18/27 为 1111，C25–26/33 为 0000。 |
| P0/P1 地点 | Greenhouse 旧 25 条和 AJ-289 的 23 条均过。波士顿办公室下 6 个小写加拿大标签保留，多伦多办公室下 3 个美国标签排除，5 个出差或工作方式标签恢复多伦多。两种办公室顺序均过。 |
| 采集 | 两种搜索下，Calgary 单独、加 AB 或 Alberta 均两次取得加拿大详情。Texas 排除。正数仅有 jobId 抛 Unreadable，零条保持空。加州 9 条含 London、Regina 全过，Ontario, CA, 91761 需显式匹配。Eightfold 缺 ID、布尔 ID、[None] 保留 1 和 3，三次请求 partial 2/2。Toronto 旁有 None 和两种极大时间戳均四次请求 ok 3/3。 |
| P1 雇主与同名 | Workday 两次请求保留 Danaher，标出 Beckman Coulter Diagnostics 和 Cytiva Sweden AB。Lever 12+16 全过，含 9 次漏报和 3 次 Slack 误报。旧排除项及新增 8 种同名全拦住，明确身份的 Solace、Ritual、Super Technologies 和其他板通过。 |
| P1 等待 | 两个域各存 3600.75，同域保留更长期限。串行 0/1/3600 发 1/0/1 次。短回复 900、300 均在本地及重启后遵守 3600。ENOTSUP 无提前，锁超时和 ENOLCK 保留备用文件。600、GMT 300、601、超过一周、30 天封顶和六进程对照均过。 |

## P0 · 虚假经历

**58 条中 45 条在三种模式下都进入全部四份文件，且已批准答案丢失。** 同意和拒绝时两类交付都标 VERIFIED_DRAFT。检查模型无回应时信标 EXTRACTIVE，问答标 VERIFIED_DRAFT。导出的问答仍可能提示需要审阅。[本地判为精确支持的句子在模型拒绝后仍通过](../src/accuratejob/checks/sentence_verifier.py#L124-L155)。验收要求假话 0000 且 own=1，真话 1111。

- **新增 TC032、076–079、081。** TC078 的[解析结果](../src/accuratejob/checks/relations.py#L337-L374)已分出天气数据、受益方销售部门、工具 SQL。父提交报 object，新提交不报错。[重组检查](../src/accuratejob/checks/relations.py#L219-L245)允许把 for 后的名词移到前面修饰对象。应保留数据类型和方法，配对检查 TC080/082–083、真话 TC095–096。
- **继承 TC001–015、017–024、026–028、034–039。** 作者自报漏 8 句，交接、PR 和更新日志合计只列出 5 个不同例子，TC001–005 全部复现。其余为独立构造。管理文件变成管理人，给助理汇报变成给 CEO 汇报，做页面变成做应用，放射科医生训练模型变成我训练。TC038 用 “a tool whose accuracy was 95%” 消除 TC005 的歧义，95% 仍移到了模型上。必须核实执行人、直接对象、收件人、指标归属。保持 TC016/025/029–031 拦截和 TC046–053/070 放行。
- **继承 TC041、084、086–087。** “Used SQL to validate invoices and Python to validate claims.” 允许写成用 SQL 核验理赔，却删掉真话 TC068。应将[同一动作的对象和工具一起比对](../src/accuratejob/checks/relations.py#L501-L542)。保留 TC067，拦住 TC085/088。

## P0 · 误淘汰

- **新增 22 条。** F001–009 从 keep (–,–) 变为 drop (5,–)。这里的年限只影响员工享受牙科保险和奖金的资格。[第一项福利](../src/accuratejob/filters.py#L245-L261)在待遇词表外。F023–029/031 从 note (–,6) 变为 drop (6,–)，即使直接欢迎毕业生申请本职位，outside 描述办公时间或多伦多也会误删。F033–034/036/038–039 的 different 修饰项目经理或预算时同样误删。[需要确认排除的是谁](../src/accuratejob/filters.py#L152-L205)。保住 F010–017、030、032、035。
- **继承 10 条。** F018–019/021–022 为入职或试用期后休假，F041/044/046 为高 GPA 群体豁免，F110/113 在较长的 Analyst II 标签前丢失 Analyst I，F117 漏联合偏好。年限按 CSV 验收。F119 的硕士偏好正确给出提示。
- **多伦多办公室下 Greenhouse 丢 6 条。** 新增 `Hybrid - ad hoc`、`Hybrid - variable` 从 ok 1/1 变为 empty 0/0。继承 `hybrid (as agreed)`、`Hybrid (As Agreed)`、`Hybrid (No Commute)`、`Hybrid (Quarterly Travel)`。`Hybrid (as agreed)` 能保留。[大小写与切分](../src/accuratejob/ats.py#L216-L231)仍会盖过办公室。只有工作方式时须保留多伦多，可同时保留标签。

## P1 · 硬门槛、真话与站点

- **放宽 20 条。** F051–056 新增从 drop (6,–) 变为 note (–,6)。[末尾出现人](../src/accuratejob/filters.py#L502-L520)让 “the typing speed of applicants” 被当成年限豁免。F057–059/061 的 no interns、零人和 F064–065/067/069 明确排除本岗位仍被放宽。F075/081/087/093/099/105 在 “and be eligible for a signing bonus” 前明确要求录用年限，仍 keep (–,–)。要像 F072 的 receive 一样 drop (5,–)。
- **真话误删 16 条，全为 0000 且 own=1。** 新增 TC068/089–090/092–094 丢第二组工具与动作。TC056–061/065/073–074 和 TC091 为继承。对比 clinic 和 finance，或把 Python 放在受益方之前（TC055/057/064–065）。应保留有依据的简写。单有目的 “to produce” 不能证明已完成，TC054 明说完成时通过。
- **继承 8 条地点误收。** `Hybrid (boston)` 加多伦多办公室会把两处都留下，ok 1/1。`Hybrid (Boston)` 和 `hybrid (boston)` 则 empty 0/0。还涉及 in boston、boston office、On-site (new york)。[办公室补充逻辑](../src/accuratejob/ats.py#L839-L847)应尊重任何大小写的明确地名。
- **雇主 7 条。** Lever 有 6 条继承用例仍写 “role at Wattpad” 且无 WEBTOON 警告，含 “Your employer of record is WEBTOON.” 和 “You will be employed by WEBTOON remotely.”。新增 “You will be paid through PayPal.” 把 PayPal 提示为雇主。[分清支付渠道和雇用关系](../src/accuratejob/employer.py#L95-L128)，冲突应提示确认或采用中性文字。
- **同名继承 11 条。** 缺失目标文件的试合并对已知错误组合仍给 (1, True)，含 Super.com+CA、Super.com Inc.+Canada、Solace.&Canadian Software。[规范化](../src/accuratejob/directory.py#L194-L211)漏缩写、城市和叠加符号。应为 (0, False)，保留明确身份和另一招聘板。随附名录未改。

## P1 · 等待期限

1. **两次 3600 秒回复相隔半秒。** 新进程先发后回。墙钟为模拟时间 + 0.75，较晚期限 3601.25 已正确写入主文件或备用记录。模拟时间 3600 时，[同步](../src/accuratejob/ats.py#L319-L327)忽略半秒延长，成功后[清空期限](../src/accuratejob/ats.py#L345-L379)为 `{}`，备用记录也消失。新客户端在 3600.25 再发。两者都应等至 3600.5。持锁路径父提交也失败，备用路径本轮新增。900/3600、3600/3602 两条路径均过。比较实际期限时应保留任何正向延长。
2. **模拟一次 EIO 擦掉另一域的一小时。** 0 时 Greenhouse 写入 3600.75。1 时新 Lever 客户端只在首次读主文件时失败。[缓存](../src/accuratejob/ats.py#L275-L286)把当前文件标识和空映射一起记下，持锁合并后只剩 Lever 901.75。清进程内存后 Greenhouse 在 2 时发出请求。两版均失败，无故障对照保留两个期限。应在锁内重读，或单独保留新记录，旧状态不明时延后。此处磁盘仍能写入。

## P2 · 冻结名录与限制

父提交和新提交 Git blob 都是 `f30f4546bb74cc5af1964bd2308ba7e115cff36b`。用 `0b4c90a:company-directory.csv`、`docs/directory-sites.csv` 和随附批准名单重建到不存在的文件。**1,710 + 26 − 234 = 1,502**（大 186、中 489、小 827）。字节相同，差异零，注册键 1,502，问题零。SmartRecruiters Example 名录拒绝、个人可用、随附零条。未读数 0–1,502 全过，151 起强调。模拟清单与通知分清 84 错误、1 部分、1,417 空。

PR 与双语 README、更新日志、发行说明、下载页口径一致。保留现有措辞、大小、云端、应用和磁盘限制说明。无新增 P2 修复要求。作者的线上数据只作历史记录。未续查名录、索取密钥、实现生产打分、改 PR、合并、打标签或发布。G13 继续搁置，AJ-293 定版于 `6df7822`。

## 复现与自总结

在本复核分支的 Unix 环境使用项目 dev、UI、cloud 依赖和固定 Git 对象。命令逐条执行。最后三条在该版本应非零退出，分别为 113 个编号、32 项站点、3 项等待未达标。

```sh
D="$PWD/docs"
A="$(mktemp -d)"
git archive 4ebb61f docs/aj249_replay.py docs/AJ-249-files.csv docs/AJ-249-filters.csv | tar -x -C "$A"
git archive 7198ff9 docs/aj258_replay.py docs/aj258_sites.py docs/aj258_waits.py docs/AJ-258-files.csv docs/AJ-258-filters.csv | tar -x -C "$A"
git archive 6093213 docs/aj289_replay.py docs/aj289_sites.py docs/aj289_waits.py docs/AJ-289-files.csv docs/AJ-289-filters.csv | tar -x -C "$A"
export PYTHONPATH="$PWD/src:$PWD/tests:$A/docs"
python -m pytest -q -rs
python "$A/docs/aj249_replay.py" target
python "$A/docs/aj258_replay.py" target
python "$A/docs/aj289_replay.py" target
python -m pytest -q "$A/docs/aj258_sites.py" "$A/docs/aj289_sites.py"
python "$A/docs/aj289_waits.py"
python "$D/aj295_replay.py" 0966537 --original
python "$D/aj295_replay.py" target
python -m pytest -q "$D/aj295_sites.py" --tb=short
python -m pytest -q -s "$D/aj295_waits.py" --tb=short
```

复核父提交时保留 D 和 A，切到独立的 79bba33 工作树，按该目录重设 PYTHONPATH。AJ-289 和 AJ-295 回放脚本都先传 `79bba33` 再传 `target`，省略 `--original`。AJ-295 等待脚本加 `-k 'not note'`。修复后在改动目录重跑目标、站点和等待，固定快照保持不变。

**给 Iris 和 Claude 的自总结。** 我逐条验了原修复，对照父子提交，交付了成对的回归和对照用例。结论为退回 P0/P1。最薄弱处是动作与名词、工具和指标的对应关系，同一条原文放行错误的 SQL 改写又删除正确的 Python 改写。样本是选取的英文句子，检查模型和时钟为模拟，作者自报八句只有五句给出原文。下轮请同时验收成对正反例。
