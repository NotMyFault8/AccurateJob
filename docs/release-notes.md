# Release notes for 0.1.0 (draft)

English · [简体中文](release-notes.zh-CN.md)

**AccurateJob finds jobs on company career pages, scores them against your experience and prepares each application in your own words, on your own computer. You review everything and submit it yourself.**

- **Company pages only.** 253 companies come with the program, and you can add your own. LinkedIn, Indeed and other job sites are never read.
- **Your own facts.** Each sentence a model writes needs a line of your materials that backs it. What isn't confirmed doesn't reach your resume or letter.
- **Clear reasons.** A job is dropped only when the posting clearly rules you out, and every score says what it is based on.
- **Private by default.** A local model on your computer does the work, with no usage data and no account. Cloud writing with your own Claude or OpenAI key is optional. [Every connection it makes](network.md).
- **English and Chinese interface.** Exports to Word and PDF.

**Install:** macOS or Linux (not Windows) with Python 3.12 or later, then follow the [quick start](../README.md#quick-start). `accuratejob ui --demo` shows a fictional person's jobs without a model or an account. For the macOS app, see [macOS app](../README.md#macos-app).

**Before you rely on it**

- Read every draft before you send it. The fact check compares a draft with what you wrote; it can't know whether that is true.
- Writing with the real Claude and OpenAI services has not been tried yet.
- The macOS app is not notarized by Apple: allow it once under System Settings → Privacy & Security.
- Local models need memory: a computer with 10 GB or more for the recommended Qwen3 8B. Without a graphics card they are slow; let a run work overnight.

**Licence:** PolyForm Noncommercial 1.0.0. Free for noncommercial use, your own job search included; commercial use is not allowed.

All changes: [CHANGELOG](../CHANGELOG.md)
