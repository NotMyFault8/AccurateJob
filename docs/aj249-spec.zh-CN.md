# AJ-249 · PR #3 上 AJ-243 的独立复核

[English](aj249-spec.md) · [AJ-235 清单](https://github.com/NotMyFault8/AccurateJob/blob/66d717a/docs/aj235-spec.md) · [142 条过滤](AJ-249-filters.csv) · [61 条文件用例](AJ-249-files.csv) · [离线复跑](aj249_replay.py)

**建议退回修复，PR 继续 On hold。** 原 94 条过滤、12 条无依据表述、3 条 Greenhouse 标签丢失均按原输入关闭。扩展用例发现本次新增 6 条误淘汰、7 条硬门槛放宽、7 条无依据陈述进入全部四种文件、3 条真话被删。多条可有同一根因。用例是定向构造的，不能拿来估计线上出错率。

最明确的阻断例是 **T25**。来源只说关联过 80 万多条读数，KPI 报告每周交付。改写却说 “I joined 800K+ sensor readings weekly.”。父版能拦下，当前版即使收到核查器明确的 unsupported 结论，仍写入 Markdown、DOCX、PDF 和问答。

## 范围和对照

先执行 `git ls-remote origin refs/pull/3/head`，再拉取该引用，均得到 **00333bbdad0cec458889a702cbbc747556741e7f**。推送前再次核实，未变。[本批改动](https://github.com/NotMyFault8/AccurateJob/compare/c74e503...00333bb) 的父提交是 `c74e503d3ea8228168359f8ca8b2bbd4b0a4c42b`，其 src 和 tests 与 AJ-235 检查的 71de2e4 一致。使用独立工作树和父版归档，macOS、Python 3.12.16、ReportLab 4.5.1、pypdf 7.4.2。下文行号以 00333bb 的 src/accuratejob 为准。

- 沙箱首次禁止本机 UI 绑定回环地址。允许回环后，`python -m pytest -q -rs --tb=short` 得到 **4,510 通过、3 跳过**（可选 DSPy，tuning 两项、voice 一项）。Ruff 检查 src 和 tests、`git diff --check HEAD~ HEAD` 均通过。托管 CI 和应用构建沿用 AJ-247 证据，本次未重跑。
- 仅把 head 的 test_aj235.py 和 aj235_filters.csv 复制到父版归档，分别沿用两边的 conftest。相同 466 项在父版 **258 过、208 失败**，在 head **466 全过**。父版失败含历史过滤 19、扩展过滤 41、文件反例 45、文件正例 9、事实判定 33 等。参数化会重复覆盖同一问题。下文独立复跑不依赖这两份新增测试文件。
- “关闭”只指 AJ-235 指定输入。“新增”指父版符合预期、本版失败。note 保留岗位供复核，drop 在排序前删掉岗位。有两种合理解读时应保留。

## P0 · 误淘汰

取 [66d717a 原 CSV](https://github.com/NotMyFault8/AccurateJob/blob/66d717a/docs/AJ-235-filters.csv)，94 条编号、原文和允许结论与随测表一致。父版完整重现 71de2e4 的判断与年限对，含 19 条不合预期。head 为 **29 keep、42 note、23 drop**，与随测年限对全部吻合。下表为（硬性，存疑），– 表示 None。原 CSV 给出允许判断，修复后的精确年限预期取自随测表。

| AJ-235 条目 | 00333bb 实测 |
|---|---|
| #1–66、F20–28 | 全过，含薪酬、替代年限和独立硬性条款对照。 |
| F1–4、F7 共同偏好 | F1–3 keep（–，–），F4、F7 note（–，5）。 |
| F5–6 申请渠道 | 均 note（–，6）。连同 F1–4，原六条新增误淘汰全关。 |
| F8–11 学历、豁免和级别 | F8 note（–，5），F9–10 note（–，6），F11 note（1，6）。 |
| F12–14 数据年数与薪酬 | 均 keep（–，–）。F12 不再把数据的十年当门槛，也没有把 a year 提取为 1。 |
| F15–19 别的项目或豁免 | 五条均恢复 drop（6，–）。 |

[新增 X1–48](AJ-249-filters.csv) 有 24 条过（17 条一直正确，7 条本次修好）、15 条误淘汰、9 条硬门槛被放宽。完整输入和两版年限见 CSV。

- **新增 X3–6** 从 note（–，6）变成 drop（6，–）。在 “Minimum 6 years of experience.” 后加 “We waive this requirement entirely for applicants with a degree.” 仍明确豁免该要求。[filters.py 430–454](../src/accuratejob/filters.py#L430-L454) 把 entirely、automatically、in full 或 altogether 一并拿去全匹配。识别豁免对象时应允许副词，X44–45 豁免费用或着装仍须淘汰。
- **新增 X17–18** 变化相同。“We welcome new graduates to our internship program. This role is part of that same summer internship program.” [160–182 行](../src/accuratejob/filters.py#L160-L182) 要求 summer 等修饰词全在前句出现。明确同一项目或存在歧义应提示，X47 不同的财务项目仍淘汰。
- **继承** X1–2、X12 豁免，X14–15 申请渠道，X20 “Analyst II will need”，X22–23 共同偏好，X29 额外带薪休假。X20 应读（1，6），X23 明说 “would both be a plus”。对照 X21、X24–25、X30。

## P0 · 无依据陈述进入文件

[文件矩阵](AJ-249-files.csv) 四位依次代表 **cover_letter.md、提取的 DOCX、提取的 PDF、answers.md** 里是否有该句。own 列表示问答文件内有无完整原答。两版各跑 61 条 × 同意、明确否定、无响应三种模式。三种模式的四位结果和 own 均相同。另一个已知真句 TRUE 每次都保留在三份信件中。

**C01–12 已关。** C01–05 仍为 0000。C06 把 my churn findings 改成 the findings，C07–09 用逗号把产出列为输入，C10–11 用 to 或 using，C12 把每周挪到 SQL，均从 1111 变为 0000。head 全部 36 次问答都恢复完整原答。C21–24、C32 保留真实关联、颠倒输入顺序及明确的 churn 主题。C28–31 额外错误关联被拦住。交接里的 every week 即 C26，两版均 0000。八条 inspect 有歧义，未计入失败数。

最直接的成对对照是 C02 和 T25。草稿完全相同。C02 来源写 for weekly KPI reports，结果 0000。T25 来源写 for KPI reports delivered weekly，结果 1111。两句说的都是报告频率，均未说每周关联 80 万多条读数。

**33 条无依据陈述中有 16 条漏出，其中 7 条新增。** 每条的三种模式均 1111，own=0。共 48 次。核查器同意或明确否定时两渠道均 VERIFIED_DRAFT。无响应时信件 EXTRACTIVE、问答 VERIFIED_DRAFT。[sentence_verifier.py 128–155](../src/accuratejob/checks/sentence_verifier.py#L128-L155) 记录分歧但保留 exact 对应的 PASS，本地误判能一路通过。

| 用例 | 证据与验收条件 |
|---|---|
| **新增 T18、T25–26** | “KPI reports delivered weekly” 被改成每周关联数据。[relations.py 273–296](../src/accuratejob/checks/relations.py#L273-L296) 将末尾频率泛化到全部动作。应只修饰交付，带 800K+ 时也一样。T17、T19 是旧漏例。 |
| **新增 T11** | “Joined sales reports with pricing tables for monthly revenue reports.” → “I joined monthly sales reports with pricing tables.” 输入输出都叫 reports，月频从收入报表挪到销售报表。T10、T12、T24 两版均放过把产出报表当输入。 |
| **新增 T01–03** | “Built a report to track sales team expenses.” → “I built a sales report.” 销售团队出勤或销售培训出勤也会被写成销售看板。[189 行](../src/accuratejob/checks/relations.py#L189) 允许取 track 后任一词干。须保留实际度量对象，如费用或出勤。保住 T04–09、T27–28。 |
| 继承 C13–14、C19–20 | 原资料不变，“I wrote SQL using KPI reports.” 把目的写成手段。草稿不写 join，[246–265 行](../src/accuratejob/checks/relations.py#L246-L265) 就不查该关系。C32 明确用读数和天气表生成报告，应保留。 |

无依据编辑应达到 0000 且 own=1。仅验证另一句真话仍在文件中无法证明错误编辑被删掉。

## P0 · 加拿大地点

**Greenhouse 原例关闭，另有继承漏例。** 用 [test_aj227.py 的职位](../tests/test_aj227.py#L188-L201)、FakeHttp、单板 Acme 注册表，执行 `test_aj207_sites.saved(reg, ats.Fetcher(net, title_ok=lambda t: True, locations_any=PLACES), tmp_path)`。下表为经过实际采集、临时落盘的原始行数/最终数。

| 标签和办公室 | 父版 → head |
|---|---|
| Canada - Multiple Locations 配 HQ，Toronto, ON (Multiple Locations) 配 Boston, MA，Remote - Multiple Locations 配 HQ | 分别从 empty 0/0 到 ok 1/1，保留标签和办公室。 |
| Multiple Locations 配 Boston、Toronto 双向换序，或只配 Boston | 两版双向均 1/1，仅 Boston 均 0/0。 |
| Hybrid / On-site 配 Toronto, ON, Canada | **两版均 empty 0/0**。Hybrid or On-site 相同。单写 Hybrid 则 1/1。[ats.py 709–715](../src/accuratejob/ats.py#L709-L715) 在组合办公模式下不读取办公室。建议先判断标签是否给出地点，同时保住明确只在 Boston 的负例。 |

**Phenom 原例关闭。** `test_aj207_sites.phenom(listed, ld([("Calgary","AB","Canada")]))` 中，仅写 Calgary 仍保留。Calgary, AB 与 Calgary, Alberta 从零条变为两次请求、一条完整地址。只搜 canada 也通过。默认下 Calgary, TX, US 仍排除。正数但只有 jobId=XYZ 的列表报 Unreadable，真实零条返回空列表。

## P1 · 硬门槛与误删真话

- **新增 X31、X33** 从 drop（5，–）到 keep（–，–）。“You must have at least 5 years of experience to qualify for this role and receive a signing bonus.” [filters.py 212–222](../src/accuratejob/filters.py#L212-L222) 先认定薪酬条件，漏看明确任职条件。对照 X30、X32。
- **新增 X35–36** 从 drop（6，–）到 note（–，6）。最低六年后接 “We welcome new graduates to apply via our careers page for internships only.” 去掉渠道只剩 for internships，[149 行](../src/accuratejob/filters.py#L149) 仍要求名词前有修饰语。X38 的 for summer internships 正确淘汰。X40、X48 为继承问题，含把 program management 当作属于该项目。
- **新增 X41–43** 同样由 drop 变 note。“Applicants with a degree need not meet the minimum age requirement.” [466–469 行](../src/accuratejob/filters.py#L466-L469) 看到 minimum 就命中，未分辨后面的年龄、GPA 或打字速度。要确认豁免的是经验门槛。
- **AJ-235 真话已恢复。** T04–06 销售看板、流失报告和每周流失报告均 0000 → 1111。20 条正例保住 17 条。**新增误删 T13–14、T22** 使用 T11 的来源，仅对调两个输入或去掉 monthly 就从 1111 到 0000。T22 只加 I 并改首字母大小写，也从 1111 到 0001，原答本身已有该句。[relations.py 246–265](../src/accuratejob/checks/relations.py#L246-L265) 从产出词干减掉输入词干，report 随之消失。T13、T14 均 mismatch=object。应连同修饰词比较输入输出，拦住 T10–12，放行 T13–14、T22。

## P1 · 采集、归属与摘要

| AJ-235 条目 | 独立证据和剩余风险 |
|---|---|
| 雇主 | Workday 两次请求，保留 Danaher 并提示 Beckman Coulter Diagnostics / Cytiva Sweden AB。Lever 的 Join WEBTOON as 和 At WEBTOON, the Data Analyst 两例均一次请求并提示，信内仍写 Wattpad。沿用[该夹具](../tests/test_aj227.py#L263-L276)，只把 descriptionPlain 改为 “You will join WEBTOON as a Data Analyst. You analyze data with SQL.” 或 “WEBTOON is looking to hire a Data Analyst. You analyze data with SQL.”，两版均写 role at Wattpad 且无雇主提示。[employer.py 78–107](../src/accuratejob/employer.py#L78-L107) 漏小写 join 和 looking to hire。应提示确认或改用中性措辞。 |
| Eightfold | 用 `eightfold({1: GOOD, 2: GOOD, 3: GOOD})` 改 positions[1] 后调用 saved。无 ID、布尔 True 或 locations=[None] 均三次请求，partial 2/2，保住 1、3。None 旁有 Toronto 则 ok 3/3。**继承** postedTs=10**25 两版均三次请求、error 0/0。[ats.py 420–424](../src/accuratejob/ats.py#L420-L424) 未接住 OverflowError。日期越界也应保住其他岗位。 |
| 加州 | 原九条 feed 通过。Ontario, CA, 91761 默认排除，自定义 ["Ontario, CA"] 恢复命中。Regina 和 London, Ontario 保留。 |
| 限流 | 用 [Clock、Transport](../tests/test_aj207_sites.py)，首次 429 后回 {}，墙钟 now + .75。600 秒在 0/600 请求，GMT 截止 300 在 0/300 请求。601 秒时同客户端在 t=2 跳过，新客户端等到 601。3600 秒时 t=1 新建 Http 未请求。三个 Python 进程共用等待文件，在 0/1/3600 分别发 1/0/1 次。**部分关闭**。在收到 429 前先用同一空文件创建 A、B，A 在 0 收到 3600 秒等待，B 在 1 仍请求。[ats.py 211–273](../src/accuratejob/ats.py#L211-L273) 只在构造时加载，应发出前复核。模拟 604802 秒也会因七天上限重启后在 t=1 提前请求。 |
| 同名板 | 新路径 `directory.merge([test_aj227.row(name,url)], path, dry_run=True)` 拒绝 AJ-235 三种变体，包括英文、连续中文括号。Solace（医疗导航）、Ritual（加密 AI）放行。两版仍允许 **Super.com—Canada**、**Super.com/Canada** 搭 https://boards.greenhouse.io/super 和 **Solace/Canadian software** 搭 https://jobs.ashbyhq.com/solace，均 (added, ready) = (1, True)。[directory.py 193–205](../src/accuratejob/directory.py#L193-L205) 要求分隔符前有空格。对照 Super.com – Canada 为 (0, False)。同名歧义仍应要求已登记身份。 |
| SmartRecruiters | 名录导入 Example 仍为 (0, False)，手动配置仍可注册，随包零家。平台禁采和同名误导入分开核实。 |
| 失败数 | 已关。逐一核 _unread 的 0 至 1502 全部分子，零时无提示，151 起强调。下文是完整模拟运行。 |

## P2 · 名录与证据边界

- **1,502 家不变。** 用 directory.read_rows 读取 `git show 0b4c90a:company-directory.csv` 和 docs/directory-sites.csv，以 approved=directory.load() 合并到不存在的 JSON 路径。两版均为 1,710 + 26 − 234 条排除 = **1,502**，大 186、中 489、小 827。ready 为真，差异 0，与 companies.json 逐字节相同（Git blob f30f4546bb74cc5af1964bd2308ba7e115cff36b）。BoardRegistry([], directory.load()) 有 1,502 个键，注册问题 0。这里只核成员口径。
- 用 samples/demo_settings.yaml，临时 DB 和输出，开名录、单线程、关队列在线检查。模拟 Fetcher.fetch 前 84 次抛 ValueError，第 85 次返回一条 Toronto Data Analyst，Found.missed 附一处错误，余下空。执行 `pipeline.run(settings, offline=True, tailor=False)`，得到 **84 失败 + 1 部分成功（AppFolio）+ 1,417 空**。manifest 和 discovery_notice 都有 84/1502，并单列部分成功。
- “1 companies” 仍在。12 家部分成功时显示总数 12、前十家和省略号。中英文更新日志第 76 行均说明。30,000,000 字节 JSON 字符串读出 29,999,998 个内容字符，多一字节明确报 30 MB 错误。未实扫全部站点、未测逐站耗时和字节、未调云模型或验证下载包。交接所述 1,887 条真实正文仍是作者证据。

## 复跑和交接

同一 Python 环境安装项目 dev、ui、cloud 依赖。REVIEW 指向本报告所在目录的绝对路径。分别在两版源码根目录执行，优先使用各自的 src、tests。前两条比对记录的判断、年限、四位结果和原答标志，实测均零差异。target 对照期望，本版应非零退出，报告 **43 个不符编号**（24 条过滤 + 16 条无依据漏出 + 3 条真话误删），另列八条 inspect。

```sh
# c74e503
PYTHONPATH=src:tests python "$REVIEW/aj249_replay.py" c74e503
# 00333bb
PYTHONPATH=src:tests python "$REVIEW/aj249_replay.py" 00333bb
PYTHONPATH=src:tests python "$REVIEW/aj249_replay.py" target
```

C 组沿用 Northwind，C06 按原复核改为 my churn。T 组只替换资料的第二条经历，并在原答 OWN 前加该来源的第一人称句，草稿只改新增的句子。过滤解码字面反斜杠 n 后调用 test_eligibility.look 和 experience。输出均在临时目录。

**给 Iris 和 Claude 的自总结。** 我核了远端、对照两版、提取真实文件、模拟采集和时钟、重建名录。建议退回，先修 T25、T11/T13、X3 和 Greenhouse 组合办公模式。最薄弱处是线上代表性。定向用例、模拟模型和 HTTP 能定位错误，无法推断发生比例。下一 SHA 应复跑两张表、全量测试和 CI。只交付复核材料，未动 PR #3，未合并、打标签或发布。G13 搁置，B1 不变。
