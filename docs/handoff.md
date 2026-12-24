# AccurateJob 交接摘要（2026-12-24，实验完成后更新）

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
- 79b5c43、7e18625：公司名录的读取与导入（`directory.py`、`accuratejob ats merge 文件`），能识别中文列名，确信度低的行不导入。**名录目前是空的。**
- 7c024a6：OpenAI 默认模型为 `gpt-6.1-terra`，自检不过时用 `gpt-6.2-sol`，已对照官方文档。
- 否定句：`negation.py`。`asserted` 抹去被否定的技能名，`affirmed` / `kept` 去掉整个否定分句，“以下不要求：”标题下的列表整段不算。用在技能覆盖、模型清单（含学历）、语义相似度、简历排序和版本选择、硬过滤（“No PhD required”以前会直接淘汰职位；年限、安全许可同理）、写作事实检查（规则检查和求职信逐句核对）。测试：`tests/test_negation.py`、`tests/test_negation_followup.py`。没有覆盖的：模型事实检查（`llm_check`）仍靠模型读原文；从简历或 GitHub 导入技能时不看否定；中文的正面学历要求仍不会被识别成学历类；说法含糊或跨句的否定按原样保留。
- CI 去重：push 只在 main 触发，分支靠 PR 触发，每个提交只跑一轮。以前的失败邮件都是 macOS 任务排队 15 分钟没有分到机器，不是测试失败。没有加“只改文档就跳过”：`paths-ignore` 按整个 PR 的差异判断，对本 PR 不起作用；部分 .md 会打包进应用；以后若设必需检查，被跳过的检查会一直等待。
- 真实模型实验：结果在 `reports/experiments/`。三档留存率各 8 份材料，全部由模型写成，没有空回复；每档都只有 4 份通过自检，另外 4 份含“模型判定无依据”的内容。三档之间看不出差别，样本太小，不能据此调整 `min_retention`。运行用的是 36502ca 的代码，发布时把旧名 `offline` 改成了 `baseline`。

## 其他代理的任务（由 Iris 转达，本会话没有看到原文）
| 任务 | 状态 |
|---|---|
| AJ-011（Copilot，名录扩到约 402 家） | `copilot/company-directory` 分支已有 `company-directory.csv`（402 行，41112ed），是不是核验完的最终版待 Iris 确认。未导入 |
| AJ-012（Codex，匹配打分规格） | 已完成。B1→B2→B3，冷启动阈值 80/45（可配置），72 个验收场景。可实施的要点由 Codex 整理后转达，收到之前不开始 B1 |
| AJ-013（Codex，深审 7e18625 和 7c024a6，只读） | 已有结论：云端写作暂缓放行；名录导入修好后再批量合入，402 家先离线试跑（dry-run）；B1 的数据结构可以开始，接入正式流水线要等事实许可与隐私边界。具体问题清单还没有收到 |

AJ-006A（事实可信性与资格判断）的规格，以及对 9fcddc6、79b5c43 的深审，也由 Iris 派出，结果还没有收到。

## 匹配打分的五条硬验收（AJ-012）
1. 资格不明确时，留给人工确认。
2. 没有真实证据，不得正向计分。
3. 同一能力不得因关键词、同义词或多个模型而重复加分。
4. 匹配分不得授予新的写作事实。
5. 模型故障不得静默误杀职位。

B1、B2、B3 各自的内容以 AJ-012 原文为准，不要凭本文件推测。

## 未完成
1. **停用 Indeed 默认来源，等名录导入后再做**，否则实时抓取几乎没有职位。LinkedIn 本来就默认关闭。
   - CSV 出现后：`accuratejob ats merge 文件.csv`，查看被排除的行，抽查若干招聘页能否读到职位。
   - 再把 `discovery.sites` 改为 `[]`，去掉 `discovery.py`、`settings_form.py`、`cli.py` 里 `["indeed"]` 的默认值，同步界面、两份 README 和测试。
   - 是否连用户自己启用也禁止，还没有决定。
2. **用推荐模型重跑实验（可选）**：现有结果用的是 `qwen3:4b-instruct`，不是推荐的 `qwen3:8b`，每组只有 2 个职位。重跑：Ollama 0.40.25（GitHub release，核对 SHA-256），设置文件和输出放在仓库外，命令 `accuratejob -v --config 设置文件 experiment --jobs samples/jobs.json --profiles baseline,local --retention 0.6,0.7,0.8 --limit 2 --publish 输出目录`。

## 风险与约定
- **云端写作没有用真实 key 测过**，Claude 和 OpenAI 都是。测试用的是假客户端。
- 有风格档案时，云端模型不参与写作。这是用户定的规则。
- 没有模型时，运行仍会用规则完成并提示；是否改为拒绝运行，用户还没有决定。
- 云端环境 `accuratejob` 允许访问 `registry.ollama.ai` 和 `developers.openai.com`，公司招聘网站大多不在允许范围内。
- 许可证是 PolyForm Noncommercial，不要称为“开源”。不提交个人数据，提交信息里不写模型标识。
