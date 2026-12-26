# AJ-227 · Independent review of PR #3 at 9057a94

[简体中文](aj227-spec.zh-CN.md) · [PR #3](https://github.com/NotMyFault8/AccurateJob/pull/3) · [AJ-200 and AJ-207](https://github.com/NotMyFault8/AccurateJob/blob/c892cc9/docs/aj200-spec.md) · [AJ-212](https://github.com/NotMyFault8/AccurateJob/blob/ebd9b64/docs/aj212-spec.md) · [66 comparison cases](AJ-227-filters.csv)

**Return for fixes. Hold merge and release.** Four optional qualifications that survived at 36ec062 now remove the job. Five unsupported claims reach all three letter formats and rewritten answers. Two location decisions can hide Canadian jobs before scoring. The directory rebuild passes. Its 1,502 entries and the author's 1,418 boards read measure different things.

## Evidence and scope

- Fetched `refs/pull/3/head` and checked GitHub metadata against `9057a94864a02dd1733ddb94d7aed8949c4e8bf4`. [36ec062 to head](https://github.com/NotMyFault8/AccurateJob/compare/36ec062...9057a94) changes 32 files. After [fd118d0](https://github.com/NotMyFault8/AccurateJob/commit/fd118d0755da8b5cac68171bdc95ff401b35bab8) the only changes were to the two changelogs and the handoff. File numbers below use this head and paths under `src/accuratejob` unless qualified.
- Isolated checkout, macOS, Python 3.12.16, snapshot `src:tests` first on PYTHONPATH. After allowing loopback and adding test dependencies, `python -m pytest -q -rs` gave **3,840 passed, 3 optional DSPy skips** (tuning ×2, voice ×1). Ruff and `git diff --check dc76946..HEAD` passed. [Handoff filter command](handoff.md#L120) 1,230 passed. AJ-207 sites, career sites, directory and download page together 285 passed. These counts overlap.
- Targeted tests in that run include AJ-200 filters 147, facts 23, app 53, AJ-207 sites 104 and AJ-212 158. I independently compared both historical CSVs with the embedded inputs, including line breaks, and replayed them. AJ-200 keep/note/drop = 35/32/14, AJ-212 = 9/20/8. All 118 decisions match the repair tests. **Closed** below means the specified behavior held in this review. **Partial** means the original case passed but a related acceptance condition still fails. The AJ-212 repetitions share AJ-200 IDs.
- At 9057a94 both [Ubuntu and macOS tests](https://github.com/NotMyFault8/AccurateJob/actions/runs/51866745106) and the [macOS app](https://github.com/NotMyFault8/AccurateJob/actions/runs/51866745103) succeeded. At fd118d0 [tests](https://github.com/NotMyFault8/AccurateJob/actions/runs/51864209134) passed, the [app job](https://github.com/NotMyFault8/AccurateJob/actions/runs/51864209131) was cancelled with no steps reported.

**By original ID**, AJ-200 has 4 closed and 8 partial out of 12. AJ-207 has 7 closed and 6 partial out of 13. Of the ten AJ-212 follow-ups, P1-4 and P2-2 now close and eight remain partial. Of its two additions, A is partial and B closed. The totals exclude new findings.

## P0 · Jobs lost and unsupported claims delivered

### AJ-200 and AJ-212 filter checks

Use `tests/test_eligibility.py:17–23`, a Toronto analyst, Canadian citizen, BSc, three-year ceiling. Compare `look(s)[1]` and `experience(s)` (required, uncertain) with [the CSV](AJ-227-filters.csv). A literal backslash-n represents a line break. Keep is silent, note asks for review, drop hides the job. The 66 deliberately selected cases contain **13 wrong drops** (four new) and **six missed hard limits** (one new). They do not estimate production rates.

| ID and status | Passing historical evidence | Counterexample at head and acceptance |
|---|---|---|
| P0-1 partial · filters.py 167–206, 483–487 | AJ-200 54, 60, 79 and AJ-212 1–5 separate records, pay and experience. | #3 “You must analyze 10 years of customer data and demonstrate two years of experience.” drops at 10. Digit 2 in #2 gives note (2, None). Bound the lookahead at written numbers too. Exclude #10's salary premium, retain hard analysis experience. |
| P0-2 partial · 315–374, 515–525 | AJ-200 49–51, 53, 67, 81 and AJ-212 6–12 include omitted years and a degree-only waiver. New #20–21 work across lines. | #16 “Minimum 6 years of experience. We waive this requirement for degree holders.” drops at 6, as do #17–18. Resolve the active waiver and “exempt” back to the requirement, expect note (None, 6). Keep AJ-212 12 as drop. |
| P0-3 partial · 329–348, 470–485, 499–526 | AJ-200 8, 25, 31 and AJ-212 13–22 now consider all levels, including zero. | #27 “Analyst I: 1–2 yrs. Analyst II: 6+ years of experience required.” drops (6, None). The ambiguous dot before the capitalized second label loses level I. Match #28 with “years”, note (1, 6). Two senior minima stay binding. |
| P0-4 partial · 208–264, 492–498 | AJ-200 16, 19, 63 and AJ-212 23–28 pass. | #32 “5+ years of experience (preferred, but not required for consideration).” and #35 drop at 5. Scope the negation to the experience phrase. Keep the banking-only preference and “not optional” controls binding. |
| **P0 regression linked to P1-2** · 222–251 | #65–66 correctly drop. | #59, 60, 62, 63 changed **keep → drop (5, None)**. In #62 “At least 5 years of experience with SQL is preferred but not required.” splitting at “with” makes SQL an independent wish and “at least” binding. Keep the whole qualified phrase optional. Preserve the separate mandatory clause in #66. |
| AJ-212-A partial · 143–165, 524 | AJ-212 29–30 and #38–40 recognize an explicit inclusion. | #41 “Minimum 6 years of experience. We welcome new graduates to our internship program. This role is part of that program.” drops at 6. Link the adjacent explicit inclusion and ask. Exclusion in #45 must still drop. |
| AJ-212-B **closed for Workday** · ats.py 506–514, 730–740 | tests/test_aj212.py, odd field and unreadable job tests. | With two postings, string, list, mixed, empty or null hiring organization, two retained in three requests. Preserve other records when one detail is unreadable. See the separate Eightfold list defect below. |

### AJ-200 P0-5 / AJ-212 · Partial, G15 remains open

The weather presentation and reports-for-product examples, AJ-212's four combinations, irregular “read” and the two genuine actions pass their controls in [AJ-200 facts](../tests/test_aj200_facts.py#L15-L65) and [AJ-212](../tests/test_aj212.py#L124-L190). The fictional Northwind source records **800K+ readings**, weather tables, weekly KPI reports and a presentation of **churn** findings. These five claims also pass, on both snapshots with an agreeing checker.

| Model sentence | Unsupported change |
|---|---|
| I wrote weekly KPI reports on 800K+ sensors. | Devices counted instead of readings. |
| I joined 800K+ sensor readings weekly. | Report frequency becomes data volume per week. |
| I wrote SQL to join sensor reports with KPI tables. | Recombines nouns and modifiers. |
| I wrote SQL to join weather tables with KPI reports. | Output becomes an input. |
| I joined sensor readings with weather tables and presented my findings to the product team. | “my findings” attributes the presentation to the join. |

**Reproduce** in a new temporary folder per sentence and checker. Use [letter, answer, OWN, TRUE](../tests/test_invented_experience.py#L15-L54) and the helpers in tests/test_aj212.py.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from test_aj212 import CHECKERS, checked_by
from test_invented_experience import letter, answer, JOB, OWN, TRUE
from test_aj200_facts import delivered, ApplicationPackage, FilterResult, MatchReport, write_package

def reproduce(s):
    for kind in CHECKERS:
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            out = letter(p, s, llm=checked_by(kind, s))
            assert all(s in text and TRUE in text for text in delivered(p, out))
    with TemporaryDirectory() as tmp:
        a = answer(Path(tmp), OWN.replace(OWN.split(". ")[0] + ".", s))
        pkg = ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[a])
        folder = write_package(pkg, Path(tmp) / "qa")
        assert s in " ".join((folder / "answers.md").read_text().split())

reproduce("I wrote weekly KPI reports on 800K+ sensors.")
```

These assertions describe the defect. At head all **15/15** letter cases reached Markdown, joined DOCX paragraphs and PDF text with the true control intact. Each got exact/PASS. Agreement and explicit unsupported both gave VERIFIED_DRAFT, complete. No answer gave EXTRACTIVE, incomplete, with the invented clause still present. All five answers reached answers.md as VERIFIED_DRAFT with the agreeing fake. At 36ec062 use `letter(p, s)` and the AJ-200 helpers. These are inherited failures under controlled inputs. No live model or submission was involved.

[relations.py 109–130, 175–177](../src/accuratejob/checks/relations.py#L109-L130) accepts a subset of counted words and removes trailing frequency. [grounding.py 137–150, 325–373](../src/accuratejob/checks/grounding.py#L325-L373) can treat reordered words as exact and misses the possessive reference. [sentence_verifier.py 128–155](../src/accuratejob/checks/sentence_verifier.py#L128-L155) leaves a prior PASS intact. finalize.py 37–40 then permits delivery. Require support for the counted noun, time basis, input/output roles and antecedent. Remove unsupported clauses, recheck dependencies or restore the original answer. Reverse the five negative checks for all checker modes, keep TRUE, the valid two-action sentence and the user's original. Rerun G16 and G20 through the actual files.

### AJ-207 P0 · Collection

Use [test_aj207_sites.py](../tests/test_aj207_sites.py) helpers with default PLACES, fake transport and a temporary BronzeRun. The left numbers below are AJ-207 IDs.

| ID | Evidence, result and acceptance |
|---|---|
| P0-1 closed · ats.py 981–1099 | Tests 36–72, one late success and eight errors at 1/3/12 workers in varied order. Nine ordered saves, one job, real outage stops early, no worker left. |
| P0-2 **partial** · career_sites.py 78–84, 189–204 | Tests 74–109 pass for vague locations, distant remote and the cap. New `phenom("Calgary", ld([("Calgary","AB","Canada")]))` requests both pages but returns zero. Without filtering only “Calgary” survives. The city match discards the richer address. Keep Canada and return one, as with “Multiple Locations”. |
| P0-3 closed · career_sites.py 266–298 | Tests 113–129 retain both Toronto and Boston in either order, repeated labels and split addresses. |
| P0-4 closed within documented scope · ats.py 150–168, 215–246, 530–557 | Tests 138–207 cover cross-host links, redirects, refusal vs empty and public API exceptions. Refused target bodies receive zero requests. |
| **New P0 · Greenhouse** · ats.py 602–618, 909–915 | With FakeHttp return one Data Analyst, id 1, valid absolute_url, SQL content, location.name “Multiple Locations”, offices named “Boston, MA” and “Toronto, ON, Canada”. Feed Fetcher and saved with PLACES. Result empty, raw/final 0/0. Only clearing location.name yields ok 1/1. `loc or offices` discards real offices. Combine trusted locations, retain Toronto in both orders, drop Boston-only. |

## P1 · Hard requirements, saved state and collection quality

| AJ-200 / AJ-212 | Evidence and next acceptance |
|---|---|
| P1-1 partial · filters.py 143–165 | AJ-200 33, 35, 72 and AJ-212 31–32 drop correctly. #42–44 still relax a minimum for mailing lists and similar invitations. #45 changes drop → note with “excluding this opening”. Require positive evidence about this job and retain all four hard limits. |
| P1-2 partial · filters.py 222–264 | AJ-200 36, 70–71 and AJ-212 33–37 pass. #52–53 “Required: 5 years of experience and preferably a degree.” or “… and an extra bonus for SQL.” silently keep. Both must drop, without reintroducing #62. |
| P1-3 closed · ui/api.py 215–237 | test_aj200_app.py 21–34, auto, broken style YAML, POST cloud-model/use OpenAI → 400, unchanged bytes, no new backup, still Anthropic. Correct the style, retry → 200, OpenAI, one backup. |
| P1-4 closed for reported inputs · config.py 162–200 | App with probe disabled. Nested strings in mapping slots and [] or {} as cloud backend rejected before write. Additional loopback POST /api/config with backend [] gave 400, no diff or backup. qwen3, local qwen3:8b and null backend saved once each and returned 200 from overview, system, architecture, cloud-model, local-model and ats. |
| P1-5 partial · employer.py 53–106, ats.py 530–532, 621–637 | Original Beckman match, conflicting names and equal-opportunity controls pass. In test_aj200_app.workday use “Cytiva Sweden AB” and “At Beckman Coulter Diagnostics we analyze data. We are part of Danaher.” Danaher chosen without employer_unsure. Recognition depends on punctuation and the owner mention. Also [Wattpad's board](https://jobs.lever.co/wattpad/) lists [WEBTOON roles](https://jobs.lever.co/wattpad/0757df26-6e2a-4669-b295-c60021eb5f2c). With a simulated Lever wattpad posting, text “Data Analyst”, Toronto, descriptionPlain “At WEBTOON, you analyze data with SQL.”, letter_for writes “role at Wattpad” without employer warning. Ask on conflict or use a neutral opening, retain the owner and one fetch per board/detail. |

| AJ-207 | Evidence and next acceptance |
|---|---|
| P1-1 partial · career_sites.py 301–332 | Tests 214–268 preserve two valid details around 404 and skip missing text before the cap. In `eightfold({1:GOOD,2:GOOD,3:GOOD})` replace positions[1] in the search response with {}. saved returns −1/error, no raw or final jobs, one call. Validate each list ID and keep 1 and 3 as partial. |
| P1-2 partial · career_sites.py 54–68, ats.py 909–915 | Tests 272–298 fix San Diego and preserve Regina. Replace both FEED locations as at test line 285 with “Ontario, CA, 91761”. Raw spelling survives but default “ontario” admits California. “Los Angeles, Los Angeles County, CA” becomes Canada. Use the full address and ZIP, prevent both Canadian matches. |
| P1-3 partial · career_sites.py 174–218 | Tests 300–339 reject four unknown responses, preserve real zero and SAP JSON-LD. Phenom `results([{"title":"Data Analyst","location":"Toronto","jobId":"XYZ"}],1)` has no jobSeqNo. One search, silent empty. A positive total without usable IDs must report unreadable or partial. |
| P1-4 closed · ats.py 998–1036 | Tests 344–377, pre-cancel sends zero, mid-run retains completed work, stops dispatch and leaves no boards threads. |
| P1-5 partial · ats.py 189–236, 274–284 | Tests 381–446 cover delay 45, last Retry-After 120 through second 360, shared robots lookup and cancellation. With Transport and Clock, first Greenhouse response 429, Retry-After 600, then {}. Log says 600, actual requests at 0 and 300. Respect the full hold or defer the board and report it. |
| P1-6 closed · directory.py 215–264 | Tests 449–468 and the independent two-source rebuild below. Removing a required source row fails approval. |
| P1-7 closed · ats.py Board.from_cfg, 918–936 | Tests 471–489 reject ambiguous co.uk inference, retain two explicit tenants and report same-source conflicts. |

### Additional P1 findings in the 1,502-board import

1. **Ambiguous names and excluded boards can re-enter.** directory.py 39, 95, 179–212, 233–242. On an absent temporary path use `directory.merge([row], path, dry_run=True)` with verified, small, careers_url `https://boards.greenhouse.io/super`. Plain Super.com is rejected. “Super.com（加拿大）” adds one, ready true. So does “Solace（加拿大软件）” on ashby:solace. Raw names are checked before the stripped name is used for approval. Require explicit evidence for the permitted identity, preserve the intended health-care Solace. A fictional Example on `https://jobs.smartrecruiters.com/Example` also adds one. Nine pairs in _CLOSED do not enforce [D8](handoff.md#L97) for new directory entries. Exclude that platform in directory imports while preserving the documented separate user-setting policy. No such board ships today.
2. **The summary can omit all 84 failures.** discovery.py 82–103, pipeline.py 103–129, ui/static/app.js 220. Construct `reg = BoardRegistry([], directory.load())` and call `_unread(reg, {k: -1 if i < n else 0 for i,k in enumerate(reg.boards)})`. At 75, 84 and 150 it returns []; 151 shows the count. Individual errors remain in logs and batch coverage. Always show failed/total for nonzero failures, distinguish partial and empty, reserve the 10% threshold for emphasis. [CHANGELOG 74](../CHANGELOG.md#L74) promises a count every run.

## Directory reconciliation and P2 evidence

- Export [0b4c90a](https://github.com/NotMyFault8/AccurateJob/blob/0b4c90a/company-directory.csv) via `git show 0b4c90a:company-directory.csv`. Concatenate directory.read_rows on that CSV and [directory-sites.csv](directory-sites.csv). Merge to an absent file with `approved=directory.load()`. Candidate rows came only from the CSVs. 1,710 + 26 − 234 = **1,502**. Ready true, zero differences, byte-identical to companies.json (SHA-256 `5ac5139244a43c652339e1d86f9f53445b104cf42287ef83599850238368a4fb`). Dry runs on both rebuilt and shipped files add zero. BoardRegistry gives 1,502 keys and zero problems. All 409 entries from b8c90e8 remain identical. +46/+372/+675 gives **186 large, 489 medium, 827 small**. Size is upstream's estimate.
- 711 Greenhouse, 402 Ashby, 178 Lever, 125 Workday, 39 Workable, 21 BambooHR, 16 SuccessFactors, 5 Phenom, 3 Avature, 2 Eightfold. 1,496 case-folded names. Disco, Extend, Flex, Nooks, Orchard and Radar each have distinct Ashby and Greenhouse keys. Compare [Nooks on Greenhouse](https://job-boards.greenhouse.io/nooks) and [Nooks sales on Ashby](https://jobs.ashbyhq.com/nooks/31d0c938-c681-4d2d-89a2-90fc946ed8f9/). Counts establish separate boards, without certifying every legal employer.
- 1,480 direct rows lose Super.com, dbt Labs/Fivetran and Beckman Coulter/Danaher duplicates, and mixed Tim Hortons/RBI. The other 230 source rows comprise two pending (MEC, Bolt) and 228 marked “其他”. Of the latter, 15 carry robots notes (nine SmartRecruiters, six Workday including eBay), 26 are restored by the supplement and 187 remain unsupported. So **208 companies absent**, 234 rejected input rows. The importer reports all 228 as unsupported. The robots split comes from upstream annotations. Zero source or shipped links classified as job sites. Zocks and Trellis use US Lever. The historical 58 Workday and 17 BambooHR names at handoff 370–371 match after expanding Ontario Teachers’ and Memorial Sloan Kettering. This verifies membership only.
- **P2 · Measurement provenance and wording.** [Handoff 136–158](handoff.md#L136-L158) and both [English](../CHANGELOG.md#L72-L75) and [Chinese](../CHANGELOG.zh-CN.md#L72-L75) known limits reconcile. One author run, 3,358 s (56 min), 2,616 requests, 1,418/1,502 (94.4%), 84 missed = 58 + 17 network-blocked, seven Workable 429 and two oversized Greenhouse lists (Anduril Industries, SpaceX). “Read” can include empty or partial results. No per-board trace was committed to independently verify duration, response sizes or those statuses. I did not repeat the live sweep. At ats.py 253–287 a synthetic JSON string over 30,000,000 bytes gave JSONDecodeError after truncation. Report oversize explicitly. Keep an anonymized same-version aggregate with configuration, statuses, retry times and byte counts, including prior load (~1,300 Greenhouse calls before the run).
- **AJ-207 P2-2 partial.** Defaults config/settings.yaml 11–13 give 12 workers and 1.5 s. _minutes returns 24, not an observed time. With fake 429, 429, success, success and Retry-After 20, calls at 0/20/60/66 confirm 6 s spacing. test_career_sites.py 403–413 confirms three holds together raise 1.5 to 3 only once, a later one to 6. _lane at ats.py 963–969 serializes Greenhouse in ordinary crawl. The direct hold test cannot establish simultaneous Greenhouse requests in that run. Correct handoff 99's 5–10 minutes, reconcile 152's 601 checked vs **602 added** (109 → 711), qualify CHANGELOG 20's “read out of the box” and 35's categorical fact guarantee. Keep the old 410-board and separate Workable timings distinct.
- **AJ-207 P2-1 closed.** Root refusal documented in CHANGELOG 73, tested at test_aj207_sites.py 492–496 even when children are allowed. **AJ-200 P2-1 closed.** test_ending 70 and test_app_ends 2 pass, including retention for retry and removal after exit. **AJ-200/AJ-212 P2-2 closed.** Handoff 36, 62, 78, 235, 506–513 points to the actual AJ-097 receipt and labels AJ-126 as historical. Prior CI is scoped to its SHA.

## Release gates and self-summary for Iris and Claude

| Gate | Evidence and boundary |
|---|---|
| Download and privacy | README 99, CHANGELOG 20, release-notes 7, download 36 in both languages and PR body agree on 1502. test_download_page 11 and test_docs 15 pass. Both pages' actual Mac commands accepted a matching test zip and failed after mutation. Static assets only, both queue screenshots show Alex Demo, six JPEGs had no EXIF or comment. scripts/build_app.py 124–129 lists example/demo files. No tracked personal YAML, .env or output in this snapshot. No published zip or SHA256SUMS verified. Require the final pair and manual downloaded-app first open and quit before release. |
| Personal data | test_privacy 18, settings_files 322, reused_letters 141, signature 29, no_cloud 87, local_only 24 and release_gate 19 pass with fictional markers and fake services. No unexpected disclosure observed there. The selected cloud service can receive writing inputs including names in the user's own prose. README 124, 166, 287 explains exceptions. Real cloud verification G13 remains deferred. |
| Models and sources | model_profiles.py 61–88 and test_model_default 22 confirm built-in offline removed, legacy maps to local, custom offline stays local. Style statistics still have --offline. README 132–162 gives Ollama and qwen3:8b, local alternatives without quality assurance. Download 73–75 and notes 34 state recommendation, choice and own Claude/OpenAI API key, subscriptions excluded. **P2** add Ollama and the exact tag on those short pages for standalone clarity. test_job_sites 32, off_switches 16 and where_links_lead 78 pass, including zero LinkedIn/Indeed requests on direct links and redirects, old settings and replay. |

**Self-summary.** I compared two revisions, rebuilt the directory independently, followed claims to files and tested status reporting with controlled failures. First pin #62, the five delivered claims and both Canadian location losses, then cover the P1 cases. Repeat the historical and new cases, full suite and all three CI jobs on the repaired commit. Keep handoff until its final removal gate. No real model, personal application, G13 key, scoring change, merge, tag or release. B1 remains undecided (31 baseline tests passed). Only review documents and case data belong to this branch.
