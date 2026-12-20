# AccurateJob

[English](README.md) · 简体中文

在你自己电脑上运行的个人求职 Agent。它负责找职位、过滤、打分，并**用你自己的话**准备每份申请。你审核后自己提交。

AccurateJob 不是海投机器人。它只关心两件事：哪些职位值得投，以及每份申请是否真的针对这个职位。

- **匹配**：硬条件过滤、技能覆盖、语义相似度，加上可选的 LLM 评分，合成 1–5 分并给出理由。
- **定制**：挑选和排序简历 bullet，不改字；在你亲手写的回答上做最小改写。
- **事实核查**：草稿里的数字、技能和说法都会对照你的资料和故事，没有出处的会删除或标出。
- **本地优先**：可以完全离线，可以用 Ollama 本地模型，也可以填入 API key 让 Claude 负责写作。
- **由你提交**：AccurateJob 从不代你提交申请。

界面默认英文，点顶栏的“中文”按钮切换成中文。

![职位页：分数、命中技能和投递方案](docs/images/job.zh.jpg)

| 用你自己的话写的材料 | 待投递队列 |
|---|---|
| ![一个职位的回答和求职信](docs/images/materials.zh.jpg) | ![按分数排序的待投递队列](docs/images/queue.zh.jpg) |

## 快速开始

需要 Python 3.12 或更高版本。

```bash
git clone https://github.com/NotMyFault8/AccurateJob.git
cd AccurateJob
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev,scrape,ui]"
.venv/bin/accuratejob ui --demo
```

浏览器会打开 http://127.0.0.1:8765，使用虚构人物 Alex Demo 的数据，不需要模型或账号。进入“流水线与运行”，保持样例职位和 `offline`，点运行即可。

六个样例职位展示各种结果：三个高匹配职位会生成回答和求职信，一个走快投，两个被过滤。在待投递队列里打开 **Kingfisher Bikeshare** 就能看到材料。不用模型时，材料是 Alex 的原文加上公司名和职位名，并标记需人工；接入模型后还会按职位描述改写。

## macOS App

App 里已经装好 Python 和所有依赖，使用时不需要终端。在 macOS 14 或更高版本上构建：

```bash
.venv/bin/pip install -e ".[app]"
.venv/bin/python scripts/build_app.py
```

会生成 `dist/AccurateJob.app` 和一个可以分享的 `.zip`。构建请用 [python.org](https://www.python.org/downloads/) 或 conda-forge 的 Python。在 Apple 芯片上构建的 App 只能在 Apple 芯片上运行；Intel 版要在 Intel Mac 上构建。

- **第一次打开**：App 没有经过 Apple 公证，macOS 会拦截。确认来源可信后，到“系统设置 → 隐私与安全性”点“仍要打开”。
- **你的数据**在 `~/Library/Application Support/AccurateJob`，不在 App 里。换新版 App 不会丢数据。
- **本地模型**不包含在内，需要时另外安装 Ollama（见[模型](#模型)）。
- 本文其他地方的命令和路径针对源码版。在 App 里，`data/`、`config/` 和 `.env` 都在上面的数据文件夹中。

## 用于自己的求职

1. 运行 `.venv/bin/accuratejob init` 生成个人文件，再用 `.venv/bin/accuratejob ui` 打开界面。
2. 在“简历与资料”上传一份或多份简历。每个字段都会回到原文核对，确认后再保存。工作许可、搬迁和薪资由你填写，系统不猜。
3. 在“答案库”用平时的语气写常见问题的回答和一封通用求职信，系统会在这些文字上改写。求职信里，在公司名和职位名的位置写 `[company]` 和 `[role]`。

   如果你已经把回答整理成文档，可以点“从文件导入”，支持 DOCX、TXT 和 Markdown。它只把文字拆成问题和回答，不改一个字，由你逐条核对、勾选后保存。每个问题设成标题，或以 `Q:` 开头，识别最准。PDF 请先另存为 DOCX。
4. 在“故事库”写下真实经历，以及可以引用的事实和数字。
5. 在“写作样本与风格”加入自己写的英文，构建风格档案。
6. 在 `config/settings.yaml` 设置搜索词、地点、过滤条件和要关注的公司，然后运行流水线。

`accuratejob doctor` 会列出还缺什么。

## 职位来源

**公司招聘页**是主要来源。在 `config/settings.yaml` 的 `ats.boards` 里添加公司，AccurateJob 会读取它们在 Greenhouse、Lever、Ashby、Workday 等系统上的公开页面：

```yaml
ats:
  boards:
    - {ats: greenhouse, board: stripe}
    - {ats: ashby, board: ramp}
```

**招聘网站**通过 JobSpy 搜索，默认只开 Indeed。只想用公司招聘页时，设 `discovery.sites: []`。

**LinkedIn 默认关闭。** 它的用户协议禁止自动抓取，你的 IP 可能被封。你可以自己把 `linkedin` 加进 `discovery.sites`，风险自负。

包括 Indeed 在内，其他网站对自动访问也有自己的规定，抓取前请先看条款。默认设置的请求频率较低，但如何使用由你负责。

## 模型

| 配置档 | 打分与核查 | 写作 | 向量 |
|---|---|---|---|
| `offline` | 仅规则 | 保留你的原文，标记需人工 | TF-IDF |
| `local` | Ollama 上的 qwen3:8b | qwen3:8b | nomic-embed-text |
| `hybrid` | qwen3:8b | Claude Haiku，自检不过时换 Sonnet | nomic-embed-text |
| `cloud` | qwen3:8b | Claude Sonnet | nomic-embed-text |

本地模型需要先安装 [Ollama](https://ollama.com)，再执行 `ollama pull qwen3:8b` 和 `ollama pull nomic-embed-text`。使用 `hybrid` 或 `cloud` 时，把 `ANTHROPIC_API_KEY` 写进 `.env`。

常用命令和各环节说明见[英文 README](README.md#commands)。

### 技能匹配

不会扩写你的资料，而是把职位要求的每项技能展开成"证据技能 + 权重"：有这个技能，能在多大程度上说明满足这条要求。例如 machine learning ← PyTorch 0.9、XGBoost 0.85、scikit-learn 0.85、Python 0.4；data warehouse ← Snowflake 0.9、dbt 0.8、SQL 0.3。

- 每条要求取你已有技能里的**最高**权重，不累加。
- ≥ 0.8 算**会**，0.3–0.8 算**相关**，< 0.3 算**缺口**。必备和加分项分开平均（默认 0.8 / 0.2，`matching.skill_priority_weights`）。
- 每一行都能追溯，例如 `machine learning ✓ ← XGBoost 0.85 (from project NYC Taxi Fare Prediction)`，报告和职位页都会显示。
- **相关**只用于打分：不会成为求职信的依据，草稿里如果声称会这项技能，事实核查照样标出来。
- 权重由本地模型对每个词生成一次，缓存在 `output/cache/evidence/`；没有模型时用内置表。`matching.evidence_weights` 可以覆盖任何词。

## 隐私

- **不收集任何使用数据。** 没有遥测、统计、崩溃上报或更新检查，维护者看不到谁在用、怎么用，只能看到 GitHub 自带的仓库访问和克隆数。
- 只会连接你搜索的招聘网站和公司招聘页、GitHub（仅在你导入项目时），以及你选择的模型服务。
- 资料、回答、简历、写作样本、数据库和生成的材料都在 `data/` 和 `output/`。除模板外，Git 会忽略这两个目录。
- 界面只监听 `127.0.0.1`，每次启动都会生成新令牌。
- 使用 `hybrid` 或 `cloud` 时，写作所需的文字会发给 Anthropic API；`offline` 和 `local` 不会。
- `samples/` 和 `reports/` 里的内容都属于虚构人物 Alex Demo，不能用于真实申请。

## 开发

```bash
.venv/bin/python -m pytest -q
```

测试不联网，也不调用模型。代码地图和约定见 [AGENTS.zh-CN.md](AGENTS.zh-CN.md)。
