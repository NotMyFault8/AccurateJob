# 0.1.0 发布说明（草案）

[English](release-notes.md) · 简体中文

**AccurateJob 从公司官网招聘页找职位，对照你的经历打分，并用你自己的话准备每份申请，全部在你自己的电脑上完成。所有内容由你审阅、由你提交。**

- **只读公司官网。** 自带 1502 家公司，也可以添加自己的。从不读取 LinkedIn、Indeed 等招聘网站。
- **只写你的事实。** 模型写的每句话都要有你资料里的一句作为依据，没有确认的内容不会进入简历或求职信。
- **理由清楚。** 只有职位明确排除你时才淘汰，每个分数都说明依据。
- **默认保护隐私。** 由你电脑上的本地模型工作，不收集使用数据，也不需要账号。云端写作是可选的。[全部联网行为](network.zh-CN.md)。
- **中英文界面。** 可导出 Word 和 PDF。

**安装**需要 macOS 或 Linux（不支持 Windows）和 Python 3.12 或更高版本：

```bash
git clone https://github.com/NotMyFault8/AccurateJob.git
cd AccurateJob
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev,ui,cloud]"
.venv/bin/accuratejob ui --demo
```

这会打开一个用虚构人物做的演示，不需要模型或账号。接下来见[快速开始](../README.zh-CN.md#快速开始)。

**macOS 应用：** 需要 macOS 14 或更高版本和 Apple 芯片。从 [Releases 页面](https://github.com/NotMyFault8/AccurateJob/releases)下载 `AccurateJob-0.1.0-macos-arm64.zip` 和 `SHA256SUMS`，打开之前先校验：

```bash
cd ~/Downloads
grep AccurateJob-0.1.0-macos-arm64.zip SHA256SUMS | shasum -a 256 -c
```

结果必须以 `OK` 结尾。Intel Mac 请[自己构建](../README.zh-CN.md#macos-app)。

**模型：** 推荐在自己电脑上用 Ollama 运行 Qwen3 8B（`qwen3:8b`）。可以选用任何其他本地模型，但不保证质量。云端写作需要你自己的 Claude 或 OpenAI API key；订阅不等于 API key。

**使用前请知道**

- 每份草稿发送前都要读一遍。事实核查只对照你写过的内容，不能判断你写的是否属实。
- 还没有用真实的 Claude 和 OpenAI 服务试过写作。
- macOS 应用没有经过 Apple 公证：需要在“系统设置 → 隐私与安全性”里允许一次。
- 本地模型需要内存：推荐的 Qwen3 8B 需要 10 GB 或更多内存的电脑。没有显卡时会很慢，适合放到夜里运行。

**许可证：** PolyForm Noncommercial 1.0.0。非商业用途免费，包括你自己找工作；不允许商业使用。

全部变更见[更新日志](../CHANGELOG.zh-CN.md)。
