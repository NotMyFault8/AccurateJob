# AccurateJob · 给 coding agent 的说明

[English](AGENTS.md) · 简体中文

个人求职 Agent：抓职位（公司招聘页）→ 过滤 → 打分 → 按职位排简历 bullet → 在本人原话上最小改写开放题和求职信 → 自检 → 早上的待审队列。提交永远由人完成。

## 先读这些

| 想知道 | 读 |
|---|---|
| 最近一次例子运行的结果（6 个虚构职位，演示人物） | `reports/examples/REPORT.md`，机器可读 `reports/examples/report.json` |
| 模型 × min_retention 对比实验 | `reports/experiments/REPORT.md`，机器可读 `reports/experiments/results.json` |
| 项目全貌、命令、设计取舍 | `README.md` |
| 配置 | `config/settings.yaml`（演示用 `samples/demo_settings.yaml`） |
| 界面怎么启动、每页做什么 | `README.md` 的 “Quick start”；`accuratejob ui [--demo]` |
| 投递分档（精投 / 快投），逻辑和验收测试 | 实现 `src/accuratejob/routing.py`，测试 `tests/test_routing.py` |
| 求职信逐句溯源、公司自建 Greenhouse 页 | `src/accuratejob/tailoring/letters.py`，验收测试 `tests/test_letters.py` |
| 事实怎么核查：出处（`evidence.py`）、句子比出处多说了什么（`grounding.py`、`relations.py`）、模型的逐句结论（`sentence_verifier.py`）、哪些能交付（`finalize.py`） | `src/accuratejob/checks/`，测试 `tests/test_sentence_verifier.py`、`test_fact_delivery.py`、`test_relations.py`、`test_invented_experience.py`（`tests/fake_checker.py` 是一个什么都同意的模型） |
| macOS 应用的内置模型：文件与自检、运行程序、构建 | `src/accuratejob/builtin_models.py`、`builtin_server.py`、`scripts/build_llama.py`，测试 `tests/test_builtin_model.py`（`tests/fake_llama.py` 是它的替身） |
| 哪类文件放哪里、各部分可以导入什么 | `boundaries.toml`（规则和理由）、`docs/path-boundaries.zh-CN.md`、`scripts/check_boundaries.py`，测试 `tests/test_boundaries.py` |
| 什么算本地模型 | `src/accuratejob/ollama_api.py`（`not_local_reason`），测试 `tests/test_local_only.py` |
| 从一篇样本学写作习惯、按习惯扩写 | `src/accuratejob/tailoring/voice.py`，验收测试 `tests/test_voice_habits.py` |
| 从本人公开 GitHub README 补充项目 | `src/accuratejob/github_import.py`，测试 `tests/test_github_import.py` |
| 从文件导入整理好的问答 | `src/accuratejob/qa_import.py`，测试 `tests/test_qa_import.py` |
| 新版本提示 | `src/accuratejob/updates.py`，测试 `tests/test_updates.py` |
| 独立 macOS App | `scripts/build_app.py`、`scripts/check_app.py`、`src/accuratejob/desktop.py`，测试 `tests/test_desktop.py`、`tests/test_app_ends.py` |

## 代码地图（src/accuratejob/）

- `pipeline.py` 编排；`cli.py` 命令入口；`progress.py` 判断哪些资料已填好（主页和 `doctor` 共用）；`routing.py` 投递分档（精投 / 快投、求职信栏、提交渠道、选哪份简历；从不自动提交）
- 发现：`discovery.py`（对各公司跑一轮）、`ats.py`（10 种 ATS 连接器；`crawl` 同时读取多家公司；Workday 链接只由 `workday_site` 解析；单个职位链接导入 `fetch_job_url`：JSON-LD → microdata）、`career_sites.py`（SuccessFactors、Phenom、Avature、Eightfold）、`robots.py`（招聘网站的 robots.txt）、`employer.py`（一个招聘板有几家公司时，职位属于哪一家）、`bronze.py`（不可变原始批次）、`directory.py` + `reference/companies.json`（随程序附带的公司名录，只收官方招聘页；`accuratejob ats merge 文件 [--approved 文件] [--dry-run]` 可并入名单：要么全部写入要么不写，只收写明确信度的行（词后可以带括号备注，但链接本身要能解析出招聘板，备注也不能存疑），不覆盖已有条目）、`identity.py` + `db.py`（跨站去重）
- 匹配：`filters.py`（硬规则；误杀最严重，能两读的只提示）、`eligibility.py`（国籍和工作许可对照个人资料，没填的交给用户确认）、`matching.py`（技能 + 向量 + LLM → 1–5 分；技能表用 `skill_groups` = skills + 项目 `tech`）、`skill_evidence.py`（JD 技能 → 证据技能 + 权重；取最高权重，≥ 0.8 会 / 相关 / 缺口；相关不进写作）、`negation.py`（`asserted` 抹去只被否定的技能：JD 里的“不需要 X”、材料里的“没有 X 经验”；说法不明确时保留该技能；`affirmed` / `kept` 去掉整个否定分句和“以下不要求：”列表，供语义相似度、学历、年限和硬过滤使用）、`calibration.py`（用面试/拒绝结果校准）
- 定制：`resume.py`（bullet 排序与取舍：每段条数上限、同一件事只留一条，其余列为备选；不改字）、`tailoring/`（检索、风格、改写、预判问题；`fill_job` 不用模型填入 `[company]` 和 `[role]`）、`checks/`（事实、保留率、风格、套话）
- 模型：`model_profiles.py`（默认 auto；还有 local / hybrid / cloud；没有“不用模型”的配置档，模型都连不上时用规则兜底，由 `model_mode` 给出提示；设置里的 `local_model` 和 `cloud_model` 会替换所有配置档的模型）、`llm.py`（任务 → 模型层路由；内置模型、Ollama 或 localhost 上兼容 OpenAI 接口的服务；`CLOUD` 列出云端服务 Claude 和 OpenAI，只用用户自己的 key）、`embeddings.py`、`builtin_models.py`（一键下载的两个模型：写定的地址、大小和 SHA-256；断点续传、自检）、`builtin_server.py`（启动和结束 App 里或 `.runtime/llama` 里的 `llama-server`，每个模型一个）、`local_models.py`（按内存和磁盘选大小；检测 localhost 上的 Ollama / LM Studio / llama.cpp / Jan / vLLM；从 GitHub 发布页下载 Ollama、SHA-256 校验后装进 `.runtime/`；下载模型；运行时启动已安装的 Ollama）
- 评估：`evaluation.py`、`experiments.py`（profile × min_retention 网格）
- GitHub 项目：`github_import.py`（公开 README → 规则拆候选句 → 本人勾选 → `merge_into_profile`；只读 api.github.com，存 `data/github/`）
- 简历解析：`resume_parse.py`（抽文本 → 规则 / 本地模型拆结构 → `verify` 逐字回原文核对 → `merge_into_profile`，`union=True` 合并多份简历）；解析记录在 `data/resume/.parsed/`，界面“简历库”和 `accuratejob resume import` 读它
- 图表：`analysis.py`（“分析”图表背后的数字，只从数据库里数；按现在的权重能算出当时的分数时，才给出各项占比），测试 `tests/test_analysis.py`
- 界面：`ui/server.py`（标准库 HTTP、令牌、Host 校验）、`ui/api.py`（`App`：所有页面的数据和写操作）、`ui/tasks.py`（后台任务；停止靠 `cancel.py`：长循环里调 `cancel.check()`，等待用 `cancel.sleep()`）、`ui/static/`（原生 JS 单页，无构建步骤）
- 问答导入：`qa_import.py`（DOCX / TXT / Markdown → 问题 + 回答，原文照录；本人勾选后保存）；`docx_read.py` 是简历、写作样本和问答导入共用的 DOCX 读取，限制解压大小
- 独立 App：PyInstaller 打包。打包运行时 `config.ROOT` 是 `~/Library/Application Support/AccurateJob`；`desktop.prepare_home` 在那里创建初始文件，不覆盖用户已有的文件
- 导出：`export.py`（简历计划 + 资料，或 `cover_letter.md` → Word / PDF；资料里已删除的条目不会写入，手动改过的文件不会被覆盖）
- 是否关闭：`postings.py`（只认明确迹象；不访问求职网站；已有材料的只做标记）、`JobDB.waiting` / `close_posting`；状态 `closed`
- 夜间运行：`nightly.py`（可选步骤允许失败；除非 `nightly.allow_cloud`，否则只用本地模型；结果在 `output/state/nightly.json`）
- 设置表单：`settings_form.py` 只替换设置文件里的单个值并保留注释；写入前会重新解析，如有其他内容变化就拒绝写入
- 清理：`cleanup.py` 只删除本程序命名并带日期的输出（批次、`cache/requirements`、日志、备份），先列出再删除，并保留最新 5 份
- 调优：`optimize/dspy_tune.py`（可选依赖 dspy，只用本地模型）。`metric` 不看“需复核”标记（有风格档案时每份草稿都带这个标记），含无来源说法的草稿记 0 分
- 投递记录：`db.py` 的 `status_history`（每一步的日期和备注；退回较早的状态会撤销后面的步骤）、`follow_ups`；`calibration.py` 按历史打标签，不只看当前状态

## 约定

- 对外部网站的请求一律走 `ats.Http`：使用真实的程序名，并按域名间隔。不要伪装成浏览器。招聘网站（`identity.is_job_site`：LinkedIn、Indeed 等）一律不访问：`Http` 在每次请求前和每次跳转时都会拒绝；不要绕过它，也不要加抓取库。
- `retrieval.original` = 用户自己写的文本（唯一的风格依据）；`retrieval.reusable` = 可作底稿，包括 `learn` 带回并已确认的定稿，使用前先经过 `without_job`。
- 样本职位是虚构的：正式工作区要用户同意（`allow_sample`）才会运行。`output/imports/` 里的是真实职位（`ats.is_import`）。
- 新技能名加到 `COMMON_SKILLS`；同时也是日常用词的，还要在 `WRITTEN_AS` 里加一条。传给 `_mentions` 的文本要保留大小写。
- 许可证：PolyForm Noncommercial 1.0.0（`LICENSE`）。不要把项目称为“开源”，也不要加入许可证与此冲突的代码。
- 模型写的文字必须带有 `checks.finalize` 的 `delivery` 记录才能交付；`report.write_package` 和 `export.export` 会扣下其他文字。能声称什么由用户自己写的文字决定（`facts.skill_permission`），不由匹配决定。
- 风格档案和写作样本从不发给云端模型：`style.private_style` 会把这类写作任务交给本地模型。
- CI（`.github/workflows/ci.yml`）用 `uv.lock` 里的版本运行 `python scripts/check_boundaries.py`、`ruff check` 和测试；改了依赖后运行 `uv lock`。
- `check_boundaries.py` 的报错写明规则和理由：移动文件或代码。不要为了变绿放宽规则或添加例外，那要由项目所有者决定。
- 测试全部离线：`.venv/bin/python -m pytest -q`。网络和模型都用假实现注入；不要在测试里联网。
- `tests/frozen_benchmark/` 是历次复核用例的冻结集：误淘汰不超过 2%，没有虚假句子进入文件。不要改里面的用例，其中的 `test_benchmark.py` 会核对校验和。
- `data/*.yaml`、`.env`、`output/` 是个人数据或运行产物，不要读进提示词以外的地方，不要提交。打进 App 的文件在 `scripts/build_app.py` 的 `STARTER` 里逐个列出。
- 演示人物 Alex Demo（`samples/demo_data`）是虚构的，生成的材料不能当作真实申请。
- 事实只来自 `data/profile.yaml`、`story_bank.yaml`、`answer_bank.yaml`；任何改动都不能让模型新增经历、技能或数字。
- 不加任何遥测或统计（`tests/test_no_telemetry.py` 列出了可以联网的文件），下载次数只看 GitHub 自己的计数。唯一的更新检查在 `updates.py`：只由界面发起，每天最多一次，用户同意之后才询问，出错时不提示，从不下载；不要再加别的。职位只来自用户自己的公司和公司名录。
- `docs/download/` 是中英文静态下载页：没有脚本、表单和外部内容（`tests/test_download_page.py`）。没有任何流程会部署它。发布时要附上 `SHA256SUMS`，在 `dist/` 里用 `shasum -a 256 *.zip > SHA256SUMS` 生成，推送标签后 `.github/workflows/release.yml` 会完成这些步骤并留下一个草稿发布，由项目负责人公开。`scripts/release.py check TAG` 会找出仍写着未发布的文字。发布之后把校验值写到页面上。
- 定时任务（launchd）默认**关闭**；需要时 `python scripts/schedule.py install`。
- 界面里的写操作都要经过 `App._guard_write`（演示工作区只读）和 `App._backup_and_write`（先备份再原子替换）；新增读文件的接口必须用 `App._inside` 限定目录。前端渲染外部文本只用 `textContent` / `h()`，不要拼 innerHTML（`md()` 已先转义）。
- 代码、注释和界面文案以英文为准。新增界面文案时，在 `ui/static/i18n.zh.js` 补一条中文（`tests/test_i18n.py` 会查漏）。改文档时同步更新 `.zh-CN.md`。
- 测试界面后端用 `App(tmp_root, probe_ollama=False)`，见 `tests/test_ui.py`。
