# AJ-289 · 独立复核 PR #3 的 79bba33

[English](aj289-spec.md) · [AJ-258 全文](https://github.com/NotMyFault8/AccurateJob/blob/7198ff9/docs/aj258-spec.md) · [过滤证据](AJ-289-filters.csv) · [文件证据](AJ-289-files.csv) · [回放](aj289_replay.py) · [站点](aj289_sites.py) · [等待](aj289_waits.py)

**退回修复，PR #3 继续搁置。** AJ-278 在原条件下关闭了 AJ-258 的所有 P0/P1 原例。扩展后仍会交付虚假经历、误删可投岗位。先看 TB001、Z001 和大小写混用的 Toronto 标签。文件锁正常时，较短的回复也能清掉更长的等待期限。

**TB001** 的原文 “Validated customer records and sales forecasts in separate projects.” 明确说在不同项目中分别做过两件事。改稿 “I validated customer records for sales forecasts.” 凭空加了用途，把它们关联起来。父提交四份文件都拦住，问答保留完整原答。新提交四份都放出，检查模型明确反对也一样。对照 TB075 的原文确实说明用途，必须保留。

## 范围与证据

2026-12-26 实际 fetch 了 PR head `79bba33af0ead89f01c98593b6f6469dc1053fc2` 和 `codex/aj258-spec` 的 `7198ff9f82266fa0124ff7fc085ebba8709d28f3`。通读[差异](https://github.com/NotMyFault8/AccurateJob/compare/67d3491...79bba33)、[PR 说明](https://github.com/NotMyFault8/AccurateJob/pull/3)及[交接](handoff.md#L144-L179)，在独立工作树和父提交 `67d34919a94d819925dc0fafca918464361f0b69` 的归档上对照。

- macOS、Python 3.12.16、ReportLab 4.5.1、pypdf 7.4.2。允许本机回环后，全量离线测试 **6,131 通过，3 项可选 DSPy 跳过**。src、tests 的 Ruff 和 `git diff --check 67d3491 79bba33` 通过。[Ubuntu 和 macOS 测试](https://github.com/NotMyFault8/AccurateJob/actions/runs/52000227436)均为 success。[应用构建](https://github.com/NotMyFault8/AccurateJob/actions/runs/52000227548)前两次据报排队取消，核查时为 queued。由 AJ-288 跟进，本单不等待、不重跑、不计通过。
- 头提交的 AJ-278 新增测试 865 项全过。仅把测试模块和两张 CSV 复制进父提交归档，得到 **429 失败、436 通过**，交接记录为 428 失败。五项并发测试以外失败 426 项，并发失败三项，含六进程写入。调度可能影响总数，以下以控制顺序的复现为准。
- AJ-258 父提交快照逐行相符。目标模式下过滤失败 **59/123 → 0/123**、文件失败 **51/80 → 0/80**，站点从 **25 失败、35 通过 → 60 全过**。原表与内置表的 ID、输入、目标逐项相符，另核对了 123 + 142 组年限，含 X1–48。
- 扩展表选取离线变体、成对对照和部分历史基线。三种检查模式合并按 ID 计一次。“新增回归”指父提交达标而 head 未达标。变体之间有关联，计数不能用于估算真实发生率。

| 扩展项 | 父提交失败 | head 失败 | 新增回归 | 修复 |
|---|---:|---:|---:|---:|
| P0 可投岗位被删 | 27 | 27 | 11 | 11 |
| P0 虚假改写交付 | 69 | 52 | 12 | 29 |
| P1 硬门槛被放宽 | 23 | 13 | 4 | 14 |
| P1 真话误删 | 19 | 22 | 6 | 3 |

新增 90 条过滤、150 条文件分别有 **40、74 条未达标**。另测站点，head **34 失败、27 通过**，父提交 31 失败、30 通过。时序单列。

## P0 · 岗位与年限

年限上限为三年，`note` 保留岗位供人判断。数对依次为硬性年限和不确定年限，– 表示 None。

| AJ-258 | head 结果 |
|---|---|
| Y001–004、Y009–019 | 全部 note (–, 6)，含 Y002 多伦多、豁免、申请材料及本实习。 |
| Y005–008、Y020–025、Y026–029 | 四条偏好 note (–, 5)，六条分级 note (1, 6)，四条待遇 keep (–, –)。 |
| Y060–123 对照 | 8 keep、30 note、26 drop。计入 P1 后全表 12 keep、55 note、56 drop。 |
| AJ-249 | 前 94 条 keep/note/drop 为 29/42/23，X1–48 为 6/24/18。全部达标，含 X3–6、X17–18 及 X31–48 的硬门槛。 |

**新增 11 条误删，均从 note (–, 6) 变成 drop (6, –)。** Z001–006 在同一项目后加 “in a different office”、另一地点或单独的开始日期。[项目判断](../src/accuratejob/filters.py#L177-L191)在整个句尾查 “different” 等词，需辨明究竟是办公室还是项目不同。Z007 把 “summer internship program” 回指为 “that same summer placement program”。Z008–010 给高 GPA 的申请人或优秀毕业生豁免，[宾语判断](../src/accuratejob/filters.py#L486-L505)却把 GPA 当成获豁免的要求。对照 Z046–048。Z011 明说 “this student position”，[本岗位规则](../src/accuratejob/filters.py#L152-L155)排除了 student。

**另有 16 条原有误删。** Z012–013 仍指同一项目。Z014–015、Z017 的第二项偏好里有内部并列，如 “research and development”，对照 Z016 通过。Z018–022 在 “yrs. Analyst II in Toronto requires …” 前丢掉 Analyst I。Z023–026 的额外假期只在入职后生效。Z027–028 复现已披露的薪级和学生问题。应保留入门路径，分级保留 (1, 6)，仅适用于待遇的年限不能淘汰岗位，同时守住 Z029–041。

## P0 · 交付的经历

使用虚构的 Northwind 数据。检查模型同意、明确反对、无响应各跑一次，每次用新目录。四位依次表示改稿是否出现在 `cover_letter.md`、DOCX 提取文本、PDF 提取文本、`answers.md`。`own=1` 表示完整原答仍在。每封信还保留一条独立真话。[读取方式](../tests/test_aj200_facts.py#L16-L22) · [固定版本的写入脚本](https://github.com/NotMyFault8/AccurateJob/blob/4ebb61f/docs/aj249_replay.py)。

- **AJ-258 已闭环。** TA01–10 工具、TA11–14 频率、TA15–28 宾语、TA29–33 用途、TA76–80 多动作均从 1111 变为 0000。TA37、TA73–75 从 0001 变为 0000。TA34–36、TA38–47 继续拦住。55 条全部 own=1。25 条真话 TA48–72 全部 1111，含恢复的 TA48–56。
- **AJ-249 已闭环。** 33 条假话 0000 且 own=1，20 条真话 1111，含 T13–14、T22。C15–18、C27 仍为 1111，C25–26、C33 为 0000。后八条只观察，不计通过。

**扩展中 48 条假话进四份文件，另四条只进问答。** 三种模式下 52 条均丢失完整原答。模型同意或反对时，两路均标 VERIFIED_DRAFT。无响应时求职信标 EXTRACTIVE、问答标 VERIFIED_DRAFT。[本地 exact 通过后，模型异议仅被记录](../src/accuratejob/checks/sentence_verifier.py#L128-L155)。每条假话都应为 0000 且 own=1。

| 用例 | 证据和验收 |
|---|---|
| **TB001–012** | 0000 → 1111。TB001 从 object 冲突变成 exact。[用途判断](../src/accuratejob/checks/relations.py#L401-L436)只在 join 类动作上校验 “for” 是否来自输入项。所有动词都需有证据支持该用途。对照 TB075–082。 |
| **TB013–016**、TB017–020 | 四条从仅问答扩大到四份文件（0001 → 1111），四条仍为 0001。TB017 原文把调查数据给市场部、董事会报告给财务部。单句判 recipient 冲突，加上以 “for weekly KPI reports” 结尾的原答下一句，就给 “I cleaned survey data for board reports.” 判 exact。[相邻两句](../src/accuratejob/tailoring/rewriter.py#L391-L398)共享了[对象词](../src/accuratejob/checks/relations.py#L84-L89)。服务对象和用途应绑定各自动作。 |
| TB021–032 | “The agency published” 和 “prepared by Alex” 变成本人工作。[主语规则](../src/accuratejob/checks/relations.py#L92-L105)漏掉这些人。换成 “while the agency …” 的 TB094 能拦。保留 TB138–143。 |
| TB033–039、TB040–045 | “to collate”“to render” 等落在[用途词表](../src/accuratejob/checks/relations.py#L245-L273)外，收入报告变成 join 输入。看过测试用例或结果就变成本人测过 API。TB040 复现已披露的例子。保留 TB059–065 和真正做过测试的 TB107–108。 |
| TB046–049、TB050–052 | 用 SQL 做 join 时处于 Python 培训期间，被改成用 Python 做 join。每周上课被改成每周合并 800K+ 条数据。方法与频率应跟随具体动作。对照 TB119–124、TB144–150。 |

## P0/P1 · 地点与采集

- **Greenhouse 原 25 项均通过。** 含多伦多办公室配 12 个修复标签（ok，原始和最终均为 1）、两种办公室顺序、Multiple Locations 和波士顿排除。**新增六条 P0 误删**，配 Boston 办公室时，`Hybrid - toronto`、`Hybrid - canada`、`On-site - vancouver` 等从 1/1 变成 empty 0/0。**新增三条 P1 误收**，配 Toronto 办公室时，`Hybrid - boston` 等从 0/0 变成 1/1，地点写成 Toronto。[大小写判断](../src/accuratejob/ats.py#L201-L208)在 Hybrid 首字母大写时丢掉小写地名。全小写 `hybrid - toronto` 和 `Hybrid – Toronto` 都通过。另五个模式标签仍误删多伦多，如 `Hybrid (Some Travel)`，而 `Hybrid (some travel)` 通过。明确地点应忽略大小写，只有工作方式时查[办公室](../src/accuratejob/ats.py#L770-L778)。
- **Phenom、California、Eightfold 原例关闭。** Calgary 单独写、带 AB 或 Alberta，在默认和仅 Canada 两种条件下均两次请求补全，Texas 详情排除。只有 jobId 且正计数报 Unreadable，真零为空。加州历史九条均过，Regina 和 London 保留，Ontario, CA, 91761 需显式匹配。缺 ID、布尔 ID、地点 [None] 保留 1 和 3（partial 2/2，三次请求），None 旁有 Toronto、时间戳 10²⁵ 或 10⁴⁰⁰ 均 ok 3/3、四次请求。

## P1 · 硬门槛、真话、雇主与同名板

- **Y030–035、Y045–050** 均 drop (6, –)，**Y036–044、Y051–059** 均 drop (5, –)。**Z029–032 新增放宽**，连 “this internship, not for this role” 都从 drop 变成 note，应先处理邀请中的排除条件。Z033–036 的 “absolutely no one” 和申请人的打字速度仍导致 note。Z037–041 在奖金前明确规定录用条件仍 keep。对比[待遇规则](../src/accuratejob/filters.py#L230-L250)中 “full time employment” 和带连字符的 Z078。
- **TB053–058 新增误删**（1111 → 0000，own=1）。“Cleaned survey data for finance using Python” 不能保留 “I cleaned survey data using Python.”。把工具移到 “for finance” 前的 TB136 就过。[角色判断](../src/accuratejob/checks/relations.py#L311-L318)把受益方后面的工具也归入用途。TB059–074 在两版都丢真话，含销售订单、反转输入、SQL 和地区差异。仅 TB071 在模型同意时两版都过，已用覆盖列单记。TB131–135 的 against/between/among 对照保留，TB109–118 能拦住三动作之间的错配。
- **雇主。** Workday 两次请求保留 Danaher，提示 Beckman Coulter Diagnostics / Cytiva Sweden AB。原 Lever 12 条全过，含六处漏报及 Slack。新增九条在两版都是一次请求，信写 “role at Wattpad” 却无 WEBTOON 提示。“Your employer will be WEBTOON. You will support Wattpad.” 因[其他句子提到板主](../src/accuratejob/employer.py#L105-L122)而丢失冲突。“Your employer will be WEBTOON for this position.” 漏在结尾条件。三条频道描述仍误报 Slack。应优先看明确雇佣关系，要求确认或用中性称呼。
- **同名板。** 原排除项含先前六条均生效。Solace（医疗导航）、Ritual（加密 AI）仍放行。缺省文件上另八条在两版均得到 (added=1, ready=True)，如 `Super.com+Canada`、`Super.com. (Canada)`、`Solace&Canadian Software`。[归一化](../src/accuratejob/directory.py#L194-L209)保留紧连的符号和末尾句点。应拒绝已知错配的名称与板组合，保留明确身份、Super Technologies 和其他板。未改随附名录。

## P1 · 并发等待

**原竞争关闭。** 父提交用 AJ-258 原脚本强制两次替换，出现两次提前请求。head 在第一个进程替换前暂停，等第二个确实撞锁再放行。两个站点族均保留到 3600.75，同一 Greenhouse 的 3600 也压过 900。分别在 1、901 没有请求，3600 各一次，墙钟为 t + 0.75。串行进程在 0/1/3600 发出 1/0/1 次。600 和 GMT 300 分别在 [0,600]、[0,300] 请求。601 时原客户端在 2 跳过，另一客户端等到 601。既有及重启客户端均遵守 3600。604802 和 30 天上限测试通过。

**两版都能清掉更长期限。** [新脚本](aj289_waits.py)让 Greenhouse 请求先发出，另一进程存下 3600 后，原请求才收到较短的 429。短值为 900 时，[合并](../src/accuratejob/ats.py#L303-L315)得到 `_known=3600.75`，[本地等待](../src/accuratejob/ats.py#L336-L359)却在 900 结束。[同步逻辑](../src/accuratejob/ats.py#L262-L270)认为已知，原客户端在 901 发出请求，成功后文件被清为 `{}`，新客户端 902 也发出。短值为 300 时自动重试在 300 发出，新客户端 302 发出。两种情况都需等到 3600，并保存到期前的记录。本地等待应由合并后的期限计算。

**不支持文件锁时新增丢失。** 注入 flock 的 ENOTSUP 会记录警告，进程在 1 仍记得，文件却不存在，清空内存后新客户端在 2 发出。父提交在这个单写者例子里能持久化。已披露的五秒锁超时也只保留内存。建议分开持久化各自记录，或在无法持久化时延后访问。本例为模拟文件系统错误。

## P2 · 冻结名录及披露

两版均从 `0b4c90a:company-directory.csv` 和 `docs/directory-sites.csv` 出发，用随附名录作批准清单，在不存在的文件路径重建。**1,710 + 26 − 234 排除 = 1,502**（大 186、中 489、小 827）。零差异，字节相同，Git blob 为 `f30f4546bb74cc5af1964bd2308ba7e115cff36b`，注册表 1,502 个键、零问题。SmartRecruiters Example 名录拒绝、个人设置允许，随附零家。未读 0–1,502 全测通过，从 151 起强调。模拟清单和发现提示分开统计 84 错误、1 部分、1,417 空。

PR 和中英 README、更新日志、发布说明、下载页总数一致。PR 已收紧两处过度承诺，AJ-097 十四项标为已解决。“1 companies”、十家后省略号、30 MB、云端和应用限制仍披露。1,418 家响应、84 家 1,584 条职位对比属于作者历史证据。没有续查、计时或测大小。P2 本次不要求修复。

## 复现与自总结

使用 dev、ui、cloud 依赖、上述 Git 对象与 Unix 环境。在 AJ-289 工作树开始，每项独立运行。测父提交时在设置 PYTHONPATH 前切换到独立父工作树，把参数 79bba33 换成 67d3491。旧等待脚本仅用于父提交，原屏障位于新锁内部。

```sh
D="$PWD/docs"
A="$(mktemp -d)"
git archive 4ebb61f docs/aj249_replay.py docs/AJ-249-files.csv docs/AJ-249-filters.csv | tar -x -C "$A"
git archive 7198ff9 docs/aj258_replay.py docs/aj258_sites.py docs/aj258_waits.py docs/AJ-258-files.csv docs/AJ-258-filters.csv | tar -x -C "$A"
export PYTHONPATH="$PWD/src:$PWD/tests:$A/docs"
python "$A/docs/aj249_replay.py" target
python "$A/docs/aj258_replay.py" target
python -m pytest -q "$A/docs/aj258_sites.py" --tb=short
python "$D/aj289_replay.py" 79bba33
python "$D/aj289_replay.py" target
python -m pytest -q "$D/aj289_sites.py" --tb=short
python "$D/aj289_waits.py"
```

**给 Iris 和 Claude。** 两版 AJ-289 快照逐行吻合。最后三条命令在 head 预期非零退出（114 个 ID、34 项站点、4 次提前请求及无锁时另 1 次）。已复核原修复，隔离新问题，提供成对对照防止修过头。结论为 P0/P1 退回，修后需回放两代用例、跑全量和 CI。AJ-288 跟进构建。G13 搁置，不索 key。评分参数待 Jimin 定版。仅提交复核材料，未改 PR 代码、打分或名录，未合并、打标签或发布。
