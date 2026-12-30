# Path boundaries

English · [简体中文](path-boundaries.zh-CN.md)

AJ-344. A path should say what kind of file it is and which rules apply to it. Facts, generated files, frozen test cases and user data each have a place of their own, and a check without network or model keeps it that way. Scoring, filters and fact checks are not changed.

## 1. What was there before

| Kind | Where | Mixed with something else? |
|---|---|---|
| Program code | `src/accuratejob/`, 75 Python files, 53 of them side by side at the top | Yes: `companies.json`, a list of facts, lies between them |
| Facts that come with the program | `src/accuratejob/companies.json`, `docs/directory-sites.csv` | Yes: one between code, one between texts for people |
| Generated and committed | `reports/` (5 files), `uv.lock` | Nearly not, but see the two leaks below |
| Generated, not committed | `output/`, `output_demo/`, `.runtime/`, `dist/` | No, all ignored by Git |
| Generated code | None is committed. The build writes its files to a temporary folder | No |
| Frozen test cases | `tests/aj*_filters.csv`, `tests/aj*_files.csv`, `tests/benchmark_labels.csv`, `tests/benchmark.py` | Yes: 11 files between about 100 ordinary test files |
| Tests of numbered reviews | `tests/test_aj*.py`, 11 files | Yes: the name says a number, the path doesn't say what it means |
| User data | `data/`, `config/settings.yaml`, `.env`, `output/` | Partly: `data/` also holds the templates; `config/settings.yaml` is in Git and is also the file the interface writes to |
| Demo data | `samples/` | No |

Two ways in which user data could get into Git:

- `scripts/run_examples.py --config config/settings.yaml` writes the results of your own run to `reports/examples/`, which is in Git.
- `.gitignore` only covers `data/*.yaml` and a few folders. Another file in `data/` or `config/`, and the summary of the voice experiment in `reports/experiments/voice/`, would go in with `git add .`.

## 2. Boundaries

| Place | Holds | Who changes it |
|---|---|---|
| `src/accuratejob/` | Program code only | Developers and coding agents |
| `src/accuratejob/reference/` | Facts confirmed by a person: `companies.json`, `directory-sites.csv` | Only `accuratejob ats merge` or a person |
| `reports/` | Published summaries of demo runs. No code, nobody's own run | Only the programs that write them |
| `tests/frozen_benchmark/` | The frozen cases, the program that measures them, the test that knows their checksum | Nobody without a decision |
| `tests/reviews/` | Regression tests of the independent reviews, one file per review | With the review they belong to |
| `tests/` | Ordinary tests and their stand-ins (`fake_*.py`) | Developers and coding agents |
| `data/`, `config/`, `.env`, `output/` | User data. In Git: only the templates and the default settings | The user, through the program |
| `samples/` | The fictional Alex Demo and the fictional jobs | Developers |

User data stays where it is: moving it would cut existing installations off from their own files.

## 3. Rules

`boundaries.toml` holds the rules with their reasons, `scripts/check_boundaries.py` applies them. A finding names the file, the line, the rule and the reason, so whoever reads it knows what to do.

**Places** (`place`): each folder lists what it may hold. A file without a place is a finding. Why: a new folder, or a personal file added with `git add -f`, is seen at once.

**Imports**, also inside functions:

| Rule | Where | Not allowed | Why |
|---|---|---|---|
| `network` | `src/`, except the 7 files that connect | `urllib.request`, `http.client`, `socket`, `requests`, `httpx`, `anthropic`, `openai` and the like | Connections keep to pauses, robots.txt, the ban on job sites and the user's consent only if they all go through these files |
| `interface-on-top` | `src/`, except `ui/`, `cli.py`, `desktop.py` | `accuratejob.ui` | A run at night or on the command line must not depend on the interface |
| `checks-alone` | `checks/` | Models, embeddings, network, writing, reports, database, `random` | The fact check judges what the writing side made, so it can't use that side. A model is handed in by the caller |
| `scoring-alone` | `matching.py`, `skill_evidence.py`, `negation.py`, `filters.py`, `eligibility.py`, `profile_rules.py`, `routing.py` | Writing, fact checks, reports, database, calibration, interface, `random` | Scores come from the posting, the profile and the settings, not from drafts, saved results or chance |
| `product-without-tests` | `src/` | `pytest`, `fake_*`, `test_*`, `dspy`, the build scripts | A stand-in that agrees with everything must never judge a real application |
| `tools-without-tests` | `scripts/`, `optimize/` | `pytest`, `fake_*`, `test_*`, `benchmark` | Building, tuning and example runs use the real program |
| `release-stdlib` | `release.py`, `build_app.py`, `build_llama.py`, `check_boundaries.py` | Anything outside the standard library when the file is loaded | The release job that may write to GitHub installs nothing |
| `benchmark-offline` | `tests/frozen_benchmark/` | Network, model clients, `random` | The benchmark gives the same numbers everywhere |

**Text**:

| Rule | Where | What | Why |
|---|---|---|---|
| `benchmark-unseen` | `src/`, `scripts/`, `optimize/` | Must not name the frozen cases | A program that reads them, or is tuned on them, can pass without being better |
| `reports-fictional` | `reports/examples/report.json` | Must say that the person is Alex Demo | Nobody's own run gets published |

Two exceptions are older than the rules and are listed in `boundaries.toml`: `nightly.py` uses `ui/tasks.py`, `tailoring/rewriter.py` uses `ui/catalog.py`. An exception that is no longer needed is a finding too.

**Why not an existing tool:** Ruff has one list of banned imports per configuration file, but the parts of `src/accuratejob/` lie in one folder. import-linter can't tell `urllib.parse` from `urllib.request` and doesn't look at places. Ruff keeps its own rules (`E9`, `F`).

**CI:** a job of its own, `lint`, runs `uv lock --check`, Ruff and the boundary check. After the tests, `git status` has to be clean: a test that writes into the project is a failure.

## 4. Cost and risk

| Step | Files | Risk | Kept small by |
|---|---|---|---|
| Frozen benchmark to `tests/frozen_benchmark/` | 12 moved, 3 tests read a new path | A case changes unnoticed | Moved without a change; the checksum in the test stays the same |
| Review tests to `tests/reviews/` | 11 moved | Tests import from each other by name | `pythonpath` in `pyproject.toml`; no import changes. The number of tests has to stay the same |
| `companies.json` and `directory-sites.csv` to `reference/` | 2 moved; `directory.py`, `pyproject.toml`, `scripts/build_app.py`, a comment in `config/settings.yaml` | The macOS app is built without the directory | The self-test of the app reads it; the pull request builds the app on a real Mac |
| `run_examples.py`, `.gitignore` | 2 changed | Somebody expects their own report in `reports/` | The program prints where it is |
| Rules, check, tests, CI | 4 new or changed | A false alarm stops a good change | The rules hold for today's code; each is tested with a case it must find |

Whoever has changed `config/settings.yaml` in a copy of the source may have to merge one comment line at the next `git pull`.

To undo it, revert the pull request: no data format and no place of user data changes.

## 5. Left out on purpose

- **Splitting `src/accuratejob/` into packages.** It would touch the import lines of scoring, filters and fact checks and collide with the scoring work that is being specified. The import rules give most of the use without it.
- **Taking `config/settings.yaml` out of Git**, with a template in its place. That is the cleaner boundary, but the next `git pull` would remove or block the settings of people who run from the source. It needs a migration and a decision of its own.
- **Moving the templates out of `data/`.** Installed apps and the fallback to templates expect them there. `.gitignore` and the check guard the folder instead.
- **Removing the two old exceptions.** One is in the rewriting code, which stays as it is here.
- **The program that writes the voice summary** keeps its folder; Git now ignores it.
