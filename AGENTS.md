# AccurateJob · notes for coding agents

English · [简体中文](AGENTS.zh-CN.md)

A personal job search agent: collect jobs (company career pages) → filter → score → order resume bullets per job → minimal edits to the user's own answers and cover letter → self-check → review queue. A person always submits.

## Read first

| To learn about | Read |
|---|---|
| The latest example run (6 fictional jobs, demo persona) | `reports/examples/REPORT.md`, machine-readable `reports/examples/report.json` |
| Model × min_retention experiment | `reports/experiments/REPORT.md`, machine-readable `reports/experiments/results.json` |
| Overview, commands, design choices | `README.md` |
| Settings | `config/settings.yaml` (demo: `samples/demo_settings.yaml`) |
| Starting the interface | "Quick start" in `README.md`; `accuratejob ui [--demo]` |
| Tiers (focus / quick) | `src/accuratejob/routing.py`, tests `tests/test_routing.py` |
| Sentence-level sources for letters, company-built Greenhouse pages | `src/accuratejob/tailoring/letters.py`, tests `tests/test_letters.py` |
| How facts are checked: sources (`evidence.py`), what a sentence adds to its source (`grounding.py`, `relations.py`), the model's verdict per sentence (`sentence_verifier.py`), what may be handed over (`finalize.py`) | `src/accuratejob/checks/`, tests `tests/test_sentence_verifier.py`, `test_fact_delivery.py`, `test_relations.py`, `test_invented_experience.py` (`tests/fake_checker.py` is a model that agrees with everything) |
| The built-in model of the macOS app: files and self-check, its program, the build | `src/accuratejob/builtin_models.py`, `builtin_server.py`, `scripts/build_llama.py`, tests `tests/test_builtin_model.py` (`tests/fake_llama.py` is its stand-in) |
| Which file belongs where, what each part may import | `boundaries.toml` (rules and reasons), `docs/path-boundaries.md`, `scripts/check_boundaries.py`, tests `tests/test_boundaries.py` |
| What counts as a local model | `src/accuratejob/ollama_api.py` (`not_local_reason`), tests `tests/test_local_only.py` |
| Learning writing habits from one sample | `src/accuratejob/tailoring/voice.py`, tests `tests/test_voice_habits.py` |
| Projects from public GitHub READMEs | `src/accuratejob/github_import.py`, tests `tests/test_github_import.py` |
| Importing prepared Q&A files | `src/accuratejob/qa_import.py`, tests `tests/test_qa_import.py` |
| The note about a newer version | `src/accuratejob/updates.py`, tests `tests/test_updates.py` |
| The standalone macOS app | `scripts/build_app.py`, `scripts/check_app.py`, `src/accuratejob/desktop.py`, tests `tests/test_desktop.py`, `tests/test_app_ends.py` |

## Code map (src/accuratejob/)

- `pipeline.py` runs the stages; `cli.py` is the command line; `progress.py` says what is set up (dashboard and `doctor`); `routing.py` decides the tier, cover letter field, submission channel and resume file (never submits)
- Discovery: `discovery.py` (one run over the companies), `ats.py` (10 ATS connectors, `crawl` = several companies at a time, `workday_site` = the only reading of Workday links, single job links through `fetch_job_url`: JSON-LD → microdata), `career_sites.py` (SuccessFactors, Phenom, Avature, Eightfold), `robots.py` (robots.txt of career sites), `employer.py` (whose job it is on a board of several companies), `bronze.py` (immutable raw batches), `directory.py` + `reference/companies.json` (company directory shipped with the program: official pages only; `accuratejob ats merge FILE [--approved FILE] [--dry-run]` adds a list, all or nothing: only rows with a confidence word; a remark in brackets may follow it when the link itself is a readable board and the remark raises no doubt, no overwriting), `identity.py` + `db.py` (dedupe across sites)
- Matching: `filters.py` (hard rules; a wrong rejection is the worst outcome, so what can be read both ways becomes a note), `eligibility.py` (citizenship and work permits against the profile; an empty field asks the user), `matching.py` (skills + embeddings + LLM → 1–5; skills come from `skill_groups` = skills + project `tech`), `skill_evidence.py` (JD skill → evidence skills with weights; highest weight, have ≥ 0.8 / related / gap; related never reaches writing), `negation.py` (`asserted` blanks out skills a text only denies: "Java is not required" in a posting, "no experience with Spark" in your materials; unclear wording keeps the skill; `affirmed` / `kept` drop whole denied clauses and "Not required:" lists for semantic similarity, degrees, years and the hard filters), `calibration.py` (interview / rejection outcomes)
- Tailoring: `resume.py` (orders and selects bullets, never rewords), `tailoring/` (retrieval, style, rewriting, predicted questions; `fill_job` fills `[company]` and `[role]` without a model), `checks/` (facts, retention, style, clichés)
- Models: `model_profiles.py` (auto is the default; local / hybrid / cloud. There is no profile without a model; when none answers, rules are the fallback and `model_mode` gives the notice. `local_model` and `cloud_model` in the settings replace the models of every profile), `llm.py` (task → model; the built-in model, Ollama or an OpenAI-style server on localhost; `CLOUD` lists the cloud services, Claude and OpenAI, used only with the user's own key), `embeddings.py`, `builtin_models.py` (the two models one click downloads: pinned address, size and SHA-256; resume, self-check), `builtin_server.py` (starts and ends the `llama-server` in the app or in `.runtime/llama`, one per model), `local_models.py` (size by memory and disk, detecting Ollama / LM Studio / llama.cpp / Jan / vLLM on localhost, installing Ollama from its GitHub release with a SHA-256 check into `.runtime/`, pulling models, starting an installed Ollama for a run)
- Evaluation: `evaluation.py`, `experiments.py` (profile × min_retention grid)
- Imports: `resume_parse.py` (text → structure by rules or local model → `verify` against the source → `merge_into_profile`; records in `data/resume/.parsed/`), `github_import.py` (reads api.github.com only), `qa_import.py` (DOCX / TXT / Markdown → question + answer, verbatim; the user ticks and saves). `docx_read.py` is the size-limited DOCX reader they share.
- Charts: `analysis.py` (the numbers behind the Analysis charts, only counted from the database; a share of the score is given only when today's weights lead to the saved score), tests `tests/test_analysis.py`
- Interface: `ui/server.py` (standard library HTTP, token, Host check), `ui/api.py` (`App`: data and writes for every page), `ui/tasks.py` (background tasks; long loops call `cancel.check()` and wait with `cancel.sleep()`), `ui/static/` (plain JavaScript, no build step)
- Standalone app: PyInstaller bundle. When frozen, `config.ROOT` is `~/Library/Application Support/AccurateJob`; `desktop.prepare_home` creates starting files there and never overwrites the user's

- Export: `export.py` (resume plan + profile, or `cover_letter.md` → Word / PDF; drops bullets no longer in the profile, never overwrites a file changed by hand)
- Open or closed: `postings.py` (clear signs only; never asks job sites; jobs with materials are only marked), `JobDB.waiting` / `close_posting`; status `closed`
- Unattended run: `nightly.py` (optional steps may fail; local models only unless `nightly.allow_cloud`; result in `output/state/nightly.json`)
- Settings form: `settings_form.py` replaces single values in the settings text and keeps comments; it parses the result again and refuses to write if anything else changed
- Cleaning: `cleanup.py` deletes only output named and dated by this program (batches, `cache/requirements`, logs, backups), lists first, and keeps the newest 5
- Tuning: `optimize/dspy_tune.py` (optional dspy; local model only). `metric` ignores "needs review", which every draft with a style profile carries, and scores drafts with an unsourced claim 0
- Tracking: `db.py` `status_history` (every step with date and note; going back to an earlier step undoes the later ones), `follow_ups`; `calibration.py` labels from the history, never from the current status alone

## Conventions

- Requests to other sites go through `ats.Http` with its real program name and a pause per host. Never imitate a browser. Job sites (`identity.is_job_site`: LinkedIn, Indeed ...) are never asked: `Http` refuses them before each request and at each redirect; don't add a way around it or a scraper.
- `retrieval.original` = text the user wrote (the only style evidence); `retrieval.reusable` = may be a base, including confirmed finals from `learn`, which go through `without_job` first.
- Sample jobs are fictional: the main workspace runs them only after a yes (`allow_sample`). Files in `output/imports/` are real postings (`ats.is_import`).
- New skill names go in `COMMON_SKILLS`; names that are also everyday words also need an entry in `WRITTEN_AS`. Pass text to `_mentions` with its capital letters.
- License: PolyForm Noncommercial 1.0.0 (`LICENSE`). Don't call the project open source, and don't add code whose license forbids these terms.
- A text a model wrote leaves only with a `delivery` record from `checks.finalize`; `report.write_package` and `export.export` withhold anything else. What you may say comes from the user's own words (`facts.skill_permission`), never from matching.
- The style profile and writing samples never go to a cloud model: `style.private_style` sends those writing tasks to the local model.
- CI (`.github/workflows/ci.yml`) runs `python scripts/check_boundaries.py`, `ruff check` and the tests with the versions in `uv.lock`; run `uv lock` after changing dependencies.
- A finding of `check_boundaries.py` names the rule and its reason: move the file or the code. Don't widen a rule or add an exception to get it green; that is a decision for the owner of the project.
- `tests/fake_ollama.py` is a stand-in server for tests that should go through the real model client.
- Tests run fully offline: `.venv/bin/python -m pytest -q`. Inject fakes for network and models.
- `tests/frozen_benchmark/` is the frozen set of all reviews: at most 2% wrongly dropped jobs, no false sentence in a file. Don't change its cases; `test_benchmark.py` in it knows their checksum.
- `data/*.yaml`, `.env` and `output/` are personal data or run output: never commit them or use them outside prompts. Files that go into the app are listed one by one in `STARTER` (`scripts/build_app.py`).
- The demo persona Alex Demo (`samples/demo_data`) is fictional. Never use its materials in a real application.
- Facts come only from `data/profile.yaml`, `story_bank.yaml` and `answer_bank.yaml`. No change may let a model add experience, skills or numbers.
- No telemetry or analytics of any kind (`tests/test_no_telemetry.py` lists the files that may open a connection); downloads are counted by GitHub only. The one update check is `updates.py`: from the interface, at most once a day, after the user said OK, silent on trouble, never downloading; don't add another. Jobs come only from the user's own companies and the company directory.
- `docs/download/` is a static download page in both languages: no scripts, forms or outside content (`tests/test_download_page.py`). Nothing deploys it. A release has to carry `SHA256SUMS`, made in `dist/` with `shasum -a 256 *.zip > SHA256SUMS`; `.github/workflows/release.yml` does it from a tag and leaves a draft release, which the owner publishes. `scripts/release.py check TAG` finds texts that still say something isn't published. Afterwards the checksum goes on the page.
- The nightly schedule (launchd) is **off** by default; `python scripts/schedule.py install` turns it on.
- Interface writes go through `App._guard_write` (the demo is read-only) and `App._backup_and_write` (backup, then atomic replace); endpoints that read files use `App._inside`. Render outside text only with `textContent` / `h()`, never by joining innerHTML (`md()` escapes first).
- English is the source language for code, comments and interface text. Each new interface text needs a Chinese entry in `ui/static/i18n.zh.js` (`tests/test_i18n.py` finds missing ones). Update the `.zh-CN.md` copy together with each document.
- Test the interface backend with `App(tmp_root, probe_ollama=False)`; see `tests/test_ui.py`.
