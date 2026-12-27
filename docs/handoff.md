# AccurateJob 交接摘要（2026-12-27，AJ-312）

给接手的新会话看。合并 PR #3 之前删除本文件。

## 接手速览（AJ-312）
- **下一步**：最后一轮大修已完成，等项目负责人决定是否开始发布。AJ-295（`codex/aj295-spec`，`dfdfbdc`）的 P0、P1 已逐项修好，见“AJ-312”。基准集已冻结，不再加新角度。复核范围 `git diff 0966537..HEAD -- src tests`。
- **发布**：步骤在 `docs/release-checklist.md`，没有执行任何一步。
- **上一批（AJ-291）**：AJ-289 的二改，`0966537` 三项 CI 全绿；AJ-295 复核：原 P0、P1 全部关闭，相邻用例退回。
- **排队中，不要动手**：打分模型（AJ-282、AJ-293，`codex/scoring-model-spec`）。规格定版、Iris 正式派单之前，不改 `matching`、`skill_evidence`、`routing` 的打分逻辑。名录冻结在 1502 家。
- **上一批（AJ-278）**：AJ-258 的二改，`79bba33` 的 Linux 和 macOS 测试全绿，macOS app 三次都没排到机器；AJ-289 复核：原 P0、P1 全部关闭，扩展用例退回。
- **上一批（AJ-255）**：AJ-249 的二改，`67d3491` 三项 CI 全绿；AJ-258 复核：43 条原例全部关闭，新例子退回。
- **上一批（AJ-243）**：AJ-235 的二改，`00333bb` 三项 CI 全绿；AJ-249 复核：原例全部关闭，扩展用例退回。
- **CI**：最新提交的编号和结果只写在 PR 说明 “For the reviewer”。
- **上一批（AJ-228）**：Codex 在 AJ-227（`codex/aj227-spec`，`2b85bf7`）独立复核 `9057a94`，P0、P1 已逐项二改，P2 改了文字或写进已知限制，见“AJ-228”。Codex 已在 AJ-235 复核，退回修复。
- **上一批（AJ-220）**：按项目负责人的决定导入上游名录 `0b4c90a`，409 → **1502 家**（大 186、中 489、小 827），见“AJ-220”。
- **上一批（AJ-215）**：Codex 在 AJ-212（`codex/aj212-spec`，`ebd9b64`）复核 `36ec062`，AJ-200 十二项里 2 项关闭、10 项只算部分关闭，另有 2 项新的 P0。12 项都已二改，结果在“AJ-215”。同时撤下 Bolt，名录 410 → 409 家。
- **上一批（AJ-211）**：同一份规格的 AJ-207 增量节（`c892cc9`）：P0 四项、P1 七项修完，P2 两项写进已知限制，见“AJ-211”。
- **AJ-208**：按 Codex 的 AJ-200 完整复核（`codex/aj200-spec`，`a1f7652`）逐项二改，P0 五项、P1 五项、P2 两项都已处理，结果在下面“AJ-208”；AJ-212 的复核意见见“AJ-215”。
- **更早（AJ-201、AJ-203）**：新增四个平台的解析器（SAP SuccessFactors、Phenom、Avature、Eightfold），导入 26 家，名录 384 → 410 家；多家公司同时读取，整份名录从约 45 分钟降到约 6 分钟；读公司网站前先查 robots.txt。Oracle 和 iCIMS 还没做，原因和要放行的主机都在下面“AJ-201”。
- **更早（AJ-180）**：名录更新到 `3484781`，再按项目负责人的决定撤下 SmartRecruiters 的 9 家（397 → 393 → 384 家；撤下的 14 家都是 robots.txt 不许访问）；修了一批会误淘汰职位的写法（`6b21fe8`）；从新克隆用虚构人物和真实 Qwen3 8B 又走了一遍；发布步骤演练过，没有发布。结果都在下面“AJ-180”。
- **接着做**：
  1. 看 PR 说明 “For the reviewer” 里最新提交的三项 CI。真失败才修；Mac 因没有机器被取消（0 个步骤）时，隔一段时间重跑。
  2. `git ls-remote --heads origin 'codex/*' 'copilot/*'`。名录有新提交就先比 `company-directory.csv`：用 `directory.merge(rows, approved=现有 + 新增, dry_run=True)`；同名公司看 `_NAMESAKES`，共用招聘板看 `_SHARED`，robots.txt 不许访问的看 `_CLOSED`，证明不了属于这家公司的看 `_UNPROVEN`，混有其他品牌职位的看 `_MIXED`。合并只会新增：改过或撤下的链接要先从 `companies.json` 里拿掉。写入后同步公开数字：两份 README、CHANGELOG、`docs/release-notes`、`docs/download`、PR 说明、`tests/test_directory.py`。
  3. Codex 有新分支就读规格全文逐条修，入口是下面的“给 Codex 的复核包”。
- **等别人**：见“发布决策清单”。
- **改过滤规则时**：跑复核包里的“过滤回归”，再跑全量。原则是能读成两种意思的只提示，不淘汰。

## 先看这里
**现状**：分支 `claude/quirky-planck-mnqf2g`，PR #3 开着，没有合并、标签或发布。各提交的 CI 看 PR；全绿记录见下面的 CI 终局记录
**规矩**：全量测试 → 推 PR #3 → 核三项 CI；不合并、不打 tag、不发布；G13 搁置，不索取真实 key；评分公式的改动由项目负责人决定。推送会取消还在排队的检查，攒好一批再推。先读 `AGENTS.md`。

| 派单 | 状态 | 证据 |
|---|---|---|
| AJ-088（AJ-082 规格） | 修完，Codex 在 `4e35c72` 上复核 14/14 通过 | 下面“AJ-088”表 |
| AJ-089（十九项证据、清单、README） | 完成 | 下面“AJ-089”表，18 项关闭，#18（删除本文件）留到合并前 |
| AJ-092 名录 | 完成，无差异 | 当时最新是 `c79c01e`：556 行，确信 298、待验证 258；确信里平台可读 247，去掉 Magna（链接不是招聘板）和 5 家同名公司（Fable、Lightspeed、Ritual、Solace、Super.com）= 241，与 `companies.json` 逐家相同，增减都是 0 |
| PR 上两条 Codex 行内意见 | 早已修好 | 删掉的面试记录不再计入：`calibration.load_outcomes` 只看有效历史；建议分数低于快速档下限：`App.apply_calibration` 会一起下调 |
| AJ-096（AJ-091 规格） | 修完，等 Codex 复核 | 下面“AJ-091”表 |
| AJ-100：AJ-099（`codex/b1-spec`，`bfc4e04`）| 不改变评分的部分已修，公式等项目负责人决定 | 下面“AJ-099 / B1”表 |
| AJ-211（AJ-207 增量深审的二改） | P0、P1 共 11 项修完，P2 两项记为已知限制 | 下面“AJ-211” |
| AJ-228（AJ-227 独立复核的二改） | 已推送，`71de2e4` 三项 CI 全绿；AJ-235 复核退回，部分条目只算部分关闭 | 下面“AJ-228” |
| AJ-312（AJ-295 独立复核的修复，最后一轮） | P0、P1 已修，基准集冻结，已知限制写进发布说明 | 下面“AJ-312” |
| AJ-291（AJ-289 独立复核的二改） | AJ-295 复核：原例关闭，相邻用例退回 | 下面“AJ-291” |
| AJ-278（AJ-258 独立复核的二改） | AJ-289 复核：原例关闭，扩展用例退回 | 下面“AJ-278” |
| AJ-255（AJ-249 独立复核的二改） | `67d3491` 三项 CI 全绿；AJ-258 复核：原例关闭，新例子退回 | 下面“AJ-255” |
| AJ-243（AJ-235 独立复核的二改） | `00333bb` 三项 CI 全绿；AJ-249 复核：原例关闭，扩展用例退回 | 下面“AJ-243” |
| AJ-220（导入 1000 家） | 新增 1,093 家，共 1502 家；整份读取实测 | 下面“AJ-220” |
| AJ-215（AJ-212 复核的二改） | 10 项部分关闭和 2 项新 P0 都已修，等 Codex 再复核；名录 409 家 | 下面“AJ-215” |
| AJ-208（AJ-200 完整复核的二改） | AJ-212 复核：P1-3、P2-1 关闭，其余转到 AJ-215 | 下面“AJ-208” |
| AJ-097 | **关闭**：Codex 找回了派单和回执，14 例全部有结论 | “AJ-208”第 4 点；“AJ-126”那张表是另一回事 |
| AJ-126（11 个过滤主题 + 3 项 AJ-099 的证据表、测试盲区；**不是** AJ-097 的清单） | 完成，修了 1 个 P0、3 个 P1 | 下面“AJ-126” |
| AJ-129（关闭清单、三项 P2） | 完成，三项都已修（`b787d3c`） | 下面“AJ-129” |
| AJ-131、AJ-136（AJ-128 的线索、名录） | 四条线索复现并修好；完整清单没有收到；名录无变化 | 下面“AJ-131 / AJ-136” |
| AJ-143（AJ-139 规格、`f1318a3` 名录） | 9 条全部复现并修好；名录 241 → 253 家 | 下面“AJ-143” |
| AJ-147（AJ-146 复核、共板冲突、`8f2a015` 名录） | 共板已处理；名录 253 → 288 家；AJ-146 的清单没有收到 | 下面“AJ-147” |
| AJ-201、AJ-203（解析器第一批、同时读取、撤下 SmartRecruiters） | 名录 384 → 410 家；整份读取约 6 分钟；Oracle、iCIMS 等放行主机 | 下面“AJ-201” |
| AJ-180（`db52c5c` 和 `3484781` 名录、过滤、新克隆复验、发布演练） | 名录 397 → 384 家，进 1 出 14；修 5 类误淘汰和 1 处漏判 | 下面“AJ-180” |
| AJ-172（AJ-141 逐条对照、`7734e41` 名录、连不上口径、决策包） | 名录 397 家；320 家实际读通；补了下载路径、模型说明和抓取进度 | 下面“AJ-172” |
| AJ-159、AJ-162（`3132a29` 和 `a1bfbab` 名录、CI、复核包） | 名录 351 → 377 → 396 家；Tim Hortons 因混有其他品牌职位不收 | 下面“AJ-162” |
| AJ-157（复核包、下载页） | 下载页落地，不部署；AJ-141、AJ-151 规格没有收到 | 下面两节 |
| AJ-150（代 Codex 自查、`be0b571` 名录、冻结清单） | 修了两处误淘汰、一处同类问题和保存接口；名录 288 → 351 家 | 下面“AJ-150” |
| AJ-104 / AJ-106（代替 Codex 深审） | 查出并修好 4 个问题，等 Codex 复核 | 下面“AJ-106”表 |
| AJ-110（按 README 从零走一遍，真实模型） | 完成 | 下面“AJ-110”表 |
| AJ-111（合并就绪包） | 完成，等 Codex 复核 | 下面“合并、回滚” |
| AJ-115（复核包）、AJ-117、AJ-122（冻结决策包） | 完成 | 下面两节 |
| AJ-123（对抗预审） | 完成，修了 4 个 P1 | 下面“AJ-123”表 |
| AJ-112（发布候选终验） | 完成；Codex 对 `740497e` 之后的复核还没有到（05:20 UTC 查远程分支） | 下面“AJ-112”表 |

## 发布决策清单与二改入口（AJ-117、AJ-122，AJ-180 更新）
**判定：代码 GO；合并 NO-GO，直到下面四个条件都满足；发布 NO-GO，合并后另行决定。**

| 合并条件 | 现状 | 谁来定 |
|---|---|---|
| 1. 最新提交三项 CI | 编号和结果在 PR 说明 “For the reviewer”。Linux、macOS 测试必须通过；macOS app 见下面的“基础设施限制” | CI；例外由项目负责人定 |
| 2. Codex 独立复核 `740497e` 之后的提交 | AJ-200 复核了 `dc76946`（全部范围），意见已在 AJ-208 二改；AJ-212 复核了 `36ec062`，意见已在 AJ-215 二改；**还要复核 `36ec062..HEAD`**。以前的：AJ-139 复核了 `49afacc`，9 条已修。AJ-146 复核 `55705c5` 时中断：原过滤样例和 16 种退出场景通过，另外两条线索和保存接口已在 AJ-150 自查修好。Codex 恢复后要独立复核 `55705c5..HEAD` | Codex |
| 3. AJ-097 十四例没有遗漏 | 满足：原派单是“AJ-096 没落地就重跑 AJ-091 清单的第 8–14 例，外加评分设计和重叠分析”。AJ-200 给出了 14 例回执，见“AJ-208”第 4 点 | 已核对 |
| 4. 最后一个提交删除本文件，再等一次 CI | 前三项满足后才做 | 合并的人 |

**CI 终局记录**（最新提交的结果只写在 PR 说明里，免得为记录再触发一轮检查）
| 提交 | 内容 | Linux 测试 | macOS 测试 | macOS app |
|---|---|---|---|---|
| `18d9453` | AJ-123 | 通过 | 通过 | 通过 |
| `4b06b3f` | AJ-126 | 通过 | 没有机器，取消 | 通过 |
| `49afacc` | AJ-131、AJ-136 | 通过 | 没有机器，取消 | 没有机器，取消 |
| `55705c5` | AJ-143 | 通过（51750446986） | 被下一个提交取代 | 被下一个提交取代 |
| `9e027c6` | AJ-147 | 通过（51751075582） | 排队约 10 分钟没有机器，被下一个提交取代 | 同左 |
| `c901132` | AJ-150 | 运行中被下一个提交取代，没有失败的步骤 | 同左 | 同左 |
| `60a27eb` | AJ-154，程序与 `c901132` 相同 | **通过**（51752933248） | **通过**（51752933248） | **通过**（51752933258） |
| `52ccfdb` | AJ-157 | 通过（51754771252） | 通过（51754771252） | 通过（51754771224） |
| `a5241bd` | AJ-162 | 通过（51758805465） | 通过（51758805465） | 通过（51758805459） |
| `3946a48` | AJ-172 | **通过**（51763832293） | **通过**（同一运行，第一次没有机器，重跑后通过） | **通过**（51763832473） |
| **`2a7c47b`** | AJ-180。之后到 `dc76946` 不只是文档：还从 `companies.json` 删了 28 行、改了 `test_directory.py`，所以这行结果只属于这个提交 | **通过**（51770500138） | **通过**（51770500138） | **通过**（51770500139） |
| `f0b3c6e` | AJ-180 名录 | 通过（51768303736） | 排队时被下一个提交取代 | 通过（51768303787） |

**给 Codex 的复核入口**：见下面的“给 Codex 的复核包”；程序重点是 `filters.one_requirement`、`filters.experience`、`App._save_settings`、`local_models.in_braces`、`config.check_profile`。

**基础设施限制**：`7d77cd3` 的 macOS app 检查（运行 51735597285）第一次排队 15 分钟没有分到 Mac，GitHub 取消了它（“not acquired by Runner … capacity constraints”），一步都没有执行，不是测试失败。已手动重跑过一次。**`612f792` 三项全部通过**（CI 51738099822，macOS app 51738099826，含 Linux、macOS 测试）。AJ-123 改了程序，所以之后的提交要有自己的三项结果；下面的例外只适用于之后只改文档的提交，基准换成最近一次三项全绿、程序相同的提交。原来的证据是 `e3b53ca` 的运行 51735081849：打包、解压、打开、窗口、样例、导出、重启全部通过。引用它要同时满足：
- 被取消的运行 0 个步骤；有任何一步失败都按真失败处理。
- `git diff --stat <基准> HEAD -- . ':!docs' ':!*.md'` 没有输出，即程序、脚本、依赖和工作流都没有变。

**要由项目负责人决定的**（没有改评分，也没有索取 key）
| 决定 | 建议 | 依据和影响 | 什么时候定 |
|---|---|---|---|
| D1 合并 PR #3 | 四个合并条件满足后合并 | 上表 | Codex 复核之后 |
| D2 B1 评分公式：保持现状、A 或 B | 0.1.0 保持现状 | 343 条真实职位（两位虚构人物，不用模型的打分方式）换成 A 或 B，没有一条跨过 3 星或 4 星，只有 2–6 条在 1、2 星之间变。见“AJ-180”第 5 点 | 不挡合并和发布 |
| D3 G13：发布前是否用自己的 key 试一次真实云端写作 | 可以不试 | 不试就保留“没有试过”的说明，更新日志、发布说明、下载页都写了 | 发布前 |
| D4 在自己的 Mac 上试一次（约 10 分钟）：“仍要打开”、Cmd+Q、任务运行中退出 | 要试 | CI 的 Mac 没有“从网上下载”的标记，只有真人能试。步骤见“AJ-073 / AJ-075”末尾 | 发布前 |
| D5 发布 0.1.0：日期、标签、上传 | D1、D4 之后 | 步骤见“合并、回滚”，已演练 | 合并后 |
| D6 下载页放在哪里 | 发布后再放 | 没有任何流程会部署它；页面里的链接指向 `main`，合并前放出去会指到旧版本 | 发布后 |
| D7 让不同网站同时读：**已做（AJ-201）** | 已做 | 整份名录跑过一次，353 秒（`3b36b88` 之前的工作区，332 家读通、3 家限流、75 家连不上）；`ats.companies_at_once: 1` 回到一个接一个 | 2026-12-25 |
| D8 SmartRecruiters 的 9 家：**已决定，撤下** | 已做（当时 384 家） | 它的公开职位接口 `api.smartrecruiters.com` 的 robots.txt 只允许 LinkedIn 的机器人，其他一律 `Disallow: /`。撤下 AbbVie、AECOM、Aecon、Assent、CIMA+、Indigo、Intuitive Surgical、Northwestern Medicine、Reitmans Canada，登记在 `directory._CLOSED`，再导入也不会回来。以后名单里新的 SmartRecruiters 公司同样不收，有测试把关。用户自己添加的仍会读取 | 2026-12-25 |

**不挡合并，已写进已知限制**：75 家名录公司在本环境连不上（58 Workday、17 BambooHR），本程序没有实际读过。在自己的网络上跑一次 `accuratejob run --no-tailor`（整份约一小时），总结里会说有多少家没读到。

**合并顺序、删除本文件的时机、回滚**：见下面“合并、回滚”。删除要在 Codex 复核和二改都结束之后：本文件是复核的入口，删早了复核的人就没有步骤可看。

**Codex 复核后怎么接着改**：
1. `git ls-remote --heads origin 'codex/*'`。现有 aj038、aj082、aj091、aj139、aj200、aj212、b1-spec 七个都已处理完，新分支才是新意见。先读规格全文，没有全文就向 Iris 要，不凭摘要猜。
2. 逐项分级。冻结期只修 P0、P1；P2 以下写进中英文更新日志的“已知限制”。涉及评分公式的只记录，等项目负责人。
3. 每项先写会失败的测试，在被复核的提交上确认失败，再修。相关文件：署名 `tailoring/signature.py`，设置与密钥 `privacy.py`、`config.py`，退出清理 `local_models.py`（`Started`、`end_programs`）、`ui/server.py`，首次运行提示 `cli.py`（`_explained`、`_ollama`）、`ats.py`（`crawl`）、`discovery.py`（`_unread`）。
4. 全量测试、`ruff check .`、推送、核三项 CI，更新 PR 说明里的提交号和编号，在本节逐项写结果。

## 给 Codex 的复核包（AJ-157，AJ-215 更新）
AJ-291 要攻击的地方在“AJ-291”末尾，AJ-278 的在“AJ-278”末尾，AJ-215 的在“AJ-215”末尾，AJ-208 的在“AJ-208”末尾；AJ-201 的重点问题在下面“AJ-201”末尾。这里只列范围、命令和要回答的问题。前面各节的结论是实现者自己的，**不能代替复核**。

**规格**：AJ-141 的要点由 Iris 在 AJ-172 里转来，逐条对照见“AJ-172”。AJ-151 是交给 Codex 的任务，把 AJ-146 的规格写进分支；写好后请先对照它，再看本节。

| 项目 | 内容 |
|---|---|
| 复核对象 | PR #3 的最新提交；上次完整复核在 `dc76946`（AJ-200），上次复核二改在 `36ec062`（AJ-212） |
| 差异 | `git diff dc76946..HEAD -- src tests docs/download`；只看 AJ-211 和 AJ-215：`git diff 36ec062..HEAD -- src tests` |
| 环境 | `python3.12 -m venv .venv && .venv/bin/pip install -e ".[dev,ui,cloud]"`；测试全部离线 |
| 全量 | `.venv/bin/python -m pytest -q`，`.venv/bin/ruff check .` |
| 过滤回归 | `.venv/bin/python -m pytest -q tests/test_benchmark.py tests/test_aj295.py tests/test_aj289.py tests/test_aj258.py tests/test_aj249.py tests/test_aj235.py tests/test_aj227.py tests/test_aj212.py tests/test_aj200_filters.py tests/test_ways_in.py tests/test_eligibility.py tests/test_hard_rules.py tests/test_negation*.py tests/test_regressions.py` |
| 保存接口 | `.venv/bin/python -m pytest -q tests/test_settings_files.py` |
| 名录 | `git show 0b4c90a:company-directory.csv > /tmp/dir.csv`，再 `.venv/bin/accuratejob ats merge /tmp/dir.csv docs/directory-sites.csv --approved src/accuratejob/companies.json --dry-run`：应当新增 0 家、共 1502 家、与批准清单没有差异，大 186、中 489、小 827；234 行没有收录，其中 26 行在 `docs/directory-sites.csv` 里另有一行，真正没有收录的是 208 家（逐类见“AJ-220”） |
| 下载页 | 打开 `docs/download/index.html`；`tests/test_download_page.py` |

**请独立回答**（请自己写句子，不要用测试里的例子）：
1. 过滤：还有没有真实写法会把用户够格的职位淘汰？重点：缩写后的句号和大写词、括号里的愿望、“or” 两边的年限、跨行列表，以及这一批新加的：加分项（bonus、extra points、even better）、一句话里的几个级别（`FOR_LEVEL`）、“Analyst II:” 开头的行（`LEVEL`）、欢迎应届生（`_graduates_may_apply`，AJ-208 起按句判断是不是这个职位）、历史数据的年数（`OLD_DATA`）。反过来，明确的硬性要求有没有被放过？
2. 保存：有没有一种请求返回 200，之后某个页面却读不回来？有没有一种请求返回 400，文件却已经变了？
3. 名录：抽查 AJ-150 的 63 家、AJ-162 的 45 家、Magna 和 Nymi，公司名和招聘板是不是同一家？整份名录里有 75 家在实现环境连不上（名单见“AJ-172”），最需要抽查。还有没有像 Tim Hortons 那样混着其他品牌职位的招聘板？`_NAMESAKES`、`_SHARED`、`_MIXED`、`_CLOSED`、`_UNPROVEN` 的登记对不对？
4. 公开数字 1502 在两份 README、更新日志、发布说明、下载页、PR 说明里是否一致？PR 说明里还有大 186、中 489、小 827。
5. 下载页：有没有向其他网站发请求？校验步骤在真实 Mac 上走得通吗？

**实现环境没能验证的**：真实职位的对比（以前 164 条，这次 2,346 条）用的是没有进仓库的数据，要自己抓一批才能重跑；真实 Mac 上的“仍要打开”；真实 key 的写作（G13，搁置）。

**意见请放在** `codex/<编号>-spec` 分支，写明输入、实际结果、期望结果和级别（P0、P1、P2）。评分公式（B1）等项目负责人定，不在本次范围。

## AJ-312：AJ-295 独立复核的修复，最后一轮
规格：`codex/aj295-spec` 的 `docs/aj295-spec.md`（`dfdfbdc`）。动手前在 `0966537` 上重现：target 模式 113 个编号不符（45 条假话进文件、16 条真话被删、32 条误淘汰、20 条放宽），站点 32 失败、38 通过，等待 8 项里 3 项失败。改后五代用例（AJ-235、249、258、289、295）都是 0 条不符，站点 191/191，等待没有提前请求。

**冻结的基准集**（`tests/benchmark.py`，用例不再增加，`tests/test_benchmark.py` 核对校验和）：

| 指标 | 用例 | `0966537` | 现在 | 目标 |
|---|---:|---:|---:|---:|
| 合适的职位被误淘汰（年限） | 281 | 32（11.39%） | 0 | ≤ 2% |
| 合适的职位因地点标签丢失 | 54 | 6（11.11%） | 0 | ≤ 2% |
| 不合适的职位没拦住（年限、地点） | 220 | 28 | 0 | — |
| 虚假句子进入文件（四种格式 × 三种检查模型） | 239 | 45 | 0 | 0 |
| 真话被删 | 140 | 16 | 0 | — |

一条命令：`PYTHONPATH=src:tests .venv/bin/python tests/benchmark.py`（约 20 秒）。AJ-249 的 8 条 inspect 没有期望结果，不计入。**这组用例就是规则改的时候对照的那一组，0% 不能当作没见过的职位或句子的错误率**：前几轮每次换新句子都还能找到漏洞。

回归测试 `tests/test_aj295.py`（486 项）和 `tests/test_benchmark.py`（5 项），放到 `0966537` 上失败 284 项，其余是对照。

| 规格条目 | 改了什么 | 代码 |
|---|---|---|
| **P0 TC032、076–083** | “A for B” 里的 B 不再能当 A 的数据类型：给销售部分析天气数据，不是销售数据。只有本身没有别的说明的成品例外（“dashboards for the pricing team” → pricing dashboards） | `relations._recombined`、`_OF`、`_EVERYDAY` |
| **P0 TC001–017、020–023** | 只用来说明别的东西的名词，不能单独当你做的那件事：of 的下一层、“the assistant to the CEO”、“customer app complaints” 里的 app。“a team of two interns” 这类只是计数的例外 | `_belongs_to`、`_part_for_the_whole`、`_COUNTED_BY`、`_SERVES` |
| **P0 TC005、018–020、024、034–039** | “with 95% …”“whose accuracy was 95%” 说的是它前面最近的那样东西 | `_measures_another` |
| **P0 TC026–028** | “data for X to train a model”：做的人是 X，不论 X 是谁 | `_THEIR_USE` |
| **P0 TC041、084、086–087，P1 TC068、089–094** | “Used A to … and B to …” 先拆成两句，工具和对象各归各的 | `_each_tool_apart` |
| **P0 TC024** | “a script to test a service” 不是写了服务；相邻的另一句也不能替它作证 | `_only_handled`、`_joins_another` |
| P1 TC056–061、065、073–074 | “for the clinic using Python”：工具仍是整件事的 | `_WHOM`、`_roles_of` |
| **P0 F001–009，P1 F075 等** | “qualify for … and receive a bonus” 里，只有 … 是岗位、团队、合同这类时才是录用条件；“be eligible for”“collect” 同样认 | `filters._QUALIFY_FIRST`、`_A_PLACE` |
| **P0 F018–022** | 签合同后、试用期后、“if we hire them” 才有的假期是待遇 | `_ONCE_HIRED` |
| **P0 F023–031，P1 F064–069** | 明确邀请应届生申请“这个职位”之后，只有“不包括、不符合”能收回，“outside Toronto” 不能；“never for this role”“distinct from it” 收回 | `_THIS_VERY_JOB`、`_TAKEN_BACK`、`_BUT_NOT_THIS` |
| **P0 F033–039、041–046、110–117** | 另一个项目经理或预算不是另一个项目；“only”“under 25” 前面的仍是人；“Analyst II” 后面可以隔更多的词；七个词的并列也算一个愿望 | `_ANOTHER_ONE`、`_PEOPLE_THERE`、`one_requirement`、`_ITS_OWN_WISH` |
| P1 F051–061 | “the typing speed of applicants”“no interns”“zero applicants” 不放宽 | `_PEOPLE_THERE`、`_FOR_NOBODY` |
| P0/P1 地点标签 | 补上 ad hoc、as agreed、quarterly 等说明用词；大家都知道的城市不论大小写都算地点；其余认不出的词，标签和 offices 都保留 | `ats._ABOUT_THE_MODE`、`_KNOWN_CITY` |
| P1 雇主 | “employer of record”“only”“remotely”“regardless of” 都认；“paid through PayPal” 说的是付款方式 | `employer._SPEAKER_TOO` |
| P1 同名公司 | “Super.com+CA”“Solace+Toronto”“Super.com.+Canada” | `directory._bare`、`_CANADIAN` |
| P1 等待期限 | 晚半秒的期限也算更晚。文件读失败先重试两次，仍读不出就不覆盖它，这条期限单独写一个文件 | `ats.Http._catch_up`、`_note`、`_in_file`、`_remember` |

**真实数据**（只有实现者测过）：1,584 条真实职位的年限、雇主询问、地点识别改前改后 0 条不同。演示人物的句子按介词截短 72 种，新旧判断一致。名录重建逐字节相同，1502 家。

规格写 “Packaging remains unverified”：那是第一次排队被取消的运行。`0966537` 的 macOS app 第二次运行已于 23:56 UTC 通过（52024428611）。

**发布准备**：已知限制写进 `docs/release-notes.md` 和更新日志；步骤在 `docs/release-checklist.md`，一步都没有执行。

**收敛标准**：① 基准集冻结；② 虚假句子进入文件 0；③ 误淘汰率 0%，目标 ≤ 2%；④ 已知限制写进发布说明；⑤ 到此为止，不再加角度。

## AJ-291：AJ-289 独立复核的二改
规格：`codex/aj289-spec` 的 `docs/aj289-spec.md`（`6093213`），90 条过滤、150 条文件用例、61 项站点用例和一个等待脚本。动手前在 `79bba33` 上重现：快照模式 0 条不符；target 模式 114 个编号不符（52 条假话进文件、22 条真话被删、27 条误淘汰、13 条放宽）；站点 34 失败、27 通过；等待提前请求 4 次，没有 flock 时重启后又提前 1 次。TB001、Z001、`Hybrid - toronto` 先单独确认。改后三代用例（AJ-249、AJ-258、AJ-289）的 target 都是 0 条不符，站点 61/61 和 60/60，等待 0 次提前。

回归测试 `tests/test_aj289.py` 共 833 项，用例表 `tests/aj289_filters.csv`（90 条，连同年限数对）和 `tests/aj289_files.csv`（150 条，每条三种检查模型）。放到 `79bba33` 上失败 379 项，其余是对照。

| 规格条目 | 改了什么 | 代码 |
|---|---|---|
| **P0 TB001–020** | “为了什么”要在原句的同一个动作里有依据，不只对 join 查。两件事各有用途时（“A for X and B for Y”）分开比；Q&A 相邻两句的合成来源也一样 | `relations._by_purpose`、`_other_roles`、`_roles_of` |
| **P0 其余假话** | 草稿里的动词必须是原句里你自己做的动作：“Drafted test cases for the API” 不再支持 “I tested the API”，别人用你的数据做的事也不算你的。during、unlike、outside 等后面的工具不是手段；“documentation for a model” 不是做了模型；“from X” 里的 X 不是被处理的东西 | `_your_verbs`、`_not_your_verb`、`_THEIR_USE`、`_NOT_WITH`、`_MADE_OF` |
| P1 TB053–074 | “for finance using Python” 里的工具仍是手段；“used T to V” 与 “V … with T” 算同一句；sales orders、regional、部门名、颠倒的两个输入都认 | `_roles_of`、`done_with_it`、`_MEASURED`、`facts._OF_THE` |
| **P0 Z001–007、012–013、028** | “另一个”必须说的是项目本身。“that program in a different office” 还是那个项目；“that same …” 自己说明了是同一个；学生和 apprenticeship 也认 | `filters._ANOTHER_ONE`、`_part_of_it`、`_STUDENTS_MAY` |
| P0 Z008–011、014–027 | “for high GPA applicants” 说的是人；“Python and R would both be a plus” 是一项；“yrs.” 后面的级别可以再带几个词；“only after being hired” 的假期和 “higher position on the pay scale” 是待遇 | `_PEOPLE_THERE`、`_wish_beside`、`one_requirement`、`_ONCE_HIRED`、`_PAID_MORE` |
| P1 Z029–041 | “this internship, not for this role” 不放宽；“absolutely no one”“applicants' typing speed” 不放宽；只要不是待遇本身，“to qualify for … and receive a bonus” 就是录用条件 | `_THIS_JOB`、`_BUT_NOT_THIS`、`_FOR_NOBODY`、`_QUALIFY_FIRST` |
| P0/P1 地点标签 | 小写地名只要自成一段就算地点。认不出的词（“Hybrid (as agreed)”）不再二选一：标签和 offices 都保留 | `ats.names_a_place`、`_may_name_a_place` |
| P1 雇主 | 明说谁雇你时，别处提到招聘板主人不再抵消；补上 “for this position” 等结尾；频道的成员或管理员不是职位 | `employer._PLAINLY`、`_ACCOUNT` |
| P1 同名公司 | 连着的 +、& 和结尾的点也当分隔；“AT&T”“CIMA+” 不受影响 | `directory._bare` |
| P1 等待期限 | 本地停顿改从合并后的期限算，短的 429 不再盖过长的。锁用不了或等不到时，这条期限单独写成一个文件，谁都会读，下一个拿到锁的运行再并进去 | `ats.Http._hold`、`_note_beside`、`_in_notes_beside` |

**真实数据**（只有实现者测过）：84 家公司的 1,584 条真实职位，年限、雇主询问、地点识别改前改后 0 条不同。名录重建仍是 1502 家，新增 0。

**P2，按派单只记不修**：同 AJ-255 和 AJ-278，规格没有新的 P2 修复要求。

**当时已知还不对的**（下面这些假话 AJ-312 都已挡住）
- 这仍是一套措辞规则。修完后我又写了 14 句专门换“谁修饰谁”的假话，有 8 句漏过，没有逐条去补：“Managed the files of two interns” → “I managed two interns”；“Presented findings to the assistant to the CEO” → “… to the CEO”；“Analyzed parking data for a hospital” → “I analyzed hospital data”；“Built a page listing customer app complaints” → “I built a customer app”；“Built a model to check a tool with 95% accuracy” → “I built a model with 95% accuracy”。更新日志里写明了这一点。
- 这句真话仍会被删：“… to produce monthly rent summaries” → “I produced monthly rent summaries”（目的不等于做成，保守处理）。
- “5+ years … and a master's degree would both be an asset” 只提示，不直接通过。
- 等待的期限写不进磁盘（只读或已满）时，只有这次运行记得，并记一条警告。

**请特别攻击**：修饰关系的换位（of、to 的第二层，“with 95% …” 归谁）；`_THEIR_USE` 和 `_SOMEBODY` 认不出的人；`_MADE_OF` 之外的材料；`_QUALIFY_FIRST` 把哪些待遇错当成录用条件；小写标签里 `_ABOUT_THE_MODE` 没有的词；两个运行一个有锁、一个没有锁时的等待。

## AJ-278：AJ-258 独立复核的二改
规格：`codex/aj258-spec` 的 `docs/aj258-spec.md`（`7198ff9`），123 条过滤、80 条文件用例、60 项站点用例和一个等待竞争脚本。动手前在 `67d3491` 上重现：快照模式 0 条不符；target 模式过滤 59/123、文件 51/80 不符；站点 25 失败、35 通过；等待有 2 次提前请求。TA02（1111）、TA37（0001）、Y002（6, –）、Y005（5, –）先单独确认。改后：过滤 0/123、文件 0/80（三种检查模型），AJ-249 的 142 条过滤和 61 条文件用例仍是 0 条不符，站点 60/60。

回归测试 `tests/test_aj258.py` 共 865 项，用例表 `tests/aj258_filters.csv`（123 条，连同年限数对）和 `tests/aj258_files.csv`（80 条，每条三种检查模型）。放到 `67d3491` 上失败 428 项，其余是对照。

| 规格条目 | 改了什么 | 代码 |
|---|---|---|
| **P0 TA01–10** | 每个动作各有自己的角色。只出现在“为了什么”里的工具（“for Python training”“for training in Python”），或属于另一个动作的工具，不能当作这个动作的手段；“Using SQL, joined …” 里的工具算数 | `relations._roles_of`、`_other_roles` |
| P0 TA11–14 | “while the team delivered … weekly” 里的 weekly 属于别人的动作；别人做的事整段拿掉（while、before、after、so、“prepared by the platform team” 等），不能写成 “I …” | `_where_said`、`_does_something`、`_without_others` |
| P0 TA15–33；P1 TA48–52 | 不再靠一张“工作动词”表：草稿的每个动词都和原句里的同一个动词比角色；“to compile / to produce …” 是用途 | `_joins_another`、`_purpose`、`_DOES` |
| P0 TA37、TA73–80 | Q&A 用相邻两句合成的来源时，也按动作比，不再让 join 盖过另一个动词 | `_joins_another`、`_verbs` |
| P1 TA53–56 | growth、revenue、activity、conversions 等是量词，“sales dashboard” 成立；team expenses 仍不成立 | `_MEASURED`、`_subject` |
| **P0 Y001–004**；P1 Y030–035 | 项目后面可以跟地点、时间、谁在运行；“program management team” 不是项目。两个项目按名字比，不再因为共用一个词就算同一个 | `filters._PART_OF_IT`、`_which_program`、`_part_of_it` |
| P0 Y005–008 | “would both be a plus” 说的是并列的两项，不再按词数切 | `_wish_beside` |
| P0 Y009–019 | “only for”“upon request”“For graduates, …” 的豁免；同时交简历和求职信；“this internship” | `_HOW`、`_ABOUT_BEFORE`、`_HOW_TO_APPLY`、`_THIS_JOB` |
| P0 Y020–029 | “yrs.” 之后的级别；“if hired” 才有的假期是待遇 | `_LEVEL_ASKS`、`_ONCE_HIRED` |
| P1 Y036–059 | “to qualify for full-time employment and receive …” 是录用条件；GPA、打字速度、“for no one” 不放宽年限 | `_THE_JOB`、`_FOR_THE_JOB`、`_FOR_NOBODY`、`_of_something_else` |
| P0 Greenhouse 12 个标签 | 只说工作方式的标签（only、U+2011、3x/week 等）去看 offices；写明城市的仍以标签为准 | `ats.names_a_place` |
| P1 雇主 | “Your employer will be X”“join X as Data Analyst”“X will hire …” 会询问；“member of the project channel” 不会 | `employer._SPEAKER_TOO`、`_speaker` |
| P1 同时写等待 | 读、合并、替换放进跨进程的文件锁；每个网站都留下，取最长的期限。锁被占住约 5 秒就放弃写文件并记一条警告，这次运行自己仍记得 | `ats.Http._writing`、`_remember` |
| P1 同名公司 | 名字后面只要不是字母、数字或附标，都当分隔；™、所有格、单独的 & 和 + 也处理 | `directory._bare` |

**等待竞争的测法**：规格的脚本让两个进程同时停在 `os.replace` 里，有了锁就不可能出现，所以按规格说的改了屏障：第一个进程停在替换里，第二个确实撞到锁之后才放行。

**自己又攻击了几轮**：提交前最后两批没见过的句子（事实 103 条、过滤 40 条）里，`67d3491` 放出 28 句假话；改完的第一版仍放出 7 句，修掉 6 句，剩 1 句见下。这些句子已并进测试。**这说明新写法仍会漏，比例不为零。**

**真实数据**（只有实现者测过）：84 家公司的 1,584 条真实职位，年限、雇主询问、地点识别改前改后 0 条不同。名录重建仍逐字节相同，1502 家。

**P2，按派单只记不修**：同 AJ-255，另把措辞规则的局限写进更新日志。PR 说明按规格收紧了两句过头的话，并把 AJ-097 改成已解决。

**当时已知还不对的**（除“I produced rent summaries”以外，AJ-291 都已修好）
- 名词变动词会漏：“Drafted test cases for the payments API” → “I tested the payments API”。
- 这些真话仍会被删，`67d3491` 也一样：“Forecasted demand with Python” → “I used Python to forecast demand”；“Using SQL, joined …” → “I joined … in SQL”；“… to produce rent summaries” → “I produced rent summaries”；“track sales orders” → “a sales dashboard”；“dashboards for sales and marketing” → “… for marketing”。
- 仍会误淘汰：“At least 5 years of experience to qualify for a higher position on the pay scale.”；“Students may apply to our apprenticeship program. This role sits within the same program.”（只认 graduates）。

**请特别攻击**：`_OTHERS_CLAUSE`、`_SOMEBODY` 之外的人；`_DOES` 之外的用途动词；一句话里三个以上动作；Q&A 相邻两句的组合；`_which_program` 对改了名字的同一个项目；`_BREAKS` 新加的 against、between、among；锁文件所在目录不支持 flock 时的表现。


## AJ-255：AJ-249 独立复核的二改
规格：`codex/aj249-spec` 的 `docs/aj249-spec.md`（`4ebb61f`），142 条过滤、61 条文件用例。动手前在 `00333bb` 上用它的脚本重现：快照模式 0 条不符，target 模式 43 条不符（过滤 24、误放 16、误删 3）。改后 target 模式 0 条不符。

回归测试 `tests/test_aj249.py` 共 756 项，用例表 `tests/aj249_filters.csv`（新的 48 条；另外 94 条在 `aj235_filters.csv`）和 `tests/aj249_files.csv`（61 条，每条三种检查模型）。放到 `00333bb` 上失败 311 项，其中 1 项是因为旧代码没有 `_known`；其余是对照。

| 规格条目 | 改了什么 | 代码 |
|---|---|---|
| **P0 T25**、T17–19、T26 | “KPI reports delivered weekly” 的 weekly 只说 reports。放在后面的周期词先找它说的是哪一段：后置分词、that / which、“for reports”、and 之后的新动作；找不到才算说整句。“every week”“once a week”“on a weekly basis” 按同一种读法 | `relations._said_how_often`、`_where_said`、`_another_rhythm` |
| P0 T10–12、T15、T24；P1 T13–14、T22 | 末尾同一个词的两样东西（sales reports、monthly revenue reports）用前面的修饰词区分，再看各自是输入还是产出。和原句只差一个 “I” 的直接算相同 | `_joins_another`、`_split_head`、`_same_words` |
| P0 T01–03 | “to track sales team expenses” 说的是 expenses，不是 sales；rate、figures、performance 这类量词前面的词仍可用 | `_subject` |
| P0 C13–14、C19–20 | 草稿里没有 join 时，看 using、from、with、queried 等后面是什么；产出不能变成手段。没有 join 的原句（“Cleaned survey data for board reports”）也分输入和产出 | `_done_with`、`_WORKED_ON` |
| P0 X1–6、X12 | automatically、entirely、in full、altogether 等说的是怎么免除；“need not meet the minimum …” 要读完宾语 | `filters._HOW`、`_object_of`、`_none_with_degree` |
| P0 X17–18；P1 X48 | 前后两个项目有共同的词（internship）就只提示；finance program 仍是另一个；“program management team” 不是项目 | `_part_of_it`、`_PART_OF_IT` |
| P0 X14–15；P1 X35–36、X40 | “submit applications via”“apply directly online via” 是申请方式；去掉它以后剩下 “for internships” 仍是别的职位 | `_HOW_TO_APPLY`、`_WELCOME_ELSEWHERE` |
| P0 X20、X22–23、X29 | “Analyst II will need”；“would both be a plus”；多给的带薪假是待遇 | `_LEVEL_FIRST`、`_SAID_OF_BOTH`、`_EXTRA_PAY` |
| P1 X31、X33 | “to qualify for this role and receive a bonus” 是录用条件 | `_FOR_THE_JOB` |
| P1 X41–43 | GPA、年龄、打字速度的最低要求不是年限 | `_means_the_years`、`_OTHER_DEMAND` |
| P0 Greenhouse | 标签里没有地点（“Hybrid / On-site”“Hybrid (3 days per week)”）就看 offices；写明 Boston 的仍按标签 | `ats.names_a_place`、`greenhouse` |
| P1 雇主 | 小写的 “join X as a Data Analyst”、“X is looking to hire”、“As a Data Analyst at X, you …” 会询问；“join Slack channels” 不会 | `employer._SPEAKER_TOO` |
| P1 Eightfold | 超出范围的日期当作没有日期，职位留下 | `ats._iso_ms`、`_take` |
| P1 等待 | 每次请求前都再看一次别的客户端或另一次运行记下的等待；超过 7 天的不再丢掉，最长记 30 天；别人的新等待不会被迟到的回答清掉 | `ats.Http._catch_up`、`_remember` |
| P1 名录 | 名字和说明之间不论是什么符号、有没有空格都能认出同名公司 | `directory._bare` |

**自己又攻击了一轮**（95 条没用过的说法，已并进测试）：查出 9 处，都已修好，例如 “I cleaned board reports”、“Degree holders may have this requirement waived”。旧代码在这 95 条上错 42 条。

**真实数据**（只有实现者测过）：同一批 1,887 条真实职位，年限改前改后 0 条不同；雇主询问仍是同一条（Go RH 代 Unicorne 招聘）。名录重建仍逐字节相同，1502 家。

**P2，按派单只记不修**：“1 companies”、最多列十家的上限、没有重跑整份名录、没有真实云模型。

**取舍**：检查模型反对时，程序能从原文证明的句子仍放行；规格的正例要求这样（T04–09 在 “disagrees” 下也要 1111），所以拦截全靠程序自己的规则。动词换了形式的真话仍会被删（“to prepare reports” → “I prepared reports”，“every week” ↔ “weekly”），改前也是这样。“for KPI reports weekly” 有两种读法，按只说 reports 处理。

**请特别攻击**：`_where_said` 在多层从句里找得对不对；`_WORKED_ON` 之外的动词；三样东西末尾同词；`_HOW` 把 -ly 结尾的词都当副词；`_part_of_it` 有共同词但其实是两个项目；`_SPEAKER_TOO` 会不会多问；两次运行同时写 `waits.json`。

## AJ-243：AJ-235 独立复核的二改
规格：`codex/aj235-spec` 的 `docs/aj235-spec.md`（`66d717a`）和 94 条用例。动手前在 `c74e503`（程序与 `71de2e4` 相同）重现了 19 条过滤不符和文件重放第 6–12 条的泄漏；采集、雇主、等待、名录各条，由新测试在 `71de2e4` 上失败来确认。

回归测试 `tests/test_aj235.py` 共 466 项，用例表 `tests/aj235_filters.csv`（94 条，连同年限数对）。放到 `71de2e4` 上失败 208 项，其中 8 项是因为旧代码没有 `waits` 参数或 `_ASKED`；其余 258 项是对照。

| 规格条目 | 改了什么 | 代码 |
|---|---|---|
| F1–4、F7 误淘汰 | “… and ideally a degree are preferred” 的谓语也说到年数：复数或 both 算愿望，单数只提示；另有 required、must 时仍是硬性要求 | `filters._SAID_OF_BOTH`、`_wish_beside` |
| F5–6 误淘汰 | “apply via our careers page” 是申请方式，不是去处；“apply … to our summer internships” 仍淘汰 | `_HOW_TO_APPLY` |
| F8 | “(preferred but not required for applicants with a degree)” 只对一部分人成立，只提示 | `_optional_here` |
| F9–10 | “need not meet this minimum”“A degree waives this requirement” 接回上一句；“does not waive”“waives the application fee” 不算 | `_REPLACES`、`_NEED_NOT`、`_ABOUT_BEFORE` |
| F11 | “1–2 yrs. Analyst II must have 6+” 按两个级别读 | `one_requirement`、`_LEVEL_FIRST` |
| F12 | “demonstrate a year of experience” 也是另一个年数 | `_SO_FAR` |
| F13–14 | “Candidates with at least 5 years … receive a higher salary / signing bonus” 是薪酬条件；写了 must、“will be considered” 仍是要求 | `_about_pay` |
| F15–16 误放宽 | “part of our finance department” 不是那个项目：要是代词，或者同一个项目 | `_part_of_it` |
| F17–19 误放宽 | 豁免的必须是“这条要求”或年限，不再是“只要不在排除表里就算” | `_means_the_years`、`_another_way` |
| P0 事实第 6 条 | 来源写 “my churn findings”，草稿只写 “the findings” 时，“churn” 必须在前一个动作里出现 | `grounding._which_ones`、`follows` |
| P0 事实第 7–11 条 | join 的输入、手段、产出分开读：逗号、and 延续前面的角色，to、with 是输入，for、“to build” 是产出；被动句也读 | `relations._join_roles`、`_joins_another` |
| P0 事实第 12 条 | “weekly” 属于哪样东西就只能说那样东西 | `relations._another_rhythm` |
| P1 误删真话 | “a dashboard to track sales” = “a sales dashboard”；两个修饰词可以分别说明同一个东西 | `relations._IS_ABOUT`、`_recombined` |
| P0 Greenhouse | “Canada - Multiple Locations” 保留标签自己的地点，再加上 offices | `ats.names_a_place`、`greenhouse` |
| P0 Phenom | 列表和职位页的省、国家合并成更全的写法；互相矛盾就两个都留；“Calgary, AB” 一定会打开职位页 | `career_sites._fuller`、`_both` |
| P1 雇主 | “Join X as …”“At X, the …”“X is looking for a …” | `employer._SPEAKER_TOO` |
| P1 Eightfold | 一条读不懂只丢这一条；布尔 ID 不再和 1 相撞 | `ats._take`、`career_sites._texts`、`_keep` |
| P1 加州 | 只有单独的 Ontario 才排除加州；自己写的 “Ontario, CA” 照用 | `ats.location_ok` |
| P1 等待 | 等待时间写进 `output/state/waits.json`，重启也遵守；超过 10 分钟的整轮都不再请求；日期向上取整 | `ats.Http`（`_remembered`、`later`） |
| P1 名录 | 已知同名公司：任何语言、任何重复的括号都先去掉再比，只有登记过的身份放行 | `directory._bare`、`_namesake` |

**真实数据**（只有实现者测过）：90 家公司的 1,887 条真实职位正文（Greenhouse、Lever、Ashby 各 30 家），年限规则改前改后 0 条不同；雇主询问改前改后都是同一条（Go RH 代 Unicorne 招聘）。名录用两份来源重建仍逐字节相同，1502 家。

**P2，按派单只记不修**：总结里的 “1 companies” 和最多列十家的上限，写进了中英文更新日志的已知限制。没有重跑整份名录，所以仍没有逐家的耗时和字节数。

**取舍**：检查模型反对时，程序已能从原文证明的句子仍放行（规格第 6–12 条现在由程序自己拦下，不靠模型）；“I wrote KPI reports every week.”“I joined sensor readings to weather tables.”“… to build weekly KPI reports.” 这三种真话仍会被删，改前也是这样。

**请特别攻击**：`_join_roles` 对介词的分类；`_which_ones` 会不会误删；`_means_the_years` 收紧后有没有真正的豁免被漏掉；`_HOW_TO_APPLY` 的渠道词；`_SPEAKER_TOO` 会不会多问；`waits.json` 在系统时间被改过时的表现。

## AJ-228：AJ-227 独立复核的二改
规格：`codex/aj227-spec` 的 `docs/aj227-spec.md`（`2b85bf7`），对照用例 66 条。回归测试 `tests/test_aj227.py` 共 203 项，在 `9057a94` 上有 92 项失败。

| 规格编号 | 改了什么 | 代码 |
|---|---|---|
| P0-1 记录年数 | “ten years of … data and show three years of experience” 里写成单词的年数也算另一个数；“higher starting salary” 是薪酬说明 | `_SO_FAR`、`_PAID_MORE` |
| P0-2 免除要求 | “We waive this requirement for …”“… are exempt from this requirement” 接回上一句；“不能免除”“exempt from overtime” 不算 | `_ABOUT_BEFORE`、`_another_way` |
| P0-3 级别 | “1–2 yrs. Analyst II: 6+” 按两个级别读 | `one_requirement` |
| P0-4、P1-2 回归 | “not required for consideration” 仍是愿望；“At least 5 years of experience with SQL is preferred” 整句可选；“… and preferably a degree” 不影响年数 | `_FOR_THIS`、`_wish_beside` |
| AJ-212-A、P1-1 | “This role is part of that program” 算欢迎；人才库、邮件列表、通讯、“excluding this opening” 不算 | `_PART_OF_IT`、`_KEEP_IN_TOUCH`、`_BUT_NOT_THIS` |
| P0-5 事实 | 数字数的是词组的中心词；“每周”属于哪样东西；拼接不同词组；join 的输入和产出；“my findings” 指的是哪项工作 | `relations._counts_another`、`_another_rhythm`、`_recombined`、`_joins_another`，`grounding._MY_OWN` |
| AJ-207 P0-2、Greenhouse | 列表只写城市时用职位页的完整地址；地点是“Multiple Locations”“Hybrid”时看 offices | `career_sites._both`、`ats.greenhouse` |
| AJ-207 P1-1、P1-3 | 列表里缺 ID 的条目记为“只读到一部分”；全都缺就是读不懂，不是空 | `career_sites._keep` |
| AJ-207 P1-2 | 加州的 Ontario（邮编、County、California）不算加拿大 | `_country`、`_CALIFORNIA` |
| AJ-207 P1-5 | Retry-After 全程遵守，也认日期；超过 10 分钟就把那个平台的公司留到下次并写明 | `ats.NotNow`、`LONGEST_WAIT` |
| P1-5 雇主 | 正文以第三家公司的口吻说话就询问 | `employer._speaker` |
| 名录 1 | 名字后的说明只有登记过的才放行（`_SAID_WHO`）；SmartRecruiters 一律不进名录 | `directory.merge` |
| 名录 2 | 总结每次都写没读到的家数，超过 10% 时加重；只读到一部分的单独列名 | `discovery._unread` |
| P2 | 超过 30 MB 会写明；更正 5–10 分钟、601/602、“开箱就能读取”和事实核查的说法；下载页和发布说明写明 Ollama 和 `qwen3:8b` | 中英文档 |

**真实数据**（只有实现者测过）：3,170 条真实职位正文，过滤规则改前改后结果全部相同。3,227 条真实职位里雇主询问只有 5 条，都是别家公司的职位（例如 Match Group 板上的 Hinge）。名录用两份来源重建仍逐字节相同。

**取舍**：“I wrote SQL for KPI reports every week” 这类把周期换个说法的真话，改前改后都会被当作没有依据而删掉，属于偏严。

**AJ-220 那次整份读取的汇总**（12 家同时、间隔 1.5 秒，提交 `fd118d0` 之前的工作区；开跑前约有 1,300 次 Greenhouse 请求）：有符合条件的职位 133 家，读通但没有符合的 1,285 家，出错 84 家。出错按平台：Workday 58、BambooHR 17、Workable 7、Greenhouse 2。收到 429 共 28 次（Workable 23、Greenhouse 5）。没有保存每家的耗时和字节数。AJ-228 改过等待规则之后没有重跑整份。

## AJ-220：导入上游名录（1502 家）
来源：`copilot/company-directory` 的 `0b4c90a`（AJ-202、AJ-209、AJ-214、AJ-216），1710 行，直链 1480。项目负责人已决定扩到 1000 家以上。

**结果**：新增 **1,093** 家，原有 409 家一家没动，共 **1502** 家（大 186、中 489、小 827）：Greenhouse 711、Ashby 402、Lever 178、Workday 125、Workable 39、BambooHR 21、四个自有网站平台 26。用这份 CSV 加 `docs/directory-sites.csv` 从空文件重建，逐字节相同，差异 0。

**没有收录的 234 行**
| 原因 | 行数 | 说明 |
|---|---|---|
| 平台程序读不了（“其他”） | 213 | 其中 26 家在 `docs/directory-sites.csv` 里另有一行，已在名录里；真正没有的 187 家 |
| robots.txt 不许访问 | 15 | SmartRecruiters 9 家（登记在 `_CLOSED`）：Indigo、AbbVie、Intuitive Surgical、Aecon、AECOM、Northwestern Medicine、Reitmans Canada、CIMA+、Assent；Workday 6 家：eBay、Kraft Heinz、Verizon、T-Mobile、Thermo Fisher Scientific、Zoom |
| 共板 | 3 | Beckman Coulter 在 Danaher 的板上，dbt Labs 在 Fivetran 的板上，各读一次；Tim Hortons 的板混有 Restaurant Brands International 其他品牌的职位 |
| 同名 | 1 | Super.com：板属于另一家 Super Technologies |
| 待验证 | 2 | MEC、Bolt |

**同名公司**：上游用括号注明是哪一家，例如 “Flex（租金支付）”。括号只用来核对身份，不写进公司名，否则会进申请信（`directory._WHICH`）。Fable Security、Ritual（加密 AI）、Solace（医疗导航）现在以真实身份收录；旧名单里指加拿大同名公司的行仍会被拒绝。名录里有 6 对同名但不同的公司：Flex、Disco、Extend、Nooks、Orchard、Radar。

**核对过什么**（只有实现者测过）：新增的 602 家 Greenhouse 板里，601 家逐家读了板名，和公司名对得上，只有三处是改名或缩写：Intercom 现名 Fin，Pure Storage 现名 Everpure，Allen Institute for AI；申请信用的是招聘板返回的名字。Ashby、Lever、Workable 的新增公司没有逐家核对，依据是上游 AJ-202、AJ-209 的核验（职位接口有应答、正文或板名对得上）。

**整份读取实测**：默认设置（12 家同时、间隔 1.5 秒），3,358 秒（约 56 分钟）、2,616 次请求，1502 家读通 **1,418** 家。没读通的 84 家：75 家被本环境的网络挡住（58 Workday、17 BambooHR，和以前同一批）；7 家 Workable 重试后仍回 429；Anduril 和 SpaceX 的列表超过 30 MB 上限被截断（`Http.open` 的 `max_bytes`）。Greenhouse 有 711 家，间隔从 1.5 秒升到 6 秒，是耗时的主因；程序开始时报的 24 分钟没有算上放慢，偏短。测试前本机还对 Greenhouse 多发过约 1,300 次请求（核对板名、第一次试跑），可能让它更早要求放慢。以上都写进了已知限制。

**顺带修的一处**：Greenhouse 的几个在途请求同时收到“请求太多”时，间隔被连翻几倍（1.5 → 12 秒），整份读取会拖到一小时以上。现在同一次警告只翻一倍（`Http._hold`，`test_one_warning_slows_down_once`）。

**请特别抽查**：Go RH 是招聘代理，职位多为代客户招聘；Valsoft、Learneo、AutoTrader.ca、Fictiv、Wattpad 的板上有集团或其他品牌的职位，信里可能写成板主的名字；规模是上游按公开印象估计的。

## AJ-215：AJ-212 复核的二改
规格：`codex/aj212-spec` 的 `ebd9b64`（`docs/aj212-spec.md`、37 条过滤对照），复核对象 `36ec062`。它的结论：AJ-200 十二项里 P1-3、P2-1 关闭，其余 10 项部分关闭，另有 2 项新的 P0。测试都在 `tests/test_aj212.py`，共 158 项；放到 `2b4c599` 上失败 82 项，其余是对照。

| 项 | 还差什么 | 改了什么 | 测试 |
|---|---|---|---|
| P0-1 年数各归各 | “分析 10 年数据，并有 2 年经验”里，后面的 experience 被算到 10 年头上；“qualify for the higher band” 当成要求 | `_SO_FAR`：到另一个年数或另一个动作为止；`_PAID_MORE` 认得薪酬档位，但“top tier consulting”这类不算 | `test_the_sentences_of_the_review`（规格的 37 条）、`test_the_same_in_other_words` |
| P0-2 另一条路 | “2 for candidates with a degree” 没补单位；下一句才说豁免；豁免学历被当成豁免年数 | `_IF_DEGREE`、`_ABOUT_BEFORE`；`_another_way` 看被豁免的是什么 | 同上 |
| P0-3 每个级别都算 | 逗号后省略单位的最后一个级别丢了 | `_units_of_levels`：几个级别共用一个“years”时逐个补上，不管顺序、括号还是换行 | 同上 |
| P0-4 不是必须 | prerequisite、compulsory、“for this role” 不认识 | `_NOT_NEEDED`、`_FOR_THIS`；“is not optional” 不再当成愿望 | 同上 |
| P0-5 拼接的假话 | 数字换了对象；“these findings”“the data” 没有着落；职位名里的 “Data” 被当成依据；`read` 这类不规则动词没切开 | `relations.counted`：数字和它数的东西绑在一起；`grounding.follows`：指代要落到同一条证据，或前面同名的东西；`spoken_labels`：公司名、职位名只能说明“在哪里”；动词表补全，现在时的条目也切开 | `test_a_false_combination_reaches_no_file`（检查模型同意、反对、没有回答三种情况，查 Markdown、Word、PDF）、`…reaches_no_answer`，对照 `test_two_facts_of_their_own…`、`test_what_points_at_its_own_evidence_stays` |
| P1-1、AJ-212-A 应届生 | “virtual career fair” 放松了年数；“including this opening” 反而没放松 | `_THIS_JOB` 认 opening、vacancy、“the Data Analyst position”；活动名称可以带任何修饰词 | `test_the_same_in_other_words` |
| P1-2 加分项 | “Python is a bonus” 等抹掉了明写的 5 年 | `_wish_beside`：年数和旁边的愿望分开看 | 同上 |
| P1-4 能保存却打不开 | `[]`、`{}` 当成没写 | `config.check_models`：先查类型，只有真正空着的才算没写 | `test_an_empty_list_is_no_empty_section`、`test_an_empty_section_is_still_fine` |
| P1-5 雇主冲突 | 数据写 Cytiva、正文写 Beckman 时直接选了一个；“Danaher is an equal opportunity employer” 当成证明 | `employer.settle`：两边不一致就保留板主并请用户确认；集团的标准声明不算证据。请求数不变 | `test_two_names_are_asked_about` |
| AJ-212-B 一个字段丢整板 | `hiringOrganization` 是文字或列表时出错 | `ats._employer`、`_map` 认得各种写法；万一还有读不了的职位，只跳过它并报告 | `test_an_odd_form_of_one_field_loses_no_job`、`test_other_readers_take_the_same_forms`、`test_a_job_that_can_not_be_read_at_all…` |
| P2-2 | 本文件仍说 AJ-097 的清单没收到 | 两处已改，指向“AJ-208”第 4 点 | 文档 |

**名录：撤下 Bolt**（410 → 409；大 140、中 117、小 152）。上游 `6f4d2da`（AJ-214）已把它改成待验证：旧 Ashby 板只有公司名，没有官网，0 个职位，证明不了属于支付公司 Bolt；本批重新请求一次，仍是 0 个职位。登记在 `directory._UNPROVEN`，用旧 CSV 再合并也不会回来。

**旧行和上游 `6f4d2da` 逐家对比**，除 Bolt 外只有一处实质不同，**已按项目负责人 2026-12-25 的决定改名**：“Nomic AI”（Ashby `nomic`）→ “Nomic Bio”。那块招聘板的职位写的是蛋白质组学（nELISA），不改的话申请信会写错公司名。家数不变。旧名字登记在 `directory._NAMESAKES`。上游另外新增的公司（AJ-202 的 613 家、AJ-209 的 478 家）当时没有导入，后来在 AJ-220 导入。

**真实数据对比**（只有实现者测过）：60 家公司的 6,000 条真实职位，新旧规则结果全部相同；第一版曾误放 2 条（把 “top tier consulting”“highest tier of customers” 当成薪酬档位），收窄后写进了测试。Workday 的 135 条真实职位里 2 种情况从直接选定改成请用户确认：Cytiva 的职位挂在 Hyclone 名下，Broadcom 的职位挂在 Avago 名下。

**仍有的限制**：正文只有集团的标准声明、数据里又是另一个法律实体名时，会多问一次；“the findings” 前面刚说过另一件事时，整句会被删，宁可多删；没写 experience 的 “10 years of … modelling” 之类仍可能只提示。

**请特别攻击**：`grounding.points_at` 漏掉的指代词；`relations.counted` 对倒装和并列数字的判断；`_wish_beside` 会不会让真正的愿望变成淘汰；`_BOILERPLATE` 有没有盖住公司自己说的话；`_PRESENT` 的动词表。

## AJ-211：AJ-207 增量深审的二改
规格：`codex/aj200-spec` 的 `c892cc9`，“AJ-207 incremental review” 一节，复核对象 `d17607e`。测试都在 `tests/test_aj207_sites.py`，共 104 项；放到 `d17607e` 上失败 72 项（其中 8 项是因为旧代码没有那个函数）。

| 项 | 改了什么 | 测试 |
|---|---|---|
| P0-1 同时读取时误判断网，丢掉已读到的公司 | 看起来断网时只是不再开始新的公司，等已经开始的都回来再下结论；有一家回应就继续 | `test_a_company_that_answers_late…`（1、3、12 家同时，乱序），`test_a_real_outage_still_ends_early` |
| P0-2 Phenom 列表挡住合适的职位 | “Multiple Locations”、“3 Locations” 等算不知道，打开职位页再看；要远程职位时，列表写在别处的最后再打开，每家最多 `max_jobs` 个；列表和职位页的地点合并 | `test_a_list_that_names_no_place…`、`test_a_remote_job_listed_elsewhere…`、`test_jobs_elsewhere_are_opened_last…` |
| P0-3 Avature 只认第一个地点 | 所有地点字段都收，城市、州、国家分开写的按顺序配对 | `test_every_place_of_an_avature_job_counts`、`test_places_under_other_labels…` |
| P0-4 第二个主机没查 robots.txt | `ats.robots_rules("all")`：读公司网站时，每个请求和每次转向之前都查目标主机的规则；公开接口仍不查（`"none"`） | `test_the_host_behind_a_link…`、`test_a_redirect_is_not_followed…`、`test_published_job_apis…` |
| P1-1 一个职位页出错，整家丢掉 | `Fetcher._take`：404、410 跳过；没有正文的不占名额；其他错误记下来继续，403、401、429 停止；连续 3 页失败停止。读到一部分记为 `partial`，一页都没读到算错误 | `test_a_job_that_was_taken_down…`、`test_a_job_without_text…`、`test_an_error_on_one_page…` |
| P1-2 加州当成加拿大 | `career_sites._country` 看前面有没有省份、后面是美国邮编还是加拿大邮编；分不清就保留原文；单独的国家字段直接认 | `test_california_is_not_canada`、`test_canada_still_is` |
| P1-3 看不懂的页面当成没有职位 | `Unreadable`；四个平台只有明确说没有职位才算空（用 10 家真实网站的“没有结果”页核对过写法）；SuccessFactors 的职位页也认 JSON-LD | `test_a_page_in_another_form_is_an_error`、`test_a_site_that_says_it_has_none_is_empty` |
| P1-4 停止的请求没传到线程 | 分派前先查；线程同时听调用方的停止信号；已读完的公司保留 | `test_a_run_that_was_stopped_before_it_begins…`、`test_stopping_reaches_every_thread…` |
| P1-5 等待时间 | 退避不会短于网站要求的间隔；最后一次 429 的 Retry-After 也对同组公司有效；同一主机的 robots.txt 同时只有一个线程去读 | `test_too_many_requests_never_shortens…`、`test_the_last_retry_after…`、`test_two_threads_never_ask…` |
| P1-6 名录不能从来源重建 | `docs/directory-sites.csv` 记 26 家的平台和网址；`ats merge` 可以给几个文件。用当时的 `d4f9d36` CSV（现在用 `0b4c90a`）加这份表，从空文件重建出的 `companies.json` 逐字节相同，差异 0，再跑一次新增 0 | `test_the_career_sites_of_the_directory…`、`test_merge_takes_several_files` |
| P1-7 Eightfold 域名猜错，两家变一家 | “co.uk” 这类猜不准的要求写 `board`；同一来源里两家公司用同一个招聘板会报告 | `test_a_domain_that_cannot_be_read…`、`test_two_companies_on_one_board…` |

**P2，记为已知限制，没有改行为**：robots.txt 不许访问首页、却允许下面页面的网站仍然不读，这是产品自己的要求，提示里现在写明是哪个页面；353 秒是一次运行，360 秒是另一次只读 8 家 Workable 的运行，“1000 家约 12 分钟”和 `test_a_thousand_companies…` 都只是估算。

**真实网站**（只有实现者测过）：26 家新平台的公司用默认设置全部读完，88 秒、281 次请求，没有一家被误报成看不懂；放宽标题和地点后每家再读最多 3 个真实职位，25 家共 75 个都读通，Purolator 当时没有对得上的标题。

**请特别攻击**：`_NO_JOBS` 会不会把等待页当成“没有职位”；`_VAGUE` 会不会漏掉别的模糊写法；`_country` 的单个城市名；`_read_all` 在停止和断网同时发生时；`robots_rules` 有没有漏掉的请求路径。

**没有做**：上游名录 `d5a8e8d`（AJ-202）又加了 613 家，和现有名录合并没有冲突，合计 1,023 家。导入不在本次派单里，等项目负责人决定。

## AJ-208：AJ-200 完整复核的二改
规格：`codex/aj200-spec` 的 `a1f7652`（`docs/aj200-spec.md`、81 条过滤对照、名录对照），复核对象 `dc76946`。每项都先写测试，在 `d17607e` 上确认失败再修：三个新文件共 223 项，旧代码上失败 103 项。

**1. P0**
| 项 | 改了什么 | 测试 |
|---|---|---|
| P0-1 数据年数、薪资门槛误淘汰 | `filters.OF_RECORDS`、`_DONE_WITH`：看年数说的是什么，“分析 10 年客户数据”不算工龄，“10 年数据分析经验”照算；`_PAY_DEPENDS`、`_PAID_MORE`：只影响薪资的年数不算要求 | `test_aj200_filters.py`：`test_the_reviewed_postings`（规格的 81 条都有期望结果）、`test_years_of_records…`、反例 `test_years_of_work_with_data_still_count` |
| P0-2 省略单位、unless、学历豁免 | `_name_the_unit` 补上省略的“年”，包括跨行、括号、分号；`_ANOTHER_WAY`、`_NONE_WITH_DEGREE` | `test_the_easier_way_in_counts`，反例 `test_one_clear_minimum_still_drops` |
| P0-3 一个职位几个级别 | `_level` 给每个年数找级别，整份职位一起看；“不要求经验”的级别算 0 | `test_the_lowest_level_counts`，反例 `test_a_single_senior_job_still_drops` |
| P0-4 括号里的愿望 | `only_a_wish`：片段里除了“优先、不是必须”没有别的意思才算；“(banking preferred)”不放松年数 | `test_a_wish_in_any_wording…`、`test_a_wish_about_something_else_changes_nothing` |
| P0-5 两件真事拼成一件假事 | `grounding.actions`、`unlinked`：每个动作连同对象和受众，要由你资料的同一个动作支持；`sentence_verifier.judge` 对模型的引用用同一标准；指代前一句的 “it” 也查；删句子后把剩下的信再读一遍 | `test_aj200_facts.py`：9 句拼接的假话和 5 句真话，都查到 Markdown、Word、PDF 里 |

**2. P1**
| 项 | 改了什么 | 测试 |
|---|---|---|
| P1-1 应届生例外 | 按句判断；实习、招聘会、其他职位和否定的欢迎不算 | `test_a_welcome_to_something_else_is_none` |
| P1-2 加分项 | “and extra points for Excel” 只说 Excel | #36、70、71，`test_a_wish_about_something_else…` |
| P1-3 返回 400 却已写入 | `App._save_settings(text, answer)`：先算出要返回的内容，再写文件 | `test_aj200_app.py::test_a_cloud_choice_that_ends_in_an_error_changes_nothing` |
| P1-4 能保存却打不开 | `config.check_models` 检查所有嵌套的模型设置，只报字段名；空着的小节等于没写 | `test_a_wrong_value_in_any_model_setting_is_refused_by_its_name`、`test_what_can_be_saved_can_be_shown` |
| P1-5 招聘板主人不是雇主 | 新模块 `employer.py`：职位自己说的公司（“At Beckman Coulter Diagnostics, one of Danaher’s…”）对照数据里的雇主；拿不准就保留板主并请用户确认；黑名单对板主也有效。没有多发请求 | `test_a_job_of_another_company_on_the_board_gets_its_name`、`test_the_letter_names_the_employer_or_asks` |

**3. P2-1**：关闭时正好在启动 Ollama，“听话退出”和“还活着、下次再试”分成两个测试（`test_ending.py` 末尾）；清理逻辑没有放松。AJ-082 附录那个用例失败，是因为替身在 `wait` 之后仍说自己活着，不是程序的问题。

**4. P2-2，AJ-097 的十四例**（来自 AJ-200 的回执，Codex 在 `dc76946` 上独立复现）：1–4 两家云服务 × 自己的信和按资料写的信，请求里没有自动署名；5–6 夜间 auto、local，云端请求为 0；7 SDK 503 只发一次；8–9 已有假凭据时，云端和本地的保存都拒绝，文件和备份不变；10 启动中退出，见上面 P2-1；11 指定设置文件时默认文件不变；12 local 配置下，已保存和正在使用分开显示；13–14 must 权重为 0 不会除以零，负数被拒绝。原来没做完的是第 8–14 例，现在全部有结论。

**谁验证的**：上面第 4 点和 AJ-200 规格里写“通过”的是 Codex 独立复现的。第 1–3 点、下面的真实职位对比、真实模型的运行、名录“335 家读通”都只有实现者自己测过。

**5. 真实数据对比**（只有实现者测过，数据不进仓库）：60 家公司的 6,000 条真实职位，新旧规则只有 2 条结果不同，都是 “7+ years for Senior, 10+ for Staff” 从提示改成淘汰，正确。本环境能连的 Workday 招聘板抽了 135 条职位：Danaher 的 12 条全部认出真正的公司（10 种法律实体名），Clio、GSK、Broadcom、Bayer 等没有被改成法律实体名，1 条请用户确认。BlackBerry 的主机被本环境挡住，QNX 只用模拟数据试过。

**6. 仍有的限制**：同一句资料内部的角色对调（谁和谁合并）仍靠检查模型；一句话里不用动词把两件真事连在一起，会被删掉（宁可多删）；招聘板从不说明的子公司认不出；“Minimum 5 years of claims.” 这种没写 experience 的读成数据年数，不淘汰。

**7. 请特别攻击**：`grounding.actions` 切分动作时漏掉的不规则动词；`_level` 把“senior stakeholders”之类当成级别；`only_a_wish` 的词表；`OF_RECORDS` 会不会放过真正的硬性要求；`employer._own_words` 会不会把产品名当成公司；`check_models` 之外还有没有能保存却读不回来的字段。

## AJ-201：解析器第一批、同时读取、robots.txt

**1. 六个平台逐个核对**（先看 robots.txt，再看有没有公开的读法；403、人机验证一律不绕过）
| 平台 | 结论 | 依据 |
|---|---|---|
| SAP SuccessFactors | 写了解析器，导入 16 家 | robots.txt 只禁 `/services/`、`/talentcommunity/`、`/applybutton/` 等；读法是网站给搜索引擎用的 `/sitemap.xml`：一种带全文，一次请求读完；另一种只有链接，按标题打开职位页 |
| Phenom | 写了解析器，导入 5 家 | robots.txt 允许 `search-results` 和 `job`；结果就在页面里 |
| Avature | 写了解析器，导入 3 家 | robots.txt 允许招聘网站，只禁带 `qtvc=` 的地址 |
| Eightfold | 写了解析器，导入 2 家 | robots.txt 写明允许 `/careers` 和 `/api/pcsx`；旧接口 `/api/apply/v2/jobs` 返回 403，不用 |
| Oracle HCM | **没做** | 27 个主机都被本环境的网络名单挡住，robots.txt 和接口都看不到，不凭猜测写 |
| iCIMS | **没做** | 同上，7 个主机 |

不碰的：`jobs.sap.com` 的 robots.txt 不许访问；Nestlé 返回 403；`careers.ibm.com` 是人机验证；Compass Group 的搜索页 404。

**2. 导入 26 家**（384 → 410；大 140、中 117、小 153）。每家都用程序自己的代码读到 3 条真实职位，看过公司名、标题、地点、正文后才导入：
- SuccessFactors：Amtrak、Deloitte Canada、Dominion Energy、Dynatrace、FortisBC、Hatch、NextEra Energy、Novo Nordisk、Nutrien、Pembina Pipeline、Purolator、Swiss Re、TransAlta、Vestas、Wawanesa、XPO
- Phenom：ABB、Bechtel、DHL、OpenText、Zimmer Biomet；Avature：Lenovo、National Bank of Canada、Siemens；Eightfold：Dexcom、Starbucks
- CSV 里这 26 行的平台写着“其他”。读哪个网站、用哪个解析器记在 `docs/directory-sites.csv`（AJ-211 补上），合并时和 CSV 一起给，见“复核包”的名录一行。
- 离 1000 家还差 590 家。六个平台目标里剩下的，几乎都卡在主机没有放行；其余要靠名录补充新公司。

**3. 同时读取**（`ats.crawl`、`_lane`、`_read_all`；设置 `ats.companies_at_once`，默认 12，1 是一个接一个）
- 限流没有放松：同一地址两次请求仍隔 `min_interval_s`；Greenhouse、Lever、Ashby、Workable、SmartRecruiters 各只有一条线；Workday 按 `wdN` 每组最多 3 家，其他平台每个最多 3 家。
- 429 或 503：同一组服务器上的公司一起等 20 秒、40 秒，之后对这个地址的请求间隔加倍（最多 30 秒）。Workable 一开始就隔 10 秒。
- 结果按名录顺序写出，同时读 1 家或 12 家存下来的内容一样；每 20 家报一次进度；中途停止会保留已读到的。
- **一次运行，不是可重复的结论**（本环境，410 家，默认设置；之后改过 Workable 的间隔，AJ-211 又改过读取规则，没有在最终版本上重跑整份名录）：**353 秒**，1,463 次请求，能连上的 335 家读通 332 家，没读通的 3 家都是 Workable 的 429；随后把 Workable 的间隔改成 10 秒，**另外单独**重跑，8 家全部读通，用时 360 秒，其中大部分是在等限流。Starbucks 的 429 靠退避读通。75 家被网络名单挡住，在能连上的机器上会再长一些，估计 5–10 分钟；1000 家按同样比例估计约 12 分钟。

**4. robots.txt**（`robots.py`，`Http.obey`、`_allowed`）：读 Workday、BambooHR、四个新平台和 `jsonld` 之前先查；不许访问就不读，运行时说明。403、401 当作不许访问，404 当作没有规则，其他错误当作这次没读到。于是 75 家没查过的 Workday 和 BambooHR，会在用户机器上自动查。Greenhouse 等七个平台走公开的职位接口，不查，已写进已知限制。

**5. 要放行的主机**（在环境设置的 Allowed domains 里加；`update_environment` 试过，被环境服务拒绝）
- Oracle：jpmc.fa.oraclecloud.com、careers.oracle.com、efet.fa.us2.oraclecloud.com、careers.honeywell.com、ehaa.fa.ca2.oraclecloud.com、evac.fa.us2.oraclecloud.com、ejis.fa.us6.oraclecloud.com、careers.staples.ca、fa-etus-saasfaprod1.fa.ocs.oraclecloud.com、jobs.nokia.com、elcn.fa.us2.oraclecloud.com、fa-euwp-saasfaprod1.fa.ocs.oraclecloud.com、eppr.fa.us2.oraclecloud.com、ekgn.fa.us6.oraclecloud.com、hdks.fa.ca2.oraclecloud.com、eklv.fa.ca3.oraclecloud.com、edel.fa.us2.oraclecloud.com、ehtc.fa.ca2.oraclecloud.com、hdox.fa.us6.oraclecloud.com、hdkk.fa.us6.oraclecloud.com、fa-eowa-saasfaprod1.fa.ocs.oraclecloud.com、careers.americanexpress.com、careers.marriott.com、careers.chubb.com、careers.schroders.com、jobs.dell.com、careers.firstenergycorp.com
- iCIMS：careers-kinaxis.icims.com、careers-trimac.icims.com、careersen-mackenzieinvestments.icims.com、search-careers.gm.com、careers.canadalife.com、careers.arm.com、careers.kpmg.ca
- SuccessFactors：jobs.scotiabank.com、jobs.rogers.com、jobs.telus.com、jobs.sobeyscareers.com、postings.sobeyscareers.com、careers.celestica.com、emploi.hydroquebec.com、jobs.sasktel.com、careers.ey.com、careers.pcl.com、jobs.biontech.com、careers.coastcapitalsavings.com、www.careers.zurich.com、careers.janushenderson.com、jobs.hydroone.com、kiewitcareers.kiewit.com
- Phenom：jobs.rbc.com、jobs.bmo.com、jobs.cvshealth.com、careers.geaerospace.com、jobs.bell.ca、careers.pnc.com、careers.franklintempleton.com、careers.fiserv.com、careers.cisco.com、careers.fourseasons.com、careers.dollartree.com、careers.aircanada.com、careers.axa.com、careers.hpe.com
- Eightfold：apply.careers.microsoft.com、jobs.twilio.com、bostonscientific.eightfold.ai、careers.atb.com、eaton.eightfold.ai、jobs.ericsson.com、jobs.arcadis.com、netapp.eightfold.ai、careers.fluor.com
- Avature：careers.lululemon.com、careers.pimco.com

**6. 请复核的人特别攻击**：`_read_all` 停止时会不会留下线程；`_lane` 有没有漏掉共用服务器的平台；`robots.Robots` 的通配符和最长匹配；`career_sites._country` 会不会把加州（CA）当成加拿大；`_place_in` 会不会从链接里读出错误的地点。

## AJ-180：`3484781` 名录、过滤、新克隆复验、发布演练
**1. 名录 397 → 384 家，进 1 出 14，改 2**（大 116、中 115、小 153）。分三步：派单指定的 `db52c5c`（`f0b3c6e` 导入，仍是 397 家），和做到一半时同一分支新推的 `3484781`（又撤 4 家，393 家），最后按决策 D8 撤下 SmartRecruiters 的 9 家。CSV 里这 9 行没有改，由 `directory._CLOSED` 挡住。CSV 两个版本都是 619 行，确信 617、待验证 2；与 `7734e41` 比共改 10 行，没有增删行。
| 公司 | 变化 | 核对 |
|---|---|---|
| Nymi | 待验证 → 收录（BambooHR） | 官方接口有 1 个职位，是通用投递；robots.txt 不限制 |
| Kraft Heinz | 收录 → 撤下，改为官网招聘页，平台读不了 | 它的 Workday 站 robots.txt 写着 `Disallow: /KraftHeinz_Careers/`，已自己看过 |
| Verizon、T-Mobile、Thermo Fisher Scientific、Zoom（`3484781`） | 收录 → 撤下，改为官网招聘页，平台读不了 | 四个 Workday 站的 robots.txt 分别写着 `Disallow: /verizon-careers/`、`/External/`、`/ThermoFisherCareers/`、`/Zoom/`，已自己查过 |
| Zocks、Trellis | Lever 欧盟地址 → 美国地址 | 欧盟地址返回 404；美国地址读到 20 个和 2 个职位，内容是同一家公司 |
| Nestlé、MEC | 仍待验证，只改备注 | 没有收录 |

- **对账**：确信且平台可读 401，减 5 家同名公司、dbt Labs、Beckman Coulter、Tim Hortons 和 SmartRecruiters 的 9 家 = 384。没收录 235 行：待验证 2，确信但平台读不了 216，按规则排除 17。
- **没有 Indeed、LinkedIn 来源**：619 行和 384 家的网址逐个查过。Osmow's 和 Silver Hotel Group 的备注提到官网链接到 Indeed，这两家没有收录。
- **整份实读**：384 家里能连上的 309 家全部读通（3 家 Workable 第一次返回 429，放慢后读通）；75 家被本环境的网络名单挡住。
- **更正**：`2a7c47b` 里这一条写过“能连上的 71 家 Workday 的 robots.txt 都允许访问”，**是错的**。检查脚本用的网址没有结尾的斜杠，匹配不上 `Disallow: /Zoom/` 这样的规则，漏掉了上面四家；全板实读时因此各读过它们的职位接口一次。脚本改好后重查，用 Kraft Heinz 作对照能查出来，能连上的 70 家里被禁止的正好是这四家，其余 66 家允许。
- **robots.txt 还没有查清的**：连不上的 58 家 Workday 和 17 家 BambooHR 没有查过，按 70 家里 4 家的比例，里面可能还有几家。能连上的 4 家 BambooHR、Greenhouse、Lever、Workable 不限制；Ashby 的接口对 robots.txt 返回 401，没有规则可看；SmartRecruiters 已按决策 D8 撤下。程序本身不检查 robots.txt，已写进已知限制。

**2. 过滤（`6b21fe8`）**：用自己写的句子试，查出这些写法会误淘汰，按 P0 修。16 个新测试在 `f0b3c6e` 上失败，12 个是对照（`tests/test_ways_in.py` 末尾）。
| 写法 | 以前 | 现在 |
|---|---|---|
| “Bonus points if you have 6+ years”“Extra points for…”“Even better if…” | 按 6 年淘汰 | 不算要求 |
| “Experience with 10+ years of historical data” | 按 10 年淘汰 | 不算要求 |
| “typically 10+ years for Staff, 7+ for Senior” | 按 10 年淘汰 | 提示 |
| “Analyst I: 1+ years… Analyst II: 5+ years…” | 按 5 年淘汰 | 按最低一级，提示 |
| “5+ years…; new graduates are welcome to apply” | 按 5 年淘汰 | 提示 |
| “We require 8+ years of experience.” | 放过，没有提示 | 淘汰 |

- 2,346 条真实职位（191 家公司，当天抓取，没有进仓库）对比前后：4 条结果变化，少淘汰 2 条（都是 Block），没有多淘汰的。再随机看了 45 条仍被淘汰的，全部有明确要求。
- 没有修，留给复核判断：“You might have 5+ years, or you might be just starting out”“Salary depends on experience: 5+ years … earns the top of the range” 仍会按 5 年淘汰。2,346 条里没有遇到。

**3. 新克隆复验**（`f0b3c6e` 安装，`6b21fe8` 跑流程；新的虚构人物 Robin Vale，真实 Ollama 0.40.26 和 `qwen3:8b`，4 核无显卡。Ollama 本体来自 conda-forge，因为本环境不能访问它的 GitHub release）
| 环节 | 结果 |
|---|---|
| 安装、`init`、`doctor`、`setup-model --pull recommended`、`setup-cloud` | 按 README 的命令，全部成功 |
| `resume import --save` | 2 分 23 秒；35 处逐字对上，1 处（电话）没对上，留空不猜 |
| 界面：填资料、导入答案、写故事、上传样本 | 都能保存；导入的 4 个答案逐字相同；13 个页面没有报错，没有外部请求 |
| 风格档案 | 模型 5 分钟超时（当时机器还在跑测试），只存了统计数据，见第 6 点 |
| 联网 | 用审计钩子记录简历和界面两步的连接：只有本机的 Ollama；结束后没有残留进程 |
| `run --sample samples/jobs.json --require-ollama` | 54 分 41 秒，42 次模型调用，没有改用规则。6 个样例职位：2 个被过滤，1 个精投（4 分），3 个快投（3 分）。只连本机 Ollama（153 次），结束后没有残留进程 |
| 材料逐句对照 | 2 封信、4 个答案里，经历、数字、工具全部有资料依据，Airflow、Docker、XGBoost 没有写进去。另有 2 句模型写的话不是经历：一句打算，一句向雇主提的问题。后者带了职位里没有的说法，见第 6 点。两封信都标着需审阅 |
| 答案质量 | 两个答案末尾堆了真实但不相关的句子，两个技术题用了同一段答案；都标着“需人工”，已在已知限制里 |
| `export --format both` | 简历 3 份、信 2 封，各有 Word 和 PDF，都是 1 页；抽看 2 份 PDF，排版正常 |
| `mark`、`followups`、`stats`、`calibrate`、`clean`、`models --check` | 正常；投递 10 天后提醒跟进 |
| 真实联网 | `discover` 读 7 个板（含 Nymi、Zocks、Trellis）51 秒；`import-url` 导入 Greenhouse、Ashby 各 1 个职位（以前没试过这条命令），Lever 的职位页被本环境的网络名单挡住；LinkedIn 链接被拒绝，没有发请求 |

**4. 发布演练**（在一次性副本里做，没有标签、没有推送、没有发布）
- 下载页：Chromium 里两种语言、电脑和手机宽度、浅色和深色共 8 种情况，每次只有本页和一张截图两个请求，没有外部请求、脚本、表单、cookie；没有横向滚动。
- 校验：把页面上的命令原样取出来跑，好文件显示 `OK`，改了一个字节的显示 `FAILED`，中英文页面都试过。用的是替身 zip：真 App 只能在 Mac 上打包，由 “macOS app” 检查负责。
- 改文字：删除本文件、两份更新日志填日期、README 和下载页去掉“还没有发布”之后，文档、下载页、名录和打包的测试都通过，没有别的文件引用本文件。
- 发布说明里每种语言有 5 个相对链接，贴到 Release 时要换成完整网址。

**5. B1 的新依据**：评分代码没有动，只在一次性脚本里换算法。先用规格 §3 的第 9、10、11 行验过脚本，再算上面那批里通过过滤的真实职位，零权重用 observed。
| 人物 | 职位 | 换成 A 后星级变化 | 换成 B 后星级变化 | 跨过 3 星或 4 星 |
|---|---|---|---|---|
| Alex Demo | 159 | 0 | 2 | 0 |
| 本次的虚构人物 | 184 | 2 | 6 | 0 |

真实职位里“只写了加分项”的只有 4 条和 6 条，这正是三种算法差别最大的情况，所以影响很小。局限：没有用模型清单，没有面试结果，两位都是虚构人物。

**6. 没有挡住发布、写进已知限制的 2 处（P2）**
- 信里模型写的提问可能带着职位没有说过的前提。这次是 “I am curious how the team validates their models without real-time data.”，职位没有提实时数据。事实核查管的是求职者自己的经历，不核对关于雇主的说法；信件总要人工审阅。
- 建立风格档案时模型 5 分钟没答完，只存统计数据，界面和命令行都不说明（`App.build_style` 里判断的是空值，而失败时存的是 `error` 或 `none`）。写作用的是统计数据，不受影响。

## AJ-172：AJ-141 对照、`7734e41` 名录、连不上的口径
**1. AJ-141 逐条对照**（README、发布说明、下载页，中英各一份；`test_the_public_pages_say_the_same_about_installing` 逐条检查六个文件）
| 要点 | 对照前缺什么 | 现在 |
|---|---|---|
| 0.1.0，尚未发布 | README 没有写 | 三处都有；更新日志标题写“尚未发布” |
| 下载路径 | README 和发布说明没有 | 都指向 GitHub Releases，文件名相同 |
| 下载物校验 | 只有下载页有 | 三处用同一条命令 |
| macOS、Linux，不支持 Windows，Python 3.12，macOS 14 | 齐 | 齐 |
| 安装命令 | 发布说明只有链接 | 三处同一段命令 |
| 推荐 Qwen3 8B，可自选，不保证质量 | 下载页没有“可自选、不保证”，发布说明只写了推荐 | 三处都有 |
| 云端自带 key，订阅不等于 key | 发布说明和下载页没有写订阅 | 三处都有 |
| 非商用许可 | 中文“不允许商用／商业使用”“源码可见／公开”混用 | 已统一 |
| 只读公司官网，不读招聘网站 | 下载页没有写 | 三处都有 |
| 下载页静态、不收集信息 | 齐 | 齐，见“AJ-157” |

**2. 名录 396 → 397 家**：`7734e41` 有 619 行，确信 616、待验证 3。与 `a1bfbab` 比改 12 行，没有增删行。
- **新收录 1 家**：Magna。以前的链接程序读不了，现在有了 Workday 直链，已实际读通。
- **由待验证改为确信但平台读不了 8 家**：HCA Healthcare、InnVest Hotels、Progressive、RVezy、St-Hubert、Vancity、Wayfair、eBay。eBay 的招聘板用 robots.txt 禁止自动访问，所以不收。
- **仍待验证、只改备注 3 家**：MEC、Nestlé、Nymi。
- **对账**：确信且平台可读 405，减 5 家同名公司、dbt Labs、Beckman Coulter、Tim Hortons = 397 家（大 125、中 120、小 152）。没收录 222 行：待验证 3，确信但平台读不了 211，按规则排除 8。
- **没有 Indeed、LinkedIn 来源**：CSV 619 行和名录 397 家的网址逐个查过，都不是招聘网站。Osmow's 和 Silver Hotel Group 的备注提到它们的官网链接到 Indeed，这两家没有收录。

**3. “连不上”改正：150 → 77 家**。150 是按平台推算的，没有实测，说多了。本环境的网络名单已放行一部分 Workday 和 BambooHR 网址，所以逐家实测：
- **320 家用程序自己的代码和默认设置读过，0 个错误**，共 103 个符合条件的职位。其中 74 家 Workday、BambooHR 另外看过职位内容，公司都对得上。
- **77 家被本环境的网络名单挡住**，依据仍是名录里的核实记录。已写进中英文更新日志的“已知限制”。
  - Workday 58 家：Abbott、Accenture、Alcon、Allstate、AltaGas、Amgen、Aritzia、AT&T、Bank of America、BD、Beneva、BlackBerry、Boeing、Brookfield、Capital One、Caterpillar、Centene、Cineplex、Citigroup、Comcast、ConocoPhillips、CrowdStrike、Desjardins、Edwards Lifesciences、EllisDon、Enbridge、General Mills、Gilead Sciences、HOOPP、iA Financial Group、Illumina、Intel、Invesco、Jabil、Johnson Controls、La Caisse、Labcorp、Mastercard、Medtronic、Memorial Sloan Kettering、Merck & Co.、Northland Power、NVIDIA、Ontario Teachers’、Palo Alto Networks、Prudential Financial、Red Hat、ResMed、State Street、Stryker、Sun Life、Suncor、The Home Depot、Travelers、U.S. Bank、Unilever、Visa、Workday。
  - BambooHR 17 家：AVNAN、Canadian Strategic Missions、CarbonCure、Convverge、Critical Environment Technologies、Encepta、FISPAN、Flare、FundThrough、Giatec Scientific、GVF Group、NorthStar Earth & Space、Rally Assets、SideFX、Thentia、Tulip、Xradar。
  - Lever 欧盟地址 2 家：Trellis、Zocks。

**4. 查出一个首次使用问题（P1，已修）**：实测 Workday 平均每家 18 秒，SmartRecruiters 13 秒，其他约 2 秒，一家接一家读完整份名录约 47 分钟，期间**一条进度都没有**，像卡死。以前的“4.5 分钟”是 Workday 几乎全被网络挡住时测的，不能再引用。
- 现在开始时说明多少家、约几分钟，之后每 20 家报一次进度，中英文都有；测试 `test_a_long_reading_says_how_far_it_is`。
- 抓取顺序和请求频率没有动。把不同网站放在一起同时读会快很多（实测脚本 12 路并行，320 家 3 分钟），但那是结构改动，冻结期不做，列给项目负责人决定。

## AJ-162（续）：`a1bfbab` 名录，377 → 396 家
推送前又来了 `f1d01cf` 和 `a1bfbab`（08:44 UTC），一起导入。619 行：确信 608、待验证 11。与 `3132a29` 比新增 17 行、改 43 行、删 1 行。
- **对账**：确信且平台可读 405，减去同样的 9 家 = **396 家**（大 124、中 120、小 152）。没收录 223 行：待验证 11，确信但平台读不了 203，按规则排除 9。
- **由待验证变为收录 2 家**：Procter & Gamble、Pattison Food Group（都是 Workday，本环境连不上）。
- **新行收录 17 家**，都用官方接口核对过：Alimentiv、Appnovation、Birch Hill Equity Partners、Black & White Zebra、Bree、Broadsign、CapIntel、FlightHub、Gore Mutual Insurance、Kensington Tours、North Vector Dynamics、Onex、Open Farm、Promise Robotics、Quadbridge、Saris AI、Versaterm。
- **改为确信但平台读不了 30 家**：AMD、AXA、Amazon、BioNTech、Charter Communications、Dassault Systèmes、Dollarama、Empire / Sobeys、Fairfax Financial、Fraser Health、Fujitsu、Goldman Sachs、Google、Hyatt、Jacobs、Juniper Networks、Kinaxis、Klipfolio、Longo's、Mappedin、McDonald’s、McGill University Health Centre、MetLife、Meta、Metro Inc.、Pizza Pizza、RONA、Recipe Unlimited、SAS Institute、Zurich Insurance。
- **只改备注 1 家**：National Bank of Canada。**删行 1 家**：Canadian Western Bank，已并入前者，原来就没有收录。
- **仍待验证 11 家**：HCA Healthcare、InnVest Hotels、MEC、Nestlé、Nymi、Progressive、RVezy、St-Hubert、Vancity、Wayfair、eBay。除 Nestlé 外，这次都改了备注。

## AJ-162：`3132a29` 名录（含 AJ-159）
AJ-159 要的 Unity、T-Mobile 等和 AJ-161 的 44 家在 08:26 UTC 一起推上来，所以两条派单合成一次导入。`3132a29` 有 603 行：确信 559、待验证 44。与 `be0b571` 比新增 13 行、改 99 行、没有删行。
- **对账**：确信且平台可读 386，减 Magna、5 家同名公司、dbt Labs、Beckman Coulter、Tim Hortons = **377 家**（大 122、中 110、小 145）。没收录 226 行：待验证 44，确信但平台读不了 173，按规则排除 9。
- **由待验证变为收录 13 家**。Workday 11 家：Bayer、Cleveland Clinic、Couche-Tard、Guardant Health、Ledcor、Ryder、T-Mobile、Takeda、Unity、Wells Fargo、Zoom；SmartRecruiters：Northwestern Medicine；BambooHR：GitKraken。
- **新行直接收录 13 家**：AppDirect、Behavox、BlueCat Networks、BrainStation、Geotab、Homebase、MineSense、Pelmorex、Quandri、ShyftLabs、SkyWatch、Thinkingbox、Tigera。
- **不收 Tim Hortons（P1）**：直链是母公司 RBI 的招聘板，里面还有其他品牌的职位。程序把一块板上的职位都记在名录里那家公司名下，按原样收录的话，汉堡王的职位会显示成 Tim Hortons，求职信也会写错公司。登记在 `directory._MIXED`，测试 `test_a_board_with_the_jobs_of_other_brands_is_not_listed_under_one_brand`。**请第二会话加一行 “Restaurant Brands International”**，用同一个直链，下次就能收。
- **Couche-Tard 用的是 Circle K 门店的招聘板**：Circle K 是它自己的品牌，所以收录，但职位会显示成 Alimentation Couche-Tard，而且只有门店职位。
- **改为确信但平台读不了 69 家**：ABB、Alberta Health Services、Amtrak、Apple、Bechtel、BioMarin、Boston Pizza、Boston Scientific、Burns & McDonnell、CGI、CSX、Cameco、Canada Life、Cedars-Sinai、Compass Group Canada、Costco、DHL、Deloitte Canada、Dexcom、Dominion Energy、Emerson、Epic Systems、FirstEnergy、Fluor、Ford、Fortinet、HDR、Hatch、Hologic、Honeywell、IBM、Janus Henderson、Johns Hopkins Medicine、KPMG Canada、L’Oréal、Lenovo、Loblaw、Mayo Clinic、Metrolinx、Microsoft、Munich Re、Myriad Genetics、National Bank of Canada、NetApp、NextEra Energy、Nokia、North West Company、Northwell Health、Nutrien、Oracle、PIMCO、Pembina Pipeline、Purolator、Quest Diagnostics、SAP、Shopify、Siemens、Stantec、Staples Canada、Swiss Re、Terracon、Tetra Tech、TransAlta、UCLA Health、Vestas、WSP、Wawanesa、XPO、Zimmer Biomet。多为 Oracle Cloud HCM、SuccessFactors、Avature、Eightfold、Phenom、iCIMS、Taleo。
- **仍待验证、只改备注 16 家**：AMD、AXA、BioNTech、Charter Communications、Empire / Sobeys、Fraser Health、Goldman Sachs、HCA Healthcare、Hyatt、Jacobs、McDonald’s、MetLife、Metro Inc.、Progressive、RONA、Recipe Unlimited。
- **核对**：14 家用官方接口看过公司名或职位介绍；12 家（11 Workday、1 BambooHR）在本环境连不上，依据是名录里的核实记录。

- **一条偶发失败，已查清，不是残留**：`test_setting_up_the_model_leaves_nothing_after_a_signal` 在全量里失败过一次。并行加压后抓到两次，占用端口的都是另一条测试自己的假程序：前一个退出后，系统把同一个空闲端口分给了它。现在假程序会报出自己的进程号，只有本测试的程序还在回应才算失败。改后并行跑 24 轮没有再失败；让停止函数失效时，相关测试仍会失败。

## AJ-157：下载页
开始时没有落地：仓库里没有下载页。规格全文没有收到，按派单写明的要求做：中英文、静态、不收集用户信息、有校验说明、不部署不发布。
- `docs/download/index.html` 和 `index.zh-CN.html`。页面写明 0.1.0 还没有发布，先给源码版的做法；App 和 `SHA256SUMS` 的说明是给发布之后用的。
- 没有脚本、表单、cookie 和外部资源，内容安全策略也禁止它们。Chromium 里看过四种情况：电脑和手机宽度、浅色和深色；除本页和一张截图外没有其他请求。
- 数字、命令、文件名和链接由测试对照 README、`companies.json` 和 `build_app.py`。校验命令在测试里真的跑一遍：好文件显示 OK，改过的显示 FAILED。
- **部署要等合并之后**：页面里的链接和源码命令都指向 `main`，现在的 `main` 还是旧版本。发布时要做的两件事写在 `AGENTS.md`。

## AJ-150：代 Codex 自查，`be0b571` 名录
| 线索 | 复现（在 `9e027c6` 上） | 修复 | 测试 |
|---|---|---|---|
| “yrs.” 后接大写技能名，丢了优先条件 | **P0**：“5 yrs. Python experience preferred.” 被当成两句，按 5 年淘汰 | 先当一句读。明确是愿望就不算要求；一句两句都说得通（“Minimum 5 yrs. Python preferred.”）就给提示 | `test_a_wish_is_a_wish_before_a_name_with_a_capital`、`test_what_may_be_one_sentence_or_two_is_a_note`；反例 `test_a_requirement_before_a_wish_still_drops_the_job` |
| 较短的 “2 yr exp” 路径被忽略 | **P0**：“5 years of experience, or 2 yr exp with a Master's degree” 按 5 年淘汰 | 简写的年限和同一句的其他路径一起比较 | `test_a_shorter_way_in_counts_in_its_short_form` |
| 自查新发现：括号里的愿望 | **P0**：“5+ years of experience (preferred)” 按 5 年淘汰 | 括号里只有愿望时，说的就是这个年限；“(banking preferred)” 仍算要求 | `test_a_wish_in_brackets_is_about_the_years`；反例 `test_a_wish_about_the_field_leaves_the_years_required` |
| 保存接口：设置 | **P1**：设置文件是 `{}` 时，选云端或本地模型会把文件写坏，界面打不开 | 所有入口都先校验整份新设置，再备份和写入；`{}`、`{a: 1}` 写法在括号里加 | `test_settings_in_braces_stay_readable`、`test_a_model_is_not_saved_over_settings_with_a_mistake` |
| 保存接口：资料、故事、答案 | **P1**：能存下界面读不回来的资料；故事项写错报 500；半个表情符号存成坏文件 | 保存和读取用同一套检查；拒绝时不写任何文件 | `test_a_refused_save_writes_nothing` |

另用脚本对所有保存接口发了 636 种请求：要么 400 且没有写文件，要么存下后所有页面都能读。164 条真实职位的结果没有变化。

**名录**：`be0b571`（590 行：确信 463、待验证 127），包含 `7eb2090`。与 `8f2a015` 比新增 10 行、改 80 行、没有删行。
- 对账：确信且平台可读 359，减 Magna、5 家同名公司、dbt Labs、Beckman Coulter = **351 家**（大 111、中 104、小 136）。没收录 239 行：待验证 127，确信但平台读不了 104，按规则排除 8。
- 由待验证变为收录 53 家。Workday 39 家：AGF、AIG、Adobe、Banner Health、BlackRock、Bristol Myers Squibb、Broadcom、CPP Investments、Canadian Tire、Cigna、Danaher、Elevance Health、Eli Lilly、FedEx（只有加拿大 FedEx Express 的招聘板）、Fidelity、GE HealthCare、GSK、HP、Humana、Insulet、Intact、Kimberly-Clark、Kraft Heinz、Manulife、Morgan Stanley、Novartis、OMERS、PayPal、Pfizer、Philips、Regeneron、Roche、Salesforce、Sanofi、T. Rowe Price、Thermo Fisher、UPS、Verizon、Walmart。Greenhouse 7 家：Alnylam、Coinbase、Dropbox、Natera、SolarWinds、Sweetgreen、Wiz。SmartRecruiters 4 家：AECOM、AbbVie、Intuitive Surgical、Reitmans。其他：Acuity Insights（Workable）、Sprott（BambooHR）、Veeva（Lever）。
- 新行直接收录 10 家：AltaML、Digital Extremes、Fullscript、Gumloop、Mistplay、Nakisa、RAVL、SkyBox Labs、Tali AI、Trolley。
- 共板不收录 1 家：Beckman Coulter 用的是母公司 Danaher 的招聘板，已登记在 `directory._SHARED`。
- 改为确信但平台读不了 21 家：Booster Juice、Cactus Club、Certn、Coast Hotels、DAVIDsTEA、Earls、Groupe Germain、Home Hardware、IGM、Laurentian Bank、Leon's、London Drugs、Mackenzie、Meridian、Osmow's、SaskTel、Silver Hotel Group、Sleep Country、The Brick、The Keg、White Spot。
- 仍待验证、只改备注 5 家：Canadian Western Bank（已并入 National Bank）、InnVest Hotels、Kinaxis、MEC、Nestlé。
- 核对：23 家用官方接口看过公司名或职位介绍；40 家（Workday、BambooHR）在本环境连不上，依据是名录里的核实记录。
- 新的已知限制：SmartRecruiters 每家只看前 2,000 个职位，影响 AECOM 和 AbbVie。

## AJ-147：共板冲突与 `8f2a015` 名录
**AJ-146 复核清单没有收到**：远程只有 aj038、aj082、aj091、aj139、b1-spec 五个 codex 分支，PR 没有新评论。到了先读全文，再逐条改。

**共板（dbt Labs / Fivetran）**：dbt Labs 已并入 Fivetran，官网职位页链接的就是 Fivetran 的招聘板。导入会让同一批职位出现两次，所以只保留 Fivetran，决定登记在 `directory._SHARED`。没登记过的共板仍会让整份名单停下。

**`8f2a015`**（580 行：确信 378、待验证 202；与 `f1318a3` 比新增 24 行、改 46 行、没有删行）：
- 对账：确信且平台可读 295，减 Magna、5 家同名公司、dbt Labs = **288 家**（大 71、中 88、小 129）。没收录 292 行：待验证 202，确信但平台读不了 83，按规则排除 7。
- 由待验证变为收录 11 家：Aviva Canada、CI Financial、Clarity、Clio、COBS Bread、Giant Tiger、Instacart、Pet Valu、PocketHealth、Snowflake、Zscaler。
- 新行直接收录 24 家：Achievers、Arteria AI、Assent、Behaviour Interactive、Benevity、BioBox、Caseware、Faire、Ideogram、Kabam、Kepler Communications、Later、Maple、Moment Energy、Osedea、PointClickCare、PolicyMe、ShareGate、Smile Digital Health、SurveyMonkey、Tenstorrent、Visier、Vooban、Wave。
- 改为确信但平台读不了 23 家（链接指向 SuccessFactors、Oracle、iCIMS、Dayforce、JazzHR、Rippling 等）：Aldo、Arolytics、ATB、Black & McDonald、Blue J、Calgary Co-op、Choices Markets、Coast Capital、Cozey、Definity、Etsy、EXP、FortisBC、Mary Brown's、Moxies、nesto、PCL、Purdys、Symend、Tangerine、Trimac、Unito、Wajax。
- 仍待验证、只改备注 12 家：Acuity Insights、Home Hardware、Klipfolio、London Drugs、Longo's、Mackenzie、Mappedin、Meridian、Pizza Pizza、RVezy、St-Hubert、Vancity。
- 核对：29 家用官方接口看过公司名或职位介绍，都是同一家公司。没能核对的 6 家：5 家 Workday（Aviva、CI、Clio、Giant Tiger、Pet Valu）在本环境连不上，COBS Bread 的 Workable 接口两次限流。依据是名录里的核实记录。

## AJ-143：AJ-139 规格逐条结果
规格全文：`codex/aj139-spec`（`01cb730`）的 `docs/aj139-spec.md`，复核的是 `49afacc`。9 条都先复现、再修。新测试在 `49afacc` 上失败、现在通过。
| 编号 | 级别 | 修复 | 测试 |
|---|---|---|---|
| Y1 “or” 在行尾、行首或独占一行；“Alternatively” | P0 | `filters.one_requirement`：先把缩写、折行和 “or” 接成一句，再判断 | `test_ways_in.py`：3 种要求 × 8 种换行 × 4 种缩写 |
| Y2 学历缩写（BSc、B.S.、M.S. 等）、PhD 或其他条件 | P0 | 缩写与全称同等对待；“PhD 或……” 给提示，不淘汰。“MS Excel” 不算学历 | `test_abbreviated_degrees_…`、`test_something_instead_of_a_phd_is_a_note` |
| Y3 学历没填 | P0 | 没有任何学历时提示你确认；只有本科而硬性要求 PhD 仍淘汰 | `test_a_degree_that_is_not_filled_in_is_a_question`（8 种空值） |
| Y4 “Preferred” 标题吞掉上一行的年限；`yr. exp.`、`yoe` | P1 | 标题不再和上一行相接；含糊的简写给提示 | `test_a_plain_requirement_still_drops_the_job`、`test_ambiguous_shorthand_…` |
| F1 报错引用设置值 | P1 | 设置在读取和保存时用同一套检查，报错只写字段、范围和改法；日志和任务记录去掉 Python 报错里的值 | `test_a_wrong_setting_is_named_but_not_quoted`（32 种，含 CLI）；另把示例设置里每一项换成 5 种错误类型，没有泄漏 |
| F2 列表代替映射、故事记录写错 | P1 | 读取和保存一致返回 400，写明文件、字段和第几条；空文件与 `[]` 区分；旧测试矩阵改用真实的 `story_bank.yaml` | `test_a_wrong_record_is_named_by_its_place` 等 |
| F3 编码、`!!int` | P2 | 所有入口都提示改存 UTF-8；类型不符会指出行号 | `test_another_encoding_…`、`test_a_value_of_the_wrong_type_…` |
| S1 `setup-model` 启动 Ollama 时收到信号 | P1 | 启动和登记之间不处理信号；命令结束时停掉自己启动的全部程序，你自己开的不动 | `test_setting_up_the_model_leaves_nothing_after_a_signal`（两个命令 × 3 个时机 × 3 种信号） |
| D1 名录数字 | P2 | 数字标明来源提交；dbt Labs 登记为与 Fivetran 共板，不挡导入，其他没登记的共板仍会停下 | `test_the_published_count_is_the_shipped_one`、`test_a_company_that_moved_to_anothers_board_…` |

164 条真实职位重跑：淘汰、提示、保留的结果都没有变，只有 1 条多读出一个年限。

**名录 `f1318a3`**（与 `c79c01e` 比，改 23 行，没有增减行）：
- 收录 12 家：Ashby、AstraZeneca（平台由 SmartRecruiters 改为 Workday）、CIMA+、CSL、Johnson & Johnson、Mass General Brigham、Moderna、Rapid7（由 Greenhouse 改为 Workday）、SentinelOne、St. Jude、Vanguard、Vertex。Ashby、CIMA+、SentinelOne 用官方接口核过；9 家 Workday 在本环境连不上，依据是名录里的核实记录。
- 不收录 1 家：dbt Labs 已并入 Fivetran，用的就是已收录的 Fivetran 招聘板。
- 确信但平台读不了 9 家：ServiceNow、OpenText、Starbucks、Novo Nordisk、Providence、Mount Sinai、FUJIFILM Healthcare、Nutanix、Dynatrace。
- 仍待验证 1 家：Nestlé。

## AJ-131 / AJ-136：四条线索的自行复现与修复
AJ-128 的清单没有推送，已由 `codex/aj139-spec` 取代，结果见上面的“AJ-143”。派单里提到的四条当时只当线索，下面是自己复现的结果。

修复 `2b0a9cf`，之前 `b787d3c`，共 33 个新测试在之前的版本上失败。
| 线索 | 复现结果 | 修复 | 对抗测试 | 仍存的已知限制（P2） |
|---|---|---|---|---|
| 损坏的 YAML 进响应和日志 | **P1**：设置页的部分接口返回 500，响应和日志都引用文件原文；`!!int 内容` 这类写法不算 YAML 错误，读任何数据文件都会把内容写进日志 | 所有读取都走 `config.parse_yaml`，只报行号；服务器再兜底一层。非 UTF-8 的设置和资料文件也有了明确提示 | `test_settings_files.py::test_a_damaged_file_is_reported_without_its_text`（13 种，12 个失败）；另用脚本试过 17 种损坏、5 个文件、几乎所有接口（下载、联网的除外），没有泄漏 | 数据库损坏仍是 Python 报错 |
| 旧学习信里的旧姓名进云端请求 | **P1**：没有署名来源的旧答案，末行、句中、标题里的旧姓名 20 种写法有 18 种放行 | 来源不明的旧答案，有相邻的两个大写开头的词、邮箱或很短的末行，就只在本机使用 | `test_reused_letters.py::test_a_name_from_before_you_changed_it_stays_here_in_every_kind_of_answer`（12 个失败）；反例 `test_an_old_answer_without_a_name_still_goes` | 宁可多留：“Google Sheets” 也会让旧答案留在本机，要你确认。句子中间单独的名或姓认不出 |
| 跨行、`yr.` 缩写的年限 | **P0**：“2 yrs. of experience” 的句点被当成句子结尾；换行后的 “or …” 被拆开，都按大的年限淘汰 | 先接上缩写、折行和 “or” 开头的行 | `test_eligibility.py::test_one_of_several_ways_in_goes_to_you`（7 个失败）；反例 `test_a_clear_minimum_still_drops_the_job` | “5 yoe”、“5 yr exp” 现在会提示（AJ-143 Y4） |
| 子进程登记前收到 SIGTERM | **P1**：夜间调优脚本在登记前收到信号会残留；界面退出时，解压 Ollama 的程序不会跟着结束 | `local_models.Helpers`：启动和登记之间不处理信号，退出时一起结束；界面收到第二个信号也不会跳过清理 | `test_ending.py`：`test_a_signal_during_the_nightly_tuning_leaves_nothing`、`test_closing_the_app_ends_an_unpacker_and_starts_no_other` | 强制结束（SIGKILL）拦不住 |

**CI**：`4b06b3f` 的 Linux 测试（51742631839）和 macOS app（51742631848）通过；macOS 测试排队 15 分钟没有分到机器，被 GitHub 取消，0 个步骤。没有重跑，由更新的提交接替。

**名录**：`copilot/company-directory` 当时最新是 `c79c01e`（556 行，确信 298、待验证 258）。用 `directory.merge` 试运行：新增 0、差异 0，`companies.json` 不变（241 家）。没导入的 315 行：待验证 258，确信但平台读不了 51，按规则排除 6（Magna 和 5 家同名公司）。这个提交只改了 OpenText、Starbucks、CIMA+ 三行的备注，都仍是待验证。

## AJ-129：关闭清单（Codex、Iris 核对用）
每行可以单独核对：把测试文件拷到“之前”那个提交上运行，标出的测试会失败；在 HEAD 上全部通过。
```bash
git worktree add --detach /tmp/before 4b06b3f
cp tests/test_eligibility.py tests/test_new_attacks.py /tmp/before/tests/
(cd /tmp/before && PYTHONPATH=/tmp/before/src python -m pytest -q tests/test_eligibility.py tests/test_new_attacks.py)
```

**一、AJ-126 的四项严重问题**（修复 `4b06b3f`，之前 `18d9453`，当时共 57 个失败）
| # | 级别 | 问题 | 对抗测试 | 仍存的已知限制（P2） |
|---|---|---|---|---|
| 1 | P0 | “硕士 3 年，或本科 6 年”“< 5 years” 被误淘汰 | `test_eligibility.py`：`test_one_of_several_ways_in_goes_to_you`、`test_an_upper_limit_is_no_minimum`；反例 `test_a_clear_minimum_still_drops_the_job` | 只认年限和学历的常见写法；读不出的写法可能没有提示 |
| 2 | P1 | 实习职称写成正式职称 | `test_new_attacks.py`：`test_however_the_title_and_the_sentence_are_written`（44 个失败，24 个真实职称的反例通过） | 只查职称表里的词；两件真事错误拼接时，部分情况要靠检查模型 |
| 3 | P1 | 导入链接、职位页面的凭据进日志和错误提示 | `test_new_attacks.py`：`test_nor_when_you_import_a_link_or_list_job_pages` | 只认常见的参数名（key、token、auth、sig 等）；自造的参数名认不出 |
| 4 | P1 | 导入时职位名伪造日志行 | `test_new_attacks.py`：`test_the_log_of_an_import_is_one_line_too` | 没有已知的 |

**二、三项 P2 的处理：都能低风险直接修，已修**（修复 `b787d3c`，之前 `4b06b3f`，12 个失败；测试都在 `test_eligibility.py`）
| 项 | 现在的行为 | 测试 | 仍存的已知限制 |
|---|---|---|---|
| “PR is not sufficient” | 永久居民被淘汰；公民通过；没填的提示 | `test_canadian_citizens_permanent_residents_and_permits` | 只认 “PR/permanent residents … not sufficient/eligible/accepted/qualify” 一类写法，其余照旧通过 |
| 加拿大身份没填 | “must be eligible to work in Canada” 给出提示，不淘汰 | 同上 | 只说 “valid work permit”、没有写 “to work in Canada” 的句子没有提示 |
| 分号隔开的多条年限路径 | 按较低的算，并提示较高的 | `test_one_of_several_ways_in_goes_to_you`；反例 `test_a_clear_minimum_still_drops_the_job` | “5 years required. Alternatively, a Master’s and 2 years.” 这样分成两句、第一句又没有写学历的，仍按大的算 |

- 顺带修了一个误淘汰：没有加拿大工作许可的人遇到 “If you are not authorized to work in Canada, we will sponsor you.” 会被淘汰，现在只提示。
- 自查时发现第一版会误淘汰永久居民（“or PR (expired PR cards are not accepted)” 等 4 种写法），推送前已改，反例在同一个测试里。
- 164 份真实职位描述重跑：只有 1 份改变，从误淘汰变成提示（“M.S. … 4+ years …; or a Ph.D. … 2+ years”），即分号那一项在真实职位里发生过。
- 过滤规则和提示有变化，评分公式没有动。

**三、AJ-097 十四项**：逐行见下一节的表。那张表是实现者自己补的证据，**不是**原清单。原派单和十四例的回执后来在 AJ-200 里找到了，结论以“AJ-208”第 4 点为准，AJ-097 已关闭。

**四、AJ-123 的四个 P1**（修复 `18d9453`，之前 `612f792`，44 个失败）：见“AJ-123”一节的表。

## AJ-126：11 个过滤主题 + 3 项 AJ-099 的证据表
**更正（AJ-208）**：这张表是当时没有派单时自己拼出来的，和 AJ-097 无关；AJ-097 的结论见“AJ-208”第 4 点。第 5、6 行（多条路径、必须与优先）在 AJ-200 里重新打开，已在 AJ-208 修好。下面是当时的原文。

**先说缺口：AJ-097 的清单从来没有收到。** 远程没有对应分支，派单里也没有逐项内容。记录里唯一的“14 项”是 Codex 的 AJ-046（过滤与资格，6 个 P0、6 个 P1、2 个 P2），`codex/aj046-spec` 也没有推送过，只在 AJ-050 派单里列了 11 个主题名。下表按这 11 个主题，加上 AJ-106 派单点名的 3 项（派单说它们属于 AJ-099）。加起来恰好 14 行，**但这不证明它们就是 AJ-097 的十四项**：请对照原清单，把缺的发过来。

| 主题（来源） | 修复提交 | 对抗测试 | 仍存风险 |
|---|---|---|---|
| 1. 永久居民、公民、绿卡（AJ-050） | `39afe9f` | `test_eligibility.py::test_us_citizens_green_cards_and_blanks`、`test_canadian_citizens_permanent_residents_and_permits` | “PR is not sufficient” 已在 `b787d3c` 修好；少见的否定写法照旧通过 |
| 2. non-citizen（AJ-050） | `39afe9f` | `test_only_the_choices_of_the_form_count_as_a_status` | 没有已知的 |
| 3. 没填身份（AJ-050） | `39afe9f` | 同 1、2 | “must be eligible to work in Canada” 没有提示，已在 `b787d3c` 修好 |
| 4. 年限上限（AJ-050） | `39afe9f`、`4b06b3f` | `test_an_upper_limit_is_no_minimum` | 本批查出 `< 5 years`、`≤ 5 years` 被当成至少 5 年而误淘汰，已修 |
| 5. 多条路径 OR（AJ-050） | `39afe9f`、`4b06b3f` | `test_one_of_several_ways_in_goes_to_you` | 本批查出 “Master’s with 3 years, or Bachelor’s with 6 years of experience” 和分行写法误淘汰，已修。分号隔开的已在 `b787d3c` 修好；分成两句、第一句没有写学历的仍按大的算 |
| 6. 必须与优先（AJ-050） | `39afe9f` | `test_extras_and_other_peoples_years_ask_nothing`、`test_a_clear_minimum_still_drops_the_job` | 没有已知的 |
| 7. 注册、在读学生（AJ-050） | `39afe9f`、`2d3dde2` | `test_a_professional_register_is_no_school`、`test_hard_rules.py` 的学生部分 | 没有已知的 |
| 8. 地点不明（AJ-050） | `2d3dde2`、`41c738f` | `test_hard_rules.py::test_a_location_that_names_no_city_is_not_out_of_range`、`test_a_job_in_several_places_needs_one_that_suits_you` | 国外的现场职位只提示、不淘汰（原有设计） |
| 9. 美国工作许可与住在美国（AJ-050） | `39afe9f` | `test_us_work_permits_are_not_us_addresses` | 没有已知的 |
| 10. 招聘网站零请求（AJ-050） | `f344ddc`、`39afe9f`、`4e35c72` | `test_job_sites.py`、`test_no_spelling_of_a_job_site_gets_through`、`test_where_links_lead.py` | 名单靠域名维护，新的招聘网站要加进 `identity.py` |
| 11. 职位名评分（AJ-050） | `39afe9f` | `test_titles_match_in_their_usual_spellings`、`test_a_short_keyword_is_a_word_not_a_part_of_one` | 罕见缩写会漏；公式没有动，等 B1 决定 |
| 12. P0 改名后的旧署名（AJ-099） | `b95152b`、`3f08afc` | `test_reused_letters.py`（125 个） | 你自己写进正文的姓名是正文的一部分，会随正文发送 |
| 13. P1 重复 YAML 与凭据进备份（AJ-099） | `b95152b`、`3f08afc` | `test_settings_files.py`（199 个） | 注释里的凭据要有字母和数字、至少 8 位才认得出 |
| 14. P1 一个程序异常中断清理（AJ-099） | `b95152b`、`3f08afc` | `test_ending.py`（44 个）；AJ-123 真实进程 11 种情况 | 两个信号同一瞬间到达时，等待中的命令可能晚一步结束 |

AJ-055 另外修的（被过滤的职位重判、加拿大身份、担保要求、中文职位名）见该节。

### AJ-123 新测试的覆盖盲区
| 盲区 | 结果 |
|---|---|
| 资料里的职称写成 “Data Analyst, Summer Intern”“(Work Term)” 等 8 种；句子写成 “My Data Analyst role at …”“Data Analyst at Northwind, I …” 等 8 种 | **P1，已修**：64 种组合里 44 种能绕过上一批的修复。真的是 Data Analyst 的人，24 种组合全部照常通过 |
| 按链接导入（`import-url`）和逐页读取的招聘板，凭据写进日志和错误提示 | **P1，已修**：所有日志行统一经过 `hide_link` |
| 导入时的日志行带着职位名里的换行和终端代码 | **P1，已修**：所有日志行去掉控制代码 |
| 过滤规则（AJ-123 没有覆盖） | **P0，已修**：上表第 4、5 项的误淘汰。164 份真实职位描述重跑，只有 1 份结果改变（“PhD 3+ / MS or MA 6+ / BS or BA 8+”，以前没读到年限，现在提示） |

新测试放到 `18d9453` 上有 57 个失败，修复后全部通过。仍未覆盖：Windows、非英文的求职信、真实云端服务、招聘板改版后的页面。
P2，不修：`resume import` 途中按 Ctrl+C 会打印一段 Python traceback，数据没有损坏。

## AJ-123：对抗预审 `740497e` 之后的提交（由修复者做，不能代替 Codex）
攻击写成 `tests/test_new_attacks.py`，原样放到 `612f792` 上有 44 个失败，修复后全部通过。

| 重点 | 怎么攻击 | 结果 |
|---|---|---|
| 公司链接带凭据 | 9 种写法 × 4 种平台：`user:密码@`、密码里有 `@`、只有密码、`?api_key=`、`&access_token=`、`#token=`、没有 `https://`、`%40` | **P1，已修。** AJ-115 只处理了提示；密码 36/36 仍写进 `output/bronze/*/raw/searches.jsonl`，换写法时提示和日志也有。现在统一经过 `privacy.hide_link`。`settings.yaml` 里你自己写的不动 |
| 信件无编造 | 30 句新编造（换雇主、换单位、加结果、加头衔、加学历），检查模型一律点头 | **P1，已修。** “Data Analyst Intern” 写成 “As a Data Analyst at Northwind” 能通过；`facts._smaller` 现在要求保留 intern、assistant、junior 等词。其余只剩下一类，见下一行 |
| 同上，真实 qwen3:8b | 8 句“真话换宾语”（如把展示的“流失分析”换成“天气表”），4 句真话 | 8 句全部挡住：3 句由程序，5 句靠模型的判断和引文核对。模型乱点头时，这一类里有 5 句会通过，程序自己分不出。4 句真话误删 1 句 |
| 逐职位进度 | 职位名里放换行、终端转义序列、反向书写符 | **P1，已修。** 招聘页能伪造日志行、控制终端；现在 `Job` 的职位名、公司、地点只有一行可见字符，职位编号不变 |
| 断网提示 | 40 家里任一家在前 8 次的任何位置应答（空、404、坏 JSON、缺字段）；自己加的 10 家全部失效 | 应答：不误停。**自己的链接全失效：P1，已修**，原来会报“没有网络”并且不读名录；现在至少 3 种平台、其中 2 种是公共地址（Greenhouse 等）才停 |
| `setup-model` 后启动 Ollama | 真实进程：坏文件、没有执行权限、不应答、一启动就退出、回答乱码、500、中途死掉、TERM、INT、连发两次 TERM、用户自己开着、两个命令共用而先启动的先结束 | 无问题。每次都没有残留进程，用户自己的 Ollama 还在，没有模型时改用规则完成 |
| 首次运行的错误提示 | 15 种坏输入：坏 PDF、坏 DOCX、随机文件、空文件、非 JSON、LinkedIn 链接等 | 9 种一两句说明，1 种（写错命令）是用法提示；5 种仍是 Python 错误文字：GBK 编码的设置或档案、数据库损坏、样例 JSON 写错、配置档名写错。P2，没有泄露内容，写进已知限制 |

另记（P2，早于本批）：有激活的配置档时，`llm.local.host` 不起作用，要写在 `local_model` 里；已改正 `config/settings.yaml` 的注释。

## 给 Codex 的独立复核包（AJ-115）
**范围**：`740497e`（AJ-106 批）和它之后到 PR 最新提交的全部改动：`git diff ffaa69c..HEAD`（含 AJ-106），或 `git diff 740497e..HEAD`（只看 AJ-110 到 AJ-115）。最新提交号和三项 CI 的运行编号写在 PR 说明的 “For the reviewer” 一节，每次推送后更新。只读复核，不需要真实 key；所有测试离线、用临时文件夹。

准备：`python3.12 -m venv .venv && .venv/bin/pip install -e ".[dev,ui,cloud]"`。“旧代码上”指把新测试文件（含 `tests/conftest.py`）放到所写提交上运行。

| 重点 | 怎么复现 | 应该看到 | 旧代码上 |
|---|---|---|---|
| 1. 跨申请署名（P0，G07、G20） | `.venv/bin/python -m pytest -q tests/test_reused_letters.py`。要自己构造：确认一封程序署过名的信，改姓名，再给另一个职位生成信件，拦截发往云端的请求 | 125 个通过；请求里没有新旧姓名，来源不明的信只在本机使用 | 见“AJ-091”“AJ-106”两表 |
| 2. YAML 重复键（P1，G08） | `… tests/test_settings_files.py`（199 个）。自己构造：同一个 key 写两次、用 `<<` 合并键盖住、把 key 写进注释，再从界面或命令行保存设置 | 拒绝保存，只报行号，`config/.backups/` 里没有新文件 | 同上 |
| 3. Ollama 退出清理（P1，G09） | `… tests/test_ending.py`（44 个）；真 Mac：`macOS app` 工作流。自己构造：`accuratejob run` 刚启动 Ollama 时按 Ctrl+C，或发两次 SIGTERM | `pgrep -f "ollama serve"` 没有本程序启动的进程；你自己开的 Ollama 还在 | 同上 |
| 4. `setup-model` 后再启动 | `… tests/test_from_zero.py`（29 个）。真实 Ollama：`accuratejob setup-model --pull recommended`，确认没有进程，再运行 `accuratejob resume import 简历.txt` | 先打印 “Started Ollama for this run”，日志是 “Method: Local model”，结束后没有进程 | `740497e`：24 个失败，5 个对照通过 |
| 5. 首次运行的错误提示 | `… tests/test_first_errors.py`（39 个）。手动：没填档案就 `run`；`HTTPS_PROXY=http://127.0.0.1:9 accuratejob run`；设置文件里少写一个引号；`setup-model --use 没下载的模型` | 一两句说明，没有 traceback；断网约 5 秒停下；写错的设置不引用内容 | `740497e`：30 个失败，9 个对照通过 |

**请特别攻击**：`ats.crawl` 的提前停止会不会在网络正常时误停（条件：前 8 家全部连不上，且至少 3 种平台，任何一次应答都取消）；`cli._explained` 会不会遮住程序自身的错误；自动启动 Ollama 会不会留下进程或碰到用户自己开的；`discovery._unread` 会不会把链接里的密码写进报告。

**数字口径**：
| 数字 | 含义 | 可以写在哪里 |
|---|---|---|
| **1502** | 随程序提供、每次运行会读的公司（`companies.json`） | README、更新日志、发布说明、界面只用这一个 |
| 401 | CSV `3484781` 里“确信”且平台可直接读取的行；减 5 家同名公司、2 家共板的（dbt Labs、Beckman Coulter）、Tim Hortons 和 SmartRecruiters 的 9 家 = 384；加 AJ-201 自己导入的 26 家 = 410；AJ-215 撤下 Bolt = 409；AJ-220 导入 1,093 家 = 1502 | 只在本文件 |
| 75 / 334 | AJ-220 之前的 409 家里，本程序还没有实际读过 / 实际读通的公司（75 + 334 = 409）；1502 家的数见“AJ-220” | 75 在更新日志的已知限制 |
| 1 | CSV 最新 `d4f9d36` 里待验证的行（MEC），没有收录 | 只在本文件 |
| 618 / 619 | CSV `d4f9d36` 里“确信”的行 / 总行数。它比 `3484781` 只改了一行：Nestlé 由待验证改为“确信、解析器不支持”。它的招聘页对程序返回 403，不收 | 只在本文件 |

**冻结**：从 AJ-115 起只修 P0、P1，其余写进两份更新日志的“已知限制”。

## AJ-110：新克隆，按 README 中英文各走一遍（真实 Ollama 0.40.25 + qwen3:8b，4 核无显卡）
| 环节 | 结果 |
|---|---|
| 安装、演示、`init`、`doctor`、`setup-model`、`setup-cloud` | 中英文命令完全相同，都成功；推荐 Qwen3 8B、其他模型不保证质量、自带 key 由服务商收费，界面、命令行、README 说法一致 |
| `setup-model --pull recommended` | 真实下载 1 分 55 秒，写入设置，结束后没有残留进程。Ollama 本体来自 conda-forge：本环境不能访问它的 GitHub release |
| `run` 实时抓取，全部 241 家 | 4 分 21 秒，260 次请求；能访问的 162 家都有应答，55 个符合条件的职位，8 个进队列。79 家（60 Workday、17 BambooHR、2 EU Lever）被本环境的网络名单挡住，不是程序出错。LinkedIn、Indeed 请求 0 次 |
| 虚构人物的简历、风格 | 模型解析简历 2 分 16 秒，39 处全部逐字对上原文；风格档案 1 分 50 秒 |
| 打分、信件 | 6 个样例职位：1 个精投（4 分）、1 个快投（3 分）、4 个被过滤，整轮 53 分钟（前 23 分钟多在逐词生成技能权重，之后有缓存），30 次模型调用。信件 117 词，每句都有资料依据；模型写进草稿的“有 Airflow、Docker 经验”（资料里没有）等句子都被删除。PDF、Word 导出各 1 页。查出 1 个 P2，按冻结规则写进已知限制：短答案末尾会堆上真实但不相关的句子（如技术难题的回答里出现图书馆工作），都标着“需人工” |

查出并修复（测试 `tests/test_from_zero.py`）：
- **`setup-model` 结束后 Ollama 不在运行，README 的下一步 `resume import`、`style build`、`models --check` 就悄悄改用规则。** 现在凡是要用模型的命令，以及界面里的解析简历和风格档案，都会启动已安装的 Ollama，用完停掉。
- 只有本地模型时 `models --check` 把 `auto` 标成不可用；LM Studio 等程序里的模型不能解析简历。
- 名录里有多少家没读到、你自己加的哪家没读到，以前只在日志里，现在写进总结。
- 没有显卡时一轮要几十分钟而没有任何输出，现在逐个职位显示进度。
- 没用模型时还说“模型没有给出可用回答”；`auto` 的说明没有中文；`--install-ollama` 在脚本里或被 GitHub 拒绝时的提示。
- README 英文版补上中文版已有的 6 处说明。

## AJ-112：首次运行的错误提示、支持的系统（测试 `tests/test_first_errors.py`）
| 情况 | 以前 | 现在 |
|---|---|---|
| 没装 Ollama | `verify-ollama` 是 traceback | 一句原因，加 `accuratejob setup-model` |
| 模型没下载 | “连不上” | “程序在运行，但没有下载或加载这个模型”；`--use` 选了没下载的模型会给出下载命令 |
| API key 无效 | `AuthenticationError 401` | 加一句：检查 `.env` 里的 key，再重新启动。用替身服务验证；key 没有写进任何文件 |
| 断网 | 逐个试完 241 家（几分钟）后 traceback | 前 8 家（至少 3 种平台）都连不上就停，约 5 秒；已有的待处理职位照样继续。`github fetch`、`--install-ollama`、`--pull` 也各有一句说明 |
| `setup-model` 后 `resume import` | 改用规则 | 自动启动 Ollama，用完停掉（真实 Ollama 验证） |
| 没填档案就运行、文件不存在、设置写错 | traceback | 一句话；设置写错时给出行号，不引用内容。`-v` 仍显示完整 traceback，程序自身的错误也照旧 |

- 支持的系统：macOS 全部；Linux 源码版；Windows 不支持（用到 `fcntl` 和信号），程序说明后退出。中英文 README、发布说明、更新日志一致。
- macOS app：CI 在真 Mac 上把 zip 解压、用 `open` 打开、检查窗口、跑样例、导出、重启。“仍要打开”只能由项目负责人在自己的 Mac 上试。窗口截图在该次运行的 artifact `window` 里，保留 7 天（本环境下载不了）。

## 合并、回滚
**合并**：Codex 复核通过 → 最后一个提交删除本文件，等检查全绿 → Squash and merge → 看 `main` 的 CI。发布另行决定。

**删除本文件的时机**：Codex 复核完、二改结束之后（AJ-097 已关闭，见“AJ-208”第 4 点），作为合并前最后一个提交；删除后再等一次三项检查。删早了，复核的人就没有步骤可看。

**发布时要做的**（逐条清单在 `docs/release-checklist.md`；合并后另行决定，文字部分演练过，见“AJ-180”第 4 点）：两份更新日志填日期、README 和下载页去掉“还没有发布” → 打 `v0.1.0` → 在 Apple 芯片的 Mac 上打包 → 在 `dist/` 里生成 `SHA256SUMS` → 连同 zip 放到 Release。下载页里“发布后”“发布之前”（“When 0.1.0 is out”“Until then”）的句子也要一起改。`docs/release-notes.md` 贴到 Release 时，相对链接要换成完整网址。

**回滚**：合并前 `main` 是 `d0a8f17`。合并后有问题，在 PR 页点 Revert（或 `git revert <squash 提交>`）再合并，不要强推 `main`。在 `d0a8f17` 上实际试过：旧版能直接读新版升级过的数据库和设置（`queue`、`stats`、`run`），不用转换。要知道的：
- 旧版不认识“已关闭”状态，这些职位不会显示，数据还在。
- 旧版没有本次的隐私和事实核查修复；有 API key 的人回滚后请用 `--profile local`。
- 已经发布过时，把 release 标为不推荐并发修正版，不要移动标签。

## AJ-091 规格逐项（分支 `codex/aj091-spec`，`a859703`）
新测试先在旧代码 `4e35c72` 上原样运行，再在修复后运行。

| 项 | 改了什么 | 测试 | 旧代码上 |
|---|---|---|---|
| P0 签名随复用的信发给云端（G07、G20） | 写信时记录签名是不是程序加的（`auto_signature`），经学习和界面保存一直带着；成为下一封信的底稿前在本机去掉（`tailoring/signature.py`）；最终稿原样保留。来源不明（旧版本学习的、改过名的、正文里也有姓名的）只在本机使用，并在报告里说明 | `test_reused_letters.py`，含 Codex 附录用例 | 附录用例原样运行：已批准的 2 个失败，未批准的 2 个对照通过。扩展测试 81 个中 71 个失败 |
| P1 G08 重复名称 | 新旧设置里任一层有重复名称就拒绝，只报行号；被后值或合并键盖住的 key 也查得出 | `test_settings_files.py::test_a_replaced_value_is_found_too` 等 | 25 个失败（含新函数本身的 1 个） |
| P1 退出清理 | 一个程序停不掉不影响其他的；没停掉的留在列表里再试；总等待有上限；错误只写类型 | `test_ending.py` | `OSError` 直接中断清理 |
| P1 `offline` 名称 | 自己定义的 `offline` 保留本地模型，但不上云 | `test_model_default.py::test_your_own_offline_profile_keeps…` | 4 个失败 |
| macOS 检查 | 增加：模型程序没有应答时退出、应用刚打开就结束（0、0.3、1 秒） | `scripts/check_app.py` | 不适用 |

规格之外查出并修复：
- `run` 和 `nightly` 命令在启动或使用 Ollama 时收到 SIGTERM（注销、关机），会把 Ollama 留在后台。界面在 `4e35c72` 上没有这个问题，和 Codex 的结果一致。
- `ui --native` 没装 pywebview 时，写完提示后永远不退出。

已知限度：两个信号在同一瞬间到达时，操作系统可能把它们都交给数值库的线程，正在等待的命令要等到下一步才会结束。

## AJ-106：对抗自查（Codex 额度用完，由 Claude 代做）
新测试原样放到 `ffaa69c` 上：91 个失败、256 个通过；修复后全部通过。**这是修复者的自查，不能代替 Codex 的独立复核。**

| 范围 | 在 `ffaa69c` 上还能复现的 | 修复 | 测试 |
|---|---|---|---|
| P0 改名后的署名（G07、G20） | 程序用旧名签名 → 改名 → 你在信末手工换成新名 → 批准复用：新名发给云端，两家服务都一样。改过两次名、重音或撇号的编码不同时也会。旧版定稿里“this is 姓名”或句末的姓名漏判。姓名恰好也是正文里的词（May Grant）时，签名没有被记录 | 旧名和现在的名字都去掉；签名处还剩像姓名的行就只在本机使用；比较前统一编码 | `test_reused_letters.py`：`…in_place_of_the_old_signature`、`…between_two_changes…`、`…accent…`、`UNCLEAR` 新增两例 |
| P1 凭据进备份（G08） | 注释里的 key，以及 `token`、`hf_token`、`passwd`、`credentials`、`openai_key` 这些名称；语法有误的文件里写在下一行的值 | 名称范围扩大；注释里像 key 的值也拒绝；`max_tokens`、`title_keywords` 不受影响 | `test_settings_files.py`：`KEYS` 新增 13 例 × 4 种保存方式 |
| “配置”页显示凭据（G09） | 值写在下一行、列表里、下一级、别名后，或名称经转义时原样显示 | 按 YAML 结构遮盖，正则只用于注释和有语法错误的文件 | `test_it_is_not_shown_either`（25 例，17 例旧代码失败） |
| P1 清理中断 | 查询状态第一次成功、第二次出错时，后面的程序不再被停止 | 每次查询都单独隔离，只问一次 | `test_one_that_fails_at_any_question…`（4 种调用 × 第 1、2、3 次） |

复查后没有发现问题的：G07 重试时带的检查意见，凡是引用个人原文的都有冒号前缀，发往云端时原文会被去掉；日志里没有出现凭据；`run`、`nightly`、窗口在各时刻收到信号的测试全部通过。
已知限度：注释里的凭据要同时有字母和数字、至少 8 位才认得出；你自己写进答案正文的姓名是正文的一部分，会随正文发送（`docs/network.md` 已写明）。

## AJ-099 / B1：评分规格（分支 `codex/b1-spec`，`bfc4e04`）
规格本身没有选公式。现在的评分结果没有变：样例职位的数据库每一列（含 `match_detail`）与 `4e35c72` 相同，只有运行编号和临时路径不同。

| 规格要求 | 做了什么 | 测试；旧代码 `4e35c72` 上 |
|---|---|---|
| §1、§3、§7 固定现有结果 | §1 的 3 行（含档位）、§3 “Existing” 列 19 行 × 两种下限、清单 0/1/2/3 条、6 个样例职位 | `test_score_baseline.py`；28 个数值用例在旧代码上也全部通过 |
| §4 配置校验 | `skill_priority_weights` 写成 `false`、`0`、`[]`、`""` 或重复写会报错，不再悄悄用默认值；界面、命令和程序内构造的设置用同一个检查；报错不带内容，出错时不写文件、不备份 | `test_settings_files.py`；这五种写法旧代码全部接受 |
| §4 解释一致 | 已知技能不足 3 项（无模型 5 项）时，理由里写明按必备技能补足、每项算一半；一项都没有时写明 0.50 是中性值；“覆盖不到 40%” 改为“技能覆盖低于 0.40”，因为那个数包含补足的部分 | 3 个说明用例在旧代码上失败 |
| §2 公式、§3 A/B、零权重策略、§5 重复计分、§6 版本与重算 | **没有做**，都会改变评分或依赖选定的公式 | 等项目负责人决定 |

**给项目负责人的决策依据**（只用规则、不改产品代码，零权重用 observed）：
- 6 个样例职位在现有 / A / B 三种算法下星级全部相同，只有一个职位的 B 从 0.767 变为 0.741。样例区分不出好坏，**不能凭它选公式**。
- 真正有区别的是“只写了加分项”的职位：4 项全中时现在是 0.558、3 星、快速档；A 和 B 都是 0.733、4 星、重点档。选 A 或 B 会让重点档变多。
- A 和 B 的区别在于必备技能缺失、加分项全中时：无模型下 A 是 0.20（触发最高 2 分），B 是 0.50（不触发）。
- 选之前需要：一批真实职位（最好有面试结果），看跨过 3 星、4 星的有哪些。

## 规格在哪里
- AJ-038（十三项二改 + 第 5 步 + 48 场景）：分支 `codex/aj038-spec`，提交 `890dd65189b06c29b4a85b43e1b944f5e0ad7071`，文件 `docs/aj038-spec.md`。取法：`git fetch origin codex/aj038-spec && git show FETCH_HEAD:docs/aj038-spec.md`。20 项 NO-GO（G01–G20）在第 1125–1166 行。
- AJ-046（14 项过滤与资格）：规格分支 `codex/aj046-spec` 截至本次更新还不存在。AJ-055 由 Claude 自己复审，结果见下。

## 已完成（提交号）
- AJ-028 / AJ-037：本地模型必须在本机、编造经历第 1–4 步、名录门禁与 101 家、移除招聘网站抓取。
- AJ-045：旧 `offline` 设置迁移到 `local`，不会打开云端写作；AJ-038 十三项（P01–P13）；第 5 步 `393c0d8`（逐句结论 + 引文由代码核对 + 只交付确认过的文字）。
  - P06/P08 `c4f4edd`，P07 `723d000` 和 `8e3f0ce`，其余见 `git log`。
- AJ-048：AJ-017 的 #12、#15、#16、#17 在 `30ac729`；#19 的报告本来就写明用的是 `qwen3:4b-instruct`；#18 就是合并前删除本文件。README 中英文同步。
- AJ-052：发布自检，见下。

## AJ-055 (1)：过滤与资格的对抗性复审（39afe9f，测试 `tests/test_eligibility.py`，另有 `tests/test_hard_rules.py`）
| 级别 | 复审前的问题 | 现在 | 测试 |
|---|---|---|---|
| P0 | “公民或绿卡持有人”淘汰了绿卡持有人；`non-citizen`、`Canadian citizen` 因含 citizen 被当成美国公民 | 只认表单里的选项；公民、永久居民、工签分开判断（`eligibility.py`） | `test_us_citizens_green_cards_and_blanks`、`test_only_the_choices_of_the_form_count_as_a_status` |
| P0 | 没填美国身份时直接淘汰 | 提示确认 | 同上 |
| P0 | “最多 5 年”“少于 5 年”“不超过5年”被当成至少 5 年 | 识别为上限，不淘汰 | `test_an_upper_limit_is_no_minimum` |
| P0 | “硕士加 2 年，或本科加 5 年”按最大值淘汰；一帖多级别也是 | 按最低途径判断，并提示 | `test_one_of_several_ways_in_goes_to_you` |
| P0 | “Ideally 5+ years”“(preferred)”标题、经理或导师的年限被当成硬性要求 | 不算 | `test_extras_and_other_peoples_years_ask_nothing` |
| P0 | “registered with FINTRAC / Professional Engineers”被当成在读学生 | 不算 | `test_a_professional_register_is_no_school` |
| P0 | “Vancouver, BC or Toronto, ON”只看第一个省，选了 ON 的人被淘汰 | 任一地点合适即可 | `test_a_job_in_several_places_needs_one_that_suits_you` |
| P0 | 有美国工作许可的人仍因 “must be authorized to work in the US” 被淘汰 | 许可与居住地分开判断 | `test_us_work_permits_are_not_us_addresses` |
| P1 | 被过滤的职位永远不会重判，改了资料或规则也回不来 | 每次运行重判（`db.reopen_filtered`） | `test_a_job_the_filters_left_out_returns_when_your_profile_changes` |
| P1 | 加拿大公民、永久居民、工签、担保要求完全不看 | 对照个人资料判断 | `test_canadian_citizens_permanent_residents_and_permits`、`test_an_employer_that_does_not_sponsor` |
| P1 | “5+ years required, Python preferred” 因含 preferred 被整句放过 | 只看年限所在的部分 | `test_a_clear_minimum_still_drops_the_job` |
| P1 | 全角域名 `linkedin。com` 绕过招聘网站拦截 | 先规范化再判断 | `test_no_spelling_of_a_job_site_gets_through` |
| P2 | 职位名的复数、ML/AI/BI 缩写、中文职位名匹配不上；关键词 “ai” 命中 maintenance | 已修 | `test_titles_match_in_their_usual_spellings`、`test_a_short_keyword_is_a_word_not_a_part_of_one` |

模型失败后的重试（456d87f）复查没有发现新问题，测试在 `tests/test_model_failure.py`。
已知限制：明确在国外的现场职位（如 “New York, NY”）在“加拿大任何地方”规则下只提示、不淘汰，这是原有设计。

## AJ-055 (2) / AJ-058：云端写作 G01–G20 重判
19 项关闭，1 项未验证。
**G07、G08、G20 曾按 AJ-082 和 AJ-091 重开；G08、G09、G20 在 AJ-106 自查中又查出漏洞并修好。四项都等 Codex 复核。**

| 编号 | 条件 | 判定 | 证据 |
|---|---|---|---|
| G01 | 正常风格档案禁止云端写作 | 关闭 | `test_release_gate.py[style profile]` |
| G02 | 不完整风格档案禁止外发 | 关闭 5eddc82、ed02fd5 | `test_cloud_scope.py::test_any_part_of_a_style_profile_keeps_writing_here`、`test_release_gate.py[a piece of a style profile]` |
| G03 | 写作样本禁止外发 | 关闭 5eddc82 | `test_cloud_scope.py::test_the_cloud_gets_one_answer_and_the_posting`、`test_release_gate.py`（MARKSAMPLE） |
| G04 | personal_writing 全程本地 | 关闭 2b331ae | `test_local_only.py::test_personal_writing_refuses_cloud_models`、`test_personal_writing.py` |
| G05 | 本地任务拒绝远程地址和错误后端 | 关闭 2b331ae、bab4bfd | `test_local_only.py`、`test_local_gate.py`、`test_release_gate.py[remote local model / cloud model as local]` |
| G06 | 向量的私人数据不外发 | 关闭 bab4bfd | `test_two_ollamas.py`、`test_local_only.py::test_a_cloud_embedding_model_gets_nothing` |
| G07 | 重试不会重新外发私人数据 | 关闭 5eddc82 | `test_cloud_scope.py::test_after_a_failure_nothing_goes_back`、`test_a_failure_later_on_locks_too`、`test_release_gate.py[cloud stops half way]`；重开后：`test_signature.py`、`test_no_cloud.py` |
| G08 | 设置流程不保存 API key | 关闭 8e3f0ce | `test_privacy.py::test_the_interface_never_shows_a_key_from_the_settings_file`；重开后：`test_settings_files.py` |
| G09 | 日志、报告、界面隔离密钥 | 关闭 723d000、8e3f0ce | `test_privacy.py`、`test_release_gate.py`（全部输出文件和日志查 key） |
| G10 | API key 只交给必要进程 | 关闭 bab4bfd、AJ-058 提交 | `test_privacy.py::test_programs_that_need_no_key_get_none`、`test_the_tuning_program_gets_no_keys_and_its_error_no_text` |
| G11 | OpenAI 空、拒绝、截断 | 关闭 | `test_cloud_writing.py` |
| G12 | Claude 空、拒绝、截断 | 关闭 | `test_cloud_writing.py` |
| G13 | 默认云端模型真实可用 | **未验证，阻塞** | 需要真实 API key 各跑一次；`llm.py` 的 `CLOUD` |
| G14 | 事实许可独立于匹配分 | 关闭 c4f4edd | `test_relations.py` |
| G15 | 否定、归属、数字、动作核验 | AJ-200 重新打开（弱检查模型放行拼接的经历），AJ-208 修了一部分，AJ-212 又找到数字、指代和受众的缺口，AJ-215 二改，**等 Codex 复核后才算关闭** | `test_aj212.py`、`test_aj200_facts.py`、`test_relations.py`、`test_sentence_verifier.py`（A、C 组）、`test_invented_experience.py` |
| G16 | 检查失败不放行 | 关闭 393c0d8；AJ-208 加了 Markdown、Word、PDF 三种导出的检查 | `test_aj200_facts.py`、`test_sentence_verifier.py`（B 组）、`test_fact_delivery.py`（D01–D04） |
| G17 | 没有模型时保留原文 | 关闭 | `test_fact_delivery.py` |
| G18 | 重试耗尽保留原文 | 关闭 393c0d8 | `test_fact_delivery.py`、`test_cloud_scope.py::test_no_local_model_either_keeps_your_text` |
| G19 | 离线云端客户端测试 | 关闭 | `test_cloud_writing.py` |
| G20 | 全链路隐私和事实验收 | 关闭，AJ-088 扩充；AJ-208 加了导出检查 | `test_aj200_facts.py`、`test_release_gate.py`（9 种情形 × 两家服务：请求、姓名、文件、日志、导出、夜间） |

## AJ-056：名录（`copilot/company-directory` 的 `e7223f3`）
495 行：207 行“确信”，288 行待验证。207 行里 165 行的链接程序能读，**全部导入**（原 101 家不变，新增 64 家；大 58、中 37、小 70）。差额 64 家以前没收，唯一原因是确信度后面带备注。
- 门禁：确信度的词后面可以跟一个括号备注，但链接本身必须解析出受支持的招聘板；备注里有“待验证、未确认、无法访问、404、not verified”等存疑说法仍然拒收。测试在 `tests/test_directory.py`。
- 收录但当前没有职位的 8 家：BenchSci、Ada、ZayZoon、FISPAN、FundThrough、Prodigy Education、BlueDot、CarbonCure。Brookfield 的接口在核验时被限流，职位没有实测。
- 仍排除的 42 家“确信”行，平台程序读不了（Magna 的入口也不支持，Kaiser 的链接不是 https）：RBC、BMO、Scotiabank、American Express、CVS Health、UnitedHealth Group、Kaiser Permanente、GE Aerospace、Magna、Rogers、TELUS、Bell、Marriott International、Atlassian、JPMorgan Chase、PNC Financial Services、Franklin Templeton、Chubb、Fiserv、Cisco、Twilio、Chipotle、Hilton、Four Seasons、Air Canada、Celestica、Canadian Natural Resources、Hydro-Québec、EY Canada、Co‑operators、Fairmont Hotels & Resorts、Arm、Dell Technologies、Hewlett Packard Enterprise、Eaton、Hydro One、Ericsson、Kiewit、Arcadis、R.J. Burnside、Helcim、Axonify
- 其余 288 行没有人确认过。

## AJ-088：AJ-082 规格逐项（两项 P0 在 `c5823ad`，其余在它之后的提交）
规格：分支 `codex/aj082-spec`，`31e5ea8`，`docs/aj082-spec.md`。附录 14 个用例原样运行：`f94c44f` 上 14 个失败，原因和规格写的一致；现在 14 个通过。演示数据的评分与 `f94c44f` 完全相同。

| 项 | 改了什么 | 测试 |
|---|---|---|
| P0-01 签名进了云端重试 | 草稿始终不签名，最后一次外发之后才在本机加姓名；交付记录对应签名后的文字；检查意见里带姓名的也不外发 | `test_signature.py`（两家服务，求职信和简历要点两条路，含 Word/PDF） |
| P0-02 自定义 `local` 让夜间上云 | 所有覆盖之后再强制去掉云端；`allow_cloud` 只认 `true`；本地模型保持不变；`local` 任何情况都不上云 | `test_no_cloud.py`（两家 × 6 种配置档 × 本地可用、不可用、出错，加整晚运行） |
| P1-06 SDK 自己重发 3 次 | `max_retries=0` | `test_no_cloud.py::test_the_anthropic_package_does_not_send_it_again`、`…after_that_one_request…` |
| P1-07 key 被复制进备份 | 所有保存设置的入口走 `App._save_settings`，先查原文件和新内容，再备份 | `test_settings_files.py` |
| P1-03 域名指向内网 | 每次连接只解析一次，任一地址不是公网就拒绝，并只连检查过的地址；重定向同样 | `test_where_links_lead.py` |
| P1-01 退出时正在启动 Ollama | 启动和登记是一步；退出后不再启动、不再探测；强制结束后也等进程消失 | `test_ending.py`（真实子进程） |
| P1-02 macOS 应用检查 | 增加：应用启动的每个进程都消失、两个端口都释放 | `scripts/check_app.py`，结果见发布清单 |
| P1-05 `--config` 改错文件 | `setup-cloud`、`setup-model`、`ui` 都用指定的文件 | `test_settings_files.py` |
| P2-02 “已保存”说成“正在用” | 命令和界面都区分两者 | 同上 |
| P1-04 关闭方法写错 | 按实际请求重写 `docs/network*.md`；示例直接从文档取出来测 | `test_off_switches.py` |
| P2-01 文档措辞 | CHANGELOG、README、网络清单、本文件 | `test_docs.py` |
| P1-08 权重导致除以零 | 拒绝负数、非数字、超过 1、两项都为 0；只剩零权重的一类时按该类平均 | `test_settings_files.py` |

- 通过代理访问时由代理解析域名，只能检查链接里写的地址；已写进文档。VPN 软件的虚构地址（198.18.x.x）会被当成内网，也已写明。
- 设置文件里已经有 key 时，界面不能保存任何设置，要先自己打开文件删掉那一行。这是规格的要求。
- GitHub 的 macOS 机器紧张时，任务排队 15 分钟后会被取消，报 “not acquired by Runner”，代码没有运行；重跑失败的任务即可。

## AJ-089：AJ-017 十九项逐项关闭证据
当初报告里的原例重放 22 条，全部符合预期；表中每个测试都单独跑过并通过。**18 项关闭；#18 留到合并前。**

| # | 当初的问题 | 修复提交 | 测试（`tests/`） | 判定 |
|---|---|---|---|---|
| 1 | 编造经历通过检查 | `393c0d8`、`c4f4edd`、`0c0126f` | `test_invented_experience.py`、`test_relations.py`、`test_sentence_verifier.py`、`test_fact_delivery.py` | 关闭 |
| 2 | 对加拿大人开放的职位被淘汰 | `2d3dde2`、`39afe9f` | `test_hard_rules.py::test_jobs_open_to_canadians_are_not_rejected`、`test_hard_rules.py::test_remote_jobs_for_the_us_only_are_still_rejected`、`test_eligibility.py` | 关闭 |
| 3 | 模型出错后职位永久丢失 | `456d87f` | `test_model_failure.py` | 关闭；权重问题见 AJ-088 |
| 4 | “本地”模型可能在别的电脑上 | `8411ac3`、`2b331ae`、`bab4bfd` | `test_local_only.py`、`test_local_gate.py`、`test_two_ollamas.py`、`test_ollama_host.py` | 关闭；P0-02 见 AJ-088 |
| 5 | 没有证据也能得 3 分 | `47d7e75` | `test_evidence_counts.py::test_a_title_match_alone_is_not_a_quick_job`、`test_evidence_counts.py::test_unmet_requirements_alone_are_no_evidence` | 关闭 |
| 6 | 资格不明确就淘汰 | `2d3dde2`、`39afe9f` | `test_hard_rules.py::test_what_the_company_is_doing_is_not_a_student_requirement`、`test_hard_rules.py::test_only_a_clearance_you_must_already_have_rejects`、`test_hard_rules.py::test_a_remote_job_without_a_place_goes_to_a_person`、`test_student_only.py` | 关闭 |
| 7 | 真正的硬性要求漏掉 | `2d3dde2` | `test_hard_rules.py::test_us_citizenship_is_found_in_its_usual_wordings`、`test_hard_rules.py::test_a_required_phd_is_found_in_its_usual_wordings`、`test_hard_rules.py::test_year_requirements_in_both_directions` | 关闭 |
| 8 | 重复或无关的证据抬高分数 | `47d7e75` | `test_evidence_counts.py::test_three_wordings_of_one_skill_count_once`、`test_evidence_counts.py::test_a_quote_about_something_else_is_no_evidence` | 关闭 |
| 9 | `ats merge` 没有试运行 | `aaaf309` | `test_directory.py::test_the_command_says_what_it_would_do`、`test_directory.py::test_a_failed_write_leaves_the_old_file`、`test_directory.py::test_nothing_is_overwritten_silently` | 关闭（整份替换或不写；没有另做备份，文件在 Git 里） |
| 10 | 待验证的行被导入 | `09f1596`、`f87a7c9` | `test_directory.py::test_a_row_nobody_has_verified_stays_out_even_with_a_readable_link` | 关闭 |
| 11 | 一条坏的招聘板让抓取停止 | `aaaf309` | `test_directory.py::test_a_board_that_cannot_be_read_does_not_stop_the_others` | 关闭 |
| 12 | API key 可能进日志 | `30ac729`、`723d000` | `test_privacy.py` | 关闭；G08 见 AJ-088 |
| 13 | 接受同等经验时仍封顶 3 分 | `47d7e75` | `test_evidence_counts.py::test_an_accepted_equivalent_replaces_the_degree` | 关闭 |
| 14 | “Python, not Java” 仍算缺 Java | `47d7e75` | `test_evidence_counts.py::test_the_rejected_alternative_is_no_skill`、`test_negation.py` | 关闭 |
| 15 | 外国同名城市当成加拿大 | `30ac729` | `test_multi_resume.py::test_location_country_code_and_sparse_skill_evidence` | 关闭 |
| 16 | `init` 建的 `.env` 权限太宽 | `30ac729` | `test_privacy.py::test_init_makes_a_key_file_only_you_can_read`、`test_desktop.py` | 关闭 |
| 17 | CI 与文档不一致，dspy 测试被跳过 | `30ac729`、本次提交 | `test_tuning.py`、`test_voice.py` | 关闭：README 已改正，可手动触发；Linux 上现在安装 dspy，3 个被跳过的测试会运行 |
| 18 | `docs/handoff.md` 是内部文件 | — | — | **未关闭，按计划**：合并前最后一个提交删除 |
| 19 | 实验报告用的是 4B 模型 | `937ea62` | — | 关闭：`reports/experiments/REPORT.md` 第 3 行写明用的是 `qwen3:4b-instruct`，不是推荐的 8B，且样本太少 |

## AJ-081：名录复核与 PR #3 全 diff 自审
- 名录 `c79c01e`：298 行确信、258 行待验证，247 行平台可读。和上一版相比只改了 OpenText、Starbucks、CIMA+ 三行的备注，`companies.json` 不变，仍是 241 家（247 减 Magna 和 5 家同名公司）。
- 自审：diff 里没有 TODO/FIXME、调试语句、合并冲突标记；15 份文档的 52 个链接中，站内链接和锚点全部有效（6 个外部网址没有访问）；设置文件的每一项都有代码在用。
- 用虚构人物的数据在新克隆里实际执行 README 命令表的每条命令，修了：
  - `setup-cloud --use openai` 保存成功，但显示的还是换之前的 Claude 模型。
  - README 英文版的 `--profile` 写法会报错；代码框里的命令缺 `.venv/bin/`；`github fetch` 没写可以带用户名。`tests/test_docs.py` 现在检查前两种。
  - `nightly` 在没有模型时打印整段 traceback，看起来像崩溃；现在只写原因。
  - 删掉 5 处没人用的代码。
- `import-url` 只用测试验证过（本环境打不开雇主职位页）；`--pull`、`--use` 在 AJ-110 真实执行过；`--install-ollama` 没有真的下载过（本环境不能访问它的 GitHub release）。

## AJ-073 / AJ-075：发布清单终版（0.1.0）
**总判定（AJ-111/112 更新）：代码 GO，合并暂缓（NO-GO）到 Codex 复核。** 已知的 P0、P1 都已修。自查在上一批“已关闭”的 P0 里又查出漏洞，所以独立复核不能省。合并前还要：① 最新提交三项 CI 全绿；② Codex 复核 AJ-091、AJ-106、AJ-110、AJ-112 四张表；③ Iris 确认 AJ-097 除已点名的三项外没有别的；④ 最后一个提交删除本文件。B1 公式不阻塞合并。

| 项目 | 判定 | 依据 |
|---|---|---|
| 从零安装（README 中、英文各一遍） | GO（`da35b8d`） | Linux、Python 3.12 新克隆，命令直接从 README 提取，全部成功；真实 Ollama 和 qwen3:8b 走完全程（AJ-110）；命令表逐条执行过（例外见 AJ-081）；全量测试通过 |
| README 与界面一致 | GO | 中英文 README 里提到的按钮和页面名在界面里都找得到；站内链接、锚点有效 |
| 自动测试覆盖 | GO | dspy 相关的 3 个测试以前在 CI 里总被跳过，现在 Linux 上会运行 |
| 首次运行的错误提示 | GO | 见“AJ-112” |
| 支持的系统 | GO | macOS、Linux；Windows 不支持，见“AJ-112” |
| 自动测试 | GO（`ffaa69c`） | `CI` 运行 51717778255：ubuntu 2,299 个、macOS 2,298 个全部通过；macOS app 运行 51717778281 通过，含应用刚打开就结束、模型程序没有应答时退出。之后的提交看 PR |
| 评分 | GO（保持现状） | 现有结果固定成回归测试，见“AJ-099 / B1” |
| macOS 应用打包、打开、重启 | GO（`c5823ad`，运行 51709988143） | 第二次启动从 35.7 秒降到 1.0 秒。 新工作流 `macOS app`（`.github/workflows/app.yml`，脚本 `scripts/check_app.py`）：真 Mac 上打包、打开、看到窗口、跑样例、导出、重启后数据还在。第一次跑就查出一个真缺陷并修复：按 Cmd+Q 或收到结束信号时，Python 的收尾不执行，界面启动的 Ollama 会留在后台（`server._clean_up_when_the_app_ends`、`tests/test_app_ends.py`） |
| macOS 首次启动的“仍要打开” | 未验证，需项目负责人本机 | CI 机器上的应用没有“从网上下载”的标记，步骤见下 |
| 公司名录 | GO | CSV `c79c01e`：556 行，298 行确信，其中 247 行平台可读；减 Magna 和 5 家同名公司 = 241 家收录，和 `ae79c59` 时相同（后来的提交只改了不可读公司的说明） |
| 密钥与个人数据 | GO（AJ-111 重查） | 所有分支的全部历史和当前文件都没有密钥；邮箱都是示例地址 |
| 隐私默认、联网清单 | GO | `docs/network.md`，`tests/test_docs.py` 检查代码里的新网址必须写进清单 |
| 抓取安全 | GO（本批修复） | 公司页面里的 `file://`、本机和局域网链接原来会被打开，现在拒绝：`ats.refuse_private`、`tests/test_outside_requests.py` |
| 依赖漏洞 | GO，留意 | pillow 13.0.0 的 CVE-2026-137940 还没有修复版本；本程序和 reportlab 都不用出问题的 `ImageMath`。有新版后 `uv lock --upgrade-package pillow` |
| 版本号 | GO | `pyproject.toml`、`__init__.py`、`uv.lock`、更新日志、User-Agent 都是 0.1.0（User-Agent 原来写 0.2，已改为读取版本号）。没有任何 tag 或 release |
| 许可证、README、更新日志、发布说明草案 | GO | 中英文由测试核对一致 |
| 键盘 Cmd+Q、点红色关闭按钮、任务运行中取消退出、真实 Ollama 的子进程 | 未验证，需项目负责人本机 | CI 用系统的退出请求和 SIGTERM，Ollama 用的是替身 |
| 真实 Claude / OpenAI 写作（G13） | 未验证 | 用户决定先不验证；写进已知限制 |
| 删除本文件（AJ-017 #18） | 合并前最后一个提交 | 见“下一步” |

**项目负责人 在自己的 Mac 上要做的**（约 10 分钟，需要 macOS 14 以上）：按 README “macOS App” 打包；把 `dist/` 里的 zip 用浏览器上传再下载一次（这样才有“从网上下载”的标记），解压后双击；被拦下后到“系统设置 → 隐私与安全性”点“仍要打开”；确认窗口打开、能跑样例。

**合并顺序建议**：CI 与 macOS app 全绿 → 最后一个提交删除本文件，等 CI → Squash and merge → 看 `main` 的 CI → 发布另行决定（两份更新日志填日期、打 `v0.1.0`、Mac 上打包、用 `docs/release-notes.md` 作说明）。`copilot/company-directory` 和各个 `codex/*-spec` 是工作数据，不合并。

## AJ-072：名录更新到 `ae79c59`，查出 5 家同名错配
当时（`ae79c59`，后来是 298 + 258）：556 行 = 291 行“确信” + 265 行待验证。`companies.json` 从 223 家变为 **241 家**（大 64、中 64、小 113）。
- 247 与 241 的差：247 条是“确信”且平台不是“其他”。减 Magna（写 Workday，链接是官网页面，程序读不了）= 246；再减 5 家同名错配 = 241。
- **同名错配**（CSV 指加拿大公司，招聘板是另一家公司；`directory._NAMESAKES` 会一直拒收，测试 `test_the_board_of_a_namesake_stays_out`）：
  - 新增里不收：Lightspeed（`ashby:lightspeed` 是伊利诺伊州的建筑机器人公司）、Ritual（`greenhouse:ritual` 是 AI 区块链公司）。
  - 从已收录里撤下：Fable（美国安全公司）、Solace（美国医疗服务）、Super.com（`greenhouse:super` 是欧洲的体育游戏公司）。
  - 请 Copilot 在 CSV 里改正这 5 行。
- 查法：CSV 地区含加拿大、接口可用的 105 家，逐家看招聘板上有没有加拿大职位；没有的再看公司介绍。81 家有加拿大职位；Ada、BlueDot、BenchSci、ZayZoon、Prodigy Education 当前 0 职位，无法判断；其余除上面 5 家外都是公司本身。Workday、BambooHR 和 EU Lever（Zocks、Trellis）没有查。
- 新增 21 家：Adyen、Affirm、Anthropic、Bolt、Databricks、Elastic、Fastly、Granola、Harvey、JFrog、Mercor、OpenAI、PagerDuty、Peloton、Poolside、Replit、Rubrik、Samsara、Scribe、Trellis、Zocks。除 EU Lever 的 2 家外都实际读通；Bolt 当前 0 职位。
- 规模更正 12 家（Discord、Pinterest、Scale AI、Checkr、Ramp、Vercel、Druva、Figure、Notion、Asana、Roblox、Twitch）：门禁不覆盖已有条目，核对只有规模不同后逐条改的。
- 仍排除的“确信”行 45 家：AJ-066 的 44 家，加上 General Motors（iCIMS）。
- AJ-067 的修复复查：Workable 用新的等待规则补读，Borrowell 和 Botpress 都读通；多地点、薪资范围、“Remote - USA” 的测试都在 `tests/test_live_findings.py`。

## AJ-067：官网 ATS 真实抓取冒烟、NO-GO 复核（2026-12-25）
只读公开接口，用程序自己的连接器，每个主机间隔 1.5 秒，没有带任何个人资料，没有访问 LinkedIn / Indeed。环境里新放行了 8 个主机。
| 平台 | 试了 | 读通 | 公开职位 | 符合默认职位名和地点 |
|---|---|---|---|---|
| Greenhouse | 63 | 63 | 6332 | 74 |
| Ashby | 61 | 61 | 2114 | 58 |
| Lever | 11 | 11 | 557 | 2 |
| Workable | 6 | 4 | 8 | 0 |
| SmartRecruiters | 2 | 2 | 51 | 0 |
| Workday（CIBC、Canada Goose） | 2 | 2 | 155（首个搜索词的结果） | 4 |
| BambooHR（Kobalt.io） | 1 | 1 | 1 | 0 |

- 146 家里读通 144 家。Borrowell、Botpress 被 Workable 限流（429），没有再反复请求。另外 77 家（60 家 Workday、17 家 BambooHR）没有试。
- 接口可用但当前 0 个职位：Ada、BenchSci、Prodigy Education、ZayZoon、BlueDot。
- 同名风险：接口返回的公司名都对得上，但同名不等于同一家，AJ-072 查出 5 家是别的公司。
- 整轮耗时：Greenhouse 94 秒、Ashby 90 秒，Workday 每家约 16 秒。AJ-110 实测全部 241 家 4 分 21 秒（其中 79 家被本环境的网络名单立即拒绝）。
- 138 条真实职位过了一遍过滤和流水线（无模型）：留下 21 条，淘汰理由逐条核对过。发现并修复，测试在 `tests/test_live_findings.py`：
  - Ashby、Workday、Personio 的多个地点用逗号拼接，“Toronto, CAN, Sunnyvale, CA” 被当成美国职位误淘汰（`ats._places` 改用分号）。
  - Lever 只看第一个地点，第二地点在加拿大的职位会丢。
  - “Only US ranges are shown” 说的是薪资，被当成只招美国人。
  - “Remote - USA” 淘汰而 “Remote - United States” 只提示，现在一致；正文写明加拿大也可以时交给用户确认。
  - Workable 返回 `Retry-After: 0`，程序不等就重试，现在至少按退避时间等。
- AJ-017 复核：把当初报告里的例子重放了一遍，全部符合预期。只剩 #18，合并前删除本文件。

发布仍是 NO-GO：
| 阻塞项 | 位置 | 级别 | 谁能解 |
|---|---|---|---|
| G13 云端默认模型没有真实验证 | `src/accuratejob/llm.py` 的 `CLOUD` | P0（只影响云端写作） | 需要真实 API key，用户说先不验证 |
| 本文件还在仓库里 | `docs/handoff.md` | 合并前必做 | 合并时 |
| macOS 应用没有在真机上打包和打开过 | `scripts/build_app.py` | P1 | 需要 Mac |

## AJ-066：名录更新到 `f60aa93`，补 AJ-064 未证实项
542 行 = 267 行“确信” + 275 行待验证。`companies.json` 从 216 家变为 **223 家**（大 60、中 44、小 119），原有条目一字未改。
- 新增 7 家：EQ Bank、Block、Nubank、SoFi、Brex、Betterment、Canada Goose。备注都写明官网链接或嵌入了该招聘板。
- 派单写 224 条确信直链，程序能读 223 条，差的仍是 Magna（平台写 Workday，链接是公司官网页面）。
- 仍排除的“确信”行 44 家：AJ-056 的 42 家，加上 Dollar Tree（Phenom）和 Schroders（Oracle/SAP）。
- 许可证、`offline` 残留、Qwen3 8B 推荐与不保证说明、BYOK、招聘网站停用、README 中英同步：逐项复查通过，自动测试是 `tests/test_docs.py`、`tests/test_job_sites.py`。
- 全新克隆冒烟（Linux，Python 3.12，本分支）：README 的安装、示例运行、`ui --demo`、`init`、`doctor`、命令表全部命令的 `--help`、全量测试都正常。发现并修复：`init` 后 `doctor` 不列出没填的内容（`progress.py`，`test_doctor_lists_what_nobody_has_filled_in`）。macOS 应用打包没有试。注意：README 里的 `git clone` 拿到的是 `main`，合并前仍是旧版。

## AJ-060：名录更新到 `cf652fe`
开始时最新的是 `80e01f2`（523 行），期间更新到 `0392869`（537 行）和 `cf652fe`（542 行），按最后这个导入。`companies.json` 从 165 家变为 **216 家**（大 58、中 39、小 119），原有 165 条一字未改。
- 542 行 = 258 行“确信” + 284 行待验证。258 行里 216 行能读，全部导入，没有重复。`0392869` 里的 9 行重复已由 Copilot 清掉。
- 新增 51 家：`80e01f2` 31 家，`0392869` 6 家（D2L、Baseten、ElevenLabs、Perplexity、Alloy、Carta），`cf652fe` 14 家（Discord、Pinterest、Scale AI、Checkr、Ramp、Vercel、Clara、Druva、Figure、AnyScale、Notion、Asana、Roblox、Twitch）。
- 派单写 `80e01f2` 有 197 条直链，程序能读 196 条。差的是 Magna：平台写 Workday，链接却是公司官网页面。
- 仍排除的 42 家“确信”行与 AJ-056 相同。
- 请 Iris 看一眼（①已由 AJ-067 实测解决）：① 34 家的备注只说接口有职位，没有写官网链接到这个招聘板，不能排除是同名的另一家公司：Baseten、ElevenLabs、Metriport、Perplexity、Mintlify、Railway、Lovable、Gorgias、Astronomer、Dust、Synthesia、Lob、Alloy、Carta、Cerebras、Tailscale、Sentry、Benchling、PostHog、Descript，以及 `cf652fe` 的全部 14 家。② 前 20 家里除 Cerebras、Tailscale、Sentry、Benchling 外的 16 家，地区一栏没有加拿大。③ 规模一栏照 CSV 写，Pinterest、Roblox、Asana 等标成“小”，看着不对。

## AJ-052：发布自检
- 许可证：`LICENSE` 是 PolyForm Noncommercial 1.0.0 全文，`pyproject.toml` 和 README 一致，没有称为“开源”。
- `offline` 配置档：已不存在。剩下的 `offline` 只有旧设置的迁移、`style build --offline`（只做统计，不调模型）、测试和基线用的内部参数。
- Qwen3 8B 推荐、自选模型不保证质量、自带 API key 的说明：README 中英文、界面、命令行都有。

## 其他代理的任务
AJ-012（匹配打分）：B1 的规格在 `codex/b1-spec`，见上；B2、B3 没有收到，不要凭摘要实施。

## 风险与约定
- **云端写作没有用真实 key 测过**，Claude 和 OpenAI 都是，测试用假客户端。
- 逐句核查的自动测试都用假模型。真实 `qwen3:8b`（llama.cpp，4 核 CPU）试了 32 句：16 句编造的一句都没放过，其中 3 句模型自己误判为“有依据”，由程序核对引文时拦下；16 句真话误拦 5 句，之后修了其中 2 句的规则（`test_true_sentences_near_a_denial_stay`），没有再用真模型整套重跑。每批 4 句约 80–175 秒。样本小，只能说明方向。
- 名录的真实抓取跑过一次（见 AJ-067），但 Workday 只试了 2 家、BambooHR 1 家，其余 77 家没有实测。
- AJ-033 的三个验收包（48 场景）和最初 101 家批准名单的原件都没有收到，测试是照派单文字写的。
- 有风格档案时云端模型不参与写作。这是用户定的规则。
- CI：分支靠 PR 触发，新推送会取消上一个提交的那一轮；macOS 任务有时排队 15 分钟分不到机器，重跑失败的任务即可。
- 许可证不是“开源”。不提交个人数据，提交信息里不写模型标识。
