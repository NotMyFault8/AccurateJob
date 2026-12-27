# AccurateJob

English · [简体中文](README.zh-CN.md)

A personal job search agent that runs on your own computer. It finds postings, filters and scores them, and prepares each application **in your own words**. You review the results and submit them yourself.

AccurateJob is not a mass-apply bot. It concentrates on two questions: which jobs are worth your time, and whether each application really speaks to that job.

- **Matching.** Hard filters, skill coverage, semantic similarity and an optional LLM score combine into a 1–5 rating, with reasons.
- **Tailoring.** It picks and orders resume bullets without rewording them, and makes minimal edits to answers you wrote yourself.
- **Fact checks.** Every sentence a model writes is checked against your profile, stories and answers. What can't be confirmed is left out, and your own text is used instead ([how](#how-facts-are-checked)).
- **Local first.** A local model on your computer does the scoring, checks and writing, so your materials stay with you and nothing is paid per use. The interface picks a model size that fits your computer and can install it for you. Claude or OpenAI can take the writing step if you add your own API key and have no style profile. Without any model, rules are used as a fallback.
- **You submit.** AccurateJob never submits an application for you.

The interface is in English by default; a button in the top bar switches it to Chinese.

![The dashboard: Start matching, charts of the results, and the best matches](docs/images/dashboard.en.jpg)

| Why a job matches | Materials in your own words |
|---|---|
| ![A job page: what the score is made of, and the skills behind it](docs/images/job.en.jpg) | ![Cover letter and answers for one job](docs/images/materials.en.jpg) |

## Quick start

Requires Python 3.12 or later on macOS or Linux.

| System | What works |
|---|---|
| macOS | Everything: the source version and the [app](#macos-app) (macOS 14 or later). Every change is tested on macOS |
| Linux | The source version, tested on Ubuntu with every change. There is no app; the interface opens in your browser, and the nightly run needs a line in cron that the program prints for you |
| Windows | Not supported: the program stops with a note. The Linux version inside WSL may work, but nobody has tried it |

```bash
git clone https://github.com/NotMyFault8/AccurateJob.git
cd AccurateJob
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev,ui,cloud]"
.venv/bin/accuratejob ui --demo
```

This opens http://127.0.0.1:8765 with a fictional person, Alex Demo. For a first look, click **Start matching**; the demo runs the sample jobs. Set up [a local model](#models) first to see real drafts; without one the run still finishes and says that no model was used.

The six sample jobs show each outcome: three strong matches get answers and a cover letter, one gets a quick-apply plan and two are filtered out. Open **Kingfisher Bikeshare** on the dashboard to see the materials. Without a model they are Alex's own texts with the company and role filled in, marked for review; a model also adapts them to the posting.

The same run from the command line:

```bash
.venv/bin/accuratejob --config samples/demo_settings.yaml run --sample samples/jobs.json
```

## macOS app

The app needs macOS 14 or later, and no Python or terminal: Python and all dependencies are inside.

Download version 0.2.0: `AccurateJob-0.2.0-macos-arm64.zip` (for Apple silicon) and `SHA256SUMS` from the [releases page](https://github.com/NotMyFault8/AccurateJob/releases). Check the file before you open it; the answer has to end with `OK`:

```bash
cd ~/Downloads
grep AccurateJob-0.2.0-macos-arm64.zip SHA256SUMS | shasum -a 256 -c
```

For an Intel Mac, or if you prefer, build the app yourself on a Mac:

```bash
.venv/bin/pip install -e ".[app]"
.venv/bin/python scripts/build_app.py
```

This creates `dist/AccurateJob.app` and a `.zip` you can share. For the build, use Python from [python.org](https://www.python.org/downloads/) or conda-forge. An app built on Apple silicon runs on Apple silicon only; build on an Intel Mac for Intel.

- **First start.** The app is not notarized by Apple, so macOS blocks it the first time. If you trust where you got it, open **System Settings → Privacy & Security** and choose **Open Anyway**.
- **Your data** is in `~/Library/Application Support/AccurateJob`, not inside the app. Replacing the app with a newer version keeps it.
- **The AI model** is one click on the first page: choose Qwen3 4B (2.8 GB, recommended) or Qwen3 8B (5.3 GB), and the app downloads, checks and tests it. It needs no Ollama and no terminal, and afterwards no internet. The model stays in the data folder (see [Models](#models)).
- **Commands and paths** elsewhere in this README are for the source version. In the app, `data/`, `config/` and `.env` are in the data folder above.

## Use it for your own search

1. Create your files. This writes your profile, story bank, answer bank and `.env` from templates:

   ```bash
   .venv/bin/accuratejob init
   .venv/bin/accuratejob ui
   ```

2. The first page takes you through three steps (in the macOS app a first one sets up the AI model): upload one or more resumes (PDF, DOCX, TXT or Markdown), check what was read, and click **Start matching**. Each extracted field is checked against the original text before you save. The last step also asks for job titles, places and work permits. Relocation and salary are under **Resume & profile**; the system does not guess any of these.

The other steps make the drafts better and can wait until after your first run:

3. In **Answer bank**, write answers to common questions and one general cover letter. Use your normal voice, because these are the texts that get edited. In the letter, write `[company]` and `[role]` where the names belong.

   Already have your answers in a document? **Import from file** reads DOCX, TXT and Markdown. It splits the text into questions and answers without changing a word, and you check and tick each one before saving. It works best when each question is a heading or starts with `Q:`. Save a PDF as DOCX first.
4. In **Story bank**, add real experiences with the facts and numbers that drafts may cite.
5. In **Writing samples & style**, add some of your own English writing and build the style profile.
6. Under **Search & filters**, set the job titles, places, filters and the companies to follow, then click **Start matching** on the dashboard. The page changes only these values in `config/settings.yaml`; everything else can be edited in that file.

`accuratejob doctor` shows what is still missing.

## Where jobs come from

**Company career pages are the only source.** AccurateJob reads the public pages of companies on Greenhouse, Lever, Ashby, Workday, SAP SuccessFactors and other applicant tracking systems:

- **The company directory** comes with the program: 1502 companies, large, medium and small, each with a job board that was confirmed when the list was compiled (December 2026). `ats.directory: false` in `config/settings.yaml` turns it off.
- **Your own companies**: paste a link under **Search & filters**, or add them to the settings file:

```yaml
ats:
  boards:
    - {ats: greenhouse, board: stripe}
    - {ats: ashby, board: ramp}
    - {ats: successfactors, url: "https://jobs.example.com"}                  # also phenom and avature: the address of the career site
    - {ats: eightfold, url: "https://careers.example.com", board: example.com}
```

**Job sites such as LinkedIn and Indeed are never read**, whatever the settings say, and neither are links or redirects that lead there. Their terms forbid or restrict automated access. If you find a job there, open it yourself and import the employer's own link. Jobs that an older version collected from them stay in your database.

## Models

AccurateJob is meant to work with a model. A local model keeps your materials on your computer and costs nothing per use, and requirement checks, scores, fact checks and writing are all better with one.

| Profile | Scoring and checks | Writing | Embeddings |
|---|---|---|---|
| `auto` (default) | Your local model | Your cloud model when its API key is set*; otherwise your local model | nomic-embed-text |
| `local` | Your local model | Your local model | nomic-embed-text |
| `hybrid` | Your local model | Your cloud model: the smaller one first, the stronger one if checks fail* | nomic-embed-text |
| `cloud` | Your local model | Your cloud model: always the stronger one* | nomic-embed-text |

\* **A style profile never leaves this computer.** Once you build one, your local model writes under every profile, even with an API key; without a local model, drafts are then your own text. The same goes for letters that start with your own opening. To let a cloud model write, move `data/style_profile.yaml` away. If a cloud call fails, the local model writes that draft and the run says so.

There is no profile without a model. If no model answers, a run still finishes with rule scores and your own text, and the command line, the report and each job page say that no model was used. Steps that read your whole profile or writing samples (fact checks, resume parsing, style, skill weights) only ever use a model on this computer, whatever the profile.

### In the macOS app

The app brings its own program for models, a build of [llama.cpp](https://github.com/ggml-org/llama.cpp). Choose a model on the first page or under **System → Local model** and click **Download and use**:

| Model | Download | Suggested memory |
|---|---|---|
| **Qwen3 4B**: more efficient, faster to download (recommended) | 2.8 GB | 8 GB |
| **Qwen3 8B**: more accurate, larger, needs more memory | 5.3 GB | 16 GB |

- Both sizes include the embedding model `nomic-embed-text`, which compares texts. The files come from Hugging Face, or from ModelScope when that doesn't answer, and are used only if their SHA-256 is the one written in the program.
- A download that stops goes on where it was. At the end the model answers two small questions; only then is it used.
- The model starts with the first text, frees its memory after five idle minutes and ends with the app.
- Ollama, LM Studio and others still work: they are under **Advanced** on the same page.
- Licences: llama.cpp is under the MIT license, the models are under Apache 2.0. The texts are in the app, in `Contents/Resources/llama/LICENSES.txt`.

From the source, the same program can be built with `python scripts/build_llama.py` (it needs git, cmake and a C++ compiler); otherwise use Ollama as below.

### Set up a local model with Ollama

Open **System → Local model** in the interface, or run `accuratejob setup-model` in a terminal. Both show your memory and free disk, the size that fits, and what is already installed.

1. **Install Ollama.** **Install Ollama** (or `accuratejob setup-model --install-ollama`) downloads the latest release from [github.com/ollama/ollama](https://github.com/ollama/ollama/releases), checks it against the SHA-256 sums published with the release, and unpacks it into `.runtime/` (in the app: the data folder). Nothing is installed system-wide, and its models are kept in `.runtime/models`. This works on macOS and on Linux (x86-64 and ARM). You can also install Ollama yourself from [ollama.com](https://ollama.com/download).
2. **Choose a size.** **Qwen3 4B is the recommended model**; Qwen3 8B is more accurate, but larger and slower:

   | Size | Ollama tag | Download | Memory | Quality |
   |---|---|---|---|---|
   | 4B · 4-bit | `qwen3:4b-instruct` | 2.5 GB | 6 GB+ | **Recommended.** More efficient, faster to download |
   | 8B · 4-bit | `qwen3:8b` | 5.2 GB | 10 GB+ | More accurate, larger, needs more memory |
   | 8B · 8-bit | `qwen3:8b-q8_0` | 8.9 GB | 16 GB+ | 8B, slightly more precise |
   | 1.7B · 4-bit | `qwen3:1.7b` | 1.4 GB | any | For older computers; still private and free |

   The program suggests a size by the memory this computer has, and says so when other programs hold too much of it at the moment.

   What 4B gains and costs, from one small comparison on 4 processor cores without a graphics card: it scored three sample jobs in 9 minutes, 8B in 13. But it missed the degree in the sample profile and took a line about SQL reports for Snowflake experience; 8B found the degree. In 40 true and 40 false sentences that the fact check looks at, 4B alone believed 9 of the false ones and 8B 18, so it isn't worse everywhere. The program's own rules check every sentence as well, with either model.

   **Download and use** (or `accuratejob setup-model --pull recommended`) downloads it and the embedding model `nomic-embed-text` (0.3 GB) through Ollama, then saves it as `local_model` in your settings. Every profile that uses a local model then uses it.
3. **Check it:** `accuratejob models --check`.

Commands that use the model (runs, `resume import`, `style build`, `models --check` and others) start an installed Ollama that isn't running and stop it again afterwards. In the interface, runs, resume parsing and building the style profile start it too; it stops when you close AccurateJob. On a computer without a graphics chip, reading a resume or building the style profile takes a few minutes, and a focused job takes longer than that.

### Use a model you already have

> **Quality is not guaranteed with other models.** You can use any local model, but AccurateJob is designed for Qwen3 4B and 8B. With another one, scores, checks and writing may be worse, so read every draft with extra care.

**Detect** (or `accuratejob setup-model` with no options) lists the models in Ollama and in other local model programs on their usual ports: LM Studio (1234), llama.cpp's `llama-server` (8080), Jan (1337) and vLLM (8000). Click **Use this**, or name it on the command line:

```bash
.venv/bin/accuratejob setup-model --use qwen3:14b
.venv/bin/accuratejob setup-model --use llama-3.1-8b-instruct --server http://127.0.0.1:1234
```

- **Any Ollama model:** `ollama pull NAME` (names are on [ollama.com/library](https://ollama.com/library)), then detect. Instruction-tuned models of 7–9B work best.
- **LM Studio:** load a model and start the local server (Developer → Start server).
- **llama.cpp:** `llama-server -m MODEL.gguf --port 8080`.
- The local model must run on this computer: only `localhost` addresses are accepted, for Ollama too, and Ollama's cloud models (`…:cloud`, `…-cloud`) are refused, because they send your text to its servers. If the settings name such a model, nothing is sent to it and the run says so. A tunnel or proxy on localhost that passes text on to another machine can't be detected.
- Embeddings still come from Ollama's `nomic-embed-text` when it is there, otherwise TF-IDF. Its address is `embeddings.host`. Without that setting it is the Ollama that runs your chat model, or `http://localhost:11434` when another program such as LM Studio is the local model. Chat and embeddings can use two Ollama addresses; both are started, checked and filled separately, and both must be on this computer.

### Write with Claude or OpenAI, using your own key

This is optional. AccurateJob has no account or server of its own: you bring an API key, and the provider bills you for each use. **A Claude, ChatGPT or Codex subscription is not an API key**; the API is billed separately.

1. Create a key: [Claude](https://platform.claude.com) or [OpenAI](https://platform.openai.com/api-keys).
2. Put it in `.env`, then restart AccurateJob:

   ```
   ANTHROPIC_API_KEY=…
   OPENAI_API_KEY=…
   ```
3. Claude is used by default. To use OpenAI, choose it under **System → Cloud writing**, or run `accuratejob setup-cloud --use openai`.

| Service | First draft | If checks fail, and under `cloud` |
|---|---|---|
| Claude | `claude-haiku-5-5` | `claude-sonnet-5-5` |
| OpenAI | `gpt-6.1-terra` | `gpt-6.2-sol` |

You can name other models in the same place (`--model`, `--strong-model`). Only the job posting, the one answer (or resume bullets) a draft is based on and the stories linked to it are sent; see [Privacy](#privacy). Scoring, fact checks and resume reading stay on your local model.

**Keep a local model running too.** It checks what the cloud model wrote. Without one, AccurateJob keeps only sentences that your own words prove, so most cloud drafts are replaced by your own text.

### Choose a profile

Choose a profile under **Options** on the dashboard, set `active_model_profile` in the settings, or put `--profile` before a command: `accuratejob --profile local run`.

## How it works

```
discover ─► dedupe ─► filter ─► score ─► tailor ─► check ─► review queue ─► you submit
                                  ▲        ▲                                    │
                                  │        └── your final edits ────────────────┤
                                  └── interview / rejection outcomes ───────────┘
```

| Stage | What it does |
|---|---|
| Discover | Reads public company career pages on common applicant tracking systems. You can also import single job links |
| Dedupe | Merges the same job across sites. Uncertain cases stay separate and are listed for you |
| Filter | Experience, title, location, citizenship and work permit rules. A job is dropped only when the posting clearly rules you out. Anything unclear, or a status you haven't filled in, stays with a note. Jobs left out are judged again when your profile or settings change |
| Score | Skills, semantic similarity and an optional requirement check by a model |
| Tailor | Sorts jobs into **focused** (full materials) and **quick apply** (resume choice, short letter if the form takes one) |
| Check | Sources for facts, share of your wording kept, style similarity, clichés and length. A sentence that your materials don't confirm is left out, or your own text is used instead ([how](#how-facts-are-checked)) |
| Export | The resume in the order chosen for the job and the edited letter as Word or PDF: one column, selectable text, your own words. `resume.sections` sets the order of the sections |
| Track | Each job page keeps the steps of your application with dates and notes, and reminds you to follow up (10 days after applying by default, `tracking.follow_up_days`) |
| Learn | Your edited finals go into the answer bank. Once you confirm one, it can be the base for other jobs, with the company and role swapped; your own general text still comes first. Interview results help calibrate the scoring, and suggested weights apply only when you accept them |

### How facts are checked

The program splits a draft into sentences and numbers them. Sentences that are yours, word for word, need no check. For each of the others:

1. **The program looks for a source in your own words.** It compares who did it, what was done (helping isn't leading, a prototype isn't production), for whom, with which tools and numbers, and whether you denied it. A sentence that adds something your materials don't say is out, whatever a model thinks.
2. **Your local model gives a verdict on each sentence** and quotes the line that backs it. The program looks the quote up. An invented quote, half of a denial, a quote about something else or a missing verdict confirms nothing.
3. **Only confirmed text is handed over.** An answer with an unconfirmed sentence is written again once, then replaced by your own text. In a letter the sentence is removed; if nothing is left, the letter quotes your resume. The report says what was left out and why. Files in Word or PDF are made from this text only.

If the model doubts a sentence that your own words prove, the sentence stays and is marked for you to look at. A skill that only the matching inferred (PySpark from Spark) is never a fact about you, and neither is anything in the posting or your writing samples.

This compares a draft with what you wrote; it can't know whether what you wrote is true, and no such check is perfect. **Read every draft before you send it.** On a computer without a graphics card the check can add several minutes per draft. `tailoring.fact_check_seconds` limits it (600 seconds by default); when the time is up, only proven sentences are kept.

### Application record

Each job page records every step (applied, interview, rejection, offer) with its date and your notes. You can change the dates. It reminds you to follow up 10 days after applying by default (`tracking.follow_up_days`). On the command line, use `accuratejob mark ID STATUS [--date YYYY-MM-DD] [--note TEXT]` and `accuratejob followups`.

- A job that reached an interview counts as an interview in calibration, even if it was rejected later. Suggested weights and cutoffs are saved only when you choose to use them.
- Your edited finals go into the answer bank. Once you confirm one, it can be the base for other jobs, with the company and role swapped; your own general text still comes first. Finals are never used to learn your writing style.

### Export to Word / PDF

The **Materials** tab of a job exports the resume, with the bullets chosen and ordered for that job, and your edited cover letter. The layout is one column with selectable text, in your own words; `resume.sections` sets the order of the sections. On the command line, use `accuratejob export ID [--format docx|pdf|both]`. An exported file you changed by hand is never overwritten.

### Closed postings

Before scoring, a run looks whether waiting jobs are still open: on the employer's own page or its public job API, never on job sites, at most 40 links and only for jobs not seen for 3 days. A job counts as closed only on a clear sign (the page is gone, says so, or its end date has passed). Closed jobs without materials leave the queue, and so do jobs not seen again for 30 days; a job with materials is only marked, because dropping it is your decision. All of this is set under `queue` in `config/settings.yaml`. To check by hand, run `accuratejob check-open`.

### Every night

Off until you turn it on. `python scripts/schedule.py install` runs `accuratejob nightly` at 02:17 on macOS (`remove` stops it); on Linux the same command prints a line for cron. The night starts an installed Ollama if needed, or uses the local model server you chose, refreshes the style profile and runs the pipeline. If an optional step fails, the run goes on, and **System** shows how each step went. It uses local models only, unless you set `nightly.allow_cloud: true`. After 20 edited answers it can also tune how your texts are picked, if you install the optional package: `pip install -e ".[optimize]"`.

### Cleaning up

Raw batches, cached model answers about postings, logs and backups grow with every run. `accuratejob clean`, or **System → Clean up**, lists what is older than 30 days and deletes it only when you say so (`--apply` on the command line). The newest 5 batches and the newest 5 backups of each file always stay. Your materials, jobs, applications and reports are never touched.

### Skill matching

Your profile is never expanded. Instead, each skill a posting asks for is expanded into evidence skills with weights: how far having that skill shows the requirement is met. For example, machine learning ← PyTorch 0.9, XGBoost 0.85, scikit-learn 0.85, Python 0.4; data warehouse ← Snowflake 0.9, dbt 0.8, SQL 0.3.

- A requirement takes the **highest** weight among the skills you show; weights are never added up.
- ≥ 0.8 counts as **have**, 0.3–0.8 as **related**, below 0.3 as a **gap**. Required and nice-to-have skills are averaged separately (0.8 / 0.2 by default, `matching.skill_priority_weights`). A posting that names fewer than 3 known skills, or 5 without a model, is filled up with required ones that count as half covered: one match is no proof of a full fit.
- Every row is traceable, for example `machine learning ✓ ← XGBoost 0.85 (from project NYC Taxi Fare Prediction)`, in the report and on the job page.
- All of this counts toward the score only. Neither **have** nor **related** lets a draft say you know a skill: that takes your own words.
- The weights come from your local model, once per term, cached in `output/cache/evidence/`. Without a model, a built-in table is used. `matching.evidence_weights` overrides any term.

## Commands

`accuratejob` stands for `.venv/bin/accuratejob`, here and in the rest of this README. To type it without the path, run `source .venv/bin/activate` first.

| Command | Purpose |
|---|---|
| `accuratejob ui [--demo] [--native]` | Open the interface |
| `accuratejob run [--sample FILE] [--limit N]` | Run the pipeline |
| `accuratejob import-url URL… [--run]` | Import specific job pages |
| `accuratejob resume import FILE… [--save]` | Parse and merge resumes |
| `accuratejob github fetch [USER]` | Read your public GitHub READMEs and suggest project sentences |
| `accuratejob style build --offline` | Build your style profile |
| `accuratejob queue` | Show today's queue |
| `accuratejob mark ID STATUS [--date YYYY-MM-DD] [--note TEXT]` | Update an application's status |
| `accuratejob followups` | List applications waiting for an answer |
| `accuratejob export ID [--format docx\|pdf\|both]` | Resume and cover letter of one job as Word / PDF files |
| `accuratejob clean [--older-than 30] [--apply]` | List old raw batches, cached model answers, logs and backups; `--apply` deletes them |
| `accuratejob check-open` | See whether waiting jobs are still open |
| `accuratejob nightly` | The unattended run, for a schedule |
| `accuratejob learn FOLDER` | Learn from your edited final version |
| `accuratejob calibrate` | Compare scores with interview outcomes |
| `accuratejob setup-model [--pull TAG\|recommended] [--use NAME [--server URL]] [--install-ollama]` | See the model size that fits, install Ollama, download or switch the local model |
| `accuratejob setup-cloud [--use anthropic\|openai] [--model NAME]` | Cloud writing with your own API key: what it means, choose the service |
| `accuratejob models --check` | Check which model profiles work |

## Privacy

- **No usage data is collected.** There is no telemetry, analytics or crash reporting, and the maintainers cannot see who uses AccurateJob or how. GitHub shows them only its own counts for this repository: visits, clones, and how often a release file was downloaded.
- **Once a day the interface asks GitHub whether there is a newer version**, and tells you if there is. It first says so and waits for your OK; nothing is downloaded or installed by itself. GitHub sees your IP address and the version you use. Turn it off in that note, under **System & settings**, or with `updates.check: false`. The demo, the command line and nightly runs never ask.
- Apart from that, it connects only to the career pages of the companies it reads and the job links you import, GitHub if you import projects from it, and the model service you choose. When you ask it to set up a local model, it also downloads Ollama from GitHub and the model through Ollama. [Every connection, what it sends and how to turn it off](docs/network.md).
- Your profile, answers, resumes, writing samples, database and generated materials stay in `data/` and `output/`. Git ignores both, apart from the templates.
- The interface listens only on `127.0.0.1` and needs a token created at each start.
- With `hybrid` or `cloud`, or `auto` when an API key is set, the text needed for writing is sent to the service you chose (Anthropic or OpenAI). That is the job posting, the one answer (or the resume bullets and education) that a draft is based on, and the stories you linked to that answer. Your other answers, profile, style profile and writing samples are never sent; with a style profile, nothing is. Once a cloud call fails, that draft and its later versions stay on this computer; the next answer is a new draft and may be sent. With `local`, nothing is sent.
- Everything in `samples/` and `reports/` is about Alex Demo, who is fictional. Do not use it in a real application.

## Development

```bash
.venv/bin/python -m pytest -q
```

The tests run without network access or models. GitHub Actions runs them on Linux and macOS for every pull request and every change to `main` (other branches: start it by hand), with the exact versions in `uv.lock` (`uv sync --locked --extra dev --extra ui --extra cloud` installs the same set; Linux adds `--extra optimize`). A check without a model keeps files and imports in their place: `python scripts/check_boundaries.py` ([path boundaries](docs/path-boundaries.md)). After changing dependencies in `pyproject.toml`, run `uv lock`. [AGENTS.md](AGENTS.md) has a code map and the project's conventions.

```
config/             settings
data/               your files (only templates are in Git)
samples/            demo person and fictional jobs
src/accuratejob/    pipeline, matching, tailoring, checks and interface
docs/                every connection, release notes, screenshots
scripts/            example run, building and checking the macOS app, nightly schedule
reports/            example output from the demo data
tests/              tests, without network or models
boundaries.toml     which file belongs where, and what each part may import
```

## License

[PolyForm Noncommercial 1.0.0](LICENSE). You may use, study, change and share AccurateJob for any noncommercial purpose, including your own job search. Commercial use is not allowed. This makes the project source-available, not open source in the strict sense.
