# AccurateJob

[English](README.md) · 简体中文

在你自己电脑上运行的个人求职 Agent。它负责找职位、过滤、打分，并**用你自己的话**准备每份申请。你审核后自己提交。

AccurateJob 不是海投机器人。它只关心两件事：哪些职位值得投，以及每份申请是否真的针对这个职位。

- **匹配**：硬条件过滤、技能覆盖、语义相似度，加上可选的 LLM 评分，合成 1–5 分并给出理由。
- **定制**：挑选和排序简历 bullet，不改字；在你亲手写的回答上做最小改写。
- **事实核查**：草稿里的数字、技能和说法都会对照你的资料和故事，没有出处的会删除或标出。
- **本地优先**：可以完全离线，可以用 Ollama 本地模型，也可以填入 API key 让 Claude 负责写作。
- **由你提交**：AccurateJob 从不代你提交申请。

界面支持中文和英文，在顶栏切换。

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

## 用于自己的求职

1. 运行 `.venv/bin/accuratejob init` 生成个人文件，再用 `.venv/bin/accuratejob ui` 打开界面。
2. 在“简历与资料”上传一份或多份简历。每个字段都会回到原文核对，确认后再保存。工作许可、搬迁和薪资由你填写，系统不猜。
3. 在“答案库”用平时的语气写常见问题的回答和一封通用求职信，系统会在这些文字上改写。
4. 在“故事库”写下真实经历，以及可以引用的事实和数字。
5. 在“写作样本与风格”加入自己写的英文，构建风格档案。
6. 在 `config/settings.yaml` 设置搜索词、地点和过滤条件，然后运行流水线。

`accuratejob doctor` 会列出还缺什么。

## 模型

| 配置档 | 打分与核查 | 写作 | 向量 |
|---|---|---|---|
| `offline` | 仅规则 | 保留你的原文，标记需人工 | TF-IDF |
| `local` | Ollama 上的 qwen3:8b | qwen3:8b | nomic-embed-text |
| `hybrid` | qwen3:8b | Claude Haiku，自检不过时换 Sonnet | nomic-embed-text |
| `cloud` | qwen3:8b | Claude Sonnet | nomic-embed-text |

本地模型需要先安装 [Ollama](https://ollama.com)，再执行 `ollama pull qwen3:8b` 和 `ollama pull nomic-embed-text`。使用 `hybrid` 或 `cloud` 时，把 `ANTHROPIC_API_KEY` 写进 `.env`。

常用命令和各环节说明见[英文 README](README.md#commands)。

## 隐私

- 资料、回答、简历、写作样本、数据库和生成的材料都在 `data/` 和 `output/`。除模板外，Git 会忽略这两个目录。
- 界面只监听 `127.0.0.1`，每次启动都会生成新令牌。
- 使用 `hybrid` 或 `cloud` 时，写作所需的文字会发给 Anthropic API；`offline` 和 `local` 不会。
- `samples/` 和 `reports/` 里的内容都属于虚构人物 Alex Demo，不能用于真实申请。

抓取前请查看各招聘网站的条款。默认设置的请求频率较低，但如何使用由你负责。

## 开发

```bash
.venv/bin/python -m pytest -q
```

测试不联网，也不调用模型。代码地图和约定见 [AGENTS.md](AGENTS.md)。
