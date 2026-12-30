# 路径边界

[English](path-boundaries.md) · 简体中文

AJ-344。看路径就应该知道这是哪类文件、适用哪些规则。事实文件、生成文件、冻结的测试用例和用户数据各有自己的位置，由一个不联网、不用模型的检查来守住。打分、过滤和事实核查的逻辑不变。

## 1. 改动前的状况

| 类别 | 位置 | 和别的东西混放吗 |
|---|---|---|
| 程序代码 | `src/accuratejob/`，75 个 Python 文件，其中 53 个平铺在最上层 | 是：事实清单 `companies.json` 夹在中间 |
| 随程序发布的事实 | `src/accuratejob/companies.json`、`docs/directory-sites.csv` | 是：一个在代码里，一个在给人看的文档里 |
| 生成后提交的 | `reports/`（5 个文件）、`uv.lock` | 基本没有，但有下面两个漏口 |
| 生成但不提交的 | `output/`、`output_demo/`、`.runtime/`、`dist/` | 没有，Git 全部忽略 |
| 生成代码 | 没有提交进来的。构建时写到临时目录 | 没有 |
| 冻结的测试用例 | `tests/aj*_filters.csv`、`tests/aj*_files.csv`、`tests/benchmark_labels.csv`、`tests/benchmark.py` | 是：11 个文件夹在约 100 个普通测试文件里 |
| 编号复核的测试 | `tests/test_aj*.py`，11 个文件 | 是：文件名只有编号，路径没有说明含义 |
| 用户数据 | `data/`、`config/settings.yaml`、`.env`、`output/` | 部分：`data/` 里还有模板；`config/settings.yaml` 在 Git 里，同时又是界面写入的文件 |
| 演示数据 | `samples/` | 没有 |

用户数据有两条路可能进入 Git：

- `scripts/run_examples.py --config config/settings.yaml` 会把你自己的运行结果写进 `reports/examples/`，而这个目录在 Git 里。
- `.gitignore` 只覆盖 `data/*.yaml` 和几个目录。`data/` 或 `config/` 里的其他文件，以及写作习惯实验写到 `reports/experiments/voice/` 的汇总，会被 `git add .` 带进去。

## 2. 边界

| 位置 | 放什么 | 谁来改 |
|---|---|---|
| `src/accuratejob/` | 只放程序代码 | 开发者和编程 agent |
| `src/accuratejob/reference/` | 人工确认过的事实：`companies.json`、`directory-sites.csv` | 只能由 `accuratejob ats merge` 或人来改 |
| `reports/` | 公开的演示运行汇总。不放代码，不放任何人自己的运行结果 | 只由生成它们的程序写 |
| `tests/frozen_benchmark/` | 冻结用例、测量程序、核对校验和的测试 | 没有决定就不改 |
| `tests/reviews/` | 独立复核的回归测试，每次复核一个文件 | 随对应的复核改 |
| `tests/` | 普通测试和替身（`fake_*.py`） | 开发者和编程 agent |
| `data/`、`config/`、`.env`、`output/` | 用户数据。Git 里只有模板和默认设置 | 用户，通过程序改 |
| `samples/` | 虚构的 Alex Demo 和虚构职位 | 开发者 |

用户数据的位置不动：一搬，已经在用的人就找不到自己的文件了。

## 3. 规则

规则和理由写在 `boundaries.toml`，由 `scripts/check_boundaries.py` 执行。每条报错给出文件、行号、规则和理由，读到的人知道该怎么改。

**位置**（`place`）：每个目录列明可以放什么，没有位置的文件就报错。理由：新目录或者用 `git add -f` 加进来的个人文件会马上被发现。

**导入**，函数里面的也算：

| 规则 | 范围 | 不允许 | 理由 |
|---|---|---|---|
| `network` | `src/`，7 个负责联网的文件除外 | `urllib.request`、`http.client`、`socket`、`requests`、`httpx`、`anthropic`、`openai` 等 | 所有连接都走这几个文件，停顿、robots.txt、招聘网站禁令和用户同意才绕不过去 |
| `interface-on-top` | `src/`，`ui/`、`cli.py`、`desktop.py` 除外 | `accuratejob.ui` | 夜间运行和命令行运行不能依赖界面 |
| `checks-alone` | `checks/` | 模型、向量、联网、写作、报告、数据库、`random` | 事实核查评判的是写作一侧的产出，所以不能用那一侧的东西。模型由调用方传入 |
| `scoring-alone` | `matching.py`、`skill_evidence.py`、`negation.py`、`filters.py`、`eligibility.py`、`profile_rules.py`、`routing.py` | 写作、事实核查、报告、数据库、校准、界面、`random` | 分数只来自职位描述、个人资料和设置，不受草稿、已存结果或随机影响 |
| `product-without-tests` | `src/` | `pytest`、`fake_*`、`test_*`、`dspy`、构建脚本 | 什么都点头的替身绝不能评判真实申请 |
| `tools-without-tests` | `scripts/`、`optimize/` | `pytest`、`fake_*`、`test_*`、`benchmark` | 构建、调优和样例运行用的是真实程序 |
| `release-stdlib` | `release.py`、`build_app.py`、`build_llama.py`、`check_boundaries.py` | 加载文件时用到标准库以外的东西 | 有权写 GitHub 的发布任务不安装任何东西 |
| `benchmark-offline` | `tests/frozen_benchmark/` | 联网、模型客户端、`random` | 基准在哪里跑数字都一样 |

**文本**：

| 规则 | 范围 | 内容 | 理由 |
|---|---|---|---|
| `benchmark-unseen` | `src/`、`scripts/`、`optimize/` | 不能提到冻结用例 | 程序读到这些用例，或者拿它们调优，不变好也能通过 |
| `reports-fictional` | `reports/examples/report.json` | 必须写明人物是 Alex Demo | 不会公开任何人自己的运行结果 |

有两处例外早于这些规则，登记在 `boundaries.toml`：`nightly.py` 用到 `ui/tasks.py`，`tailoring/rewriter.py` 用到 `ui/catalog.py`。不再需要的例外也会报错。

**为什么不用现成工具：** Ruff 的禁止导入清单是每个配置文件一份，而 `src/accuratejob/` 的各部分在同一个目录里。import-linter 分不清 `urllib.parse` 和 `urllib.request`，也不管文件位置。Ruff 继续负责原有规则（`E9`、`F`）。

**CI：** 单独的 `lint` 任务运行 `uv lock --check`、Ruff 和边界检查。测试跑完后 `git status` 必须是干净的：往项目里写文件的测试算失败。

## 4. 成本和风险

| 步骤 | 文件 | 风险 | 怎么控制 |
|---|---|---|---|
| 冻结基准移到 `tests/frozen_benchmark/` | 移动 12 个，3 个测试改读取路径 | 用例被悄悄改动 | 原样移动；测试里的校验和不变 |
| 复核测试移到 `tests/reviews/` | 移动 11 个 | 测试之间按名字互相导入 | 在 `pyproject.toml` 里设 `pythonpath`，导入语句不用改。测试数量必须不变 |
| `companies.json` 和 `directory-sites.csv` 移到 `reference/` | 移动 2 个；改 `directory.py`、`pyproject.toml`、`scripts/build_app.py` 和 `config/settings.yaml` 里的一行注释 | 打包出的 macOS 应用里缺公司目录 | 应用自检会读取它；这个 PR 会在真实 Mac 上构建应用 |
| `run_examples.py`、`.gitignore` | 改 2 个 | 有人以为自己的报告还在 `reports/` | 程序会打印报告位置 |
| 规则、检查、测试、CI | 新增或改动 4 个 | 误报挡住正常改动 | 规则对现有代码成立；每条都用一个必须查出的例子测过 |

在源码副本里改过 `config/settings.yaml` 的人，下次 `git pull` 可能要合并一行注释。

要撤销就回退这个 PR：数据格式和用户数据的位置都没有变。

## 5. 有意不做的

- **把 `src/accuratejob/` 拆成多个包。** 这要改打分、过滤和事实核查文件的导入行，还会和正在写规格的新打分撞上。导入规则已经能拿到大部分好处。
- **把 `config/settings.yaml` 移出 Git**，换成模板。边界会更干净，但从源码运行的人下次 `git pull` 时，设置会被删掉或者卡住更新。需要单独的迁移方案和决定。
- **把模板移出 `data/`。** 已安装的应用和“缺文件时用模板”的逻辑都认这个位置。改由 `.gitignore` 和检查守住这个目录。
- **消除那两处旧例外。** 其中一处在改写代码里，这次不动。
- **写作习惯实验的输出目录**不变，改为由 Git 忽略。
