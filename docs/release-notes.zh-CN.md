# 0.1.0 发布说明

[English](release-notes.md) · 简体中文

**AccurateJob 从公司官网招聘页找职位，对照你的经历打分，并用你自己的话准备每份申请，全部在你自己的电脑上完成。所有内容由你审阅、由你提交。**

- **只读公司官网。** 自带 1502 家公司，也可以添加自己的。从不读取 LinkedIn、Indeed 等招聘网站。
- **只写你的事实。** 模型写的每句话都要有你资料里的一句作为依据，没有确认的内容不会进入简历或求职信。
- **理由清楚。** 只有职位明确排除你时才淘汰，每个分数都说明依据。
- **默认保护隐私。** 由你电脑上的本地模型工作，不收集使用数据，也不需要账号。云端写作是可选的。界面每天向 GitHub 询问一次有没有新版本，先征得你同意，也可以关闭。[全部联网行为](network.zh-CN.md)。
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

**模型：** 推荐 Qwen3 4B；Qwen3 8B 更精准，也更大。在 macOS 应用里点一下就能下载（2.8 GB 或 5.3 GB），不需要 Ollama 和终端。在 Linux 上或用源码运行时，由 Ollama 运行它们。可以选用任何其他本地模型，但不保证质量。云端写作需要你自己的 Claude 或 OpenAI API key；订阅不等于 API key。

**使用前请知道**

- 每份草稿发送前都要读一遍。事实核查只对照你写过的内容，不能判断你写的是否属实。
- 还没有用真实的 Claude 和 OpenAI 服务试过写作。
- macOS 应用没有经过 Apple 公证：需要在“系统设置 → 隐私与安全性”里允许一次。
- 本地模型需要内存：Qwen3 4B 建议 8 GB，8B 建议 16 GB。没有显卡时会很慢，适合放到夜里运行。
- 在一次小规模对比里，Qwen3 4B 漏掉了样例资料里的学位，还把一条 SQL 报表的经历当成 Snowflake 经验；8B 认出了学位。内存够的话可以选 8B。

**这个版本的已知限制**

- **打分。** 分数看的是你的资料覆盖了职位要求的多少。新的打分方法（技能和经历分别设上限）还在计划中，这个版本没有启用。
- **事实核查。** 一句话有没有比你的原文多说了什么，是按措辞规则判断的。固定的 239 句虚假改写没有一句能进入文件，但规则就是照着这一组改好的，换一种写法仍可能漏过。最常见的一种：同一句话里，某个细节被挪到了另一样东西上。
- **真话被删。** 核查宁可删掉一句真话，也不放过一句假话：原文是 “… to produce rent summaries” 时，不接受 “I produced rent summaries”。这时会用你自己的原句。
- **合适的职位。** 固定的 335 条合适职位没有一条被误淘汰，目标是不超过 2%。规则同样是照着这一组改好的，这个数字不能说明其他写法的职位，所以请不时看一眼“已过滤”。
- **只提示，不决定。** 能读成两种意思的要求只会变成提示，所以有些要求高于你的职位会留在列表里。
- **地点。** “Hybrid” 旁边用小写字母写的小城镇，例如 “Hybrid (guelph)”，会和公司的办公地点一起显示。过滤规则和名单针对加拿大和美国。
- **谁在招人。** 公司名是从职位描述里读出来的。如果描述提到两家公司，或者从不说明职位属于集团里的另一家，寄信前请核对名字。
- **公司名录。** 名录里有 75 个招聘板和 7 个 Workable 招聘板，本程序还没有读取过；Anduril 和 SpaceX 的列表太大，读不了。Oracle、iCIMS、Taleo 和 Jobvite 的网站不能整站读取。
- **等待时间。** 网站要求多久之内不要再来，会记在一个文件里。磁盘已满或只读时，只有当次运行知道。

完整清单见[更新日志](../CHANGELOG.zh-CN.md#已知限制)。

**许可证：** PolyForm Noncommercial 1.0.0。非商业用途免费，包括你自己找工作；不允许商业使用。

全部变更见[更新日志](../CHANGELOG.zh-CN.md)。
