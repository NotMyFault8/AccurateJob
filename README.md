# AccurateJob

English · [简体中文](README.zh-CN.md)

A personal job search agent that runs on your own computer. It finds postings, filters and scores them, and prepares each application **in your own words**. You review the results and submit them yourself.

AccurateJob is not a mass-apply bot. It concentrates on two questions: which jobs are worth your time, and whether each application really speaks to that job.

- **Matching.** Hard filters, skill coverage, semantic similarity and an optional LLM score combine into a 1–5 rating, with reasons.
- **Tailoring.** It picks and orders resume bullets without rewording them, and makes minimal edits to answers you wrote yourself.
- **Fact checks.** Numbers, skills and claims in drafts are checked against your profile and stories. Anything without a source is removed or flagged.
- **Local first.** It runs fully offline, with a local model through Ollama, or with Claude for the writing step if you add an API key.
- **You submit.** AccurateJob never submits an application for you.

The interface is available in English and Chinese; switch with the button in the top bar. Command-line output and code comments are mostly in Chinese.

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

The same run from the command line:

```bash
.venv/bin/accuratejob --config samples/demo_settings.yaml run --sample samples/jobs.json --offline
```

## Use it for your own search

1. Create your files. This writes your profile, story bank, answer bank and `.env` from templates:

   ```bash
   .venv/bin/accuratejob init
   .venv/bin/accuratejob ui
   ```

2. In **Resume & profile**, upload one or more resumes (PDF, DOCX, TXT or Markdown). Each extracted field is checked against the original text before you save. Fill in work permit, relocation and salary yourself; the system does not guess them.
3. In **Answer bank**, write answers to common questions and one general cover letter. Use your normal voice, because these are the texts that get edited.
4. In **Story bank**, add real experiences with the facts and numbers that drafts may cite.
5. In **Writing samples & style**, add some of your own English writing and build the style profile.
6. Edit `config/settings.yaml` to set your search terms, locations and filters, then run the pipeline.

`accuratejob doctor` shows what is still missing.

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
| Discover | Searches LinkedIn and Indeed through JobSpy with throttling and cooldowns, and reads public company career pages on common applicant tracking systems. You can also import single job links |
| Dedupe | Merges the same job across sites. Uncertain cases stay separate and are listed for you |
| Filter | Experience, title, location and work permit rules |
| Score | Skills, semantic similarity and an optional requirement check by a model |
| Tailor | Sorts jobs into **focused** (full materials) and **quick apply** (resume choice, short letter if the form takes one) |
| Check | Sources for facts, share of your wording kept, style similarity, clichés and length |
| Learn | Your edited finals return to the answer bank; interview results help calibrate the scoring |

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

On macOS, you can also build a desktop app that opens in its own window:

```bash
.venv/bin/pip install -e ".[native]"
.venv/bin/python scripts/build_app.py --install
```

## Privacy

- Your profile, answers, resumes, writing samples, database and generated materials stay in `data/` and `output/`. Git ignores both, apart from the templates.
- The interface listens only on `127.0.0.1` and needs a token created at each start.
- With `hybrid` or `cloud`, the text needed for writing is sent to the Anthropic API. With `offline` or `local`, it is not.
- Everything in `samples/` and `reports/` is about Alex Demo, who is fictional. Do not use it in a real application.

Check the terms of each job site before you fetch from it. The default settings use low request rates, but you are responsible for how you use the tool.

## Development

```bash
.venv/bin/python -m pytest -q
```

The tests run without network access or models. [AGENTS.md](AGENTS.md) has a code map and the project's conventions, in Chinese.

```
config/             settings
data/               your files (only templates are in Git)
samples/            demo person and fictional jobs
src/accuratejob/    pipeline, matching, tailoring, checks and interface
scripts/            example run, macOS app, nightly schedule
reports/            example output from the demo data
tests/              offline test suite
```
