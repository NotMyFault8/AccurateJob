# AccurateJob

English · [简体中文](README.zh-CN.md)

A personal job search agent that runs on your own computer. It finds postings, filters and scores them, and prepares each application **in your own words**. You review the results and submit them yourself.

AccurateJob is not a mass-apply bot. It concentrates on two questions: which jobs are worth your time, and whether each application really speaks to that job.

- **Matching.** Hard filters, skill coverage, semantic similarity and an optional LLM score combine into a 1–5 rating, with reasons.
- **Tailoring.** It picks and orders resume bullets without rewording them, and makes minimal edits to answers you wrote yourself.
- **Fact checks.** Numbers, skills and claims in drafts are checked against your profile and stories. Anything without a source is removed or flagged.
- **Local first.** It runs fully offline, with a local model through Ollama, or with Claude for the writing step if you add an API key.
- **You submit.** AccurateJob never submits an application for you.

The interface is in English by default; a button in the top bar switches it to Chinese.

![A job page: score, matched skills and the plan for this application](docs/images/job.en.jpg)

| Materials in your own words | Review queue |
|---|---|
| ![Answers and cover letter for one job](docs/images/materials.en.jpg) | ![Review queue sorted by score](docs/images/queue.en.jpg) |

## Quick start

Requires Python 3.12 or later.

```bash
git clone https://github.com/NotMyFault8/AccurateJob.git
cd AccurateJob
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev,scrape,ui]"
.venv/bin/accuratejob ui --demo
```

This opens http://127.0.0.1:8765 with a fictional person, Alex Demo. No model or account is needed: go to **Pipeline & runs**, keep the sample jobs and the `offline` profile, and run it.

The six sample jobs show each outcome: three strong matches get answers and a cover letter, one gets a quick-apply plan and two are filtered out. Open **Kingfisher Bikeshare** in the review queue to see the materials. Without a model they are Alex's own texts with the company and role filled in, marked for review; a model also adapts them to the posting.

The same run from the command line:

```bash
.venv/bin/accuratejob --config samples/demo_settings.yaml run --sample samples/jobs.json --offline
```

## macOS app

The app needs no Python or terminal: Python and all dependencies are inside. Build it on a Mac with macOS 14 or later:

```bash
.venv/bin/pip install -e ".[app]"
.venv/bin/python scripts/build_app.py
```

This creates `dist/AccurateJob.app` and a `.zip` you can share. Use Python from [python.org](https://www.python.org/downloads/) or conda-forge for the build. An app built on Apple silicon runs on Apple silicon only; build on an Intel Mac for Intel.

- **First start.** The app is not notarized by Apple, so macOS blocks it the first time. If you trust where you got it, open **System Settings → Privacy & Security** and choose **Open Anyway**.
- **Your data** is in `~/Library/Application Support/AccurateJob`, not inside the app. Replacing the app with a newer version keeps it.
- **Local models** are not included. Install Ollama separately if you want them (see [Models](#models)).
- **Commands and paths** elsewhere in this README are for the source version. In the app, `data/`, `config/` and `.env` are in the data folder above.

## Use it for your own search

1. Create your files. This writes your profile, story bank, answer bank and `.env` from templates:

   ```bash
   .venv/bin/accuratejob init
   .venv/bin/accuratejob ui
   ```

2. In **Resume & profile**, upload one or more resumes (PDF, DOCX, TXT or Markdown). Each extracted field is checked against the original text before you save. Fill in work permit, relocation and salary yourself; the system does not guess them.
3. In **Answer bank**, write answers to common questions and one general cover letter. Use your normal voice, because these are the texts that get edited. In the letter, write `[company]` and `[role]` where the names belong.

   Already have your answers in a document? **Import from file** reads DOCX, TXT and Markdown. It splits the text into questions and answers without changing a word, and you check and tick each one before saving. It works best when each question is a heading or starts with `Q:`. Save a PDF as DOCX first.
4. In **Story bank**, add real experiences with the facts and numbers that drafts may cite.
5. In **Writing samples & style**, add some of your own English writing and build the style profile.
6. Edit `config/settings.yaml` to set your search terms, locations, filters and the companies to follow, then run the pipeline.

`accuratejob doctor` shows what is still missing.

## Where jobs come from

**Company career pages** are the main source. Add companies under `ats.boards` in `config/settings.yaml`; AccurateJob reads their public pages on Greenhouse, Lever, Ashby, Workday and other applicant tracking systems:

```yaml
ats:
  boards:
    - {ats: greenhouse, board: stripe}
    - {ats: ashby, board: ramp}
```

**Job sites** are searched through JobSpy. Only Indeed is on by default. To use career pages only, set `discovery.sites: []`.

**LinkedIn is off by default.** Its user agreement forbids automated scraping, and your IP address could be blocked. You can add `linkedin` to `discovery.sites`, at your own risk.

Other sites, Indeed included, have their own rules on automated access. Read the terms before you fetch from a site. The default settings use low request rates, but you are responsible for how you use the tool.

## Models

| Profile | Scoring and checks | Writing | Embeddings |
|---|---|---|---|
| `offline` | Rules only | Your original text, marked for review | TF-IDF |
| `local` | qwen3:8b through Ollama | qwen3:8b | nomic-embed-text |
| `hybrid` | qwen3:8b | Claude Haiku, then Sonnet if checks fail | nomic-embed-text |
| `cloud` | qwen3:8b | Claude Sonnet | nomic-embed-text |

For the local models, install [Ollama](https://ollama.com) and run:

```bash
ollama pull qwen3:8b
ollama pull nomic-embed-text
```

For `hybrid` or `cloud`, put `ANTHROPIC_API_KEY` in `.env`. Choose a profile in the interface, set `active_model_profile` in the settings, or pass `--profile local` to a command.

## How it works

```
discover ─► dedupe ─► filter ─► score ─► tailor ─► check ─► review queue ─► you submit
                                  ▲        ▲                                    │
                                  │        └── your final edits ────────────────┤
                                  └── interview / rejection outcomes ───────────┘
```

| Stage | What it does |
|---|---|
| Discover | Reads public company career pages on common applicant tracking systems, and searches the job sites you enable with throttling and cooldowns. You can also import single job links |
| Dedupe | Merges the same job across sites. Uncertain cases stay separate and are listed for you |
| Filter | Experience, title, location and work permit rules |
| Score | Skills, semantic similarity and an optional requirement check by a model |
| Tailor | Sorts jobs into **focused** (full materials) and **quick apply** (resume choice, short letter if the form takes one) |
| Check | Sources for facts, share of your wording kept, style similarity, clichés and length |
| Learn | Your edited finals return to the answer bank; interview results help calibrate the scoring |

### Skill matching

Your profile is never expanded. Instead, each skill a posting asks for is expanded into evidence skills with weights: how far having that skill shows the requirement is met. For example, machine learning ← PyTorch 0.9, XGBoost 0.85, scikit-learn 0.85, Python 0.4; data warehouse ← Snowflake 0.9, dbt 0.8, SQL 0.3.

- A requirement takes the **highest** weight among the skills you show; weights are never added up.
- ≥ 0.8 counts as **have**, 0.3–0.8 as **related**, below 0.3 as a **gap**. Required and nice-to-have skills are averaged separately (0.8 / 0.2 by default, `matching.skill_priority_weights`).
- Every row is traceable, for example `machine learning ✓ ← XGBoost 0.85 (from project NYC Taxi Fare Prediction)`, in the report and on the job page.
- **Related** only counts toward the score. It never leads a cover letter, and the fact check still flags a draft that claims such a skill.
- The weights come from your local model, once per term, cached in `output/cache/evidence/`. Without a model, a built-in table is used. `matching.evidence_weights` overrides any term.

## Commands

| Command | Purpose |
|---|---|
| `accuratejob ui [--demo] [--native]` | Open the interface |
| `accuratejob run [--sample FILE] [--offline] [--limit N]` | Run the pipeline |
| `accuratejob import-url URL… [--run]` | Import specific job pages |
| `accuratejob resume import FILE… [--save]` | Parse and merge resumes |
| `accuratejob github fetch` | Read your public GitHub READMEs and suggest project sentences |
| `accuratejob style build --offline` | Build your style profile |
| `accuratejob queue` | Show today's queue |
| `accuratejob mark ID STATUS` | Update an application's status |
| `accuratejob learn FOLDER` | Learn from your edited final version |
| `accuratejob calibrate` | Compare scores with interview outcomes |
| `accuratejob models --check` | Check which model profiles work |

## Privacy

- **No usage data is collected.** There is no telemetry, analytics, crash reporting or update check, and the maintainers cannot see who uses AccurateJob or how. GitHub shows them only its standard visit and clone counts for this repository.
- It connects only to the job sites and career pages you search, GitHub if you import projects from it, and the model service you choose.
- Your profile, answers, resumes, writing samples, database and generated materials stay in `data/` and `output/`. Git ignores both, apart from the templates.
- The interface listens only on `127.0.0.1` and needs a token created at each start.
- With `hybrid` or `cloud`, the text needed for writing is sent to the Anthropic API. With `offline` or `local`, it is not.
- Everything in `samples/` and `reports/` is about Alex Demo, who is fictional. Do not use it in a real application.

## Development

```bash
.venv/bin/python -m pytest -q
```

The tests run without network access or models. [AGENTS.md](AGENTS.md) has a code map and the project's conventions.

```
config/             settings
data/               your files (only templates are in Git)
samples/            demo person and fictional jobs
src/accuratejob/    pipeline, matching, tailoring, checks and interface
docs/images/        screenshots
scripts/            example run, macOS app, nightly schedule
reports/            example output from the demo data
tests/              offline test suite
```
