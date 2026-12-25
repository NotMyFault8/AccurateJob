# AccurateJob 的全部联网行为

[English](network.md) · 简体中文

除下表以外没有别的连接：没有遥测、更新检查和崩溃上报，界面也不从互联网加载任何内容。访问网站时只报程序名和版本（`accuratejob/0.1.0 (personal job search)`），不带你的姓名、邮箱或资料。和任何联网一样，对方能看到你的 IP 地址。

| 连接谁 | 什么时候 | 发送什么 | 怎样关闭 |
|---|---|---|---|
| **所读取公司的招聘板**：程序自带的公司名录和你自己的列表，平台有 Greenhouse、Lever、Ashby、SmartRecruiters、Workable、Recruitee、Workday、BambooHR、Personio，或公司自己的网站 | 实时抓取；测试某家公司的招聘板（界面或 `accuratejob ats test`）；设置了每晚运行时每晚一次 | 公司的招聘板名称。**Workday 还会收到你的职位搜索词** | `ats.directory: false` 只留你自己的列表，`ats.enabled: false` 全部停止 |
| 这些招聘板上的**单个职位页面** | 实时抓取时，两条职位可能是同一个 | 只有网页地址 | `dedupe.resolve_web: false` |
| **待处理职位的页面**，看是否仍在招聘 | 评分前，每个职位最多 3 天查一次；以及你主动要求时 | 只有网页地址 | `queue.check_open: false` |
| **你粘贴的链接** | 导入时 | 只有网页地址 | 不导入链接 |
| **GitHub**（`api.github.com`） | 从 GitHub 导入项目时 | 你填写的 GitHub 用户名 | 不从 GitHub 导入 |
| **GitHub**（`ollama/ollama` 发布页） | 点击**安装 Ollama** 时 | 与你无关的内容 | 自己安装 Ollama |
| **Ollama 模型库**，由 Ollama 连接 | 下载模型时 | 模型名称 | 使用已有的模型 |
| 本机的**本地模型**（仅限 `localhost`） | 评分、核查、写作、读取简历、计算向量 | 你的资料，不离开本机 | `llm.local.backend: none` |
| **Anthropic 或 OpenAI**，用你自己的 key | 写作时；仅在设置了 key 且配置档为 `auto`、`hybrid` 或 `cloud` 时；有风格档案时从不发送 | 职位描述、草稿依据的那一条回答（或简历要点和学历），以及关联的故事。不含姓名和联系方式，除非你自己写在了里面 | 配置档 `local`，或不设置 key |

拒绝连接的情况：

- **招聘网站**（LinkedIn、Indeed、Glassdoor、ZipRecruiter、Monster）：不发请求，也不跟随指向它们的重定向。
- **指向内部的链接**：职位或公司页面里的文件链接、本机地址和局域网地址都不打开。公开域名若指向局域网设备，程序识别不出来。
- **不在本机的“本地”模型**：其他电脑和 Ollama 的云端模型收不到任何文字。`localhost` 上通往其他电脑的隧道无法识别。

Ollama、LM Studio 等模型程序是独立软件，可能自行联网，例如检查更新。系统的代理设置（`HTTPS_PROXY`）对本地模型以外的连接都有效。你点击的链接会在浏览器里打开。
