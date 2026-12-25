# AJ-200 independent review and acceptance criteria for Claude

[简体中文](aj200-spec.zh-CN.md)

**Return for revision. Hold merge and release.** Five P0, five P1 and two P2 findings on [dc76946](https://github.com/NotMyFault8/AccurateJob/commit/dc76946). P0 covers losing eligible jobs and exporting unsupported personal claims. This is the historical AJ-200 review. Any later review has its own scope and counts below.

## Revisions and evidence

| Snapshot | Total | Large / medium / small | Remaining to 1,000 |
|---|---:|---|---:|
| Reviewed dc76946 | 393 | 120 / 120 / 153 | 607 |
| [b222b11](https://github.com/NotMyFault8/AccurateJob/commit/b222b11) at the end of AJ-200 | 384 | 116 / 115 / 153 | 616 |

The later commit records an owner decision to remove nine SmartRecruiters companies and prevent their reimport through `directory._CLOSED`. User-configured boards remain available. The earlier dispatch still described D8 as pending. Iris should reconcile the decision dates. AJ-200 made no change to either list. Only the [delta](https://github.com/NotMyFault8/AccurateJob/compare/dc76946...b222b11) and the new JSON were checked for that later revision. Its CI and app checks were queued at the time. Its changes left the logic behind the findings below intact.

- [PR #3](https://github.com/NotMyFault8/AccurateJob/pull/3), [55705c5 through dc76946](https://github.com/NotMyFault8/AccurateJob/compare/55705c5...dc76946), 11 commits and 28 files. Checked in an isolated clone and a separate base snapshot. The original checkout stayed at c79c01e. [Review questions](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/docs/handoff.md#L98-L123).
- [Linux and macOS CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51777763749) and [macOS app](https://github.com/NotMyFault8/AccurateJob/actions/runs/51777763738) passed. Local macOS 26.7.3, Python 3.12, test dependencies, target src on PYTHONPATH. After allowing loopback test servers, 3,278 passed and three optional DSPy cases skipped (two in test_tuning and one in test_voice). Ruff and git diff --check passed.
- 925 filter tests passed. Current test_ways_in.py on the base had 188 failures and 182 passes. All 370 passed on the reviewed revision. [81 additional comparisons](AJ-200-filters.csv) deliberately emphasize boundaries. Do not extrapolate error rates. In the CSV, keep means silent pass, note means pass with a warning, drop means rejection and `\n` denotes a line break.
- [Directory reconciliation](AJ-200-directory.csv) uses 3484781. Selected public pages were checked. The author's 318-board run, private set of 2,346 postings and two Qwen runs were not repeated. Ollama was unavailable. Manual first launch after downloading and Cmd+Q remain untested here. Both cloud providers used stand-ins. G13 remains deferred. No scoring formula change.

## P0 findings

Use `look(text)` and `experience(text)` from tests/test_eligibility.py with the default fictional Toronto Data Analyst, BSc, Canadian citizenship and a three-year ceiling. When eligibility depends on an uncertain alternative, keep the job with a note. File positions refer to src/accuratejob at dc76946.

| ID and location | Reproduction and observation | Acceptance |
|---|---|---|
| P0-1 [filters.py 147–165](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/filters.py#L147-L165) | #54 `We require you to analyze 10 years of customer data.` changed from keep to drop with a ten-year minimum. See #2, 55 and 56. Both revisions drop #41 about archived logs. | Determine what the duration describes. Preserve #42 and 69, enforce minimum experience in #43 and 46, count only six years in #79. |
| P0-2 [filters.py 203–303](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/filters.py#L203-L303) | #50 `We require 5 years of experience or 2 with a diploma.` now drops at five. Adding years in #51 yields (2,5) and a note. See #49 and multiline #67. #53 `We require 5 years of experience from candidates without a degree. No experience required with a degree.` now drops a graduate. See #11 and 81. | Recognize omitted units, cross-line OR, unless and degree exemptions. Count the lower valid route or ask for confirmation. Retain clear single minimums. |
| P0-3 filters.py 139–145, 260–300 | #8 `We require 5 years of experience for senior roles only. Junior roles require 1 year.` now drops. #25 Analyst I with no experience followed by Analyst II with six years drops on both. #31 also fails across a semicolon. | Group related levels across sentences, include zero and abbreviated lower levels, keep with a note. Retain #26, 27 and 29 and a strict single senior role. |
| P0-4 filters.py 169–182 | Both drop #16 `6 years of experience (preferred but not necessary).` and #19 `5+ years of experience (preferred, not essential).` Case #63 with not mandatory now passes. | Handle alternate wording and punctuation. A preference for banking alone must leave hard minimum years intact. |
| P0-5 [checks/sentence_verifier.py 88–110](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/checks/sentence_verifier.py#L88-L110), checks/relations.py 117 onward, report.py 193, export.py 380–393 | A weak checker approves a false combination of two facts under one employer. Markdown and Word contain it on both revisions with PASS, VERIFIED_DRAFT and needs_review true. | Require evidence connecting action, object and audience. Remove or replace unsupported sentences and check the resulting text again. Verify Markdown, Word and PDF, including positive controls. |

For handoff lines 151–152, #59 about someone just starting out passed silently on both revisions. #60 `Salary depends on experience: 5+ years of experience earns the top of the range.` was rejected by both. Include salary thresholds in P0-1.

### P0-5 reproduction

1. Use PROFILE, JOB and letter from [test_invented_experience.py](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/tests/test_invented_experience.py#L15-L46) and [fake_checker.agree](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/tests/fake_checker.py). The intern joined sensor readings with weather tables for weekly KPIs and separately presented churn findings to the product team.
2. Pass `I presented the weather data to the product team.` and `I wrote weekly reports for the product team.` separately to `letter(tmp_path, sentence)`. The first row has proof=near, added=['weather'] and status=PASS. F005 concerns churn, F004 weather tables and F003 the title. Joining citations from one owner permits an unsupported relationship.
3. Pass `ApplicationPackage(JOB, FilterResult(True), MatchReport(4, 0.8, {}, [], []), cover_letter=out)` to report.write_package, then call `export(folder, PROFILE, "cover_letter", "docx")`. Both sentences appeared in cover_letter.md and in the joined paragraphs returned by test_export.docx_text. The true churn sentence stayed. The claim of a full analyst role was removed.
4. Reopen G15 and add the export checks to G16 and G20. This reproduces with the weak checking fixture. A real Qwen verdict remains unknown. The digest check itself worked.

## P1 findings

| ID and location | Reproduction and observation | Acceptance |
|---|---|---|
| P1-1 filters.py 144–145, 301–303 | #33 `Minimum 6 years of experience required for this position. New graduates are encouraged to apply for our internship program.` changed from drop to note. #72 has a negated welcome and the same regression. | Scope graduate exceptions to this opening. Keep hard requirements for different programs, career fairs and negated invitations. |
| P1-2 filters.py 71, 169–182, 279–283 | #71 `Required: 5 years of experience and extra points for Excel.` changed from drop to silent keep, as did #36 and 70. | Apply the bonus to the skill. Preserve #37 and 38 for optional years under their own headings. |
| P1-3 [ui/api.py 363–383](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/ui/api.py#L363-L383), 215–232 | In a temporary App(root, probe_ollama=False) set active_model_profile to auto and data/style_profile.yaml to `habits: [`. POST /api/cloud-model/use with `{"backend":"openai"}` returns 400 after adding cloud_model, creating one backup and changing the effective backend to openai. Also occurs on the base. No transmission observed. | Validate dependencies needed for the response before committing. A 400 leaves bytes, backup count and effective choice unchanged. Fixing the style permits one successful save with one backup. |
| P1-4 config.py 160–181, ui/api.py 215–232, 510–522 and architecture | POST /api/config with text `model_profiles: {trial: {llm: {local: qwen3}}}` or `model_profiles: {trial: {embeddings: ollama}}` returns 200. GET /api/system and /api/architecture then return 500 on a string without get. `llm: {cloud: {backend: [openai]}}` saves but cloud-model and architecture return 400. | Check all nested profiles before saving. Report the field only. Reject without writing. `model_profiles: {trial: {llm: {local: {model: qwen3}}}}` must save and reload. |
| P1-5 directory.py 184–194 and [ats.py 519–526](https://github.com/NotMyFault8/AccurateJob/blob/dc76946/src/accuratejob/ats.py#L519-L526) | The [Danaher board](https://danaher.wd1.myworkdayjobs.com/en-US/DanaherJobs/job/Chaska-Minnesota-United-States/Engineering-Careers---Be-Part-of-Our-2026-Growth--Engineer-_R1301757) lists Beckman Coulter jobs. Use that Board with one mocked externalPath, hiringOrganization.name and description identifying Beckman Coulter Diagnostics. Fetcher.workday returns Danaher. [BlackBerry also lists QNX](https://bb.wd3.myworkdayjobs.com/en-US/BlackBerry/job/QNX--Field-Application-Engineer-Sales-Engineer_20260035). | Keep one fetch per board. Distinguish board owner and recruiting employer. Use a verified employer in a letter or ask when uncertain. The JSON was simulated. |

## P2 findings

1. The [AJ-082 appendix](https://github.com/NotMyFault8/AccurateJob/blob/31e5ea8/docs/aj082-spec.md) test_shutdown_owns_inflight_launch fixes poll at None even after wait. local_models.py 191–221 retains the process and ui/api.py 476 reports it. Original fixture 13/14. Changing only the temporary mock to return 0 after wait gives 14/14. Test successful exit and retry of a live child separately. Keep the stronger cleanup.
2. docs/handoff.md 46–65 and 352–373 conflates the AJ-097 dispatch with a later 11+3 reconstruction. Compare the original seven outstanding cases with the 14-case receipt below. The delta from 2a7c47b also removed 28 lines of companies.json and changed test_directory.py. Use checks for the exact revision and distinguish author-only measurements from independently reproduced results.

## AJ-082, AJ-091 and AJ-097 closure

AJ-097 requested rerunning outstanding cases 8–14 if AJ-096 had not landed, plus scoring design and overlap analysis. The recovered dispatch and receipt match the [AJ-091 case list](https://github.com/NotMyFault8/AccurateJob/blob/a859703/docs/aj091-spec.md#L9-L32).

| Original case | Result at dc76946 |
|---|---|
| 1–4 OpenAI and Anthropic, original and facts-based letters | All four passed, no automatic signature in requests |
| 5–6 nightly auto and local | Both passed with zero cloud calls |
| 7 SDK 503 | One transport request |
| 8–9 existing dummy credential, cloud and local saves | Both refused without edits or backups |
| 10 exit during launch | Old mock failed, corrected control and real child processes passed |
| 11 explicit configuration path | Default file unchanged |
| 12 local profile status | Saved and active choices distinguished |
| 13–14 zero and negative must weights | No division by zero, invalid weight refused |

Other AJ-082 checks passed on the existing scope. P1-02 uses the macOS app workflow, P1-03 test_where_links_lead (78), P1-04 test_off_switches (16), P2-01 test_docs (15), bilingual pages and deferred G13 disclosure.

- [AJ-091 two-run appendix](https://github.com/NotMyFault8/AccurateJob/blob/a859703/docs/aj091-spec.md#L60) 4/4. test_reused_letters 141, test_signature 29, test_no_cloud 87 and test_release_gate 19 passed. A name typed into the body remains user content.
- test_settings_files 322 and test_privacy 18 passed on nested duplicate fields, four save routes, comments, display, damaged YAML and logs. Original G08 cases passed. Keep P1-3 and P1-4 open.
- test_ending 68 and test_app_ends 2 passed, including repeated and concurrent shutdown, failed children, forced exits and preserving user processes. The AJ-146 matrix covered install and pull, SIGTERM and SIGINT, before registration, waiting, a second child and two signals. All 16 left no child PID or port. test_model_default 22 and test_no_cloud covered custom offline/local.
- AJ-126's supplemental list has passing original tests for 1–4 status and ceilings, 7–11 study, location, permits, excluded sites and title matching, and 12–14 signatures, backups and shutdown. Reopen alternatives and preferences (5–6) for P0-2 through P0-4.

## AJ-099, AJ-128 and subsequent work

AJ-099's changed names, duplicate fields on clean settings, backups and process failures are covered above. [B1](https://github.com/NotMyFault8/AccurateJob/blob/bfc4e04/docs/b1-spec.md) sections 1, 3 current values, 4 validation and explanations, and 7 baseline are covered by 31 test_score_baseline cases and settings tests. matching.py and skill_evidence.py were unchanged. Formula selection, zero-weight policy, double counting, versioning and rescoring remain deferred.

The recovered AJ-128 dispatch had eight priorities. No complete aj128-spec branch was found.

| Priority | Result |
|---|---|
| 1 Cross-application and old signatures | Original cases pass including 4/4 above |
| 2 Duplicate credentials in backups | Original settings and privacy cases pass |
| 3 Launch and SIGTERM | 16/16 process cases pass, P2-1 remains |
| 4 Restart after setup-model | test_from_zero 29 pass with stand-ins |
| 5 First-use failures | test_first_errors 39 pass |
| 6 Redaction of company links | test_new_attacks 173 pass including collection, imports, error notices and logs |
| 7 Unsupported claims | Author's live tests are historical. test_invented_experience 72, test_sentence_verifier 156, test_relations 32, test_fact_delivery 17 passed. P0-5 remains open. |
| 8 Experience and degrees | test_eligibility 212, test_ways_in 370 passed including master's with three years or bachelor's with six. Open cases above. |

Original cases from AJ-106, 110/112, 123/126/129, 131/136 and AJ-139/143 Y1–Y4, F1–F3, S1 and D1 have passing evidence. AJ-150 saving and shorthand remain incomplete. AJ-157/172 pages and counts passed. AJ-180 introduced filter regressions.

## Directory reconciliation

- 253 at 55705c5, 288 at 9e027c6, 351 at c901132, 396 at a5241bd, 397 at 3946a48 and f0b3c6e, 393 at dc76946. Net gain 140.
- [3484781](https://github.com/NotMyFault8/AccurateJob/blob/3484781/company-directory.csv) has 619 rows, 617 confirmed, two pending, 216 unsupported or withdrawn. Of 401 readable, exclude five namesakes, two shared boards and one mixed board. [d4f9d36](https://github.com/NotMyFault8/AccurateJob/commit/d4f9d36) moves Nestlé to unsupported. Both give 226 excluded, 393 unique names and board keys, 0 additions, no differences, ready true and written false using directory.merge with the shipped approved list and dry_run. An empty target reconstructs 393.
- Workday 124, Greenhouse 109, Ashby 81, Lever 41, BambooHR 21, SmartRecruiters 9, Workable 8. Zero excluded-site matches among source and shipped links. Fable, Lightspeed, Ritual, Solace and Super.com excluded as namesakes. dbt Labs shares Fivetran, Beckman Coulter shares Danaher. Tim Hortons excluded from the mixed RBI board. Kraft Heinz, Verizon, T-Mobile, Thermo Fisher Scientific and Zoom withdrawn. Zocks and Trellis moved to US addresses.
- Both languages of README, changelog, release notes and download page, plus the original PR body, agreed on 393. test_directory 95 and test_download_page 11 passed. Static review found no automatic external loads, scripts or forms. Both pages' macOS checksum commands accepted the intact fixture and rejected a changed one. No deployment.
- Public spot checks include [Gumloop](https://jobs.ashbyhq.com/Gumloop/94b10dd5-8498-4339-8b23-01bed81b2fc2), Danaher, [Geotab](https://job-boards.greenhouse.io/geotab), [MineSense](https://jobs.lever.co/minesense), [Open Farm](https://job-boards.greenhouse.io/openfarminc), [Magna](https://magna.wd3.myworkdayjobs.com/Magna/job/St-Thomas--Formet-Ontario-CA/Welding-Engineering-Coordinator_R00262534), [Zocks](https://jobs.lever.co/zocks/), [NVIDIA](https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite/job/Senior-AI-Compute-Engineer---NVIS_JR2020733) and BlackBerry. [Nymi](https://www.nymi.com/careers) matched the company but its [board](https://nymi.bamboohr.com/careers) supplied no readable text. SideFX, Trellis and Promise Robotics boards were not independently confirmed. Keep the author's 318 read and 75 unread (58 Workday, 17 BambooHR) separate.
- Even accepting all 619 rows would require at least 381 new companies. Prioritize parser coverage. Record the source revision, clean rebuild, incremental merge, idempotence, verified employers and actual board reads on each batch. Preserve earlier exclusions.

## Order and review summary

Reproduce P0 cases first, then fix P1 and correct the P2 records. Retain the 925 filter checks, signature and fact gates. Verify save consistency, full suite, Ruff and all three checks on one revision before independent review. Keep the handoff until rework is complete.

AJ-200 recovered the original case lists, compared two snapshots, traced an unsupported sentence through Word export and confirmed actual settings state after an error. The review made no product or release changes.

---

## AJ-207 incremental review

**Return for revision. Four P0, seven P1 and two P2 findings in the new scope.** IDs below are local to AJ-207. Keep AJ-200 open separately. [dc76946 through d17607e](https://github.com/NotMyFault8/AccurateJob/compare/dc76946...d17607e) covers 3 commits and 29 files. [b222b11](https://github.com/NotMyFault8/AccurateJob/commit/b222b11) removed nine boards, [3b36b88](https://github.com/NotMyFault8/AccurateJob/commit/3b36b88) introduced the readers, parallelism and preflight, and [d17607e](https://github.com/NotMyFault8/AccurateJob/commit/d17607e) updated the handoff. All lines below refer to d17607e.

### Reproduction environment and controls

- Isolated checkout of `d17607ef453ffbc8043ff736c55587957f82372e`, Python 3.12, target src and tests first on PYTHONPATH. No real keys, company traffic or model calls. [CI](https://github.com/NotMyFault8/AccurateJob/actions/runs/51833666799) and [app](https://github.com/NotMyFault8/AccurateJob/actions/runs/51833666788) succeeded. Local full suite **3,346 passed, 3 optional DSPy skips**. Ruff and git diff --check passed. The 189 tests in test_career_sites, test_directory, test_docs and test_download_page also passed separately.
- Replayed [all 81 earlier filter inputs](AJ-200-filters.csv) on the new head. All 81 decisions match dc76946, including its failures. No changes to the AJ-200 fact checker, UI save paths, Workday employer selection or B1 formula. Do not close the previous findings based on parser tests.
- For reader cases reuse [Site, FEED, SF, PH, AV, page, field and results](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/tests/test_career_sites.py#L14-L153). Use `Fetcher(site, title_ok=title_matcher(cfg["title_keywords"], []), search_terms=["data analyst"], locations_any=cfg["locations_any"])` with the shipped ats settings. Unless specified, use max_jobs 40, a fictional Acme board, Data Analyst, Toronto and a nonempty description. Call crawl with the same location list and a temporary BronzeRun.capture, then finish. Record requested pages, search status, raw and final count. All observed failures below used local fixtures or a fake transport. Their frequency at real employers is unknown.

### AJ-207 P0 findings

**207-P0-1 · Parallel offline detection discards a successful company.** [ats.py 861–902](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L861-L902), [930–954](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L930-L954), discovery.py 82–88.

- Register one Greenhouse board first. Its fake fetch returns one valid job after 120 ms. Follow with one Lever, one Ashby and six distinct BambooHR boards each raising URLError after 2 ms. With one worker there are nine saved batches and one raw job. With 12 workers all three trials raised NoInternet after eight fast failures. The successful worker finished during shutdown, yet only eight error batches and zero jobs were captured. No threads leaked.
- The threshold counts completions in arrival order. Closing the generator joins workers without consuming their outstanding results. Before declaring a global outage, resolve the initial in-flight sample or a bounded equivalent. Preserve completed results exactly once in registry order. Assert identical successful sets at 1 and 12, including shuffled completion order. Retain bounded early exit on a genuine outage.

**207-P0-2 · A Phenom listing can hide a matching detail.** [career_sites.py 138–153](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/career_sites.py#L138-L153), ats.py 486–497 and 791–797.

- Use results with one ABC job, location `Multiple Locations`, and a valid detail JobPosting in Toronto, ON, Canada. Result is empty after one list request. With the listing location blank or Toronto the same detail is read and one job survives. A listing in Austin with TELECOMMUTE in the detail also yields zero with remote allowed. With filtering disabled it returns one remote row.
- Treat vague list locations as unknown. Resolve bounded details before excluding candidates where the detail may establish another location or remote eligibility. Combine reliable detail and list evidence. Verify that clearly incompatible on-site jobs remain filtered and detail budgets remain bounded.

**207-P0-3 · Avature discards later valid locations.** [career_sites.py 207–232](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/career_sites.py#L207-L232).

- One search link leads to a detail with `field("Location", "Boston, MA") + field("Location", "Toronto, ON") + field("", "You write SQL.")`. Both pages are read. The result is empty. Reverse the two fields and one job survives with Toronto only. Repeating Location(s) gives the same loss. The first value wins in facts.setdefault.
- Collect distinct values for all applicable location fields, preserving separate addresses. Both orders must yield one job with both cities. Keep the existing one-field list and split-address fixtures green.

**207-P0-4 · Preflight does not cover a second host discovered during a board read.** [ats.py 190–220](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L190-L220), 462–478 and 688–707. Also review redirect handling at 147–151 for the same contract.

- In the offline Net fixture, give an employer's JSON-LD list one link to a public job on its separate listings host. Both mock hosts declare that detail off limits. The same-host control returns zero rows. The two-host fixture reads the list host's rules, list, then the detail, returning one row without consulting the second host's rules. No real site was contacted.
- Check applicable rules for each destination before requesting content during a covered crawl. Verify the sequence using fixture request logs for same-host, second-host and redirected destinations. A refused destination gets zero content requests. Keep the documented public API exceptions and record refusals separately from genuine empty results.

### AJ-207 P1 findings

| ID and location | Reproduction and observation | Acceptance |
|---|---|---|
| 207-P1-1 Eightfold detail loss. [career_sites.py 235–256](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/career_sites.py#L235-L256), ats.py 491–497, bronze.py 94–117 | Three positions with IDs 1, 2, 3. First and last details valid, second returns 404. Board result is error, count -1, zero raw jobs. The last detail is never read. In a separate pair with first detail `{"data":{}}` and a valid second detail, max_jobs=1 gives ok, raw 1, final 0. Raising the cap to 2 gives one final job. | Skip confirmed 404/410 disappearances individually. Validate required job content before counting toward the limit. Keep valid siblings, signal incomplete results and preserve refusal handling. |
| 207-P1-2 SuccessFactors California mislabelled. [career_sites.py 49–52, 63–71, 122](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/career_sites.py#L49-L71) | Replace both title suffix and g:location in FEED with `San Diego, CA, 92101`. Output is San Diego, Canada, 92101 and survives the Canada search. San Francisco, CA also becomes Canada. Explicit CA, US, 92101 is correctly excluded. | Distinguish region from country using structured address fields, ZIP/postal context and explicit country. Preserve ambiguous text. Keep Regina, SK, CA as Canada and California controls outside the Canada filter. |
| 207-P1-3 Unrecognized responses appear as empty boards. career_sites.py 56–86, 145–161, 168–193, 236–245 and ats.py 922–928 | SuccessFactors sitemap or Avature search returns a plain HTML waiting page. Phenom returns phApp.ddo with siteConfig alone. Eightfold returns a JSON error object without data. All four show empty, count 0. A valid SAP link with only a JSON-LD JobPosting is also silently lost, while the matching microdata page returns one. | Require a recognized response or explicit zero-results evidence. Mark unknown layouts, incomplete results and temporary failures. Stop on a refusal. For a supported structured job page, read it or clearly flag the unsupported format. Preserve true empty fixtures. |
| 207-P1-4 Cancellation does not reach workers before dispatch. [ats.py 873–902](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L873-L902), cancel.py 17–44 | Bind an already-set cancellation event on the caller. Give Greenhouse and Lever one board each, using Http with a fake opener. One worker made zero sends. Twelve workers made two sends before cancellation in three runs. Each worker binds a fresh, initially clear stop event. | Check before submitting and share caller cancellation with workers and retries. A pre-cancelled call must issue zero requests. During cancellation preserve finished batches, stop pending work and leave no board threads. |
| 207-P1-5 Timing and shared preflight. [ats.py 167–207](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/ats.py#L167-L207), 228–244, robots.py 40–43 | Fake clock with accepted Crawl-delay 45 and a 429 asking for 20 seconds shows sends at 0, 45, 75. The interval falls to 30. Three 429 responses with Retry-After 120 on one wd1 host give sends at 0, 120, 240, then a sibling at 260. Two simultaneous Phenom regions on one host both request robots.txt when their first lookup overlaps. | Never shorten an accepted delay during backoff. Carry the final applicable wait to the shared group. The two examples must wait until at least 90 and 360 respectively. Synchronize overlapping rules lookups by destination. Test success, failure and cancellation with a fake clock. |
| 207-P1-6 Full approved import no longer replicates the shipped list. [directory.py 209–254](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/directory.py#L209-L254), docs/handoff.md 10, 110–114 and 141–146 | The source still labels the new 26 as other. Running the handoff's approved-list operation with all 410 gives 26 differences and ready=False, even over the current file. An empty candidate reaches only 384. See the successful control below. | Supply a versioned mapping for all 26 or correct the upstream source. Rebuild from independent inputs with exact equality, zero approval differences, ready=True and zero changes on a repeat. Keep the approval check strict. |
| 207-P1-7 Eightfold domain inference drops a board. ats.py 386–405, 800–813 | Two fictional boards at careers.alpha.co.uk and careers.beta.co.uk without explicit board names both get `eightfold:co.uk`. BoardRegistry keeps one with no problem. Explicit alpha.co.uk and beta.co.uk retain both. The two shipped .com boards are unaffected. | Require explicit tenant domains when inference is uncertain or validate against reliable domain information. Report conflicting identities. Two independent companies must never collapse silently. |

### AJ-207 P2 findings

1. **Document conservative root checks.** ats.py 471–478 and career_sites.py 56–58. In the local SAP fixture a site permits the sitemap and its job pages but restricts its root. Robots.allows for the sitemap is true, yet Fetcher returns RobotsRefused after only the rules request. This is a conservative coverage limit. State whether root approval is an additional product requirement and report which scope was refused. Keep every actual restriction enforced.
2. **Separate elapsed time, reachability and clean success.** [handoff 147–154](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/docs/handoff.md#L147-L154), ats.py 835–858 and tests/test_career_sites.py 397–401. The author's 353-second run had 332 successes, three Workable rate-limit errors and 75 unreachable boards. Eight Workable boards passed on a separate 360-second retry after pacing changed. The default estimator prints five minutes on the shipped mix. The thousand-board test repeats entries and checks the estimator. Label these as separate runs or estimates. Report one same-revision timed run with counts before claiming a repeatable final duration.

### Directory and implementation handoff

- The [shipped JSON](https://github.com/NotMyFault8/AccurateJob/blob/d17607e/src/accuratejob/companies.json) contains 410 distinct company names and board keys, 140 large, 117 medium, 153 small. The change from 393 is minus nine SmartRecruiters plus 26 (24 large, two medium). New readers account for 16 SAP SuccessFactors, five Phenom, three Avature and two Eightfold. Remaining platforms are Workday 124, Greenhouse 109, Ashby 81, Lever 41, BambooHR 21 and Workable 8. Both languages of all four public documents and the reviewed PR body agree. The target is 590 additional imported companies.
- Use [d4f9d36 CSV](https://github.com/NotMyFault8/AccurateJob/blob/d4f9d36/company-directory.csv) and directory.read_rows. All 410 names occur in the 619 unique source names. **235 source rows rejected by the importer include 26 manually represented names. 209 source companies are actually absent.** Do not report 235 missing companies.
- For the control only, append the 26 entries where ats is in ats.SITES to the CSV rows in memory. In a temporary empty target, directory.merge with approved=directory.load() then produced exactly the shipped list, zero differences and zero additions on a second dry run. This control depends on the output file. The independent source mapping remains missing.
- Suggested order for Claude: first add failing offline fixtures for P0, then repair per-job validation, timing, cancellation and approved-list reproduction. Rerun the full suite, the old AJ-200 controls and the CI/app workflows on one new SHA. No public crawling is needed for the listed reproductions.

**Review summary.** AJ-207 publishes the AJ-200 record, verifies the actual 410-company snapshot and documents losses that green tests missed when jobs finish out of order, locations repeat or rules differ by destination. The evidence distinguishes offline reproductions from the author's live observations. No changes to PR #3 code, scoring or release state. G13 remains deferred.
