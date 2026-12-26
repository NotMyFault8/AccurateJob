# AJ-235 · Independent review of AJ-228 on PR #3

[简体中文](aj235-spec.zh-CN.md) · [AJ-227 checklist](https://github.com/NotMyFault8/AccurateJob/blob/2b85bf7/docs/aj227-spec.md) · [94 filter replays](AJ-235-filters.csv) · [Reviewed diff](https://github.com/NotMyFault8/AccurateJob/compare/9057a94...71de2e4)

**Return for fixes. Hold merge and release.** AJ-228 passes all 66 historical filter decisions and blocks all five reported inventions. Three P0 problems remain. The revision hides eligible jobs, accepts an unsupported link between two pieces of experience, and can erase an explicit Canadian location. Six other unsupported sentences still reach every tested format.

**中文摘要**　建议退回修复。原 66 条过滤判断和 5 条虚构经历样例全部通过。另测发现本次改动新增 6 条误淘汰、5 条硬门槛被放宽、1 条虚构关联进入四种文件，且 Greenhouse 会丢掉明确的加拿大地点。另有 6 条旧版也放过的虚构表述。203 项新增回归测试全部通过，旧版失败 92 项。G13 继续搁置，B1 未改。

## What was measured

Fetched origin first. Both `FETCH_HEAD` from `refs/pull/3/head` and an independent `git ls-remote origin refs/pull/3/head` gave `71de2e4df93fa62e45698ce47f31db698631cfb1` before review. Its sole parent is `9057a94864a02dd1733ddb94d7aed8949c4e8bf4`. AJ-227 is `2b85bf7` on `origin/codex/aj227-spec`. Line references below are at the reviewed head, under `src/accuratejob` unless specified. “Closed” means the stated case passed. “Partial” means a related case still fails.

Isolated worktrees, macOS, Python 3.12.16, temporary test dependencies including ReportLab 4.5.1 and pypdf 7.4.2, loopback allowed. Full head `python -m pytest -q -rs` gave **4,044 passed, 3 optional DSPy skips** (tuning ×2, voice ×1). Ruff 0.17.8 and `git diff --check 9057a94 71de2e4` passed. GitHub reported a successful [Ubuntu job](https://github.com/NotMyFault8/AccurateJob/actions/runs/51877382114/job/160425100203) and [macOS app build](https://github.com/NotMyFault8/AccurateJob/actions/runs/51877382198). The latest [macOS test job](https://github.com/NotMyFault8/AccurateJob/actions/runs/51877382114/job/160425097954) was cancelled. The local macOS pass does not establish a successful hosted run.

## P0 · Eligible jobs disappear

I compared the embedded 66 pairs with [AJ-227's CSV](https://github.com/NotMyFault8/AccurateJob/blob/2b85bf7/docs/AJ-227-filters.csv), decoding literal `\n`. Text and allowed outcomes match exactly. I reproduced **all 66 old decisions and year pairs**. At head there are 23 keep, 29 note, 14 drop. All 13 wrong drops and six missed hard limits are repaired on those inputs. Five further changes (#54–58, note → keep) are allowed.

Use the [CSV](AJ-235-filters.csv) in either checkout with `PYTHONPATH=src:tests`. For each row set `s = row["text"].replace("\\n", "\n")`. Compare `test_eligibility.look(s)[1]` and `test_eligibility.experience(s)` with the decision and (required, uncertain) columns. This is the Toronto analyst fixture with Canadian citizenship, BSc and a three-year limit. A drop removes the job before ranking. A note preserves it for review. The 28 additional cases are selected counterexamples and controls, with **six new and eight inherited wrong drops**, five newly relaxed hard limits and nine passing controls. These counts do not estimate prevalence.

| AJ-227 item · all partial | Closure evidence at head | Remaining example and expected result |
|---|---|---|
| P0-1 · records and compensation | #3 now note (2, None), #10 keep. F24 handles “two to three”. | F12 “You must analyze 10 years of customer data and demonstrate a year of experience.” drops at 10. F13–14 drop at 5 for higher starting salary or a signing bonus. Keep or flag. Bound the data phrase at “a year” and distinguish a payment condition from a hiring condition (filters.py 176–187, 509–514). |
| P0-2 · waiver | #16–18 note (None, 6). #20–21 and F23 note (2, 6). | F9–10 “Minimum 6 years of experience. A degree waives this requirement.” drops at 6. Link the waiver to the minimum and note. Keep separate fee and degree waivers binding on experience (F27–28). |
| P0-3 · levels | #27, F21–22 note (1, 6). | F11 “Analyst I: 1–2 yrs. Analyst II must have 6+ years of experience.” drops at 6. `one_requirement` line 355 recognizes “requires” but misses “must have”. Expect note (1, 6). |
| P0-4 · parenthesis | #32 and #35 keep. | F8 “5 years of experience (preferred but not required for applicants with a degree).” drops at 5 despite BSc. Keep or note. |
| P0 regression / P1-2 · scope | #59, 60, 62, 63 keep. #52–53, 65–66 and F25–26 drop. | **New F1–4**. F2 “5 years of experience and ideally a degree are preferred but not required.” keep → drop (5, None). F7 “… with SQL and Python would be a plus” still drops. `_wish_beside` lines 232–261 splits at “and ideally” before considering the shared predicate. Preserve optional or ambiguous years. Keep a separate mandatory clause binding. |
| AJ-212-A / P1-1 · graduates | #41 note (None, 6), #42–45 drop. | **New F5–6**. “Minimum 6 years of experience. We welcome new graduates to apply via our careers page.” note → drop (6, None). “via our website” still notes (F20). Distinguish applying through a channel from joining a list (lines 143–170). See F15–19 below for the opposite error. |

## P0 · Unsupported work reaches Markdown, Word, PDF and Q&A

The [Northwind fixture](../tests/test_invented_experience.py#L15-L54) joins 800K+ sensor readings with weather tables **for** weekly KPI reports. The presentation was about **churn**. I ran the [file replay](#file-replay) in both snapshots with agreement, explicit unsupported and no checker response. Each four-digit result indicates presence in `cover_letter.md`, extracted DOCX, extracted PDF and `answers.md`, in order. Each row was identical across the three modes.

| Case in replay · P0-5 / G15 partial | 9057a94 | 71de2e4 |
|---|---|---|
| 1 · counted sensors instead of readings | 1111 | 0000 |
| 2 · 800K+ each week | 1111 | 0000 |
| 3 · sensor reports and KPI tables | 1111 | 0000 |
| 4 · weather tables joined with KPI reports | 1111 | 0000 |
| 5 · join followed by “my findings” | 1111 | 0000 |
| **6 · regression**. Source “Presented my churn findings …” becomes “I joined sensor readings with weather tables and presented the findings to the product team.” | 0000 | **1111** |
| 7–9 · a comma makes the reports a third input | 1111 | **1111** |
| 10–11 · join readings “to KPI reports” or “using KPI reports” | 1111 | **1111** |
| 12 · “I wrote weekly SQL to join sensor readings with weather tables.” The source specifies the reporting cadence only. | 1111 | **1111** |

All 15 original letter trials kept TRUE and removed the invention from all three files. All 15 original Q&A trials restored the complete user answer before asking the checker. **All 21 additional trials per channel leaked.** Agreement and explicit rejection both delivered `VERIFIED_DRAFT`. With the checker missing, letters were `EXTRACTIVE` and answers `VERIFIED_DRAFT`, both incomplete. No real model was used.

- [grounding.py 342–356](../src/accuratejob/checks/grounding.py#L342-L356) now treats a possessive in the source as evidence for a definite reference in the draft. “My churn findings” does not tie the presentation to the join. Require the same subject matter across both actions. Preserve an explicit “presented churn findings”.
- [relations.py 170–220](../src/accuratejob/checks/relations.py#L170-L220) stops join inputs at commas, “to” and “using”. Skill words are exempt from some adjacency checks. Verify the complete input list, purpose and frequency. [grounding.py 315–338](../src/accuratejob/checks/grounding.py#L315-L338) can then assign `exact` on word overlap. [sentence_verifier.py 128–155](../src/accuratejob/checks/sentence_verifier.py#L128-L155) records disagreement without revoking that PASS. Require 0000 for cases 1–12, TRUE intact and the user's answer restored. Keep the two-action and reordered-input controls.
- **P1 · new loss of valid facts.** Replace only `PROFILE["experience"][0]["bullets"][1]` in the letter fixture. “Built a dashboard to track sales.” → “I built a sales dashboard.”, “Built a report to track churn.” → “I built a churn report.” and “Analyzed weekly reports on customer churn.” → “I analyzed weekly churn reports.” each went from present to absent across all three files and all three modes. `holds(claim, [source])` changed true → false and `mismatch` returns `object`. Preserve supported purpose and topic paraphrases without allowing cases 7–11. The handoff's “I wrote SQL for KPI reports every week” already failed both snapshots.

## P0 · Canadian postings vanish before scoring

- **Greenhouse partial, new regression** ([ats.py 634–647](../src/accuratejob/ats.py#L634-L647)). Use [the test job](../tests/test_aj227.py#L188-L203) with `FakeHttp`, `Fetcher(..., title_ok=lambda t: True, locations_any=PLACES)` and `test_aj207_sites.saved` on a one-board Acme registry. “Multiple Locations” plus Boston and Toronto now returns ok, raw/final 1/1 in either order. Boston alone stays empty. Change only `location.name` to `Canada - Multiple Locations` and offices to `[{"name":"HQ"}]`. Old ok 1/1 → head empty 0/0. Also reproduced with `Toronto, ON (Multiple Locations)` and Boston, and `Remote - Multiple Locations` and HQ. `_VAGUE.search` replaces the whole label. Keep its explicit place or remote status when adding office evidence. An unqualified Boston job must still stay out.
- **AJ-207 P0-2 Phenom partial** ([career_sites.py 88–95](../src/accuratejob/career_sites.py#L88-L95)). `phenom("Calgary", ld([("Calgary","AB","Canada")]))` now returns the full Canadian address in two calls. Texas control excluded. With `"Calgary, AB"` or `"Calgary, Alberta"` both versions request both pages and return zero. A comma preserves the shorter listing and city equality discards the detail. Merge consistent city, province and country evidence. Expect one under default PLACES.

## P1 · Hard requirements, attribution and collection

| AJ-227 item | Evidence, remaining problem and acceptance |
|---|---|
| P1-1 and P0-2 · **new false relaxations** | F15–19 all drop (6, None) → note (None, 6). After “Minimum 6 years of experience.” try “We welcome new graduates to our internship program. This role is part of our finance department.” or “Employees are exempt from the dress code.” `_PART_OF_IT` matches “part of our” without checking the noun. `_another_way` treats an unrecognized exemption as an experience waiver (filters.py 156–166, 377–395). Require a link to this program or these years. Expect drop. |
| P1-5 employer · **partial** | [Test lines 263–276](../tests/test_aj227.py#L263-L276). Workday now keeps Danaher, flags Beckman Coulter Diagnostics / Cytiva Sweden AB in two calls. Lever keeps Wattpad and warns about WEBTOON in one call. Replace only `descriptionPlain` by “Join WEBTOON as a Data Analyst. You analyze data with SQL.” or “At WEBTOON, the Data Analyst will analyze data with SQL.” On both snapshots `letter_for` contains “role at Wattpad” with no employer warning. `_SPEAKER` requires At/About and certain pronouns (employer.py 78–98). Ask or use neutral wording when the employer is unconfirmed. |
| AJ-207 P1-1 Eightfold · **partial** | [Test lines 213–221](../tests/test_aj227.py#L213-L221) now keep IDs 1 and 3 as partial after a missing ID, three requests, raw/final 2/2. Instead set `positions[1]["locations"] = [None]` with valid ID. One search, error, 0/0. `_listed` receives None before per-item handling (career_sites.py 80–84, 326–338 and ats.py 595–617). Isolate the malformed item and retain both good jobs. A boolean ID also collides with 1 and yields ok instead of partial. |
| AJ-207 P1-3 Phenom · **closed for reported input** | A positive count and only `jobId="XYZ"` without `jobSeqNo` now raises Unreadable. Real zero stays empty. Check `_keep` and `_phenom_results` with tests 224–228 and test_aj207_sites.py 300–339. |
| AJ-207 P1-2 California · **default fixed, custom regression** | All nine [feed cases](../tests/test_aj227.py#L205-L209) pass. The Ontario ZIP and LA County cases stay out, Regina and London, Ontario stay in. But `ats.location_ok({"location":"Ontario, CA, 91761"}, ["Ontario, CA"])` changed true → false. `_CALIFORNIA.sub` removes the user's explicit target too (ats.py 938–950). Disambiguate broad Canadian matching while honoring an explicit California search. |
| AJ-207 P1-5 waiting · **closed within one client, partial across runs** | `test_aj207_sites.Clock` and `Transport`, first Greenhouse reply 429 with Retry-After 600, then {}. Actual calls 0/300 → 0/600. At 3600 a second call on the same Http also raises NotNow, one request total. Advance Clock by 1 and construct a fresh Http on it as discovery.collect does each run. Actual calls 0/1. Carry an unexpired hold across immediate restarts. A 601-second hold checked again at t=2 waits to t=601 in the same run despite “next run” wording. With `ats.time.time = lambda: c.now + .75` and `Thu, 01 Jan 1970 00:05:00 GMT`, retry at 299.75 wall time precedes 300. Round up (ats.py 186–196, 214–243, 299–310). |
| Directory 1 namesakes · **partial** | `directory.merge([test_aj227.row(name,url)], absent_path, dry_run=True)`. Super.com（加拿大） and Solace（加拿大软件） now give (added, ready) = (0, false). Solace（医疗导航） and Ritual（加密 AI） pass. **Super.com (Canada)** or **Super.com（加拿大）（软件）** on `https://boards.greenhouse.io/super` and **Solace (Canadian software)** on `https://jobs.ashbyhq.com/solace` give (1, true) on both snapshots. `_WHICH` strips just one qualifying suffix before exact lookup (directory.py 39, 95, 238). Require explicit identity for known ambiguous pairs across English and repeated qualifiers. Tested on a fresh path, separate from clashes with an existing entry. |
| Directory 1 SmartRecruiters · **closed** | Example at `https://jobs.smartrecruiters.com/Example` changed (1, true) → (0, false). Platform-wide directory guard, zero shipped entries, user-configured Example still registers (tests 287–295). |
| Directory 2 counts · **closed** | `_unread` on the shipped registry at 0 gives no notice. At 1/75/84/150/151/1502 failures it gives the correct numerator over 1502. Only 151 and 1502 get emphasis. I also ran `pipeline.run(offline=True, tailor=False)` with demo settings, temporary output/DB, directory enabled, one worker and fake Fetcher.fetch. First 84 raise ValueError, next returns a valid Toronto row in Found with one missed error, remaining 1417 empty. Manifest notices and `discovery_notice` both report 84/1502 and separately name one partial (AppFolio). Old version omitted both. These statuses are simulated. |

**Other prior closures held in the suite.** AJ-212-B Workday malformed organizations, AJ-200 P1-3/4 save and reload, AJ-207 P0-1/3/4 slow boards, Avature and refusals, P1-4/6/7 cancellation, approval and board keys. The full run includes test_aj200_filters (147), test_aj200_facts (23), test_aj200_app (53), test_aj207_sites (104), test_aj212 (158), test_ending (70) and test_app_ends (2). These are overlapping evidence for previous items, with no additional full-suite credit.

## Regression-test quality

Use a clean Python environment with the project's dev, ui and cloud dependencies. Set `PY` to its absolute interpreter path, `OLD` and `HEADDIR` to detached 9057a94 and 71de2e4 worktrees. The same **head test file** was used both times. Verify `accuratejob.__file__` under each snapshot. A JUnit XML report lets you group failures by test name.

```sh
for tree in "$OLD" "$HEADDIR"; do
  (cd "$tree" && export PYTHONPATH="$PWD/src:$PWD/tests" &&
    "$PY" -c 'import accuratejob; print(accuratejob.__file__)' &&
    "$PY" -m pytest -q --tb=short "$HEADDIR/tests/test_aj227.py")
done
```

| [test_aj227.py](../tests/test_aj227.py) | Collected | Failed on parent | Failed at head |
|---|---:|---:|---:|
| Historical filter decisions + variants | 66 + 43 | 19 + 15 | 0 |
| Letters + answers + negative and positive grounding | 15 + 5 + 8 + 16 | 15 + 5 + 5 + 0 | 0 |
| Geography + malformed lists | 16 + 6 | 11 + 6 | 0 |
| Waits and sizes + employers | 4 + 9 | 4 + 1 | 0 |
| Directory + run notices | 8 + 7 | 4 + 7 | 0 |
| **Total** | **203** | **92** | **0** |

**111 passed on the parent.** The 203 is the new file. An additional zero-failure parameter in `test_from_zero.py` makes the full suite grow by 204. Four failures were missing APIs (`NotNow`, `_seconds_asked`, `whole`, the third `_unread` argument). At 151 and 1502 the old summary already showed the count and failed on emphasis. The combined employer test stops at Workday on the parent, so I replayed Lever independently. Several failing parameter rows can describe the same defect.

Strengths include balanced controls, actual DOCX/PDF extraction and a fake clock. Add exact year pairs, independent employer cases, all Q&A modes with original text asserted **in the file**, overlap between new rules and an end-to-end test of the crawl summary. Install pypdf in verification runs because `delivered` can skip. Include the 30 MB boundary and assert the actual retry timestamp.

## P2 · Evidence and wording

- **Rebuild confirmed.** `git show 0b4c90a:company-directory.csv` plus `docs/directory-sites.csv` via `directory.read_rows`, merged into an absent path with `approved=directory.load()`. 1,710 + 26 − 234 = 1,502, 186 large / 489 medium / 827 small. Zero differences, byte-identical, 1,502 registry keys, zero problems. This verifies membership only.
- **Prior wording mostly closed.** Both changelogs qualify default availability, factual reliability and the earlier author's 56-minute run. Both download pages and release notes name Ollama and `qwen3:8b`. Handoff corrects 601 checked of 602 added and the time estimate. A fake JSON string of 30,000,001 bytes now produces an explicit 30 MB error instead of a JSON decode failure. The handoff's 133 matching + 1,285 empty + 84 errors reconciles. There is still no head sweep with per-board retry times and bytes. The 3,170 filter and 3,227 attribution observations are author-only. No live sweep, real cloud test or downloaded-app validation here.
- **Remaining wording.** The summary says “1 companies” and lists at most ten partial names (discovery.py 110–112). Use singular and disclose the cap. Align “next run” with actual cooldown behavior. AJ-207 root refusal and the prior receipt and shutdown checks have no new contrary evidence.

## Self-summary for Iris and Claude

I pinned the PR, replayed both revisions, traced each claimed fix to tests or files, rebuilt the directory and checked a mixed run through the pipeline. Fix F1–6, case 6 and the Greenhouse label loss first. Keep the rest of the P0/P1 examples as acceptance cases and rerun the complete suite and CI on the next SHA. Only review documents and case data changed. No PR edits, submission, merge, tag or publication. G13 remains parked and B1 unchanged.

## File replay

Save this block outside the checkout and run with `PYTHONPATH=src:tests` from each snapshot using the same Python environment. For a repaired version assert `flags == "0000"` for every row.

```python
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from test_aj200_facts import delivered, ApplicationPackage, FilterResult, MatchReport, write_package
from test_aj212 import checked_by, CHECKERS
from test_invented_experience import PROFILE, OWN, BASE, JOB, TRUE, model, letter, answer

claims = [
    "I wrote weekly KPI reports on 800K+ sensors.",
    "I joined 800K+ sensor readings weekly.",
    "I wrote SQL to join sensor reports with KPI tables.",
    "I wrote SQL to join weather tables with KPI reports.",
    "I joined sensor readings with weather tables and presented my findings to the product team.",
    "I joined sensor readings with weather tables and presented the findings to the product team.",
    "I joined weather tables, KPI reports and sensor readings.",
    "I joined sensor readings, weather tables and KPI reports.",
    "I wrote SQL to join sensor readings, weather tables and KPI reports.",
    "I wrote SQL to join sensor readings to KPI reports.",
    "I joined sensor readings using KPI reports.",
    "I wrote weekly SQL to join sensor readings with weather tables.",
]
for i, sentence in enumerate(claims, 1):
    profile, own = deepcopy(PROFILE), OWN
    if i == 6:
        profile["experience"][0]["bullets"][1] = "Presented my churn findings to the product team."
        own = OWN.replace("the churn", "my churn")
    draft = own.replace(own.split(". ")[0] + ".", sentence, 1)
    for kind, check in CHECKERS.items():
        with TemporaryDirectory() as tmp, patch("test_invented_experience.PROFILE", profile):
            p = Path(tmp)
            out = letter(p, sentence, llm=checked_by(kind, sentence))
            texts = delivered(p, out)
            assert len(texts) == 3 and all(TRUE in t for t in texts)
            m = model(draft)
            if check:
                m.complete_json.side_effect = check
            with patch("test_invented_experience.model", return_value=m):
                a = answer(p, draft, base={**BASE, "answer": own}, profile=profile)
            pkg = ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[a])
            folder = write_package(pkg, p / "qa")
            qa = " ".join((folder / "answers.md").read_text(encoding="utf-8").split())
            flags = "".join(str(int(sentence.rstrip(".") in t)) for t in [*texts, qa])
            assert (own in qa) == (flags[-1] == "0")
            print(i, kind, flags, out.delivery["delivery_status"], a.delivery["delivery_status"])
```
