# AccurateJob 交接摘要（2026-12-25，AJ-052 后更新）

给接手的新会话看。合并 PR #3 之前删除本文件。

## 新会话第一步
1. 读 `AGENTS.md` 和本文件，检出 `claude/quirky-planck-mnqf2g`（不要新开分支）。推 PR #3，核 CI，**不合并**。
2. 看下面“下一步”，从第一个没有打勾的项开始。

## 规格在哪里
- AJ-038（十三项二改 + 第 5 步 + 48 场景）：分支 `codex/aj038-spec`，提交 `890dd65189b06c29b4a85b43e1b944f5e0ad7071`，文件 `docs/aj038-spec.md`。取法：`git fetch origin codex/aj038-spec && git show FETCH_HEAD:docs/aj038-spec.md`。20 项 NO-GO（G01–G20）在第 1125–1166 行。
- AJ-046（14 项过滤与资格）：规格分支 `codex/aj046-spec` 截至本次更新还不存在。AJ-055 改派 Claude 自己复审，不等它。

## 已完成（提交号）
- AJ-028 / AJ-037：本地模型必须在本机、编造经历第 1–4 步、名录门禁与 101 家、移除招聘网站抓取。
- AJ-045：旧 `offline` 设置迁移到 `local`，不会打开云端写作；AJ-038 十三项（P01–P13）；第 5 步 `393c0d8`（逐句结论 + 引文由代码核对 + 只交付确认过的文字）。
  - P06/P08 `c4f4edd`，P07 `723d000` 和 `8e3f0ce`，其余见 `git log`。
- AJ-048：AJ-017 的 #12、#15、#16、#17 在 `30ac729`；#19 的报告本来就写明用的是 `qwen3:4b-instruct`；#18 就是合并前删除本文件。README 中英文同步。
- AJ-052：发布自检，见下。

## 下一步
1. AJ-055 (1)：对抗性复审 AJ-017 #2/#6/#7（提交 `f344ddc`、`2d3dde2`，过滤、资格、重试），发现的 P0/P1 直接修并补测试。
2. AJ-055 (2)：重判云端写作 G01–G20，能关的关掉，其余列出文件和严重度。
3. 更新 PR #3 的描述。
4. 用真实 Qwen3 8B 试逐句核查（见“风险”）。

## AJ-052：名录差异（`copilot/company-directory` 的 `fe1c14d`）
488 行，其中 202 行确信度以“确信”开头，160 行的链接程序能读。按 AJ-037 门禁试跑：**新增 0 家**，`companies.json` 仍是 101 家（全部仍在新表里，没有冲突、没有重复）。160 − 101 = 59 家的确信度带备注，门禁只收单词，所以没有收。把这些行的确信度改成单独的“确信”，或由 Jimin / Iris 逐家批准后，用 `accuratejob ats merge 文件 --approved 名单` 即可导入。括号里是 CSV 的数据行号。
- 备注说有职位、没有疑点（52 家）：Figma（37）、Duolingo（38）、Magnet Forensics（110）、Indigo（115）、Cineplex（141）、Robinhood（278）、Snyk（340）、Fivetran（353）、Jane（424）、Neo Financial（425）、Rewind（426）、Mux（429）、Tulip（430）、Modal（431）、Supabase（432）、Borrowell（433）、OneVest（434）、Plooto（435）、Nomic AI（436）、Pine（437）、Lillio（438）、Mirego（439）、Encepta（440）、GVF Group（441）、Rally Assets（442）、Canadian Strategic Missions（443）、AON3D（444）、AVNAN（445）、Flare（446）、Critical Environment Technologies（447）、NorthStar Earth & Space（448）、Xradar（449）、Waterworth（450）、Convverge（451）、Spaceium（452）、TobogganLabs（453）、General Magic（454）、Botpress（455）、Fellow（456）、Solink（457）、Flashfood（458）、Giatec Scientific（461）、SWTCH Energy（462）、BioRender（463）、SideFX（464）、Miovision（465）、KOHO（466）、Loopio（467）、Auvik（468）、Stay22（469）、Newton（471）、Spellbook（472）
- 备注说当前 0 个职位（6 家）：BenchSci（423）、Ada（427）、ZayZoon（428）、FISPAN（459）、FundThrough（460）、Prodigy Education（470）
- 备注说接口被限流、没有核实到职位（1 家）：Brookfield（64）
- 已确认、但平台是程序读不了的（42 家；Phenom、SuccessFactors、Oracle、iCIMS、Eightfold 等，Kaiser 的链接不是 https）：RBC、BMO、Scotiabank、American Express、CVS Health、UnitedHealth Group、Kaiser Permanente、GE Aerospace、Magna、Rogers、TELUS、Bell、Marriott International、Atlassian、JPMorgan Chase、PNC Financial Services、Franklin Templeton、Chubb、Fiserv、Cisco、Twilio、Chipotle、Hilton、Four Seasons、Air Canada、Celestica、Canadian Natural Resources、Hydro-Québec、EY Canada、Co‑operators、Fairmont Hotels & Resorts、Arm、Dell Technologies、Hewlett Packard Enterprise、Eaton、Hydro One、Ericsson、Kiewit、Arcadis、R.J. Burnside、Helcim、Axonify
- 其余 286 行是“待验证”。

## AJ-052：发布自检
- 许可证：`LICENSE` 是 PolyForm Noncommercial 1.0.0 全文，`pyproject.toml` 和 README 一致，没有称为“开源”。
- `offline` 配置档：已不存在。剩下的 `offline` 只有旧设置的迁移、`style build --offline`（只做统计，不调模型）、测试和基线用的内部参数。
- Qwen3 8B 推荐、自选模型不保证质量、自带 API key 的说明：README 中英文、界面、命令行都有。

## 其他代理的任务
AJ-012（匹配打分 B1→B2→B3）的完整规格没有收到，不要凭摘要实施。

## 风险与约定
- **云端写作没有用真实 key 测过**，Claude 和 OpenAI 都是，测试用假客户端。
- 逐句核查的测试都用假模型。真实的 `qwen3:8b` 要另外试：速度、误拦和漏过都还没有数字。
- 名录的真实抓取没有跑过：云端环境访问不了多数招聘网站。
- AJ-033 的三个验收包（48 场景）和 101 家批准名单的原件都没有收到，测试是照派单文字写的。
- 有风格档案时云端模型不参与写作。这是用户定的规则。
- CI：分支靠 PR 触发，新推送会取消上一个提交的那一轮；macOS 任务有时排队 15 分钟分不到机器，重跑失败的任务即可。
- 许可证不是“开源”。不提交个人数据，提交信息里不写模型标识。
