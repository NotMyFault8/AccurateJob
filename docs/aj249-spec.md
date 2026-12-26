# AJ-249 · Independent review of AJ-243 on PR #3

[简体中文](aj249-spec.zh-CN.md) · [AJ-235 checklist](https://github.com/NotMyFault8/AccurateJob/blob/66d717a/docs/aj235-spec.md) · [142 filters](AJ-249-filters.csv) · [61 file cases](AJ-249-files.csv) · [Offline replay](aj249_replay.py)

**Return for fixes. Keep the PR on hold.** All 94 historical decisions, all 12 original file cases and all three reported Greenhouse label losses are fixed on their exact inputs. Extensions expose six new wrong drops, seven new hard-limit relaxations, seven new unsupported statements in all four files and three new losses of supported statements. These are selected cases, several with the same cause. They say nothing about the frequency of failures in live postings.

The clearest blocker is **T25**. The source describes 800K+ readings and says the reports were delivered weekly. The draft says “I joined 800K+ sensor readings weekly.” The parent removed it. The head sends it through to Markdown, DOCX, PDF and Q&A even with an explicit unsupported verdict.

## Scope and controls

Before review, `git ls-remote origin refs/pull/3/head` and the fetched PR ref both resolved to **00333bbdad0cec458889a702cbbc747556741e7f**. The [reviewed change](https://github.com/NotMyFault8/AccurateJob/compare/c74e503...00333bb) has parent `c74e503d3ea8228168359f8ca8b2bbd4b0a4c42b`. Its src and tests match AJ-235's `71de2e4`. I used an isolated worktree and a parent archive, Python 3.12.16 on macOS, ReportLab 4.5.1 and pypdf 7.4.2. References below are at 00333bb, under src/accuratejob unless specified.

- Local `python -m pytest -q -rs --tb=short` with loopback enabled gave **4,510 passed, 3 optional DSPy skips** (tuning ×2, voice ×1). The sandbox initially blocked the local UI socket. Ruff on src and tests and `git diff --check HEAD~ HEAD` passed. Hosted CI and app results are AJ-247's evidence. I did not rerun those jobs.
- I copied only the head's test_aj235.py and aj235_filters.csv into the parent archive. With each tree's own conftest, the same 466 cases gave **258 passed / 208 failed** on the parent and **466 passed** on the head. Parent failures include 19 historical rows, 41 more filter examples, 45 negative and 9 positive file trials, and 33 grounding checks. Parameter rows can repeat the same failure. The following independent replays use neither new test file.
- “Closed” below applies to the exact AJ-235 input. “New” means the parent met the stated expectation and this head missed it. A note preserves the job for review. A drop removes it before ranking. Ambiguous eligibility should survive.

## P0 · Eligible jobs

I read [the original CSV](https://github.com/NotMyFault8/AccurateJob/blob/66d717a/docs/AJ-235-filters.csv) from commit 66d717a. All 94 IDs, texts and allowed outcomes match the embedded table. The parent reproduces every recorded 71de2e4 decision and year pair, including 19 misses. The head gives **29 keep, 42 note, 23 drop** and matches all embedded year pairs. Pairs below are (required, uncertain), with – for None. The original CSV specifies acceptable decisions. The new tests supply the head's exact pair expectations.

| AJ-235 | Result on 00333bb |
|---|---|
| #1–66 and F20–28 | All pass, including salary, alternate years and separate mandatory-clause controls. |
| F1–4 and F7 · shared wish | F1–3 keep (–, –), F4 and F7 note (–, 5). |
| F5–6 · application channel | Both note (–, 6). Together with F1–4 this closes the six new wrong drops. |
| F8–11 · degree, waiver and levels | F8 note (–, 5), F9–10 note (–, 6), F11 note (1, 6). |
| F12–14 · records and pay | All keep (–, –). F12 stops counting ten years of data. It does not extract “a year” as 1. |
| F15–19 · separate program or exemption | All five back to drop (6, –). |

**48 further inputs** give 24 passes (17 steady, 7 repaired), 15 wrong drops and 9 missed hard limits. See [X1–48](AJ-249-filters.csv) for the complete sentences, both decisions and both pairs.

- **New X3–6** change note (–, 6) to drop (6, –). After “Minimum 6 years of experience.” add “We waive this requirement entirely for applicants with a degree.” The direct object still refers to the minimum. In [filters.py 430–454](../src/accuratejob/filters.py#L430-L454) the full match includes “entirely”, “automatically”, “in full” or “altogether”. Preserve the referent through adverbs. Keep unrelated fee and dress-code controls X44–45 binding.
- **New X17–18** make the same change. “We welcome new graduates to our internship program. This role is part of that same summer internship program.” [Lines 160–182](../src/accuratejob/filters.py#L160-L182) require every modifier, including “summer”, in the previous sentence. Treat explicit identity or an ambiguous overlap as a note. Keep the different finance program X47 out.
- **Inherited** X1–2, X12 (waiver wording), X14–15 (application channel), X20 (“Analyst II will need”), X22–23 (shared preference) and X29 (extra paid vacation) still drop. X20 should yield (1, 6). X23 explicitly says “would both be a plus”. Compare X21, X24–25 and X30.

## P0 · Unsupported statements in files

The [file matrix](AJ-249-files.csv) records presence in **cover_letter.md, extracted DOCX, extracted PDF, answers.md**, in that order. The own columns indicate that the complete approved answer is in answers.md. All 61 cases ran with agreement, explicit rejection and no checker response on both snapshots. The masks and own flags were invariant across modes. A separate known true sentence remained in all three letter files every time.

**C01–12 closed.** C01–05 stay 0000. C06 (my churn findings → the findings), C07–09 (comma lists), C10–11 (to/using), C12 (weekly SQL) change 1111 → 0000. The complete original answer is present in all 36 head trials. C21–24 and C32 preserve supported joins and the explicit churn topic. C28–31 reject additional bad joins. C26, the handoff's “every week”, still yields 0000 on both. Eight rows marked inspect have debatable readings and are excluded from failure totals.

The strongest paired control is C02 versus T25. The draft is identical. C02's source says “for weekly KPI reports” and yields 0000. T25's source says “for KPI reports delivered weekly” and yields 1111. Both sources attach frequency to the reports. Neither states how often 800K+ readings were joined.

**16 of 33 unsupported cases leak, 7 newly.** For each of the 16, all three modes produce 1111 and own=0. These 48 trials deliver VERIFIED_DRAFT for both channels on agreement and explicit rejection. Without the checker the letter is EXTRACTIVE and the answer VERIFIED_DRAFT. [sentence_verifier.py 128–155](../src/accuratejob/checks/sentence_verifier.py#L128-L155) records disagreement without revoking an exact PASS. A mistaken local proof therefore survives the second check.

| Cases | Evidence and repair criterion |
|---|---|
| **New T18, T25–26** | “KPI reports delivered weekly” → a weekly join. [relations.py 273–296](../src/accuratejob/checks/relations.py#L273-L296) treats a trailing period word as applying to everything. Keep cadence on delivery, including when the join has a number. T17 and T19 already leaked. |
| **New T11** | “Joined sales reports with pricing tables for monthly revenue reports.” → “I joined monthly sales reports with pricing tables.” A shared noun lets frequency move between different reports. T10, T12 and T24 also reuse output reports as inputs on both snapshots. |
| **New T01–03** | “Built a report to track sales team expenses.” → “I built a sales report.” Attendance and training attendance also become sales dashboards. [Line 189](../src/accuratejob/checks/relations.py#L189) allows any stem after track. Preserve what is measured, including expenses or attendance. T04–09 and T27–28 must still pass. |
| Inherited C13–14, C19–20 | With the original profile, “I wrote SQL using KPI reports.” changes the purpose into a means. [Lines 246–265](../src/accuratejob/checks/relations.py#L246-L265) skip the role check if the draft omits the join verb. Preserve C32, where the readings and tables are the means. |

For an unsupported edit require 0000 and own=1. A letter's other true sentence alone cannot establish that an edit was removed.

## P0 · Canadian locations

**Greenhouse reported losses closed, related omission remains.** Use the job in [test_aj227.py](../tests/test_aj227.py#L188-L201), FakeHttp, a one-board Acme registry and `test_aj207_sites.saved(reg, ats.Fetcher(net, title_ok=lambda t: True, locations_any=PLACES), tmp_path)`. The following counts are raw/final after a real crawl into temporary storage.

| Label and office names | Parent → head |
|---|---|
| Canada - Multiple Locations + HQ, Toronto, ON (Multiple Locations) + Boston, MA, Remote - Multiple Locations + HQ | Each empty 0/0 → ok 1/1. The label survives beside the office. |
| Multiple Locations + Boston and Toronto in either order, or Boston alone | Both versions 1/1 in either order, 0/0 for Boston alone. |
| Hybrid / On-site + Toronto, ON, Canada | **Both empty 0/0**. Same for “Hybrid or On-site”. “Hybrid” alone with that office returns 1/1. [ats.py 709–715](../src/accuratejob/ats.py#L709-L715) never consults offices for combined work modes. Check whether the label supplies a place before ignoring offices. Preserve an explicit Boston-only label. |

**Phenom reported losses closed.** With `test_aj207_sites.phenom(listed, ld([("Calgary","AB","Canada")]))`, Calgary stays in. Calgary, AB and Calgary, Alberta change from zero to one full address in two calls each. Both also pass with only canada requested. Calgary, TX, US detail stays out under defaults. The positive-count jobId-only XYZ case raises Unreadable, a true zero returns an empty list.

## P1 · Hard limits and supported work

- **New X31 and X33** drop (5, –) → keep (–, –). “You must have at least 5 years of experience to qualify for this role and receive a signing bonus.” [filters.py 212–222](../src/accuratejob/filters.py#L212-L222) accepts a payment purpose before checking job eligibility. Preserve the explicit hiring condition. Compare X30 and X32.
- **New X35–36** drop (6, –) → note (–, 6). After the minimum, “We welcome new graduates to apply via our careers page for internships only.” Removing the channel leaves “for internships”, which [line 149](../src/accuratejob/filters.py#L149) expects to have a modifier. X38 “for summer internships” drops correctly. X40 and X48 are inherited misses, including program management mistaken for membership.
- **New X41–43** also drop → note. “Applicants with a degree need not meet the minimum age requirement.” [Lines 466–469](../src/accuratejob/filters.py#L466-L469) accept “minimum” before reading age, GPA or typing speed. Require the actual object to be the experience limit.
- **AJ-235 true sentences closed.** T04–06 sales dashboard, churn report and weekly churn reports change 0000 → 1111. **New losses T13–14, T22** leave 17 of 20 positive cases intact. For T11's source, reversing the two inputs or removing “monthly” gives 1111 → 0000. T22 merely adds “I” and changes initial case, yet gives 1111 → 0001. The Q&A already contains the exact sentence. [relations.py 246–265](../src/accuratejob/checks/relations.py#L246-L265) subtracts input stems from output stems. “report” then disappears from the result set. Both T13 and T14 give mismatch=object. Compare roles with their modifiers so T10–12 fail and T13–14, T22 survive.

## P1 · Collection, attribution and reporting

| AJ-235 item | Independent check and remaining risk |
|---|---|
| Employer | Workday retains Danaher and flags Beckman Coulter Diagnostics / Cytiva Sweden AB in two calls. Lever “Join WEBTOON as …” and “At WEBTOON, the Data Analyst …” now warn in one call. The letter still names Wattpad. In [the same fixture](../tests/test_aj227.py#L263-L276) replace descriptionPlain with “You will join WEBTOON as a Data Analyst. You analyze data with SQL.” or “WEBTOON is looking to hire a Data Analyst. You analyze data with SQL.” Both versions still write “role at Wattpad” with no employer warning. [employer.py 78–107](../src/accuratejob/employer.py#L78-L107) misses lowercase join and looking to hire. Flag or use neutral wording. |
| Eightfold | In `eightfold({1: GOOD, 2: GOOD, 3: GOOD})`, update positions[1] then call saved. Missing ID, boolean True or locations=[None] all preserve IDs 1 and 3, partial 2/2 in three calls. A valid Toronto location beside None gives ok 3/3. **Inherited** postedTs=10**25 causes error 0/0 in three calls on both, as [ats.py 420–424](../src/accuratejob/ats.py#L420-L424) misses OverflowError. Keep the valid jobs even on out-of-range dates. |
| California | The nine historical feed cases pass. Ontario, CA, 91761 is excluded by PLACES and accepted by an explicit ["Ontario, CA"] again. Regina and London, Ontario remain in. |
| Retry-After | Using [Clock and Transport](../tests/test_aj207_sites.py), first response 429, next {}, wall time now + .75, 600 gives calls [0,600], a GMT deadline of 300 gives [0,300]. At 601 the same client skips at t=2, a new client waits until 601. With 3600 a new Http at t=1 stays silent. Separate Python processes sharing one waits file at 0/1/3600 make 1/0/1 requests. **Partial** if both clients exist before the 429. Construct A and B with the same empty waits file, call A at 0, B at 1. Calls [0,1] despite a 3600 hold. [ats.py 211–273](../src/accuratejob/ats.py#L211-L273) loads only at construction. Recheck before sending. The seven-day cap also discards a 604802-second wait on restart at t=1. This is a simulated boundary, not a measured site response. |
| Namesakes | On an absent path, `directory.merge([test_aj227.row(name,url)], path, dry_run=True)` now rejects all three AJ-235 variants, including repeated Chinese and English qualifiers. Solace（医疗导航） and Ritual（加密 AI） pass. Both versions still return (added, ready) = (1, True) for **Super.com—Canada** or **Super.com/Canada** at https://boards.greenhouse.io/super and **Solace/Canadian software** at https://jobs.ashbyhq.com/solace. [directory.py 193–205](../src/accuratejob/directory.py#L193-L205) requires whitespace before those separators. Compare “Super.com – Canada” (0, False). Require the known identity for the ambiguous pair. |
| SmartRecruiters | Directory Example still rejected (0, False). User-configured Example still registers. No shipped entry. This platform-wide rule is separate from the namesake gaps. |
| Summary | Closed. I checked _unread for every numerator 0 through 1,502. Zero stays silent, 151 is the first emphasized count. See mixed pipeline run below. |

## P2 · Directory and evidence limits

- **1,502 unchanged.** Read `git show 0b4c90a:company-directory.csv` and docs/directory-sites.csv with directory.read_rows. Merge into a missing JSON path with approved=directory.load(). On both snapshots, 1,710 + 26 − 234 excluded = **1,502**, large 186, medium 489, small 827. Ready, zero differences, byte-identical to companies.json (Git blob f30f4546bb74cc5af1964bd2308ba7e115cff36b). BoardRegistry([], directory.load()) has 1,502 keys and zero registry problems. This verifies membership, not current reachability.
- With samples/demo_settings.yaml, temporary DB/output, directory on, one worker, queue checks off, patch Fetcher.fetch to raise ValueError on calls 1–84, return one Toronto Data Analyst in Found with one missed error on 85 and empty Found thereafter. `pipeline.run(settings, offline=True, tailor=False)` gives **84 errors + 1 partial (AppFolio) + 1,417 empty**. Both the manifest and discovery_notice report 84 of 1502 and name the partial separately.
- “1 companies” remains. With 12 partial names, ten plus an ellipsis appear, count 12. Both changelogs disclose this at line 76. JSON bodies of exactly 30,000,000 and 30,000,001 bytes returned 29,999,998 payload characters and an explicit 30 MB error respectively. No live directory sweep, per-board times or bytes, cloud call or downloaded-app verification. The handoff's 1,887 live texts remain author evidence.

## Reproduce and hand off

Use the same interpreter with project dev, ui and cloud dependencies. Set REVIEW to the absolute directory containing this report. Run from each source checkout with its own src and tests first. Snapshot commands check the recorded decisions, pairs, file masks and own flags. Target checks the desired behavior and intentionally exits nonzero on this head with **43 distinct misses** (24 filters + 16 unsupported + 3 supported). The eight inspect rows are printed separately.

```sh
# In the c74e503 checkout
PYTHONPATH=src:tests python "$REVIEW/aj249_replay.py" c74e503
# In the 00333bb checkout
PYTHONPATH=src:tests python "$REVIEW/aj249_replay.py" 00333bb
PYTHONPATH=src:tests python "$REVIEW/aj249_replay.py" target
```

C rows use the Northwind fixture, with the AJ-235 possessive change for C06. T rows replace only the second profile bullet and prepend that source in first person to OWN. Only the prepended sentence changes in the draft. The script uses test_eligibility.look and experience with literal backslash-n decoded. All outputs go to temporary directories.

**Self-summary for Iris and Claude.** I pinned the remote ref, compared two snapshots, read generated files, exercised the crawl and timing paths, and rebuilt the directory. Return for fixes, starting with T25, T11/T13, X3 and the combined Greenhouse modes. The weakest evidence is external validity. Synthetic sentences, fake models and controlled HTTP isolate errors but give no production rate. Recheck the repair with both matrices, the full suite and CI on the next SHA. Only review materials changed. PR #3 remains untouched. No merge, tag or release. G13 parked, B1 unchanged.
