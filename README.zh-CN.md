# AccurateJob

[English](README.md) · 简体中文

在你自己电脑上运行的个人求职 Agent。它负责找职位、过滤、打分，并**用你自己的话**准备每份申请。你审核后自己提交。

AccurateJob 不是海投机器人。它只关心两件事：哪些职位值得投，以及每份申请是否真的针对这个职位。

- **匹配**：硬条件过滤、技能覆盖、语义相似度，加上可选的 LLM 评分，合成 1–5 分并给出理由。
- **定制**：挑选和排序简历 bullet，不改字；在你亲手写的回答上做最小改写。
- **事实核查**：草稿里的数字、技能和说法都会对照你的资料和故事，没有出处的会删除或标出。
- **本地优先**：打分、核查和写作由你电脑上的本地模型完成，资料不出电脑，用多少次都不花钱。界面会按你的电脑挑选合适的模型大小，并且可以帮你安装。填入 API key 且没有建风格档案时，可以让 Claude 负责写作。完全没有模型时，才用规则兜底。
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
.venv/bin/pip install -e ".[dev,scrape,ui,cloud]"
.venv/bin/accuratejob ui --demo
```

浏览器会打开 http://127.0.0.1:8765，使用虚构人物 Alex Demo 的数据。先看看效果不需要模型或账号：进入“流水线与运行”，保持样例职位，选择 `offline` 配置档，点运行即可。要使用模型，见[模型](#模型)。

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
- **本地模型**不打包在 App 里（一个模型 1–9 GB）。打开“系统与设置 → 本地模型”即可安装 Ollama 并下载模型，两者都放在数据文件夹里（见[模型](#模型)）。
- 本文其他地方的命令和路径针对源码版。在 App 里，`data/`、`config/` 和 `.env` 都在上面的数据文件夹中。

## 用于自己的求职

1. 运行 `.venv/bin/accuratejob init` 生成个人文件，再用 `.venv/bin/accuratejob ui` 打开界面。
2. 在“简历与资料”上传一份或多份简历。每个字段都会回到原文核对，确认后再保存。工作许可、搬迁和薪资由你填写，系统不猜。
3. 在“答案库”用平时的语气写常见问题的回答和一封通用求职信，系统会在这些文字上改写。求职信里，在公司名和职位名的位置写 `[company]` 和 `[role]`。

   如果你已经把回答整理成文档，可以点“从文件导入”，支持 DOCX、TXT 和 Markdown。它只把文字拆成问题和回答，不改一个字，由你逐条核对、勾选后保存。每个问题设成标题，或以 `Q:` 开头，识别最准。PDF 请先另存为 DOCX。
4. 在“故事库”写下真实经历，以及可以引用的事实和数字。
5. 在“写作样本与风格”加入自己写的英文，构建风格档案。
6. 在“搜索与过滤”页设置搜索词、地点、过滤条件和要关注的公司，然后运行流水线。这个页面只改 `config/settings.yaml` 里的这些值，其他设置可以直接编辑该文件。

`accuratejob doctor` 会列出还缺什么。

## 职位来源

**公司招聘页**是主要来源。在“搜索与过滤”页粘贴链接即可添加公司（也可以写在 `config/settings.yaml` 的 `ats.boards` 里），AccurateJob 会读取它们在 Greenhouse、Lever、Ashby、Workday 等系统上的公开页面：

```yaml
ats:
  boards:
    - {ats: greenhouse, board: stripe}
    - {ats: ashby, board: ramp}
```

**招聘网站**通过 JobSpy 搜索，默认只开 Indeed。只想用公司招聘页时，设 `discovery.sites: []`。没装 JobSpy 时会给出提示，并只读取公司招聘页。

**LinkedIn 默认关闭。** 它的用户协议禁止自动抓取，你的 IP 可能被封。你可以自己把 `linkedin` 加进 `discovery.sites`，风险自负。

包括 Indeed 在内，其他网站对自动访问也有自己的规定，抓取前请先看条款。默认设置的请求频率较低，但如何使用由你负责。

## 模型

AccurateJob 默认就要用模型。本地模型让资料留在你的电脑上，用多少次都不花钱；核对职位要求、打分、事实核查和写作都会因此更准。

| 配置档 | 打分与核查 | 写作 | 向量 |
|---|---|---|---|
| `auto`（默认） | 你的本地模型 | 设置了 `ANTHROPIC_API_KEY` 时用 Claude Haiku，自检不过换 Sonnet*；否则用本地模型 | nomic-embed-text |
| `local` | 你的本地模型 | 你的本地模型 | nomic-embed-text |
| `hybrid` | 你的本地模型 | Claude Haiku，自检不过时换 Sonnet* | nomic-embed-text |
| `cloud` | 你的本地模型 | Claude Sonnet* | nomic-embed-text |
| `offline`（兜底） | 仅规则 | 保留你的原文，标记需人工 | TF-IDF |

\* **风格档案不会离开这台电脑。** 建了风格档案以后，无论选哪个配置档、有没有 API key，都由本地模型写作；没有本地模型时，草稿就是你的原文。以你自己写的开头起笔的求职信也一样。想让 Claude 写作，把 `data/style_profile.yaml` 移走即可。某次 Claude 调用失败时，那份草稿改由本地模型写，运行结果里会说明。

`offline` 只用来兜底：没有模型可用时，运行照样能完成，用规则打分、保留你的原文，同时命令行、报告和每个职位页都会提示这次没有用模型。会读取你整份资料或写作样本的步骤（事实核查、简历解析、文风、技能权重）无论选哪个配置档，都只交给这台电脑上的模型。

### 安装本地模型

在界面里打开“系统与设置 → 本地模型”，或者在终端运行 `accuratejob setup-model`。两者都会显示内存、可用磁盘、适合的模型大小，以及已经装好的内容。

1. **安装 Ollama**：点“安装 Ollama”（或 `accuratejob setup-model --install-ollama`），会从 [github.com/ollama/ollama](https://github.com/ollama/ollama/releases) 下载最新版本，用该版本公布的 SHA-256 校验，再解压到 `.runtime/`（App 里是数据文件夹）。不会装到系统目录，模型也放在 `.runtime/models`。支持 macOS 和 Linux（x86-64 与 ARM）。也可以自己从 [ollama.com](https://ollama.com/download) 安装。
2. **选择大小**：推荐的那一档会标出来。

   | 规格 | Ollama 标签 | 下载 | 内存 | 质量 |
   |---|---|---|---|---|
   | 8B · 8-bit | `qwen3:8b-q8_0` | 8.9 GB | 16 GB 以上 | 最好 |
   | 8B · 4-bit | `qwen3:8b` | 5.2 GB | 10 GB 以上 | 几乎一样，体积约一半 |
   | 4B · 4-bit | `qwen3:4b-instruct` | 2.5 GB | 6 GB 以上 | 核对要求时漏得更多，写作更平淡 |
   | 1.7B · 4-bit | `qwen3:1.7b` | 1.4 GB | 不限 | 适合较旧的电脑，同样私密、免费 |

   点“下载并使用”（或 `accuratejob setup-model --pull recommended`），会通过 Ollama 下载这个模型和向量模型 `nomic-embed-text`（0.3 GB），再写进设置里的 `local_model`。之后所有用本地模型的配置档都用它。
3. **检查**：`accuratejob models --check`。

已安装但没在运行的 Ollama，运行流水线时会自动启动；命令行运行结束后会再把它关掉。

### 使用电脑上已有的模型

点“检测”（或不带参数运行 `accuratejob setup-model`），会列出 Ollama 里的模型，以及其他本地模型程序在常用端口上提供的模型：LM Studio（1234）、llama.cpp 的 `llama-server`（8080）、Jan（1337）、vLLM（8000）。点“使用这个”，或者在命令行指定：

```bash
accuratejob setup-model --use qwen3:14b
accuratejob setup-model --use llama-3.1-8b-instruct --server http://127.0.0.1:1234
```

- **任何 Ollama 模型**：`ollama pull 名称`（名称见 [ollama.com/library](https://ollama.com/library)），再检测。7–9B 的指令微调模型效果最好。
- **LM Studio**：加载一个模型，启动本地服务器（Developer → Start server）。
- **llama.cpp**：`llama-server -m MODEL.gguf --port 8080`。
- 只接受这台电脑上（localhost）的服务。向量仍然优先用 Ollama 的 `nomic-embed-text`，没有时用 TF-IDF。

要让 Claude 在 `auto`、`hybrid` 或 `cloud` 下写作，把 `ANTHROPIC_API_KEY` 写进 `.env`。这需要 `anthropic` 包，上面的安装命令已包含（`cloud`）。可以在“流水线与运行”页选择配置档，也可以在设置里改 `active_model_profile`，或者在命令前加 `--profile local`。

常用命令和各环节说明见[英文 README](README.md#commands)。

### 投递记录

职位页会按日期记录每一步（投递、面试、拒绝、offer）和备注，日期可以改；默认投递 10 天后提醒跟进（`tracking.follow_up_days`）。命令行用 `accuratejob mark ID 状态 [--date YYYY-MM-DD] [--note 文字]` 和 `accuratejob followups`。

- 面试过的职位即使后来被拒，校准打分时也算进入过面试。建议的权重和分数线只有你点“采用这些值”才会写进配置。
- 你改过的定稿会进入答案库。确认后可以作为其他职位的底稿，公司名和职位名会被替换；你自己写的通用文本仍然优先。定稿不会用来学习你的写作风格。

### 导出 Word / PDF

职位页“材料”标签下可以导出简历（按这个职位选出并排好的条目）和你改好的求职信。单栏排版、文字可选中，内容都是你的原话；`resume.sections` 可以调整各部分的顺序。命令行用 `accuratejob export ID [--format docx|pdf|both]`。你手动改过的导出文件不会被覆盖。

### 已关闭的职位

打分前会检查待处理的职位是否还开放：只看公司自己的页面或公开接口，从不访问求职网站；每次最多 40 个链接，只查 3 天没再出现的职位。只有明确的迹象才算关闭（页面不存在、页面写明、已过截止日期）。没有材料的职位关闭后，或 30 天没再出现时，会移出队列；已有材料的只做标记，由你决定。设置在 `config/settings.yaml` 的 `queue` 下，也可以用 `accuratejob check-open` 手动检查。

### 每晚自动运行

默认关闭。在 macOS 上运行 `python scripts/schedule.py install`，每天 02:17 会执行 `accuratejob nightly`（`remove` 停用）；在 Linux 上，这个命令会给出一行 cron 配置。夜间运行会按需启动已安装的 Ollama，或使用你选的本地模型服务，更新风格档案，再跑流水线。某个可选步骤失败时会继续往下跑，“系统”页会显示每一步的结果。默认只用本地模型，设 `nightly.allow_cloud: true` 才会用 Claude。改过 20 条回答后，还可以自动调优底稿的选取方式，需要先装可选包：`pip install -e ".[optimize]"`。

### 清理

原始批次、模型对职位的分析缓存、日志和备份会随每次运行增加。用 `accuratejob clean` 或“系统 → 清理”，会先列出 30 天以前的内容，你确认后才删除（命令行加 `--apply`）。最新的 5 个批次和每个文件最新的 5 份备份总会保留；你的资料、职位、投递记录和报告不会被改动。

### 技能匹配

不会扩写你的资料，而是把职位要求的每项技能展开成"证据技能 + 权重"：有这个技能，能在多大程度上说明满足这条要求。例如 machine learning ← PyTorch 0.9、XGBoost 0.85、scikit-learn 0.85、Python 0.4；data warehouse ← Snowflake 0.9、dbt 0.8、SQL 0.3。

- 每条要求取你已有技能里的**最高**权重，不累加。
- ≥ 0.8 算**会**，0.3–0.8 算**相关**，< 0.3 算**缺口**。必备和加分项分开平均（默认 0.8 / 0.2，`matching.skill_priority_weights`）。
- 每一行都能追溯，例如 `machine learning ✓ ← XGBoost 0.85 (from project NYC Taxi Fare Prediction)`，报告和职位页都会显示。
- **相关**只用于打分：不会成为求职信的依据，草稿里如果声称会这项技能，事实核查照样标出来。
- 权重由本地模型对每个词生成一次，缓存在 `output/cache/evidence/`；没有模型时用内置表。`matching.evidence_weights` 可以覆盖任何词。

## 隐私

- **不收集任何使用数据。** 没有遥测、统计、崩溃上报或更新检查，维护者看不到谁在用、怎么用，只能看到 GitHub 自带的仓库访问和克隆数。
- 只会连接你搜索的招聘网站和公司招聘页、GitHub（仅在你导入项目时），以及你选择的模型服务。只有在你要求安装本地模型时，才会从 GitHub 下载 Ollama，并通过 Ollama 下载模型。
- 资料、回答、简历、写作样本、数据库和生成的材料都在 `data/` 和 `output/`。除模板外，Git 会忽略这两个目录。
- 界面只监听 `127.0.0.1`，每次启动都会生成新令牌。
- 使用 `hybrid`、`cloud`，或在设置了 API key 时使用 `auto`，写作所需的文字会发给 Anthropic API；风格档案和写作样本从不发送，有风格档案时什么都不发；`local` 和 `offline` 不会。
- `samples/` 和 `reports/` 里的内容都属于虚构人物 Alex Demo，不能用于真实申请。

## 开发

```bash
.venv/bin/python -m pytest -q
```

测试不联网，也不调用模型。每次推送和 PR，GitHub Actions 都会按 `uv.lock` 里的确切版本在 Linux 和 macOS 上运行测试（`uv sync --locked --extra dev --extra ui --extra scrape --extra cloud` 安装同一组依赖）。改了 `pyproject.toml` 里的依赖后，运行 `uv lock`。代码地图和约定见 [AGENTS.zh-CN.md](AGENTS.zh-CN.md)。

## 许可证

[PolyForm Noncommercial 1.0.0](LICENSE)。出于任何非商业目的，包括自己求职，都可以使用、学习、修改和分享 AccurateJob；不允许商用。因此本项目是“源码公开”，不是严格意义上的“开源”。
