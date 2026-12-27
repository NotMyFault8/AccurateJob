# 0.1.0 发布清单

[English](release-checklist.md) · 简体中文

从 PR 完成到正式发布之间还要做的事，按顺序进行。**这里只是准备：没有执行任何一步，每一部分都要项目负责人同意后才能开始。**

## 合并之前

- [ ] 最后一个提交经过独立复核，意见已修好，或已列入[已知限制](release-notes.zh-CN.md)
- [ ] `PYTHONPATH=src:tests python tests/benchmark.py` 报告没有虚假句子进入文件，误淘汰不超过 2%
- [ ] 该提交的 Linux 测试、macOS 测试和 macOS 应用构建都是绿的
- [ ] 最后一个提交删除 `docs/handoff.md`，三项检查再次全绿

## 合并

- [ ] 用 Squash and merge 合并 PR 3，`main` 上的检查全绿
- [ ] 如果有问题：开新的 PR 撤销这个 squash 提交，不要强推 `main`

## 在自己的 Mac 上

- [ ] 按 README 构建应用，把 zip 用浏览器传一遍再打开：macOS 会拦下，点“仍要打开”后能启动
- [ ] 跑样例职位，任务进行中按 Cmd+Q 退出，再次打开：数据还在，应用启动的 Ollama 没有留在后台
- [ ] 决定要不要用自己的 key 试一次云端写作。不试的话，说明里保留“没有试过”

## 文字

- [ ] 两份更新日志：把“还没有发布”换成日期
- [ ] 两份 README 和两个下载页：去掉“还没有发布”，以及“发布后”“发布之前”这类说法
- [ ] `docs/release-notes.md`：标题去掉“草稿”；贴到 GitHub 时把相对链接换成完整网址
- [ ] `pyproject.toml`、`src/accuratejob/__init__.py`、`uv.lock`、更新日志和发布说明里的版本号一致，检查全绿

## 发布

- [ ] 在检查过的 `main` 提交上打标签 `v0.1.0`。程序会拿这个标签和自己的版本比较，所以只能是 `v` 加数字
- [ ] 在 Apple 芯片的 Mac 上从这个标签构建：先 `python scripts/build_app.py`，再 `python scripts/check_app.py dist/AccurateJob-0.1.0-macos-arm64.zip`
- [ ] 在 `dist/` 里：`shasum -a 256 *.zip > SHA256SUMS`
- [ ] 在 GitHub 上建 Release，放上发布说明、zip 和 `SHA256SUMS`，并设为最新版本：草稿和预发布不会提示给任何人
- [ ] 重新下载这两个文件，按说明校验并打开应用
- [ ] 最后才把下载页放上网；没有任何流程会自动部署它

## 之后

- [ ] 下载次数：GitHub 会统计发布里每个文件的下载次数，用 `gh api repos/NotMyFault8/AccurateJob/releases --jq '.[].assets[] | [.name, .download_count] | @tsv'` 查看；没有别的统计，克隆源码的人不在其中
- [ ] 发布下一个版本时：打开 0.1.0，确认它提示了新版本，链接也能打开
- [ ] 已发布的版本有问题：把 Release 标为不推荐，发布 0.1.1，不要移动标签
- [ ] 不在 0.1.0 里：新的评分、更多公司、Oracle 和 iCIMS 网站、Windows
