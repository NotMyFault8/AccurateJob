# AccurateJob 交接摘要（2026-12-24，AJ-037 后更新）

给接手的新会话看。合并 PR #3 之前删除本文件。

## 新会话第一步
1. 读 `AGENTS.md` 和本文件，检出 `claude/quirky-planck-mnqf2g`（不要新开分支）。
2. 确认 PR #3 最新提交的 CI，再向 Iris 取 AJ-012 的完整规格（72 个验收场景）和 AJ-013 的深审结论。它们不在仓库里，本文件只有要点。
3. 否定句已修（见“已完成”）。AJ-013 的结论见下表，修复要点等 Iris 转达。
4. 然后按 B1→B2→B3 实施匹配打分。

## 当前状态
- 仓库 NotMyFault8/AccurateJob，PR #3（合入 main）：打开、未合并。
- CI：937ea62 的 PR 轮在 Ubuntu 和 macOS 都通过。更新的提交看 PR 页面。

## 已完成
- 审查修复第一至四批。
- 36502ca：本地模型回复不可用时重试，拒绝未闭合的推理内容。
- 9fcddc6：删除 `offline` 配置档；推荐 Qwen3 8B，换用其他本地模型时声明不保证质量；云端写作用用户自己的 Claude 或 OpenAI key；中英文 README 章节一致。
- 79b5c43、7e18625：公司名录的读取与导入（`directory.py`、`accuratejob ats merge 文件`），能识别中文列名。
- 7c024a6：OpenAI 默认模型为 `gpt-6.1-terra`，自检不过时用 `gpt-6.2-sol`，已对照官方文档。
- 否定句：`negation.py`。`asserted` 抹去被否定的技能名，`affirmed` / `kept` 去掉整个否定分句，“以下不要求：”标题下的列表整段不算。用在技能覆盖、模型清单（含学历）、语义相似度、简历排序和版本选择、硬过滤（“No PhD required”以前会直接淘汰职位；年限、安全许可同理）、写作事实检查（规则检查和求职信逐句核对）。测试：`tests/test_negation.py`、`tests/test_negation_followup.py`。没有覆盖的：模型事实检查（`llm_check`）仍靠模型读原文；从简历或 GitHub 导入技能时不看否定；中文的正面学历要求仍不会被识别成学历类；说法含糊或跨句的否定按原样保留。
- **隐私（AJ-028，#4，8411ac3）**：“本地模型”必须真的在这台电脑上。唯一的关口是 `ollama_api.py` 的 `require_local`（`chat`、`embed` 都要过）：非 localhost 地址、`:cloud` / `-cloud` 标签、`/api/tags` 里带 `remote_host` 的别名，一律不发送任何文本。OpenAI 式服务器、向量、`personal_writing`、设置与下载也走同一判断。云端调用失败时不会退到这种模型，草稿保留用户原文。Iris 裁定：首版不支持局域网另一台电脑的 Ollama。识别不了：localhost 上的隧道或代理。
- **向量地址（bug #20，7922925）**：LM Studio 等作本地模型时，Ollama 的地址由 `embeddings.host` 决定，默认 `localhost:11434`（`ollama_host`）。
- **编造经历（AJ-028，#1 第 1–4 步，0c0126f 及其后的修正）**：`facts.py` 的 `hard_claims` / `missing_claims`（数字含英文单词写法、学历证书、职称、机构名）；`grounding.py` 的 `_kind` 对问候、意向句、过渡句、提问、打算句也查；回答与求职信一样逐句核对。Iris 裁定：重试后仍有无出处的说法，整份回答换回用户原文（`model="none"`，并注明没有采用哪一句）。只有程序自己查出的才触发替换；模型判定的“无依据”误报多，只提示人工复核。
- **名录门禁与发布（AJ-037）**：
  - 确信度必须是约定的单词（确信、高、中等）；为空或带备注的行都不收。同一招聘板出现说法不同的两条、行内 ATS 与链接矛盾，都会报冲突，不覆盖已有条目。
  - `ats merge` 要么整份写入要么不写（临时文件加原子替换）；`--dry-run` 只检查；`--approved 文件` 要求通过的行与批准名单完全一致。
  - Workday 的身份、列表请求、单个职位检查共用 `ats.workday_site`：`/en-us/Careers` 会请求 `Careers`，只有语言路径的链接直接拒绝。一条坏的公司配置只报错，不再让整轮停止。
  - `companies.json` 正式收录 101 家（来源 `096510a`）。另有 15 条链接可读，但确信度带备注，未收：Figma、Duolingo、Robinhood、Snyk、Fivetran、BenchSci、Jane、Neo Financial、Rewind、Ada、ZayZoon、Mux、Tulip、Modal、Supabase。确认后把确信度改为“确信”即可再导入。
- **移除 JobSpy 和招聘网站抓取（AJ-037）**：只读用户自己的公司和名录。`identity.is_job_site` 判断域名，`Http` 在每次请求和每次跳转前拒绝；粘贴的链接、jsonld 公司、去重时的访问、职位是否开放的检查也都拒绝。旧设置里的 `discovery.sites` 和以前自动发现的公司（`output/state/ats_boards.json`）不再读取，运行时会提示。简历里的 LinkedIn、历史职位的去重和回放照旧。`beautifulsoup4`、`certifi` 现在是正式依赖（以前由 JobSpy 带入），`pandas` 已去掉。测试：`tests/test_job_sites.py`、`tests/test_directory.py`。
- CI 去重：push 只在 main 触发，分支靠 PR 触发，每个提交只跑一轮。以前的失败邮件都是 macOS 任务排队 15 分钟没有分到机器，不是测试失败。没有加“只改文档就跳过”：`paths-ignore` 按整个 PR 的差异判断，对本 PR 不起作用；部分 .md 会打包进应用；以后若设必需检查，被跳过的检查会一直等待。
- 真实模型实验：结果在 `reports/experiments/`。三档留存率各 8 份材料，全部由模型写成，没有空回复；每档都只有 4 份通过自检，另外 4 份含“模型判定无依据”的内容。三档之间看不出差别，样本太小，不能据此调整 `min_retention`。运行用的是 36502ca 的代码，发布时把旧名 `offline` 改成了 `baseline`。

## 其他代理的任务（由 Iris 转达，本会话没有看到原文）
| 任务 | 状态 |
|---|---|
| AJ-011 / AJ-021（Copilot，名录 402 行） | `copilot/company-directory` 的 41112ed 是本轮核验版，不是最终导入版：65 条直链已核验，337 条待验证，AJ-021 继续核验。AJ-020 离线试跑：65 条全部可导入、无重复，337 条全部排除。未导入。试跑补了两处校验：没有确认的行一律不导入；同一个 Workday 招聘板的不同语言路径算同一家 |
| AJ-012（Codex，匹配打分规格） | 已完成。B1→B2→B3，冷启动阈值 80/45（可配置），72 个验收场景。可实施的要点还没有收到，B1 暂停 |
| AJ-013（Codex，深审 7e18625 和 7c024a6，只读） | 已有结论：云端写作暂缓放行；名录导入修好后再批量合入，402 家先离线试跑（dry-run）；B1 的数据结构可以开始，接入正式流水线要等事实许可与隐私边界。具体问题清单没有产出（Codex 额度用完），改由 AJ-017 全量只读审查给出；清单到之前不动云端写作 |

AJ-006A（事实可信性与资格判断）的规格，以及对 9fcddc6、79b5c43 的深审，也由 Iris 派出，结果还没有收到。

## 匹配打分的五条硬验收（AJ-012）
1. 资格不明确时，留给人工确认。
2. 没有真实证据，不得正向计分。
3. 同一能力不得因关键词、同义词或多个模型而重复加分。
4. 匹配分不得授予新的写作事实。
5. 模型故障不得静默误杀职位。

B1、B2、B3 各自的内容以 AJ-012 原文为准，不要凭本文件推测。

## 未完成
0. **#1 第 5 步（未做）**：让 `llm_check` 对每个编号的句子各给一个结论并附引文，由代码核对引文；缺结论就提示人工确认。没有它，不含数字、证书、职称、机构名的编造仍会通过，例如 “The board praised it.”、把 “product team” 换成 “executive board”。写完规则后另写的 28 句里，15 句假话拦住 8 句，13 句真话保留 12 句。已知漏网的例子在 `tests/test_invented_experience.py` 里标为预期失败（`miss`），修好后测试会提醒去掉标记。
1. **名录的真实抓取没有跑过**：云端环境访问不了多数招聘网站，101 家能否读到职位、整轮要多久都没有实测。公司是逐家读取的，Workday 每家按 7 个关键词各查最多 3 页，第一次运行可能很慢。
   - AJ-033 的三个离线验收包（48 场景）和 101 家批准名单的原件都没有收到；现在的测试是照派单文字自己写的。批准集取自 CSV 里确信度恰为“确信”的行，数目与 101 相符，名单本身还没有同 Iris 的原件逐家比对。
2. **用推荐模型重跑实验（可选）**：现有结果用的是 `qwen3:4b-instruct`，不是推荐的 `qwen3:8b`，每组只有 2 个职位。重跑：Ollama 0.40.25（GitHub release，核对 SHA-256），设置文件和输出放在仓库外，命令 `accuratejob -v --config 设置文件 experiment --jobs samples/jobs.json --profiles baseline,local --retention 0.6,0.7,0.8 --limit 2 --publish 输出目录`。

## 风险与约定
- **云端写作没有用真实 key 测过**，Claude 和 OpenAI 都是。测试用的是假客户端。
- 有风格档案时，云端模型不参与写作。这是用户定的规则。
- 没有模型时，运行仍会用规则完成并提示；是否改为拒绝运行，用户还没有决定。
- 云端环境 `accuratejob` 允许访问 `registry.ollama.ai` 和 `developers.openai.com`，公司招聘网站大多不在允许范围内。
- 许可证是 PolyForm Noncommercial，不要称为“开源”。不提交个人数据，提交信息里不写模型标识。
