# AJ-227 · 独立复核 PR #3 的 9057a94

[English](aj227-spec.md) · [PR #3](https://github.com/NotMyFault8/AccurateJob/pull/3) · [AJ-200 和 AJ-207](https://github.com/NotMyFault8/AccurateJob/blob/c892cc9/docs/aj200-spec.zh-CN.md) · [AJ-212](https://github.com/NotMyFault8/AccurateJob/blob/ebd9b64/docs/aj212-spec.zh-CN.md) · [66 条双版本对照](AJ-227-filters.csv)

**建议退回修改，暂缓合并和发布。** 36ec062 能保留的四条优先条件在新版变成硬门槛。五句无依据的个人经历进入求职信三种文件和改写后的问答。另有两种地点写法会让加拿大职位在评分前消失。名录可重建，随包 1,502 家与作者一次读通 1,418 家要分开说。

## 证据与范围

- 已抓取 `refs/pull/3/head` 并对照 GitHub 元数据，均指向 `9057a94864a02dd1733ddb94d7aed8949c4e8bf4`。[36ec062 到本次 head](https://github.com/NotMyFault8/AccurateJob/compare/36ec062...9057a94) 改动 32 个文件。[fd118d0](https://github.com/NotMyFault8/AccurateJob/commit/fd118d0755da8b5cac68171bdc95ff401b35bab8) 之后只改两份更新日志和交接。下文行号以本次 head 为准，程序路径默认从 `src/accuratejob` 起算。
- 独立检出，macOS、Python 3.12.16，PYTHONPATH 优先使用目标快照的 `src:tests`。允许回环服务并补齐测试依赖后，`python -m pytest -q -rs` **3,840 通过、3 跳过**，跳过项为可选 DSPy 的 tuning 两项和 voice 一项。Ruff 和 `git diff --check dc76946..HEAD` 通过。[交接过滤专项](handoff.md#L120) 1,230 通过。AJ-207、career_sites、directory、download_page 另跑 285 通过。各批有重叠。
- 全量含 AJ-200 过滤 147、事实 23、应用 53、AJ-207 网站 104、AJ-212 158。独立比对两份历史 CSV 和测试内嵌文本，保留换行重放。静默通过、提示、淘汰依次为 AJ-200 的 35/32/14 和 AJ-212 的 9/20/8。118 条决定都符合修复测试。**关闭**限本次验收范围。**部分**指原例通过，另有同类反例。AJ-212 对原问题沿用 AJ-200 编号。
- 9057a94 的 [Ubuntu 和 macOS 测试](https://github.com/NotMyFault8/AccurateJob/actions/runs/51866745106)、[macOS 应用构建](https://github.com/NotMyFault8/AccurateJob/actions/runs/51866745103) 均已通过。fd118d0 的[双平台测试](https://github.com/NotMyFault8/AccurateJob/actions/runs/51864209134)通过，[应用任务](https://github.com/NotMyFault8/AccurateJob/actions/runs/51864209131)取消，未列出执行步骤。

**按原编号汇总**　AJ-200 十二项关闭 4 项、部分 8 项。AJ-207 十三项关闭 7 项、部分 6 项。AJ-212 复查的十项中 P1-4、P2-2 本次关闭，其余八项仍部分通过，另列的 A 部分、B 关闭。新增反例不重复计入原项。

## P0 · 漏掉职位和交付无依据经历

### AJ-200 与 AJ-212 过滤复核

用 `tests/test_eligibility.py:17–23` 的多伦多分析师，加拿大公民、学士、上限三年。按[对照表](AJ-227-filters.csv)逐句调用 `look(s)[1]`、`experience(s)`（必需年数、存疑年数）。反斜线 n 表示换行。keep 静默通过，note 提示复核，drop 淘汰。刻意选择的 66 条中有 **13 条误淘汰，其中 4 条新增**，另有 **6 条漏判硬门槛，其中 1 条新增**。不能据此推算线上比例。

| 项目和状态 | 已通过的历史证据 | 本次复现与验收 |
|---|---|---|
| P0-1 部分 · filters.py 167–206、483–487 | AJ-200 54、60、79 和 AJ-212 1–5 能区分数据、薪资、工龄。 | #3 “You must analyze 10 years of customer data and demonstrate two years of experience.” 按十年淘汰。#2 把 two 改为 2 就提示 (2, None)。前瞻也要在文字数字前断开。#10 单纯薪资上浮不能淘汰，明确分析经验仍须执行。 |
| P0-2 部分 · 315–374、515–525 | AJ-200 49–51、53、67、81 和 AJ-212 6–12 覆盖省略 years 和只豁免学历。新 #20–21 跨行正确。 | #16 “Minimum 6 years of experience. We waive this requirement for degree holders.” 按六年淘汰，#17–18 同样。主动豁免和 exempt 应回指经验要求，提示 (None, 6)。AJ-212 12 继续淘汰。 |
| P0-3 部分 · 329–348、470–485、499–526 | AJ-200 8、25、31 和 AJ-212 13–22 已含零年和最后一级。 | #27 “Analyst I: 1–2 yrs. Analyst II: 6+ years of experience required.” 淘汰 (6, None)。缩写句点遇大写级别标签丢了一级。应同 #28 的 years 写法，提示 (1, 6)。两个高级下限仍生效。 |
| P0-4 部分 · 208–264、492–498 | AJ-200 16、19、63 和 AJ-212 23–28 通过。 | #32 “5+ years of experience (preferred, but not required for consideration).” 和 #35 按五年淘汰。否定应修饰工龄。仅偏好银行业和 “not optional” 的硬要求继续生效。 |
| **新增 P0，关联 P1-2** · 222–251 | #65–66 正确淘汰。 | #59、60、62、63 都从 **keep 变为 drop (5, None)**。#62 “At least 5 years of experience with SQL is preferred but not required.” 在 with 处分割后，SQL 被当作独立加分项，at least 变成硬下限。整个经验短语应可选，#66 单独写明的硬门槛仍须执行。 |
| AJ-212-A 部分 · 143–165、524 | AJ-212 29–30 和 #38–40 已识别本职位。 | #41 “Minimum 6 years of experience. We welcome new graduates to our internship program. This role is part of that program.” 按六年淘汰。相邻句明确包含本职位时提示，#45 明确排除时淘汰。 |
| AJ-212-B **Workday 原例关闭** · ats.py 506–514、730–740 | tests/test_aj212.py 字段变体和单条不可读测试。 | 两条职位，组织字段为字符串、列表、混合、空值或 null，三次请求保留两条。单条详情读不了时保留其余。Eightfold 的列表问题另列。 |

### AJ-200 P0-5 与 AJ-212 · 部分，G15 继续打开

天气汇报、给产品团队写报告、AJ-212 四种组合、不规则动词 read 和两个真实动作已通过 [AJ-200 事实测试](../tests/test_aj200_facts.py#L15-L65)和 [AJ-212 测试](../tests/test_aj212.py#L124-L190)。虚构 Northwind 证据只有 **超过 80 万条传感器读数**、天气表、每周 KPI 报告，以及向产品团队汇报**流失分析**。检查模型同意时，下列五句在两版都能交付。

| 模型句子 | 没有依据的变化 |
|---|---|
| I wrote weekly KPI reports on 800K+ sensors. | 把读数数量变成设备数量。 |
| I joined 800K+ sensor readings weekly. | 把报告周期移到每周处理量上。 |
| I wrote SQL to join sensor reports with KPI tables. | 名词和修饰语重新配对。 |
| I wrote SQL to join weather tables with KPI reports. | 产出被改写成输入。 |
| I joined sensor readings with weather tables and presented my findings to the product team. | “my findings” 把汇报归到了前面的表关联操作。 |

**复现** 每个句子和检查模型组合用新临时目录。使用 [letter、answer、OWN、TRUE](../tests/test_invented_experience.py#L15-L54) 和 tests/test_aj212.py 的辅助函数。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from test_aj212 import CHECKERS, checked_by
from test_invented_experience import letter, answer, JOB, OWN, TRUE
from test_aj200_facts import delivered, ApplicationPackage, FilterResult, MatchReport, write_package

def reproduce(s):
    for kind in CHECKERS:
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            out = letter(p, s, llm=checked_by(kind, s))
            assert all(s in text and TRUE in text for text in delivered(p, out))
    with TemporaryDirectory() as tmp:
        a = answer(Path(tmp), OWN.replace(OWN.split(". ")[0] + ".", s))
        pkg = ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[a])
        folder = write_package(pkg, Path(tmp) / "qa")
        assert s in " ".join((folder / "answers.md").read_text().split())

reproduce("I wrote weekly KPI reports on 800K+ sensors.")
```

这些断言复现当前错误。新版 **15/15** 组都能从 Markdown、拼接后的 DOCX 段落和 PDF 文本读到目标句，真实对照也在。全部为 exact/PASS。同意和明确反对均交付 VERIFIED_DRAFT，核验完成。无回答时交付 EXTRACTIVE，核验未完成，错句仍在。同意型替身下，五条问答均以 VERIFIED_DRAFT 写入 answers.md。在 36ec062 用 `letter(p, s)` 和 AJ-200 辅助函数复现。属于模拟条件下的遗留问题。没有调用真实模型或提交申请。

[relations.py 109–130、175–177](../src/accuratejob/checks/relations.py#L109-L130) 接受计数名词的词集子集，去掉尾部频率词。[grounding.py 137–150、325–373](../src/accuratejob/checks/grounding.py#L325-L373) 可能把词序重组当作 exact，漏掉所有格指代。[sentence_verifier.py 128–155](../src/accuratejob/checks/sentence_verifier.py#L128-L155) 保留已有 PASS，finalize.py 37–40 允许交付。验收时核对计数对象、时间单位、输入输出和指代。删句后复核依赖，或退回原答案。三种检查模式下反向断言五个反例，保留 TRUE、两个真实动作和用户原文，重跑 G16、G20 并读回文件。

### AJ-207 P0 · 采集

使用 [test_aj207_sites.py](../tests/test_aj207_sites.py) 的辅助函数、默认 PLACES、模拟传输和临时 BronzeRun。下表沿用 AJ-207 编号。

| 项目 | 证据、结果与验收 |
|---|---|
| P0-1 关闭 · ats.py 981–1099 | 测试 36–72，1、3、12 路乱序，八个失败和一个晚到的成功。九批按序保存，保留一条职位。真正断网时提前结束，无工作线程残留。 |
| P0-2 **部分** · career_sites.py 78–84、189–204 | 测试 74–109 中模糊地点、异地远程和请求上限通过。新增 `phenom("Calgary", ld([("Calgary","AB","Canada")]))` 读两页后返回零条。取消筛选后只剩 Calgary。按城市去重时丢了更完整的地址。应保留 Canada 并返回一条，与 Multiple Locations 对照一致。 |
| P0-3 关闭 · career_sites.py 266–298 | 测试 113–129 覆盖 Toronto 和 Boston 两种顺序、重复字段和拆分地址，两个城市都保留。 |
| P0-4 公开范围内关闭 · ats.py 150–168、215–246、530–557 | 测试 138–207 覆盖跨主机链接、转向、拒绝与空板、公开接口例外。禁止读取的目标正文请求为零。 |
| **新增 P0 · Greenhouse** · ats.py 602–618、909–915 | FakeHttp 返回一条 Data Analyst，id 1、有效 absolute_url、SQL 正文、location.name 为 Multiple Locations、offices 两个 name 为 Boston, MA 和 Toronto, ON, Canada。Fetcher 和 saved 均传 PLACES。结果 empty，原始和最终均零条。仅清空 location.name 就得到 ok，各一条。原因是 `loc or offices` 丢了真实办公室。合并可信地点，两种排列均保留 Toronto，仅 Boston 时排除。 |

## P1 · 硬门槛、设置与采集质量

| AJ-200 / AJ-212 | 证据与下一轮验收 |
|---|---|
| P1-1 部分 · filters.py 143–165 | AJ-200 33、35、72 和 AJ-212 31–32 正确淘汰。#42–44 的邮件名单等邀请仍放松工龄。#45 “excluding this opening” 从 drop 变 note。要求有肯定指向本职位的证据，四条都应淘汰。 |
| P1-2 部分 · filters.py 222–264 | AJ-200 36、70–71 和 AJ-212 33–37 通过。#52–53 “Required: 5 years of experience and preferably a degree.” 或 “… and an extra bonus for SQL.” 静默通过。两句均应淘汰，同时避免 #62 回归。 |
| P1-3 关闭 · ui/api.py 215–237 | test_aj200_app.py 21–34，auto，损坏的风格 YAML，POST cloud-model/use 选择 OpenAI 返回 400，字节不变、无新备份，仍为 Anthropic。修好风格后重试返回 200，选中 OpenAI，恰好多一份备份。 |
| P1-4 原例关闭 · config.py 162–200 | App 关闭探测。映射位置写字符串、云端 backend 写 [] 或 {} 均在写入前拒绝。另用回环服务 POST /api/config，backend 为 [] 时返回 400，文件和备份均不变。qwen3、本地 qwen3:8b、null backend 各保存一次，overview、system、architecture、cloud-model、local-model、ats 均可读回 200。 |
| P1-5 部分 · employer.py 53–106、ats.py 530–532、621–637 | 原 Beckman 一致、冲突和机会平等声明对照通过。test_aj200_app.workday 传 “Cytiva Sweden AB” 和 “At Beckman Coulter Diagnostics we analyze data. We are part of Danaher.”，静默选 Danaher，无 employer_unsure。识别依赖标点和集团名。另在 [Wattpad 板](https://jobs.lever.co/wattpad/)可见 [WEBTOON 职位](https://jobs.lever.co/wattpad/0757df26-6e2a-4669-b295-c60021eb5f2c)。用模拟 Lever wattpad 职位，text 为 Data Analyst，地点 Toronto，descriptionPlain 为 “At WEBTOON, you analyze data with SQL.”，letter_for 写入 “role at Wattpad”，无雇主提醒。冲突时应询问或用中性开头，保留板主和每板、每条详情各一次请求。 |

| AJ-207 | 证据与下一轮验收 |
|---|---|
| P1-1 部分 · career_sites.py 301–332 | 测试 214–268 保留 404 前后两条有效详情，缺正文不占名额。用 `eightfold({1:GOOD,2:GOOD,3:GOOD})`，把搜索响应的 positions[1] 改为 {}。saved 得 −1/error，原始和最终均零条，只请求一次。列表逐项验证 ID，保留 1、3 并标 partial。 |
| P1-2 部分 · career_sites.py 54–68、ats.py 909–915 | 测试 272–298 修好 San Diego 并保留 Regina。照测试 285 行替换 FEED 两处地点为 “Ontario, CA, 91761”。原文保留，但默认 ontario 仍让加州进入加拿大结果。“Los Angeles, Los Angeles County, CA” 又会被改成 Canada。按完整地址和邮编判断，两例都不能命中加拿大。 |
| P1-3 部分 · career_sites.py 174–218 | 测试 300–339 能拒绝四种未知响应，保留真正零条和 SAP JSON-LD。Phenom `results([{"title":"Data Analyst","location":"Toronto","jobId":"XYZ"}],1)` 缺 jobSeqNo。搜索一次，静默返回空。总数为正但无可用 ID 应报告不可读或部分成功。 |
| P1-4 关闭 · ats.py 998–1036 | 测试 344–377，提前取消零请求，中途取消保留已完成批次、停止分派，无 boards 线程残留。 |
| P1-5 部分 · ats.py 189–236、274–284 | 测试 381–446 覆盖间隔 45、最后一次 Retry-After 120 等到第 360 秒、共享预检和取消。用 Transport 和 Clock，Greenhouse 首次 429，Retry-After 600，第二次返回 {}。日志说等 600，实发时刻为 0 和 300。应等满或延期并提示。 |
| P1-6 关闭 · directory.py 215–264 | 测试 449–468 及下文两份输入独立重建通过。缺一条必需来源时批准检查失败。 |
| P1-7 关闭 · ats.py Board.from_cfg、918–936 | 测试 471–489 拒绝猜测 co.uk，显式租户保留两家，同来源冲突有提示。 |

### 1,502 家增量另发现的 P1

1. **同名与禁采板可能重新导入。** directory.py 39、95、179–212、233–242。目标临时文件不存在，调用 `directory.merge([row], path, dry_run=True)`，取 verified、small、careers_url 为 `https://boards.greenhouse.io/super`。Super.com 被拒绝，“Super.com（加拿大）”却新增一条且 ready 为真。“Solace（加拿大软件）”配 ashby:solace 也通过。排除查原名，批准比较却用去注释后的名字。应要求明确的身份对应证据，保留医疗导航 Solace。另用虚构 Example 和 `https://jobs.smartrecruiters.com/Example` 也新增一条。_CLOSED 九对不能约束 [D8](handoff.md#L97) 要求的后续名录。名录导入应排除整个平台，保持单独的用户自配政策。当前包中此平台为零。
2. **摘要可能漏报全部 84 家失败。** discovery.py 82–103、pipeline.py 103–129、ui/static/app.js 220。构造 `reg = BoardRegistry([], directory.load())`，调用 `_unread(reg, {k: -1 if i < n else 0 for i,k in enumerate(reg.boards)})`。75、84、150 都返回 []，151 才报数。日志和批次覆盖记录仍有单条状态。应在有失败时展示失败数和总数，区分部分成功和空板，10% 仅控制警示程度。[更新日志 74 行](../CHANGELOG.zh-CN.md#L74)承诺每次都说明。

## 名录对账与 P2 证据

- 用 `git show 0b4c90a:company-directory.csv` 导出[上游清单](https://github.com/NotMyFault8/AccurateJob/blob/0b4c90a/company-directory.csv)，用 directory.read_rows 读取它和 [directory-sites.csv](directory-sites.csv) 后拼接。仅用两份 CSV 作为候选，批准集 `approved=directory.load()`，合并至不存在的文件。1,710 + 26 − 234 = **1,502**。ready 为真，差异 0，与 companies.json 逐字节相同，SHA-256 为 `5ac5139244a43c652339e1d86f9f53445b104cf42287ef83599850238368a4fb`。重建文件和随包文件再试均新增 0。BoardRegistry 有 1,502 个板键，问题 0。b8c90e8 原有 409 条逐项不变。大中小各增 46、372、675，合计 **大 186、中 489、小 827**。规模为上游估计。
- Greenhouse 711、Ashby 402、Lever 178、Workday 125、Workable 39、BambooHR 21、SuccessFactors 16、Phenom 5、Avature 3、Eightfold 2。忽略大小写共 1,496 个名字。Disco、Extend、Flex、Nooks、Orchard、Radar 各有 Ashby 和 Greenhouse 两个板键。抽查 [Greenhouse 的 Nooks](https://job-boards.greenhouse.io/nooks) 和 [Ashby 的 Nooks 销售平台](https://jobs.ashbyhq.com/nooks/31d0c938-c681-4d2d-89a2-90fc946ed8f9/)。已核独立板，未逐家认证法律主体。
- 1,480 条直链扣除 Super.com、dbt Labs 与 Fivetran 共板、Beckman Coulter 与 Danaher 共板、Tim Hortons 与 RBI 混板。另 230 条包括待验证的 MEC、Bolt 和 228 条“其他”。其中 15 条备注 robots 限制（九家 SmartRecruiters，六家 Workday 含 eBay），26 条由补表恢复，187 条仍不支持。因此**实际未收录 208 家**，拒绝输入 234 行。导入器将 228 条全部归为不支持，robots 分类来自上游备注。原表和随包链接被判为招聘网站的均为零。Zocks 和 Trellis 使用美区 Lever。交接 370–371 的历史 58 家 Workday 和 17 家 BambooHR 在展开 Ontario Teachers’ 和 Memorial Sloan Kettering 全名后都能对上，仅说明仍在名录。
- **P2 · 测量证据与表述。** [交接 136–158](handoff.md#L136-L158)、[英文](../CHANGELOG.md#L72-L75)和[中文](../CHANGELOG.zh-CN.md#L72-L75)已知限制数字一致。作者一次运行 3,358 秒（56 分钟）、2,616 次请求，读通 1,418/1,502（94.4%）。未读 84 家 = 58 + 17 家网络受阻、7 家 Workable 429、两家 Greenhouse 超限（Anduril Industries、SpaceX）。读通可能含空板或部分成功。未见随提交的逐板记录可核耗时、响应字节和各状态，本次没有重抓全网。ats.py 253–287 以超过 30,000,000 字节的模拟 JSON 验证，截断后报 JSONDecodeError。应明确提示超限，附同版匿名配置、状态、重试时刻、字节数，并注明先前约 1,300 次 Greenhouse 请求。
- **AJ-207 P2-2 部分。** config/settings.yaml 11–13 默认 12 路、间隔 1.5 秒。_minutes 返回 24 分钟，仅为估算。模拟 429、429、成功、成功，Retry-After 20，发出时刻为 0/20/60/66，证实放慢至间隔 6 秒。test_career_sites.py 403–413 验证同时三次 hold 只从 1.5 升到 3，下一轮升至 6。ats.py 963–969 的 _lane 在常规 crawl 中串行读 Greenhouse，直接调用 hold 的测试无法证明实测中存在同时在途的 Greenhouse 请求。交接 99 行仍写 5–10 分钟，152 行说核过 601 家，实际**新增 602 家**（109 → 711），需对账。收窄更新日志 20 行开箱可读和 35 行事实保证的措辞。保留旧 410 家与单独重跑 Workable 的数据边界。
- **AJ-207 P2-1 关闭。** 更新日志 73 行和 test_aj207_sites.py 492–496 说明根路径拒绝时即使子页允许仍不读。**AJ-200 P2-1 关闭。** test_ending 70、test_app_ends 2 通过，包含存活保留重试和退出清除。**AJ-200/AJ-212 P2-2 关闭。** 交接 36、62、78、235、506–513 指向 AJ-097 原回执，标明 AJ-126 是历史原文，旧 CI 仅限对应 SHA。

## 发布门禁与给 Iris、Claude 的自总结

| 门禁 | 证据与边界 |
|---|---|
| 下载与隐私 | 两种语言的 README 99、CHANGELOG 20、发布说明 7、下载页 36 和 PR 正文均为 1502。test_download_page 11、test_docs 15 通过。两页实际 Mac 命令都能通过模拟包并识别篡改。仅加载本地资源，两张队列截图均为 Alex Demo，六张 JPEG 无 EXIF 和注释。scripts/build_app.py 124–129 列举示例和演示文件。此快照未跟踪个人 YAML、.env 或 output。未核正式 zip 和 SHA256SUMS。发布前须核最终两文件及下载后的首次打开与退出。 |
| 个人信息 | test_privacy 18、settings_files 322、reused_letters 141、signature 29、no_cloud 87、local_only 24、release_gate 19 通过。虚构标记与替身范围内未见意外外发。用户选定云端后，写作输入可能含自己写入正文的名字，README 124、166、287 已说明相关边界。G13 继续搁置。 |
| 模型和来源 | model_profiles.py 61–88 和 test_model_default 22 证实内置 offline 已删，旧名映射到 local，自定义同名档仍只在本地。风格统计保留 --offline。README 132–162 说明 Ollama 和 qwen3:8b，可自选其他本地模型且不保证质量。下载页 73–75 和发布说明 34 说明推荐、自选、Claude 或 OpenAI 自备 API key、订阅不能代替。**P2** 建议短页也写明 Ollama 和准确标签。test_job_sites 32、off_switches 16、where_links_lead 78 通过，含直链、转向、旧设置、历史重放，LinkedIn、Indeed 零请求。 |

**自总结。** 本轮做了双版本对照、独立重建、成品读回和模拟失败核对。先固定 #62、五句无依据经历和两个加拿大漏收，再处理 P1。修复后同一提交重跑历史与新样例、全量和三项 CI。交接保留到最后删除门禁。未用真实模型或个人申请，未索取 G13 的 key，未改评分、合并、打标签或发布。B1 未定，31 项基线测试通过。本分支仅交付复核文档和样例数据。
