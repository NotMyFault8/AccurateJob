# AccurateJob

[English](README.md) · 简体中文

在你自己电脑上运行的个人求职 Agent。它负责找职位、过滤、打分，并**用你自己的话**准备每份申请。你审核后自己提交。

AccurateJob 不是海投机器人。它只关心两件事：哪些职位值得投，以及每份申请是否真的针对这个职位。

- **匹配**：硬条件过滤、技能覆盖、语义相似度，加上可选的 LLM 评分，合成 1–5 分并给出理由。
- **定制**：挑选和排序简历 bullet，不改字；在你亲手写的回答上做最小改写。
- **事实核查**：模型写的每一句都会对照你的资料、故事和回答。无法确认的不采用，改用你的原文（[怎么核查](#事实怎么核查)）。
- **本地优先**：打分、核查和写作由你电脑上的本地模型完成，资料不出电脑，用多少次都不花钱。界面会按你的电脑挑选合适的模型大小，并且可以帮你安装。填入自己的 API key 且没有建风格档案时，可以让 Claude 或 OpenAI 负责写作。完全没有模型时，才用规则兜底。
- **由你提交**：AccurateJob 从不代你提交申请。

界面默认英文，点顶栏的“中文”按钮切换成中文。

![主页：开始匹配、结果图表和最匹配的职位](docs/images/dashboard.zh.jpg)

| 为什么匹配 | 用你自己的话写的材料 |
|---|---|
| ![职位页：分数由什么组成，背后是哪些技能](docs/images/job.zh.jpg) | ![一个职位的求职信和回答](docs/images/materials.zh.jpg) |

## 快速开始

需要 macOS 或 Linux，以及 Python 3.12 或更高版本。

| 系统 | 支持情况 |
|---|---|
| macOS | 全部功能：源码版，以及 [App](#macos-app)（macOS 14 或更高版本）。每次改动都在 macOS 上测试 |
| Linux | 源码版，每次改动都在 Ubuntu 上测试。没有 App，界面在浏览器里打开；夜间运行需要自己把程序给出的一行加进 cron |
| Windows | 不支持：程序会给出说明后退出。在 WSL 里用 Linux 版也许可行，但没有人试过 |

```bash
git clone https://github.com/NotMyFault8/AccurateJob.git
cd AccurateJob
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev,ui,cloud]"
.venv/bin/accuratejob ui --demo
```

浏览器会打开 http://127.0.0.1:8765，使用虚构人物 Alex Demo 的数据。先看看效果：点“开始匹配”，演示空间会运行样例职位。想看到真正的草稿，请先[安装本地模型](#模型)；没有模型时运行也能完成，并会说明这次没有用模型。

六个样例职位展示各种结果：三个高匹配职位会生成回答和求职信，一个走快投，两个被过滤。在主页打开 **Kingfisher Bikeshare** 就能看到材料。不用模型时，材料是 Alex 的原文加上公司名和职位名，并标记需人工；接入模型后还会按职位描述改写。

在命令行做同样的运行：

```bash
.venv/bin/accuratejob --config samples/demo_settings.yaml run --sample samples/jobs.json
```

## macOS App

App 需要 macOS 14 或更高版本，里面已经装好 Python 和所有依赖，使用时不需要终端。

下载 0.2.0 版：从 [Releases 页面](https://github.com/NotMyFault8/AccurateJob/releases)下载 `AccurateJob-0.2.0-macos-arm64.zip`（Apple 芯片）和 `SHA256SUMS`。打开之前先校验，结果必须以 `OK` 结尾：

```bash
cd ~/Downloads
grep AccurateJob-0.2.0-macos-arm64.zip SHA256SUMS | shasum -a 256 -c
```

用的是 Intel Mac，或者想自己构建时，在 Mac 上运行：

```bash
.venv/bin/pip install -e ".[app]"
.venv/bin/python scripts/build_app.py
```

会生成 `dist/AccurateJob.app` 和一个可以分享的 `.zip`。构建请用 [python.org](https://www.python.org/downloads/) 或 conda-forge 的 Python。在 Apple 芯片上构建的 App 只能在 Apple 芯片上运行；Intel 版要在 Intel Mac 上构建。

- **第一次打开**：App 没有经过 Apple 公证，macOS 会拦截。确认来源可信后，到“系统设置 → 隐私与安全性”点“仍要打开”。
- **你的数据**在 `~/Library/Application Support/AccurateJob`，不在 App 里。换新版 App 不会丢数据。
- **AI 模型**在首页一键下载：选 Qwen3 4B（2.8 GB，推荐）或 Qwen3 8B（5.3 GB），App 会自动下载、校验和自检。不需要 Ollama 或终端，之后也不需要联网。模型放在数据文件夹里（见[模型](#模型)）。
- 本文其他地方的命令和路径针对源码版。在 App 里，`data/`、`config/` 和 `.env` 都在上面的数据文件夹中。

## 用于自己的求职

1. 生成个人文件。这会从模板创建档案、故事库、答案库和 `.env`：

   ```bash
   .venv/bin/accuratejob init
   .venv/bin/accuratejob ui
   ```

2. 首次打开时，主页分三步带你完成（在 macOS 应用里，前面还有一步：设置 AI 模型）：上传一份或多份简历（PDF、DOCX、TXT 或 Markdown），核对读到的内容，然后点“开始匹配”。每个字段都会回到原文核对，确认后再保存。最后一步还会问职位名称、地点和工作许可。搬迁和薪资在“简历与资料”里填。这些系统都不猜。

其余几步能让草稿更好，可以等第一次运行之后再做：

3. 在“答案库”用平时的语气写常见问题的回答和一封通用求职信，系统会在这些文字上改写。求职信里，在公司名和职位名的位置写 `[company]` 和 `[role]`。

   如果你已经把回答整理成文档，可以点“从文件导入”，支持 DOCX、TXT 和 Markdown。它只把文字拆成问题和回答，不改一个字，由你逐条核对、勾选后保存。每个问题设成标题，或以 `Q:` 开头，识别最准。PDF 请先另存为 DOCX。
4. 在“故事库”写下真实经历，以及可以引用的事实和数字。
5. 在“写作样本与风格”加入自己写的英文，构建风格档案。
6. 在“搜索与过滤”页设置职位名称、地点、过滤条件和要关注的公司，然后在主页点“开始匹配”。这个页面只改 `config/settings.yaml` 里的这些值，其他设置可以直接编辑该文件。

`accuratejob doctor` 会列出还缺什么。

## 职位来源

**只读取公司招聘页。** AccurateJob 读取公司在 Greenhouse、Lever、Ashby、Workday、SAP SuccessFactors 等系统上的公开页面：

- **公司名录**随程序提供：1502 家大、中、小公司，招聘页在整理名单时都已确认（2026 年 12 月）。在 `config/settings.yaml` 里设 `ats.directory: false` 可以关闭。
- **你自己的公司**：在“搜索与过滤”页粘贴链接，或写进设置文件：

```yaml
ats:
  boards:
    - {ats: greenhouse, board: stripe}
    - {ats: ashby, board: ramp}
    - {ats: successfactors, url: "https://jobs.example.com"}                  # phenom、avature 也这样写：招聘网站的地址
    - {ats: eightfold, url: "https://careers.example.com", board: example.com}
```

**从不读取 LinkedIn、Indeed 等招聘网站**，无论设置里怎么写；指向它们的链接和跳转也不会访问。它们的条款禁止或限制自动访问。在那里看到合适的职位，请自己打开，再导入雇主自己的链接。旧版本从这些网站收集的职位仍保留在你的数据库里。

## 模型

AccurateJob 默认就要用模型。本地模型让资料留在你的电脑上，用多少次都不花钱；核对职位要求、打分、事实核查和写作都会因此更准。

| 配置档 | 打分与核查 | 写作 | 向量 |
|---|---|---|---|
| `auto`（默认） | 你的本地模型 | 设置了 API key 时用你的云端模型*；否则用本地模型 | nomic-embed-text |
| `local` | 你的本地模型 | 你的本地模型 | nomic-embed-text |
| `hybrid` | 你的本地模型 | 你的云端模型：先用较小的，自检不过时换更强的* | nomic-embed-text |
| `cloud` | 你的本地模型 | 你的云端模型：始终用更强的* | nomic-embed-text |

\* **风格档案不会离开这台电脑。** 建了风格档案以后，无论选哪个配置档、有没有 API key，都由本地模型写作；没有本地模型时，草稿就是你的原文。以你自己写的开头起笔的求职信也一样。想让云端模型写作，把 `data/style_profile.yaml` 移走即可。某次云端调用失败时，那份草稿改由本地模型写，运行结果里会说明。

没有“不用模型”的配置档。万一没有模型可用，运行照样能完成，用规则打分、保留你的原文，同时命令行、报告和每个职位页都会提示这次没有用模型。会读取你整份资料或写作样本的步骤（事实核查、简历解析、文风、技能权重）无论选哪个配置档，都只交给这台电脑上的模型。

### 在 macOS 应用里

App 自带运行模型的程序（[llama.cpp](https://github.com/ggml-org/llama.cpp) 的一个构建版本）。在首页或“系统与设置 → 本地模型”里选一个模型，点“下载并使用”：

| 模型 | 下载大小 | 建议内存 |
|---|---|---|
| **Qwen3 4B**：效率更高，下载更快（推荐） | 2.8 GB | 8 GB |
| **Qwen3 8B**：更精准，体积更大，需要更多内存 | 5.3 GB | 16 GB |

- 两个选项都包含用来比较文字的向量模型 `nomic-embed-text`。文件来自 Hugging Face，连不上时改用 ModelScope；只有 SHA-256 与程序里写定的一致才会使用。
- 下载中断后会接着下。最后模型要答对两道小题，通过了才启用。
- 第一次用到时启动，空闲五分钟后释放内存，随 App 一起退出。
- 仍然可以用 Ollama、LM Studio 等程序：在同一页的“高级”里。
- 许可：llama.cpp 使用 MIT 许可，模型使用 Apache 2.0。许可全文在 App 的 `Contents/Resources/llama/LICENSES.txt` 里。

用源码运行时，可以用 `python scripts/build_llama.py` 构建同一个程序（需要 git、cmake 和 C++ 编译器）；否则按下面的方法使用 Ollama。

### 用 Ollama 安装本地模型

在界面里打开“系统与设置 → 本地模型”，或者在终端运行 `accuratejob setup-model`。两者都会显示内存、可用磁盘、适合的模型大小，以及已经装好的内容。

1. **安装 Ollama**：点“安装 Ollama”（或 `accuratejob setup-model --install-ollama`），会从 [github.com/ollama/ollama](https://github.com/ollama/ollama/releases) 下载最新版本，用该版本公布的 SHA-256 校验，再解压到 `.runtime/`（App 里是数据文件夹）。不会装到系统目录，模型也放在 `.runtime/models`。支持 macOS 和 Linux（x86-64 与 ARM）。也可以自己从 [ollama.com](https://ollama.com/download) 安装。
2. **选择大小**：**推荐 Qwen3 4B**；Qwen3 8B 更精准，但更大、更慢：

   | 规格 | Ollama 标签 | 下载 | 内存 | 质量 |
   |---|---|---|---|---|
   | 4B · 4-bit | `qwen3:4b-instruct` | 2.5 GB | 6 GB 以上 | **推荐**，效率更高，下载更快 |
   | 8B · 4-bit | `qwen3:8b` | 5.2 GB | 10 GB 以上 | 更精准，体积更大，需要更多内存 |
   | 8B · 8-bit | `qwen3:8b-q8_0` | 8.9 GB | 16 GB 以上 | 8B，精度略高 |
   | 1.7B · 4-bit | `qwen3:1.7b` | 1.4 GB | 不限 | 适合较旧的电脑，同样私密、免费 |

   程序按电脑的总内存推荐大小；如果其他程序眼下占用太多内存，也会提醒你。

   4B 换来什么、代价是什么？下面是一次小规模对比（4 个处理器核心，没有显卡）：给三个样例职位打分，4B 用了 9 分钟，8B 用了 13 分钟。但 4B 漏掉了样例资料里的学位，还把一条 SQL 报表的经历当成 Snowflake 经验；8B 认出了学位。在事实核查用的 40 句真话和 40 句假话里，单靠模型判断，4B 误信了 9 句假话，8B 误信了 18 句，所以 4B 并不是处处更差。无论用哪个模型，程序自己的规则都会再检查每一句。

   点“下载并使用”（或 `accuratejob setup-model --pull recommended`），会通过 Ollama 下载这个模型和向量模型 `nomic-embed-text`（0.3 GB），再写进设置里的 `local_model`。之后所有用本地模型的配置档都用它。
3. **检查**：`accuratejob models --check`。

要用模型的命令（运行流水线、`resume import`、`style build`、`models --check` 等）会自动启动已安装但没在运行的 Ollama，用完再关掉。在界面里，运行流水线、解析简历和构建风格档案时也会自动启动它，关闭 AccurateJob 时一并停止。在没有显卡的电脑上，读一份简历或构建风格档案要几分钟，一个精投职位还要更久。

### 使用电脑上已有的模型

> **使用其他模型不保证生成质量。** 你可以选用任何本地模型，但 AccurateJob 按 Qwen3 4B 和 8B 设计。换用其他模型时，打分、核查和写作都可能变差，请格外仔细地检查每份草稿。

点“检测”（或不带参数运行 `accuratejob setup-model`），会列出 Ollama 里的模型，以及其他本地模型程序在常用端口上提供的模型：LM Studio（1234）、llama.cpp 的 `llama-server`（8080）、Jan（1337）、vLLM（8000）。点“使用这个”，或者在命令行指定：

```bash
.venv/bin/accuratejob setup-model --use qwen3:14b
.venv/bin/accuratejob setup-model --use llama-3.1-8b-instruct --server http://127.0.0.1:1234
```

- **任何 Ollama 模型**：`ollama pull 名称`（名称见 [ollama.com/library](https://ollama.com/library)），再检测。7–9B 的指令微调模型效果最好。
- **LM Studio**：加载一个模型，启动本地服务器（Developer → Start server）。
- **llama.cpp**：`llama-server -m MODEL.gguf --port 8080`。
- 本地模型必须在这台电脑上运行：只接受 `localhost` 地址，Ollama 也一样；Ollama 的云端模型（`…:cloud`、`…-cloud`）会把你的文本发到它的服务器，所以不接受。如果设置里写了这样的模型，什么都不会发给它，运行结果里会说明。localhost 上的隧道或代理如果把文本转给别的机器，程序无法识别。
- 向量仍然优先用 Ollama 的 `nomic-embed-text`，没有时用 TF-IDF。地址由 `embeddings.host` 设置；没设置时，用运行对话模型的那个 Ollama；本地模型由 LM Studio 等其他程序提供时，用 `http://localhost:11434`。对话和向量可以用两个 Ollama 地址，会分别启动、检测和下载模型，但都必须在本机。

### 用你自己的 key 让 Claude 或 OpenAI 写作

这一步是可选的。AccurateJob 没有自己的账号系统或服务器：API key 由你提供，服务商按用量向你收费。**Claude、ChatGPT 或 Codex 的订阅不等于 API key**，API 单独计费。

1. 创建 key：[Claude](https://platform.claude.com) 或 [OpenAI](https://platform.openai.com/api-keys)。
2. 写进 `.env`，然后重新启动 AccurateJob：

   ```
   ANTHROPIC_API_KEY=…
   OPENAI_API_KEY=…
   ```
3. 默认使用 Claude。想用 OpenAI，在“系统与设置 → 云端写作”里选择，或运行 `accuratejob setup-cloud --use openai`。

| 服务 | 初稿 | 自检不过时，以及 `cloud` 配置档 |
|---|---|---|
| Claude | `claude-haiku-5-5` | `claude-sonnet-5-5` |
| OpenAI | `gpt-6.1-terra` | `gpt-6.2-sol` |

在同一个地方也可以指定其他模型（`--model`、`--strong-model`）。只会发送职位描述、草稿所依据的那一条回答（或那几条简历要点），以及关联到它的故事，见[隐私](#隐私)。打分、事实核查和简历读取始终使用本地模型。

**请同时运行一个本地模型**：云端模型写的内容由它核查。没有本地模型时，只保留你的原文能证明的句子，所以大多数云端草稿会换回你的原文。

### 选择配置档

可以在主页的“选项”里选择配置档，也可以在设置里改 `active_model_profile`，或者把 `--profile` 写在命令前面：`accuratejob --profile local run`。

## 工作流程

```
找职位 ─► 去重 ─► 过滤 ─► 打分 ─► 定制 ─► 自检 ─► 待投递队列 ─► 你来提交
                          ▲       ▲                              │
                          │       └── 你改过的定稿 ──────────────┤
                          └── 面试 / 拒绝结果 ───────────────────┘
```

| 环节 | 做什么 |
|---|---|
| 找职位 | 读取公司在常见招聘系统上的公开招聘页。也可以按链接导入单个职位 |
| 去重 | 合并不同网站上的同一个职位。拿不准的保持分开，并列出来给你看 |
| 过滤 | 按经验、职位名、地点、国籍和工作许可的规则。只有职位描述明确排除你时才淘汰；说法不清楚，或你还没填的身份，会保留并提示。资料或设置改动后，被淘汰的职位会重新判断 |
| 打分 | 技能、语义相似度，以及由模型逐条核对的职位要求（可选） |
| 定制 | 把职位分成**精投**（全套材料）和**快投**（选好简历；表单收求职信时附一封短信） |
| 自检 | 事实来源、保留你原话的比例、文风相似度、套话和长度。你的资料无法确认的句子不采用，或改用你的原文（[怎么核查](#事实怎么核查)） |
| 导出 | 把按职位排好的简历和改好的求职信导出为 Word 或 PDF：单栏、文字可选中、都是你的原话。`resume.sections` 设置各部分的顺序 |
| 跟踪 | 职位页按日期记录投递的每一步和备注，并提醒你跟进（默认投递 10 天后，`tracking.follow_up_days`） |
| 学习 | 你改过的定稿进入答案库。确认后可以作为其他职位的底稿，公司名和职位名会被替换；你自己写的通用文本仍然优先。面试结果用来校准打分，建议的权重只有你接受后才生效 |

### 事实怎么核查

程序把草稿分句并编号。逐字保留的你的原句不需要核查，其余每一句：

1. **程序先在你自己写的文字里找出处。** 它会比较是谁做的、做了什么（协助不等于带领，原型不等于上线）、为谁做、用了什么工具和数字，以及你是否否认过。句子里多出你的资料没有的内容，就不采用，不管模型怎么说。
2. **本地模型逐句给出结论**，并引用支持它的原文。引文由程序自己核对。编造的引文、从否定句里截取的半句、与句子无关的引文，或者漏掉的结论，都不算确认。
3. **只交付确认过的文字。** 回答里有无法确认的句子时，会重写一次，仍不行就换回你的原文。求职信会删掉那一句；如果什么都不剩，就摘录你的简历。报告会写明没有采用什么、为什么。Word 和 PDF 只用这份文字生成。

模型怀疑、但你的原文能证明的句子会保留，并标出来请你看一眼。只由匹配推断出来的技能（例如由 Spark 推出 PySpark）不算你的事实，职位描述和写作样本里的内容也不算。

核查比较的是草稿和你写的内容；你写的内容是否属实，程序无从知道，这样的核查也不可能完美。**每份草稿发出前都请自己读一遍。** 在没有独立显卡的电脑上，每份草稿可能多花几分钟。`tailoring.fact_check_seconds` 限制时长（默认 600 秒），到时间后只保留能证明的句子。

### 投递记录

职位页会按日期记录每一步（投递、面试、拒绝、offer）和备注，日期可以改；默认投递 10 天后提醒跟进（`tracking.follow_up_days`）。命令行用 `accuratejob mark ID 状态 [--date YYYY-MM-DD] [--note 文字]` 和 `accuratejob followups`。

- 面试过的职位即使后来被拒，校准打分时也算进入过面试。建议的权重和分数线只有你点“采用这些值”才会写进配置。
- 你改过的定稿会进入答案库。确认后可以作为其他职位的底稿，公司名和职位名会被替换；你自己写的通用文本仍然优先。定稿不会用来学习你的写作风格。

### 导出 Word / PDF

职位页“材料”标签下可以导出简历（按这个职位选出并排好的条目）和你改好的求职信。单栏排版、文字可选中，内容都是你的原话；`resume.sections` 可以调整各部分的顺序。命令行用 `accuratejob export ID [--format docx|pdf|both]`。你手动改过的导出文件不会被覆盖。

### 已关闭的职位

打分前会检查待处理的职位是否还开放：只看公司自己的页面或公开接口，从不访问求职网站；每次最多 40 个链接，只查 3 天没再出现的职位。只有明确的迹象才算关闭（页面不存在、页面写明、已过截止日期）。没有材料的职位关闭后，或 30 天没再出现时，会移出队列；已有材料的只做标记，由你决定。设置在 `config/settings.yaml` 的 `queue` 下，也可以用 `accuratejob check-open` 手动检查。

### 每晚自动运行

默认关闭。在 macOS 上运行 `python scripts/schedule.py install`，每天 02:17 会执行 `accuratejob nightly`（`remove` 停用）；在 Linux 上，这个命令会给出一行 cron 配置。夜间运行会按需启动已安装的 Ollama，或使用你选的本地模型服务，更新风格档案，再跑流水线。某个可选步骤失败时会继续往下跑，“系统”页会显示每一步的结果。默认只用本地模型，设 `nightly.allow_cloud: true` 才会用云端模型。改过 20 条回答后，还可以自动调优底稿的选取方式，需要先装可选包：`pip install -e ".[optimize]"`。

### 清理

原始批次、模型对职位的分析缓存、日志和备份会随每次运行增加。用 `accuratejob clean` 或“系统 → 清理”，会先列出 30 天以前的内容，你确认后才删除（命令行加 `--apply`）。最新的 5 个批次和每个文件最新的 5 份备份总会保留；你的资料、职位、投递记录和报告不会被改动。

### 技能匹配

不会扩写你的资料，而是把职位要求的每项技能展开成"证据技能 + 权重"：有这个技能，能在多大程度上说明满足这条要求。例如 machine learning ← PyTorch 0.9、XGBoost 0.85、scikit-learn 0.85、Python 0.4；data warehouse ← Snowflake 0.9、dbt 0.8、SQL 0.3。

- 每条要求取你已有技能里的**最高**权重，不累加。
- ≥ 0.8 算**会**，0.3–0.8 算**相关**，< 0.3 算**缺口**。必备和加分项分开平均（默认 0.8 / 0.2，`matching.skill_priority_weights`）。职位里找到的已知技能不足 3 项（没有模型时 5 项）时，按必备技能补足，每项算覆盖一半：只对上一项说明不了完全合适。
- 每一行都能追溯，例如 `machine learning ✓ ← XGBoost 0.85 (from project NYC Taxi Fare Prediction)`，报告和职位页都会显示。
- 这些都只用于打分。无论是**会**还是**相关**，都不能让草稿说你掌握某项技能：那需要你自己写过。
- 权重由本地模型对每个词生成一次，缓存在 `output/cache/evidence/`；没有模型时用内置表。`matching.evidence_weights` 可以覆盖任何词。

## 命令

本文中的 `accuratejob` 都指 `.venv/bin/accuratejob`。想省去路径，先运行 `source .venv/bin/activate`。

| 命令 | 用途 |
|---|---|
| `accuratejob ui [--demo] [--native]` | 打开界面 |
| `accuratejob run [--sample 文件] [--limit N]` | 运行流水线 |
| `accuratejob import-url 链接… [--run]` | 按链接导入职位 |
| `accuratejob resume import 文件… [--save]` | 解析并合并简历 |
| `accuratejob github fetch [USER]` | 读取你公开的 GitHub README，建议项目描述 |
| `accuratejob style build --offline` | 构建风格档案 |
| `accuratejob queue` | 查看今天的队列 |
| `accuratejob mark ID 状态 [--date YYYY-MM-DD] [--note 文字]` | 更新投递状态 |
| `accuratejob followups` | 列出还在等回复的投递 |
| `accuratejob export ID [--format docx\|pdf\|both]` | 把一个职位的简历和求职信导出为 Word / PDF |
| `accuratejob clean [--older-than 30] [--apply]` | 列出旧的原始批次、模型分析缓存、日志和备份；加 `--apply` 才删除 |
| `accuratejob check-open` | 检查待处理的职位是否还开放 |
| `accuratejob nightly` | 无人值守的运行，供定时任务使用 |
| `accuratejob learn 文件夹` | 从你改过的定稿中学习 |
| `accuratejob calibrate` | 用面试结果对照打分 |
| `accuratejob setup-model [--pull 标签\|recommended] [--use 名称 [--server 地址]] [--install-ollama]` | 查看适合的模型大小，安装 Ollama，下载或切换本地模型 |
| `accuratejob setup-cloud [--use anthropic\|openai] [--model 名称]` | 用自己的 API key 做云端写作：说明和选择服务 |
| `accuratejob models --check` | 检查哪些模型配置档可用 |

## 隐私

- **不收集任何使用数据。** 没有遥测、统计或崩溃上报，维护者看不到谁在用、怎么用，只能看到 GitHub 自己统计的数字：仓库的访问和克隆次数，以及发布文件的下载次数。
- **界面每天向 GitHub 询问一次有没有新版本**，有就告诉你。第一次会先说明，等你同意后才询问；程序不会自动下载或安装任何东西。GitHub 能看到你的 IP 地址和正在使用的版本。可以在那条提示里、在“系统与设置”里关闭，或者设置 `updates.check: false`。演示工作区、命令行和夜间运行从不询问。
- 只会连接所读取公司的招聘页、你导入的职位链接、GitHub（仅在你导入项目时），以及你选择的模型服务。只有在你要求安装本地模型时，才会从 GitHub 下载 Ollama，并通过 Ollama 下载模型。[每一种连接、发送的内容和关闭方法](docs/network.zh-CN.md)。
- 资料、回答、简历、写作样本、数据库和生成的材料都在 `data/` 和 `output/`。除模板外，Git 会忽略这两个目录。
- 界面只监听 `127.0.0.1`，每次启动都会生成新令牌。
- 使用 `hybrid`、`cloud`，或在设置了 API key 时使用 `auto`，写作所需的文字会发给你选择的服务（Anthropic 或 OpenAI）；也就是职位描述、草稿所依据的那一条回答（或那几条简历要点和学历），以及你关联到该回答的故事。其他回答、个人档案、风格档案和写作样本从不发送，有风格档案时什么都不发；云端调用一旦失败，这份草稿和它之后的版本都只留在本机，下一条回答是新的草稿，仍可能发送；使用 `local` 时什么都不发。
- `samples/` 和 `reports/` 里的内容都属于虚构人物 Alex Demo，不能用于真实申请。

## 开发

```bash
.venv/bin/python -m pytest -q
```

测试不联网，也不调用模型。每个 PR 和 `main` 的每次改动，GitHub Actions 都会按 `uv.lock` 里的确切版本在 Linux 和 macOS 上运行测试，其他分支可手动启动（`uv sync --locked --extra dev --extra ui --extra cloud` 安装同一组依赖，Linux 上还有 `--extra optimize`）。另有一个不用模型的检查守住文件位置和导入关系：`python scripts/check_boundaries.py`（见[路径边界](docs/path-boundaries.zh-CN.md)）。改了 `pyproject.toml` 里的依赖后，运行 `uv lock`。代码地图和约定见 [AGENTS.zh-CN.md](AGENTS.zh-CN.md)。

```
config/             设置
data/               你的文件（Git 里只有模板）
samples/            演示人物和虚构职位
src/accuratejob/    流水线、匹配、定制、自检和界面
docs/                全部联网行为、发布说明、截图
scripts/            样例运行、构建和检查 macOS App、夜间定时
reports/            演示数据的样例输出
tests/              测试，不联网、不调用模型
boundaries.toml     哪类文件放哪里，各部分可以导入什么
```

## 许可证

[PolyForm Noncommercial 1.0.0](LICENSE)。出于任何非商业目的，包括自己求职，都可以使用、学习、修改和分享 AccurateJob；不允许商业使用。因此本项目是“源码公开”，不是严格意义上的“开源”。
