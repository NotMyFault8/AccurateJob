# AJ-258 · Independent review of PR #3 at 67d3491

[简体中文](aj258-spec.zh-CN.md) · [AJ-249 checklist](https://github.com/NotMyFault8/AccurateJob/blob/4ebb61f/docs/aj249-spec.md) · [Filter results](AJ-258-filters.csv) · [File results](AJ-258-files.csv) · [Site checks](aj258_sites.py) · [Waits](aj258_waits.py)

**Return for fixes. Keep PR #3 on hold.** All 43 AJ-249 misses are closed on the original inputs. The new cases include eight newly dropped jobs and ten newly unsupported statements that reach all four files. The directory and CI figures check out.

**Reproduce TA02 first.** The source says “Joined survey responses with customer records in SQL for Python training.” The draft says “I joined survey responses with customer records using Python.” Python is the topic of the training. The source identifies SQL as the tool for the join. On `00333bb` all four files omit the change and Q&A preserves the approved answer. On `67d3491` all four deliver it even when the checker says unsupported. The Q&A says “Needs review” and contains the invented method.

## Scope and evidence

I fetched `refs/pull/3/head` at `67d34919a94d819925dc0fafca918464361f0b69` and `codex/aj249-spec` at `4ebb61fe87b2c81e2f631c09cfc13643628d8c05`. I read the [AJ-255 diff](https://github.com/NotMyFault8/AccurateJob/compare/00333bb...67d3491) against parent `00333bbdad0cec458889a702cbbc747556741e7f`, used an isolated worktree and a parent archive, and checked the [PR description](https://github.com/NotMyFault8/AccurateJob/pull/3) on December 26, 2026. Code references below are at the reviewed head.

- Local macOS, Python 3.12.16, ReportLab 4.5.1, pypdf 7.4.2. Full offline suite **5,266 passed, 3 optional DSPy skips** (tuning ×2, voice ×1). Ruff on src and tests and `git diff --check 00333bb 67d3491` passed. With just the new test module and two CSVs copied into the parent archive, **311 failed / 445 passed** versus **756 passed** on head. One test uses the new `_known` attribute. Parameter counts include repeated variants.
- I checked GitHub Actions by head SHA, job results and logs. [Ubuntu and macOS](https://github.com/NotMyFault8/AccurateJob/actions/runs/51922560232) passed with 5,267/2 and 5,266/3 passed/skipped. The [macOS build](https://github.com/NotMyFault8/AccurateJob/actions/runs/51922560223) passed. Logs end at 03:39, 03:41 and 03:42 EST respectively. I did not rerun hosted jobs.
- I extracted the original script and both tables from `4ebb61f`. Parent snapshot mode matches every row. Target gives **43 → 0** distinct misses, comprising 24 filter decisions, 16 unsupported claims and 3 supported ones. I compared IDs, inputs and decision sets to both embedded filter tables and source, draft and target to the embedded file table. I also checked **all 142** year pairs against the embedded tests, since the original target script checks pairs only on the first 94.
- The two additional tables contain selected probes and paired controls, including some repeated baselines. “New” means parent passed and head missed the same target. Counts are case IDs, not independent causes or live error rates.

| Additional checks | Head misses | Newly failing | Already failing on parent |
|---|---:|---:|---:|
| P0 wrong drops | 29 | 8 | 21 |
| P0 unsupported file edits | 42 | 10 | 32 |
| P1 hard limits relaxed | 30 | 15 | 15 |
| P1 supported edits lost | 9 | 9 | 0 |

The 123 filter rows also include 26 repairs and 38 steady passes. The 80 file rows include 15 repairs and 14 steady passes. The site and wait checks are separate.

## P0 · Eligible jobs

`test_eligibility.look` uses a three-year ceiling. A note keeps the job for review. Pairs give required and uncertain years, with – for None. The original 94 give **29 keep / 42 note / 23 drop**, including #1–66, F1–19 and F20–28. All 48 X rows pass with **6 keep / 24 note / 18 drop**.

| AJ-249 | Evidence on head |
|---|---|
| Six new drops X3–6, X17–18 | All six now note (–, 6). The waiver survives the adverb and the internship remains a possible way in. |
| X1–2, X12, X14–15 | All note (–, 6), including the application channel. |
| X20, X22–23, X29 | Levels note (1, 6), preference note (–, 5), then two keeps (–, –). X7–11, X13, X16, X19, X21, X24–28 and X30 also meet their targets. |

**New Y001–004.** Append “based in Toronto” to “This role is part of that same program” after welcoming graduates to the internship program. The decision flips from note (–, 6) on the parent to drop (6, –). “Next summer”, “effective immediately” and “run by our Toronto team” do the same. The [lookahead after program](../src/accuratejob/filters.py#L160-L174) rejects these continuations. Preserve explicit identity while excluding “program management team”. Compare Y077–083 and Y099.

**New Y005–008.** “At least 5 years of experience with SQL and knowledge of Python would both be a plus.” Keep becomes drop (5, –). The [second wish rule](../src/accuratejob/filters.py#L285-L314) recognizes “would both be” but separates the preference based on word count. Apply “both” to the two items. Compare Y095–097 and the separate obligation X34.

**Inherited Y009–029.** Waivers with “only for”, “upon request” or an introductory “For graduates” (009–016), submitting a cover letter and resume or applying for *this* internship (017–019), levels after “yrs.” (020–025) and extra leave “if hired” (026–029) all drop. Compare Y060–094. Keep the lower level visible, and preserve ambiguity when eligibility and a benefit have different conditions.

## P0 · Delivered statements

Masks give presence in **cover_letter.md / extracted DOCX / extracted PDF / answers.md**. `own=1` means the complete approved answer survived. I used the fictional Northwind fixtures and read the exported files in separate temporary directories with agreement, explicit rejection and no checker response. A separate true sentence stayed in every letter. All masks and own flags were stable across the three modes.

| AJ-249 | Evidence on head |
|---|---|
| Seven new leaks T01–03, T11, T18, T25–26 | Each changes 1111 → 0000 with own=1. T25 and C02 now agree. |
| C13–14, C19–20, T10, T12, T17, T19, T24 | All nine also change 1111 → 0000 with own=1. |
| Other controls | All 33 unsupported cases give 0000 and own=1. C01–12, C28–31 and T15 stay closed. All 20 supported cases give 1111, including C21–24, C32, T04–09, T13–14, T16, T20–23 and T27–28. |
| Inspect only | Unchanged on both trees. C15–18 and C27 give 1111, C25–26 and C33 give 0000. No pass credit assigned. |

**38 additional edits reach all four files. Four more reach Q&A alone.** All 42 lose the complete approved answer. On agreement or rejection both deliveries say VERIFIED_DRAFT. Without a checker the letter says EXTRACTIVE and Q&A says VERIFIED_DRAFT. [Explicit disagreement](../src/accuratejob/checks/sentence_verifier.py#L128-L155) is recorded while an exact local PASS survives. Require 0000 and own=1 for each unsupported edit, while retaining the paired true edits.

| Cases | Direct evidence and acceptance criterion |
|---|---|
| **New TA01–10** | TA02 gets `proof=exact`. [Roles](../src/accuratejob/checks/relations.py#L291-L318) identify SQL as means and Python training as output, then only keep “training” in the output heads. The draft's means “Python” escapes the check. Require evidence for the tool on this action. TA68–72 explicitly use the tool and must pass. |
| TA11–14 | “Joined 800K+ sensor readings with weather tables while the team delivered KPI reports weekly.” becomes a weekly 800K+ join. [Cadence](../src/accuratejob/checks/relations.py#L366-L402) reaches back past a new subject and verb. Compare TA34–36, TA64–65. |
| TA15–28 | “Audited survey data for board reports.” becomes “I audited board reports.” Verbs outside [the work list](../src/accuratejob/checks/relations.py#L221-L225) can transfer the action to the result. Compare TA38–39. |
| TA29–33 | With three kinds of reports, “to compile monthly revenue reports” is read as another input. Revenue reports then replace pricing reports. Compare “to produce” in TA43. The same misclassification loses true TA48–52. |
| TA37, TA73–75 and TA76–80 | The first four improve only to **0001**. For TA37 the single source gives `mismatch=object`. Q&A accepts a [pair of neighboring sentences](../src/accuratejob/tailoring/rewriter.py#L391-L398) as exact proof for “I validated board reports.” The next sentence contains a join. [The join takes precedence](../src/accuratejob/checks/relations.py#L294-L300) over the separate work verb. Putting “Joined customer records with survey data.” in the same bullet yields **1111** in all five latter cases, even TA77 versus the repaired TA38. Check roles per action across both channels. |

## P0 · Canadian locations

- **Closed on the reported labels.** One-board Acme crawl through `saved` with fake HTTP, real temporary batch and default locations. “Hybrid / On-site” and “Hybrid or On-site” with Toronto change from empty 0/0 to ok 1/1 raw/final. “Hybrid” and “Hybrid (3 days per week)” also give 1/1. Canada, Toronto or Remote beside Multiple Locations survive. Both office orders retain Toronto. Boston alone or an explicit Boston label with a Toronto office gives 0/0.
- **Still open on 12 labels.** Adding “only” to “Hybrid / On-site”, changing the hyphen to U+2011 or using “Hybrid (3x/week)” gives empty 0/0 with a Toronto office on both trees. See [all inputs](aj258_sites.py#L17-L40). [Unrecognized text](../src/accuratejob/ats.py#L185-L194) counts as a place and [suppresses offices](../src/accuratejob/ats.py#L731-L739). Preserve explicit city precedence and consult offices for work modes.
- **Phenom closed.** Calgary, Calgary with AB or Alberta each resolve to Calgary, AB, Canada in two calls under defaults and Canada alone. Texas detail stays out. Positive count with jobId alone raises Unreadable. True zero stays empty.

## P1 · Hard limits and supported statements

- **Seven original relaxations closed.** X31, X33 drop (5, –). X35–36 and X41–43 drop (6, –). X40 and X48 drop (6, –) too. X32, X34, X37–39, X44–47 remain binding.
- **New Y030–035** change drop (6, –) to note (–, 6). An invitation only to the summer internship relaxes a separate summer leadership program. [Any shared word](../src/accuratejob/filters.py#L165-L174) can count, even “graduate” from the audience. Distinguish separate programs, explicit identity and genuine ambiguity.
- **New Y036–044** change drop (5, –) to keep (–, –). “You must have at least 5 years of experience to qualify for full-time employment and receive an extra week of vacation.” [The job pattern](../src/accuratejob/filters.py#L212-L231) misses “full-time employment”, “either position” and similar phrases before the benefit. Compare Y116–123. **Inherited Y045–059** include interns only, typing speed or GPA after “for”, waivers “for no one” and the same employment conditions with a signing bonus.
- **True T13–14 and T22 closed.** 0000, 0000 and 0001 respectively become 1111. **New TA48–56** go 1111 → 0000 with original answer restored. TA48–52 reverse the correct inputs and omit cadence. TA53–56 describe a sales dashboard tracking growth, revenue, activity or conversions. [Subject selection](../src/accuratejob/checks/relations.py#L175-L187) accepts sales totals and volume but loses sales growth. Preserve TA57–63 and keep team expenses out (TA44–47).

## P1 · Collection, employer and waits

| Item | Result and remaining work |
|---|---|
| Employer | Workday retains Danaher and flags Beckman Coulter Diagnostics / Cytiva Sweden AB in two calls. Both prior Lever patterns and both AJ-249 variants now flag WEBTOON in one call. The letter still names Wattpad and requests confirmation. [Six variants](aj258_sites.py#L60-L78), including “Your employer will be WEBTOON.” and “You will join WEBTOON as Data Analyst.”, still name Wattpad without the employer warning. The [new member pattern](../src/accuratejob/employer.py#L85-L112) also mistakes Slack for the employer in a project channel invitation. Require confirmation or neutral wording for a hiring conflict. |
| Eightfold | Missing ID, boolean ID or [None] in locations preserves 1 and 3, partial 2/2 in three calls. Toronto beside None and timestamps 10²⁵ or 10⁴⁰⁰ keep all three, ok 3/3 in four calls. The parent loses the whole batch on 10²⁵. |
| California | All nine historical feed cases pass. Ontario, CA, 91761 stays out by default and in for explicit Ontario, CA. Regina and London, Ontario remain in. |
| Retry-After | 600 and GMT 300 give calls [0,600] and [0,300]. At 601 the same client skips at 2, another waits until 601. At 3600, pre-existing and restarted clients stay silent at 1. Three processes at 0/1/3600 send 1/0/1 requests. A restart retains 604802 seconds. The documented cap is 30 days. Concurrent writes remain open below. |
| Namesakes | All earlier exclusions and Super.com—Canada, Super.com/Canada and Solace/Canadian software are refused on an absent path. Solace（医疗导航） and Ritual（加密 AI） pass. [Six other qualifiers](aj258_sites.py#L81-L95) still give (1, True) on both trees, including Super.com @ Canada and Solace〈加拿大软件〉. [The separator list](../src/accuratejob/directory.py#L194-L207) does not cover every sign as claimed in the handoff. Check the known identity for the ambiguous name and board. |
| SmartRecruiters and summary | Example remains refused in the directory and accepted in personal settings. None shipped. All 0–1,502 unread counts pass, first emphasis at 151. A synthetic pipeline with one worker gives 84 errors, 1 partial (AppFolio), 1,417 empty. Both manifest and discovery_notice separate the partial from the 84. |

**Concurrent wait loss on both trees.** [Two spawned processes](aj258_waits.py) each receive a fake 429 at t=0 and pause after writing their own temporary file, before replacement. Publish Greenhouse 3600 first, then Lever 3600. The file contains only Lever and a fresh client sends to Greenhouse at 1. Repeat with Greenhouse 900 second. It sends at 901. Both must wait until 3600. [Read, merge and replace](../src/accuratejob/ats.py#L257-L275) needs coordination across processes, retaining every family and its longest active deadline. The barrier forces a possible ordering and measures no real-world frequency. Adapt the barrier if a repair serializes writers.

## P2 · Directory and disclosures

- **1,502 unchanged.** On both snapshots, `0b4c90a:company-directory.csv` plus `docs/directory-sites.csv` yield 1,710 + 26 − 234 excluded = **186 large + 489 medium + 827 small**. Merge into a missing path with the shipped list as approval gives zero differences and byte-identical output, Git blob `f30f4546bb74cc5af1964bd2308ba7e115cff36b`. Registry has 1,502 keys and zero problems. The PR and bilingual README, changelog, release notes and download pages agree on total membership.
- **Disclosure only.** PR Known limits and [both](../CHANGELOG.md#L62-L76) [changelogs](../CHANGELOG.zh-CN.md#L62-L76) disclose “1 companies” and the ten-name cutoff with an ellipsis. The PR states no new per-board timing or size sweep, the 30 MB limit, untested real cloud writing and downloaded-app limits. The 1,418 live responses and comparison of 1,887 postings are author evidence. No P2 repair requested.
- **PR wording needs reconciliation.** The AJ-249 table matches the replay targets. T22 already survived in Q&A before this change. “What isn't confirmed doesn't reach a file” and “Drops a job only for a clear reason” overstate the evidence. The PR still calls AJ-097 missing and pending, while [handoff lines 42 and 68](handoff.md#L42-L68) and [AJ-208 §4](handoff.md#L336) mark all 14 resolved. Reconcile the checklist without reopening a missing-evidence request on this basis. No other merge condition is waived.

## Reproduction and self-summary

Use the project dev, ui and cloud dependencies. The site check requires the local Git object for `0b4c90a`. Run each command independently. The last three deliberately return nonzero on this head.

```sh
# From the AJ-258 review checkout
D="$PWD/docs"
A="$(mktemp -d)"
git archive 4ebb61f docs/aj249_replay.py docs/AJ-249-files.csv docs/AJ-249-filters.csv | tar -x -C "$A"

# From each checkout being tested, in the same shell
export PYTHONPATH="src:tests:$A/docs"
python "$A/docs/aj249_replay.py" target
python "$D/aj258_replay.py" 67d3491
python "$D/aj258_replay.py" target
python -m pytest -q "$D/aj258_sites.py" --tb=short
python "$D/aj258_waits.py"
```

Use `00333bb` instead of `67d3491` for the parent snapshot. [AJ-258 replay](aj258_replay.py) reuses the pinned file writer and reader. Its two snapshots match all recorded values. On head, targets miss **59/123 filters and 51/80 file cases**, sites give **25 failed / 35 passed** (12 location, 7 employer, 6 import), and waits show **two early requests**.

**For Iris and Claude.** I pinned the refs, checked CI and the description, replayed both trees, read all four file types, reproduced collection and timing cases, and rebuilt the directory. Return for fixes, starting with TA02, TA37/77, Y002/Y005 and Greenhouse. Rerun both matrices, site and wait probes, the full suite and CI on the next head. This branch adds review material only. No PR code edit, merge, tag or publication. G13 stays with Jimin. B1 scoring is unchanged.
