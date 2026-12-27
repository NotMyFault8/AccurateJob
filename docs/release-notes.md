# Release notes for 0.2.0

English · [简体中文](release-notes.zh-CN.md)

**AccurateJob finds jobs on company career pages, scores them against your experience and prepares each application in your own words, on your own computer. You review everything and submit it yourself.**

**New in this version**

- **AI model with one click.** The macOS app downloads Qwen3 4B or 8B for you, checks and tests it. No Ollama, no terminal, and it works offline afterwards.
- **A new interface.** One main action, **Start matching**, on a dashboard that also shows your best matches; a plain light theme next to the dark one; a quieter menu; settings and rules closed until you need them.
- **Analysis.** Charts of scores, skills and applications. Press one to read the numbers, jobs and skills behind it.
- **Comfortable writing.** Letters and answers are edited in a normal reading font.

If you use `qwen3:8b` in Ollama and never chose it under **System → Local model**, choose it there once: the default is now 4B.

- **Company pages only.** 1502 companies come with the program, and you can add your own. LinkedIn, Indeed and other job sites are never read.
- **Your own facts.** Each sentence a model writes needs a line of your materials that backs it. What isn't confirmed doesn't reach your resume or letter.
- **Clear reasons.** A job is dropped only when the posting clearly rules you out, and every score says what it is based on.
- **Private by default.** A local model on your computer does the work, with no usage data and no account. Cloud writing is optional. Once a day the interface asks GitHub whether there is a newer version, after your OK; you can turn that off. [Every connection it makes](network.md).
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

**macOS app:** for macOS 14 or later on Apple silicon. Download `AccurateJob-0.2.0-macos-arm64.zip` and `SHA256SUMS` from the [releases page](https://github.com/NotMyFault8/AccurateJob/releases) and check the file before you open it:

```bash
cd ~/Downloads
grep AccurateJob-0.2.0-macos-arm64.zip SHA256SUMS | shasum -a 256 -c
```

The answer has to end with `OK`. For an Intel Mac, [build the app](../README.md#macos-app).

**Models:** The recommended model is Qwen3 4B; Qwen3 8B is more accurate and larger. In the macOS app one click downloads either (2.8 or 5.3 GB), and you need neither Ollama nor a terminal. On Linux and from the source, Ollama runs them. You can choose any other local model, without a promise about quality. Cloud writing needs your own Claude or OpenAI API key; a subscription is not an API key.

**Before you rely on it**

- Read every draft before you send it. The fact check compares a draft with what you wrote; it can't know whether that is true.
- Writing with the real Claude and OpenAI services has not been tried yet.
- The macOS app is not notarized by Apple: allow it once under System Settings → Privacy & Security.
- Local models need memory: 8 GB is suggested for Qwen3 4B, 16 GB for 8B. Without a graphics card they are slow; let a run work overnight.
- In one small comparison Qwen3 4B missed the degree in the sample profile and took a line about SQL reports for Snowflake experience; 8B found the degree. Choose 8B if your computer has the memory.

**Known limits of this version**

- **Scores.** They count how much of the posting your materials cover. A new way of scoring, with separate limits for skills and experience, is planned and not part of this version.
- **Facts.** What a sentence adds to your own words is judged by rules about wording. On a fixed set of 239 false rewordings none reaches a file, but the rules were corrected with that same set, so another wording can still get through. The usual kind: a detail moves to another thing in the same sentence.
- **True sentences left out.** The check rather drops a true sentence than lets a false one pass: "I produced rent summaries" isn't accepted for "… to produce rent summaries". Your own sentence is used instead.
- **Suitable jobs.** On a fixed set of 335 suitable postings none is dropped wrongly; the aim is at most 2%. The rules were corrected with these, too. The number says nothing about postings worded in other ways, so look through "Filtered" now and then.
- **Notes instead of a decision.** What can be read both ways becomes a note, so some jobs that ask for more than you have stay in the list.
- **Places.** A small town in small letters beside "Hybrid", such as "Hybrid (guelph)", is shown together with the company's offices. The filters and lists are made for Canada and the US.
- **Who hires.** The company is read from the posting. When it names two, or never says that the job is for another company of the group, check the name before you send a letter.
- **Companies.** 75 boards of the directory and seven on Workable have not been read by this program yet, and those of Anduril and SpaceX are too large for it. Oracle, iCIMS, Taleo and Jobvite sites can't be read as a whole.
- **Waiting times.** How long a site asked to be left alone is kept in a file. If the disk is full or read-only, only the current run knows.

The [changelog](../CHANGELOG.md#known-limits) has the full list.

**Licence:** PolyForm Noncommercial 1.0.0. Free for noncommercial use, your own job search included; commercial use is not allowed.

All changes: [CHANGELOG](../CHANGELOG.md)
