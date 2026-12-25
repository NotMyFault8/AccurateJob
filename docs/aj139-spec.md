# AJ-139 · Functional acceptance cases

English · [简体中文](aj139-spec.zh-CN.md)

These observations describe `49afacc` (parent `2b0a9cf`). The earlier baseline is `b787d3c`. Line numbers refer to `49afacc`, with source paths relative to `src/accuratejob/`. Keep the case IDs when reporting results on another commit.

The three P0 cases cover jobs that may disappear from review. The four P1 cases cover minimum qualifications, file handling and shutdown. Two P2 checks cover messages and directory counts. Use temporary data, offline doubles and the existing test fixtures. Matching weights and live cloud services are outside this review.

## Qualifications

Use `look(text)` in `tests/test_eligibility.py` with its default BSc and `max_years_required=3` unless specified. Treat `\n` as a line break. Check both `experience(text)` and the decision and notes returned by `apply_filters`. The pair `(2, 5)` means a two-year minimum and a five-year alternative to review. A job retained for review must pass the filter and have a relevant note.

### Y1 · P0 · An alternative starts on the next line

`filters.py:178–191,215–251,430–437`

Run each input separately. All four were treated as requiring five years. The first was retained on `b787d3c`.

| Input | Expected minimum and alternative |
|---|---|
| `Master's degree with 2 yrs. or\nBachelor's degree with 5 yrs. of experience` | `(2, 5)` |
| `5 yrs. experience or\n1 yr. with a Master's.` | `(1, 5)` |
| `5 yrs. of experience or\nequivalent education.` | `(None, 5)` |
| `5 years of experience required. Alternatively, a Master's and 2 years of experience.` | `(2, 5)` |

**Acceptance.** Retain all four with a note. For the first three, move `or` to the start of a line or a line of its own, vary case, list bullets and the periods in `yr.` and `yrs.`. The minimum and decision should stay the same. A separate `5+ yrs. Python experience required.` still excludes the job.

### Y2 · P0 · Degree and experience alternatives

`filters.py:67–69,89,131–134,347–350,366–392`

Run the following inputs. The first two produced `Requires a PhD`. The last two produced a five-year minimum.

- `PhD required\nor a Bachelor's degree with 2 years of experience.`
- `PhD required.\nOr equivalent experience.`
- `5 years of experience or a BSc.`
- `5 yrs. of experience or M.S. with 2 yrs. of experience.`

**Acceptance.** Retain each job with a note about the applicable alternative. Joining the lines must give the same decision. Check `BSc`, `B.Sc.`, `B.S.` and `M.S.` against the corresponding degree names. In the last case report `(2, 5)`. An unqualified `PhD required.` still excludes a candidate known to hold only a bachelor's degree.

### Y3 · P0 · Education is missing

`filters.py:386–392`

Run `look("PhD required.", education=False)`. The job was excluded with `Requires a PhD`. Repeat with the `education` key absent, an empty list and a blank `degree` in an education record.

**Acceptance.** Each missing value keeps the job and prompts the user to confirm their degree. With a recorded PhD the job passes. With only a recorded BSc and a mandatory PhD the job is excluded.

### Y4 · P1 · Headings and abbreviated experience

`filters.py:22–24,140–156,180–182,215–234`

1. Run `Minimum 5 years\nPreferred qualifications:\n- 3 years of SQL experience`. Only three years were reported. Also try `Minimum 5 years\nPreferred: 3 years in Python`.
2. Run `5 yr. exp. required`. It passed silently. On `b787d3c` both the first example and this one required five years.
3. Run `5 yr exp` and `5 yoe`. Neither produced a note.

**Acceptance.** Preserve the five-year minimum in steps 1 and 2. A preferred section must stay separate. Keep ambiguous shorthand in step 3 with a note. `5 yrs. of experience preferred.` alone still passes without a hard minimum.

## User files

Use a temporary root with `config/settings.yaml` initially set to `{}`, a `data/` folder, `App(root, probe_ollama=False)` and `make_server(app, 0)`. Use the test client pattern in `tests/test_settings_files.py`. Substitute the fictional string `AJ139_SAMPLE_VALUE` for `M`. Run each case separately. Inspect HTTP errors, `SafeFormatter` output and task history.

### F1 · P1 · A configuration value appears in an error

`config.py:160–177`, `ui/api.py:1168,1230,1629–1646`, `ui/server.py:219–230`

1. Set `routing: {quick_min_score: M}`. GET `/api/overview` and POST `/api/config` with the same YAML in the JSON `text` field. Both 400 responses contained M.
2. Create an empty database using `JobDB(root / "output/jobs.sqlite")`. Set `tracking: {follow_up_days: M}` and GET `/api/overview`. Both the response and the formatted log contained M. Also test saving this setting against a clean file.

**Acceptance.** Reading and saving either invalid setting returns 400 with the field, expected type or range and a correction. Check CLI diagnostics too. No input value or raw exception appears in errors, formatted logs or task history. Failed saves preserve the file and backup set.

### F2 · P1 · YAML structure and story records

`config.py:53–63,193–196,246–255`, `ui/api.py:928–935`, `tests/test_settings_files.py:303`

1. Put `stories: [M]` in `data/story_bank.yaml`. GET `/api/overview` returned 500 with `AttributeError`. GET `/api/stories` returned 400 with `TypeError`.
2. Restore the story bank and put `[]` in the settings file. GET `/api/overview` returned 200, while saving the same YAML via POST `/api/config` returned 400.

**Acceptance.** Report a file format error consistently on read and save. Identify the file, expected mapping and, for stories, the field and item number. No 500 or quoted value. Distinguish an empty document from an empty list. The damaged-file matrix should exercise `data/story_bank.yaml` in place of the unused `data/stories.yaml`.

### F3 · P2 · Encoding and type guidance

`config.py:42–60`, `ui/api.py:1576–1609`, `ui/static/i18n.zh.js:365–368`

Write bytes `61 3a 20 ff` to settings. Compare GET `/api/overview`, GET `/api/config` and POST `/api/settings/search` with `{"changes":{"max_years_required":4}}`. Only the first gave UTF-8 instructions. The others showed `UnicodeDecodeError` and a byte. Try `a: !!int M` too. It suggested punctuation or indentation.

**Acceptance.** Give consistent English and Chinese guidance on saving as UTF-8 or correcting a value type. Include the line when known. Omit raw bytes, values and tracebacks.

## Process lifetime

### S1 · P1 · Model setup interrupted during startup

`cli.py:437–460,499–501,893–913`, `ui/api.py:298–310,466–479`, `local_models.py:225–248`, `tests/test_ending.py`

1. In an isolated CLI process call `cli.main` for `setup-model --install-ollama --yes` and `setup-model --pull recommended`. Substitute the installer, download and status checks. Simulate an installed, stopped local service.
2. Have `serve_ollama` start a short-lived Python sleeper and record its PID. Immediately before returning the process handle, deliver SIGTERM or SIGINT to the CLI process. Use a fresh process for each combination.
3. Check the recorded PID 250 ms after CLI exit. All four children were still running on the reviewed revision. Always clean up test children in the fixture.

**Acceptance.** Before exit, stop and wait for every service started by the command. Verify that its PID and any listening port are gone. Cover both commands, both signals, waiting for readiness, starting the second address, and repeated signals. Leave a pre-existing service running. Retain the timeout and retry cases for the interface, `run`, `nightly` and helpers.

## Directory counts

### D1 · P2 · Source rows and bundled companies

`directory.py`, `companies.json`, `docs/handoff.md:13,71,168–174`, `README.md`, `README.zh-CN.md`, `company-directory.csv`

Export `company-directory.csv` separately from `c79c01e` and `f1318a3`. Against `49afacc`, run `accuratejob ats list` and `accuratejob ats merge FILE --approved src/accuratejob/companies.json --dry-run` for each snapshot. Group by confidence first.

- `c79c01e` has 556 rows. The 241 bundled companies, 258 pending rows, 51 confirmed rows on unsupported platforms and 6 exclusions account for all rows. The exclusions are Magna and five namesakes.
- `f1318a3` has 556 rows. The same 241 companies, 12 additional candidates, 236 pending rows, 60 unsupported and 7 excluded or conflicting rows account for all rows. The additional conflict is dbt Labs sharing Fivetran's board. The dry run against the old list reports 12 differences.

**Acceptance.** Label counts with their source revision. Verify how the shared board is handled. For a complete import of the 12 candidates, expect 253 unique companies and boards (71 large, 68 medium, 114 small), 303 rows left out, no additions or differences on repeat, and a successful approved dry run. Public counts in both languages must equal the shipped directory. A dry run leaves the file unchanged.
