# AJ-258 · PR #3 独立复核，67d3491

[English](aj258-spec.md) · [AJ-249 全文清单](https://github.com/NotMyFault8/AccurateJob/blob/4ebb61f/docs/aj249-spec.md) · [过滤结果](AJ-258-filters.csv) · [文件结果](AJ-258-files.csv) · [采集复现](aj258_sites.py) · [等待复现](aj258_waits.py)

**退回修复，继续暂缓合并。** AJ-249 的 43 个不符项在原输入上全部关闭。扩展测试发现 8 条新误淘汰、10 条新增无依据陈述进入全部四种文件。名录和 CI 数字属实。

**建议先复现 TA02。** 原文为 “Joined survey responses with customer records in SQL for Python training.”，草稿为 “I joined survey responses with customer records using Python.”。原文明确用 SQL 关联数据，Python 是培训内容。父提交 `00333bb` 的四种文件都没有这句改写，问答保留完整原答。新提交 `67d3491` 的四种文件都有这句，即使检查模型明确判定无依据也一样。问答显示 “Needs review”，仍把错误的工具写进了文件。

## 范围与证据

实际 fetch 得到 `refs/pull/3/head` 为 `67d34919a94d819925dc0fafca918464361f0b69`，`codex/aj249-spec` 为 `4ebb61fe87b2c81e2f631c09cfc13643628d8c05`。对照父提交 `00333bbdad0cec458889a702cbbc747556741e7f` 读完 [AJ-255 差异](https://github.com/NotMyFault8/AccurateJob/compare/00333bb...67d3491)，分别使用独立工作树和父提交归档。核对了 2026-12-26 的 [PR 说明](https://github.com/NotMyFault8/AccurateJob/pull/3)。代码行号均指受审提交。

- 本机 macOS，Python 3.12.16、ReportLab 4.5.1、pypdf 7.4.2。全量离线 **5,266 通过，3 跳过**，跳过项因缺可选 DSPy，调优两条、文风一条。src 与 tests 的 Ruff、`git diff --check 00333bb 67d3491` 均通过。仅把新增测试模块及两份 CSV 放进父提交归档，得到 **311 失败、445 通过**，新提交 **756 全过**。一项测试用到了新增的 `_known` 属性。参数化测试会重复覆盖同一问题。
- 按 head SHA 查 GitHub Actions，核对任务结果和日志。[Ubuntu、macOS](https://github.com/NotMyFault8/AccurateJob/actions/runs/51922560232) 分别 5,267 通过、2 跳过和 5,266 通过、3 跳过。[macOS 构建](https://github.com/NotMyFault8/AccurateJob/actions/runs/51922560223) 通过。日志分别结束于美东时间 03:39、03:41、03:42。未重新触发托管 CI。
- 从 `4ebb61f` 直接提取原脚本和两份表。父提交快照模式逐项吻合。target 不符 ID **43 → 0**，含过滤 24、无依据改写 16、真话 3。逐行核了内置两份过滤表的 ID、输入和允许判定，以及文件表的来源、草稿、目标。原脚本 target 只验前 94 行的年限对，我另按内置测试核对了 **142 行全部年限对**。
- 两份扩展表收录定向探测及配对对照，含少量重复基准。“新增”指同一目标在父提交通过、新提交失败。按案例 ID 计数，多条可能同因，不能据此估计真实职位的出错率。

| 扩展检查 | 新提交不符 | 其中新增 | 父提交也不符 |
|---|---:|---:|---:|
| P0 误淘汰 | 29 | 8 | 21 |
| P0 无依据改写交付 | 42 | 10 | 32 |
| P1 放宽硬门槛 | 30 | 15 | 15 |
| P1 误删真话 | 9 | 9 | 0 |

123 条过滤里另有 26 条修好、38 条始终通过。80 条文件里另有 15 条修好、14 条始终通过。采集与等待另计。

## P0 · 误淘汰

`test_eligibility.look` 把要求年限上限设为三年。note 仍进入人工复核。年限对依次为硬要求和不确定年限，– 表示 None。原 94 条（#1–66、F1–19、F20–28）得到 **29 keep、42 note、23 drop**。X 组 48 条全部通过，**6 keep、24 note、18 drop**。

| AJ-249 | 新提交证据 |
|---|---|
| 六条新误淘汰 X3–6、X17–18 | 六条均变为 note (–, 6)。副词没有切断豁免指代，实习项目保留了可能的入职路径。 |
| X1–2、X12、X14–15 | 包括申请渠道在内，五条均 note (–, 6)。 |
| X20、X22–23、X29 | 两档职位 note (1, 6)，偏好 note (–, 5)，后两条 keep (–, –)。X7–11、X13、X16、X19、X21、X24–28、X30 也都符合预期。 |

**新增 Y001–004。** 先欢迎毕业生参加实习项目，再在 “This role is part of that same program” 后加 “based in Toronto”。父提交 note (–, 6)，新提交 drop (6, –)。“next summer”“effective immediately”“run by our Toronto team” 同样失败。[program 后的匹配条件](../src/accuratejob/filters.py#L160-L174) 拒绝这些后缀。应保留明确的同一项目指代，同时排除 “program management team”。对照 Y077–083、Y099。

**新增 Y005–008。** “At least 5 years of experience with SQL and knowledge of Python would both be a plus.” 从 keep 变为 drop (5, –)。[第二项偏好规则](../src/accuratejob/filters.py#L285-L314) 认出了 “would both be”，仍按词数拆开偏好。应让 “both” 覆盖两项。对照 Y095–097 和独立硬要求 X34。

**遗留 Y009–029。** “only for”“upon request” 或句首 “For graduates” 的豁免（009–016）、通过招聘页交求职信和简历或申请明确指向当前的实习（017–019）、“yrs.” 之后的职位档次（020–025）、“if hired” 后多给假期（026–029）仍被淘汰。对照 Y060–094。应保留较低档次，区分录用条件和福利条件，存疑时提示。

## P0 · 无依据陈述进入交付文件

四位依次表示 **cover_letter.md、提取的 DOCX、提取的 PDF、answers.md** 中是否出现候选句。`own=1` 表示完整原答仍在。使用虚构的 Northwind 样本，每次在独立临时目录生成并读回文件，分别模拟检查模型同意、明确反对和无响应。每封信中另一句有依据的对照句均保留。每条的四位结果和 own 在三种模式下都一致。

| AJ-249 | 新提交证据 |
|---|---|
| 七条新误放 T01–03、T11、T18、T25–26 | 均从 1111 变成 0000，own=1。T25 与 C02 结果一致。 |
| C13–14、C19–20、T10、T12、T17、T19、T24 | 另外九条也都从 1111 变成 0000，own=1。 |
| 其余对照 | 33 条无依据案例全部 0000、own=1。C01–12、C28–31、T15 保持关闭。20 条真话全部 1111，含 C21–24、C32、T04–09、T13–14、T16、T20–23、T27–28。 |
| 只观察 | 两版均为 C15–18、C27 得 1111，C25–26、C33 得 0000。未计入通过数。 |

**扩展表有 38 条进入四种文件，另有 4 条只进入问答。** 这 42 条都没有保留完整原答。模型同意或反对时两路均为 VERIFIED_DRAFT。无响应时信件为 EXTRACTIVE，问答为 VERIFIED_DRAFT。[检查模型反对时](../src/accuratejob/checks/sentence_verifier.py#L128-L155)会记录分歧，本地 exact 的 PASS 仍然有效。无依据改写应全部 0000 且 own=1，同时保留配对真话。

| 案例 | 直接证据和验收条件 |
|---|---|
| **新增 TA01–10** | TA02 得到 `proof=exact`。[输入输出判定](../src/accuratejob/checks/relations.py#L291-L318) 认出 SQL 是手段、Python training 是用途，随后只保留中心词 training。草稿的手段 Python 因而漏检。工具必须能对应到这次动作。TA68–72 明写用了工具，应保留。 |
| TA11–14 | “Joined 800K+ sensor readings with weather tables while the team delivered KPI reports weekly.” 变成每周关联 800K+ 条读数。[频率归属](../src/accuratejob/checks/relations.py#L366-L402) 越过了新的主语和动作。对照 TA34–36、TA64–65。 |
| TA15–28 | “Audited survey data for board reports.” 变成 “I audited board reports.”。[动词表](../src/accuratejob/checks/relations.py#L221-L225) 外的动词会把动作移到产出上。对照 TA38–39。 |
| TA29–33 | 三种 reports 同时出现时，“to compile monthly revenue reports” 被读成又一个输入，收入报告就能顶替定价报告。对照 TA43 的 “to produce”。这一处也误删真话 TA48–52。 |
| TA37、TA73–75 与 TA76–80 | 前四条仅改善到 **0001**。TA37 单独的依据得到 `mismatch=object`。问答把[相邻两句](../src/accuratejob/tailoring/rewriter.py#L391-L398)当成 “I validated board reports.” 的 exact 依据。后一句有 join，[它优先于前一句的工作动词](../src/accuratejob/checks/relations.py#L294-L300)。把 “Joined customer records with survey data.” 写入同一条经历，后五条都得 **1111**，包括与已修 TA38 配对的 TA77。两条渠道都应逐个动作核对对象。 |

## P0 · 加拿大地点

- **原标签关闭。** Acme 单板，模拟 HTTP，默认地点，在临时目录用 `saved` 走实际采集和落盘。多伦多办公室配 “Hybrid / On-site” 或 “Hybrid or On-site”，原始和最终计数均从 empty 0/0 变成 ok 1/1。“Hybrid” 与 “Hybrid (3 days per week)” 也为 1/1。Multiple Locations 旁边的 Canada、Toronto 或 Remote 均保留。两种办公室顺序都保留多伦多，只有波士顿办公室或标签明确写波士顿但办公室在多伦多均为 0/0。
- **12 个相邻标签仍漏采。** 在 “Hybrid / On-site” 后加 “only”、把连字符换成 U+2011，或写成 “Hybrid (3x/week)”，多伦多办公室在两版均 empty 0/0。见[全部输入](aj258_sites.py#L17-L40)。[无法消去的文本](../src/accuratejob/ats.py#L185-L194) 被视为地点，[跳过办公室](../src/accuratejob/ats.py#L731-L739)。明确城市应优先，仅描述工作方式时应查看办公室。
- **Phenom 关闭。** Calgary 单独或配 AB、Alberta，默认地点及只选 Canada 时均两次请求得到 Calgary, AB, Canada。得州详情仍排除。正计数但只有 jobId 时抛 Unreadable，真实零计数返回空。

## P1 · 硬门槛和真话

- **七条原放宽关闭。** X31、X33 为 drop (5, –)。X35–36、X41–43 为 drop (6, –)。另两条 X40、X48 也为 drop (6, –)。X32、X34、X37–39、X44–47 仍按硬要求执行。
- **新增 Y030–035** 从 drop (6, –) 变为 note (–, 6)。只欢迎毕业生参加暑期实习，另一个明确独立的暑期领导力项目也被放宽。[任一共享词](../src/accuratejob/filters.py#L165-L174) 便可能算作同一个项目，甚至会用到受邀人群里的 graduate。要区分明确分开、明确同一和确有歧义。
- **新增 Y036–044** 从 drop (5, –) 变为 keep (–, –)。“You must have at least 5 years of experience to qualify for full-time employment and receive an extra week of vacation.” [录用条件匹配](../src/accuratejob/filters.py#L212-L231) 漏了福利前的 “full-time employment”“either position” 等。对照 Y116–123。**遗留 Y045–059** 包括仅限实习、for 后另指打字速度或 GPA、无人豁免、相同录用条件配签约奖金。
- **真话 T13–14、T22 关闭。** 分别从 0000、0000、0001 变成 1111。**新增 TA48–56** 从 1111 变成 0000，问答回退原答。TA48–52 交换正确输入顺序并省去频率。TA53–56 把跟踪销售增长、营收、活动或转化的看板概括为销售看板。[主题提取](../src/accuratejob/checks/relations.py#L175-L187) 接受 sales totals 和 volume 却丢掉 sales growth。应保留 TA57–63，同时拒绝把销售团队开销等改成销售看板（TA44–47）。

## P1 · 采集、归属和限流

| 条目 | 结果及遗留 |
|---|---|
| 雇主 | Workday 两次请求保留 Danaher，提示 Beckman Coulter Diagnostics / Cytiva Sweden AB。Lever 前两种写法和 AJ-249 两条新增写法均一次请求提示 WEBTOON，信仍写 Wattpad 并要求确认。[六种变体](aj258_sites.py#L60-L78) 包括 “Your employer will be WEBTOON.” 和 “You will join WEBTOON as Data Analyst.” 仍写 Wattpad 且无雇主提示。[新增 member 匹配](../src/accuratejob/employer.py#L85-L112) 又把加入项目频道的 Slack 误认成雇主。有聘用主体冲突就提示或用中性措辞。 |
| Eightfold | 缺 ID、布尔 ID 或 locations 为 [None] 时保留 1 和 3，三次请求 partial 2/2。None 旁有多伦多，或时间戳为 10²⁵、10⁴⁰⁰，均四次请求 ok 3/3。父提交在 10²⁵ 上整板丢失。 |
| 加州 | 九条历史 feed 全过。Ontario, CA, 91761 默认排除，显式选择 Ontario, CA 时保留。Regina 与加拿大安省 London 保留。 |
| Retry-After | 600 秒与 GMT 300 秒的请求时间分别为 [0,600]、[0,300]。601 秒时原客户端在 2 跳过，另一个等到 601。3600 秒时，预先创建及重启的客户端在 1 都不发请求。三个独立进程在 0/1/3600 分别请求 1/0/1 次。604802 秒重启仍有效，记忆上限 30 天已披露。并发写的问题见下。 |
| 同名板 | 旧排除项及 Super.com—Canada、Super.com/Canada、Solace/Canadian software 在空路径上都被拒。Solace（医疗导航）和 Ritual（加密 AI）通过。[六个相邻写法](aj258_sites.py#L81-L95) 在两版仍得 (1, True)，包括 Super.com @ Canada 和 Solace〈加拿大软件〉。[分隔符表](../src/accuratejob/directory.py#L194-L207) 未覆盖交接中所说的任意符号。对已知歧义名称及板应核对身份。 |
| SmartRecruiters 和汇总 | 名录拒绝 Example，用户自配可用，随包为零。逐个测 0–1,502 个未读数，首次强调在 151。单线程模拟流水线得到 84 错误、1 部分读取（AppFolio）、1,417 空。manifest 和 discovery_notice 都把这 1 家与 84 家分开。 |

**两版均有并发等待丢失。** [两个独立进程](aj258_waits.py) 在 t=0 各收到模拟 429，写完各自临时文件，在替换前同步。先写入 Greenhouse 3600，再写入 Lever 3600，文件只剩 Lever，新客户端在 1 秒就访问 Greenhouse。把第二次换成 Greenhouse 900，新客户端在 901 秒就访问。两例均应等到 3600。[读取、合并、替换](../src/accuratejob/ats.py#L257-L275) 需要跨进程协调，保留各站最长有效期限。同步点只固定一种可能顺序，不能估计实际发生率。若修复后串行写入，应相应调整同步点。

## P2 · 名录及披露

- **1,502 家不变。** 两个版本都从 `0b4c90a:company-directory.csv` 加 `docs/directory-sites.csv` 重建。1,710 + 26 − 234 排除 = **大 186、中 489、小 827**。以随包名录为批准名单，合入不存在的路径，差异为零，逐字节相同，Git blob 为 `f30f4546bb74cc5af1964bd2308ba7e115cff36b`。注册表有 1,502 个键，零问题。PR、中英文 README、更新日志、发布说明、下载页总数一致。
- **只核披露。** PR Known limits 和[英文](../CHANGELOG.md#L62-L76)、[中文](../CHANGELOG.zh-CN.md#L62-L76)更新日志都写明 “1 companies”、最多十个名字和省略号。PR 说明未新增逐板耗时和字节实测、30 MB 上限、未测真实云写作及下载版应用等。1,418 家实测响应及 1,887 条职位对照仍属作者证据。本轮不要求修 P2。
- **PR 表述需同步。** AJ-249 表格的原例目标与重跑一致。修前 T22 已保留在问答。关于无依据内容不会进文件、只在明确理由下淘汰的承诺超出实测。PR 仍称 AJ-097 清单未收到、待确认，[交接第 42、68 行](handoff.md#L42-L68)及 [AJ-208 第 4 项](handoff.md#L336)已明确十四例关闭。应同步清单，无须因此重新追索。其余合并条件未豁免。

## 复现与自总结

使用项目 dev、ui、cloud 依赖。名录测试需要本地 Git 对象 `0b4c90a`。逐条执行，最后三条在当前 head 预期返回非零。

```sh
# From the AJ-258 review checkout
D="$PWD/docs"
A="$(mktemp -d)"
git archive 4ebb61f docs/aj249_replay.py docs/AJ-249-files.csv docs/AJ-249-filters.csv | tar -x -C "$A"

# From each checkout being tested, in the same shell
export PYTHONPATH="src:tests:$A/docs"
python "$A/docs/aj249_replay.py" target
python "$D/aj258_replay.py" 67d3491
python "$D/aj258_replay.py" target
python -m pytest -q "$D/aj258_sites.py" --tb=short
python "$D/aj258_waits.py"
```

父提交快照把 `67d3491` 换成 `00333bb`。[AJ-258 回放](aj258_replay.py) 复用指定版本的文件生成及读取函数。两版快照均与记录吻合。新提交目标检查有 **59/123 条过滤、51/80 条文件不符**，采集脚本 **25 失败、35 通过**（地点 12、雇主 7、导入 6），等待脚本复现 **2 次提前请求**。

**给 Iris 和 Claude 的自总结。** 已锁定提交、核 CI 和 PR 说明、对两版重跑、读回四种文件、复现采集和等待、重建名录。结论为退回修复，优先 TA02、TA37/77、Y002/Y005 和 Greenhouse。下一版应重跑两组矩阵、采集与等待探测、全量和 CI。本分支仅增加复核资料。未改 PR 代码，未合并、打标签或发布。G13 留给 Jimin，B1 评分未改。
