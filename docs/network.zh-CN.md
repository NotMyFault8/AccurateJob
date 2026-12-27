# AccurateJob 的全部联网行为

[English](network.md) · 简体中文

下表有些是自动发生的，有些只在你要求时才发生；关掉自动连接的设置，不会拦住你自己主动要求的操作。

除下表以外没有别的连接：没有遥测、统计和崩溃上报，界面也不从互联网加载任何内容。访问网站时只报程序名和版本（`accuratejob/0.1.0 (personal job search)`），不带你的姓名、邮箱或资料。和任何联网一样，对方能看到你的 IP 地址。

| 连接谁 | 什么时候 | 发送什么 | 怎样关闭 |
|---|---|---|---|
| **所读取公司的招聘板**：程序自带的公司名录和你自己的列表，平台有 Greenhouse、Lever、Ashby、SmartRecruiters、Workable、Recruitee、Workday、BambooHR、Personio、SAP SuccessFactors、Phenom、Avature、Eightfold，或公司自己的网站。读取 Workday、BambooHR 和公司自己地址上的网站前，先读 `robots.txt`；它们链接或转到的其他地址也一样 | 实时抓取；测试某家公司的招聘板（界面或 `accuratejob ats test`）；设置了每晚运行时每晚一次 | 公司的招聘板名称。**Workday、Phenom、Avature 和 Eightfold 还会收到你的职位搜索词** | `ats.directory: false` 只留你自己的列表。`ats.enabled: false` 停止实时抓取；你自己点测试的招聘板仍会读取 |
| 这些招聘板上的**单个职位页面** | 实时抓取时，两条职位可能是同一个 | 只有网页地址 | `dedupe.resolve_web: false`。它同时会关掉下一行的自动检查 |
| **待处理职位的页面**，看是否仍在招聘 | 评分前，每个职位最多 3 天查一次；以及你主动要求时 | 只有网页地址 | `queue.check_open: false` 只停止自动检查。**检查职位是否还开放**和 `accuratejob check-open` 仍会访问 |
| **你粘贴的链接** | 导入时 | 只有网页地址 | 不导入链接 |
| **GitHub**（`api.github.com`） | 从 GitHub 导入项目时 | 你填写的 GitHub 用户名 | 不从 GitHub 导入 |
| **GitHub**（`api.github.com`，AccurateJob 的最新发布） | 打开界面时，每天最多一次；在你看过说明并同意之前从不询问。演示工作区、命令行和夜间运行都不问。没有得到回答时不显示任何内容，当天也不再问 | 只有程序名和版本 | 提示里的**关闭**、“系统与设置”里的开关，或 `updates.check: false` |
| **GitHub**（`ollama/ollama` 发布页） | 点击**安装 Ollama** 时 | 与你无关的内容 | 自己安装 Ollama |
| **Hugging Face**（`huggingface.co`），连不上时改用 **ModelScope**（`modelscope.cn`），以及它们转向的服务器 | 在 macOS 应用里点“下载并使用”时 | 只有文件地址，以及程序的名称和版本 | 改用 Ollama 或其他程序 |
| **Ollama 模型库**，由 Ollama 连接 | 下载模型时 | 模型名称 | 使用已有的模型 |
| 本机的**本地模型**，内置的或其他程序里的（仅限 `localhost`） | 评分、核查、写作、读取简历、计算向量 | 你的资料，不离开本机 | 见[完全不用模型](#完全不用模型) |
| 本机的 **Ollama、LM Studio、llama.cpp 或 Jan** | 界面会问 Ollama 是否在运行、有哪些模型；其余几个只在你点**检测**或运行 `accuratejob setup-model` 时才问 | 与你无关的内容 | 关闭那些程序。询问只发往 `localhost`，不会去别处 |
| **Anthropic 或 OpenAI**，用你自己的 key | 写作时；仅在设置了 key 且配置档为 `auto`、`hybrid` 或 `cloud` 时；有风格档案时从不发送 | 职位描述、草稿依据的那一条回答（或简历要点和学历），以及关联的故事。不含姓名和联系方式，除非你自己写在了里面；求职信的署名在最后一次请求之后才在本机加上；你确认可复用的定稿成为下一封信的底稿之前，会先在本机去掉它。分不清署名是谁加的（例如用旧版本学习的定稿）时，这封信只在本机使用 | 配置档 `local`，或不设置 key。夜间即使有 key 也不发送，除非设置 `nightly.allow_cloud: true` |

发布文件的下载次数由 GitHub 统计，那里的每个项目都是这样。本程序不参与计数，也没有自己的统计代码。

拒绝连接的情况：

- **招聘网站**（LinkedIn、Indeed、Glassdoor、ZipRecruiter、Monster）：不发请求，也不跟随指向它们的重定向。
- **指向内部的链接**：职位或公司页面里的文件链接、本机地址和局域网地址都不打开。每次连接（包括重定向之后）都会检查域名实际指向的地址。使用系统代理时由代理解析域名，所以只能检查链接里写的地址。有些 VPN 软件会给每个域名都返回虚构地址（198.18.x.x），所有网页因此看起来都像本地地址；请改用它的代理模式。
- **不在本机的“本地”模型**：其他电脑和 Ollama 的云端模型收不到任何文字。`localhost` 上通往其他电脑的隧道无法识别。

发往 Anthropic 或 OpenAI 的请求失败后不会重发：这一份草稿和它之后的每个版本都留在本机。下一条回答或下一封信是新的文字，仍可能发送。真实服务尚未实际试过，测试用的是模拟服务。

## 完全不用模型

每个配置档都自带模型设置，所以在启用配置档时，只写 `llm.local.backend: none` 不起作用。请在 `config/settings.yaml` 里对配置档来写：

```yaml
model_profiles:
  auto:                              # 你使用的配置档
    llm: {local: {backend: none}}
    embeddings: {backend: tfidf}
```

此时评分按规则计算，材料用你自己的原文。不写 `embeddings` 的话，仍会访问向量模型。`.env` 里有 API key 时，`auto`、`hybrid`、`cloud` 仍可以用云端写作；要一并排除，请对 `local` 这样写并使用它。

## 其他程序

Ollama、LM Studio 等模型程序是独立软件，可能自行联网，例如检查更新。系统的代理设置（`HTTPS_PROXY`）对本地模型以外的连接都有效。你点击的链接会在浏览器里打开。
