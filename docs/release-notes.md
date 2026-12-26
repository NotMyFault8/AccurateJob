# Release notes for 0.1.0 (draft)

English · [简体中文](release-notes.zh-CN.md)

**AccurateJob finds jobs on company career pages, scores them against your experience and prepares each application in your own words, on your own computer. You review everything and submit it yourself.**

- **Company pages only.** 1502 companies come with the program, and you can add your own. LinkedIn, Indeed and other job sites are never read.
- **Your own facts.** Each sentence a model writes needs a line of your materials that backs it. What isn't confirmed doesn't reach your resume or letter.
- **Clear reasons.** A job is dropped only when the posting clearly rules you out, and every score says what it is based on.
- **Private by default.** A local model on your computer does the work, with no usage data and no account. Cloud writing is optional. [Every connection it makes](network.md).
- **English and Chinese interface.** Exports to Word and PDF.

**Install** on macOS or Linux (not Windows) with Python 3.12 or later:

```bash
git clone https://github.com/NotMyFault8/AccurateJob.git
cd AccurateJob
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev,ui,cloud]"
.venv/bin/accuratejob ui --demo
```

This opens a demo with a fictional person, without a model or an account. The [quick start](../README.md#quick-start) goes on from there.

**macOS app:** for macOS 14 or later on Apple silicon. Download `AccurateJob-0.1.0-macos-arm64.zip` and `SHA256SUMS` from the [releases page](https://github.com/NotMyFault8/AccurateJob/releases) and check the file before you open it:

```bash
cd ~/Downloads
grep AccurateJob-0.1.0-macos-arm64.zip SHA256SUMS | shasum -a 256 -c
```

The answer has to end with `OK`. For an Intel Mac, [build the app](../README.md#macos-app).

**Models:** Qwen3 8B (`qwen3:8b`, run by Ollama) on your own computer is recommended. You can choose any other local model, without a promise about quality. Cloud writing needs your own Claude or OpenAI API key; a subscription is not an API key.

**Before you rely on it**

- Read every draft before you send it. The fact check compares a draft with what you wrote; it can't know whether that is true.
- Writing with the real Claude and OpenAI services has not been tried yet.
- The macOS app is not notarized by Apple: allow it once under System Settings → Privacy & Security.
- Local models need memory: a computer with 10 GB or more for the recommended Qwen3 8B. Without a graphics card they are slow; let a run work overnight.

**Licence:** PolyForm Noncommercial 1.0.0. Free for noncommercial use, your own job search included; commercial use is not allowed.

All changes: [CHANGELOG](../CHANGELOG.md)
