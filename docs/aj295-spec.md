# AJ-295 · Independent review of PR #3 at 0966537

[简体中文](aj295-spec.zh-CN.md) · [AJ-289 in full](https://github.com/NotMyFault8/AccurateJob/blob/6093213/docs/aj289-spec.md) · [Filter cases](AJ-295-filters.csv) · [File cases](AJ-295-files.csv) · [Replay](aj295_replay.py) · [Sites](aj295_sites.py) · [Waits](aj295_waits.py)

**Return for fixes. Keep PR #3 on hold.** All original AJ-289 P0/P1 cases meet their targets. Adjacent cases still lose eligible jobs and deliver unsupported experience, including six new false claims in all four outputs. Start with **TC078/096**, **TC041/067/068** and **F001/072/075**.

> “Analyzed weather data for sales using SQL.” became “I analyzed sales data using SQL.” Sales received the analysis. The data described weather. The parent blocks the edit and restores the answer. Head delivers it even when the checker rejects it. The supported edit “I analyzed weather data using SQL.” now survives too.

## Scope and result

Fetched `codex/aj289-spec` at `6093213081b823161ae0acb94c4e58f4a03c5346`. Both `claude/quirky-planck-mnqf2g` and the independent PR #3 head ref resolved to `0966537b081f316ebfa58ca6270d5596d3050010`. Compared [the change](https://github.com/NotMyFault8/AccurateJob/compare/79bba33...0966537) with parent `79bba33af0ead89f01c98593b6f6469dc1053fc2` in isolated trees. Read the full spec, [handoff](handoff.md#L147-L175), [PR](https://github.com/NotMyFault8/AccurateJob/pull/3) and implementation.

- On macOS with Python 3.12.16 the initial environment lacked ReportLab. With the local dev, UI and cloud dependencies (ReportLab 4.5.1, pypdf 7.4.2), the full offline run with loopback gave **6,964 passed, 3 DSPy skips**. The handoff count from Iris was 6,962/5, same total of 6,967. I could not attribute the two extra skips there. Ruff and `git diff --check 79bba33 0966537` passed. [Ubuntu and macOS](https://github.com/NotMyFault8/AccurateJob/actions/runs/52024428610) passed. [App build](https://github.com/NotMyFault8/AccurateJob/actions/runs/52024428611) ended at 23:38:39 UTC on 2026-12-26. The workflow reports failure. [Job 160856005489](https://github.com/NotMyFault8/AccurateJob/actions/runs/52024428611/job/160856005489) was cancelled with zero steps. GitHub reports no hosted runner acquired and macOS arm64 capacity constraints. Packaging remains unverified. I did not rerun it.
- On the parent the AJ-289 snapshot matched. Its targets missed **114 IDs** (27 drops, 13 relaxations, 52 unsupported, 22 supported), 34/61 site checks failed and waits sent 2+2 early requests plus one on restart without flock. Copying only AJ-291's test module and two CSVs to the parent gave 379 failed, 454 passed. All **833 passed** on head.
- On head the pinned targets missed **0/90 filters, 0/150 file cases across three modes**. The two site scripts passed 61/61 and 60/60. Compared embedded IDs, inputs, targets and all 90 + 123 + 142 year pairs. The older targets also matched. Results below count selected cases once per ID. Some repeat earlier controls. Counts do not estimate live rates.

| Additional checks | Cases | Parent misses | Head misses | Newly broken | Repaired |
|---|---:|---:|---:|---:|---:|
| P0 eligible jobs dropped | 61 | 22 | 32 | 22 | 12 |
| P0 unsupported edits delivered | 58 | 45 | 45 | 6 | 6 |
| P1 hard requirements relaxed | 58 | 31 | 20 | 6 | 17 |
| P1 supported edits lost | 38 | 17 | 16 | 6 | 7 |
| P0/P1 site and import checks | 70 | 48 | 32 | 3 | 19 |

Waits are separate. Three of eight additional head checks fail. The fallback did not exist on the parent.

## AJ-289 closure ledger

The filter fixture caps experience at three years. Pairs give required and uncertain years. A note keeps the job visible. File bits follow Markdown, extracted DOCX, extracted PDF and Q&A in `answers.md`. `own=1` means the full approved answer appears. Each run uses fictional Northwind facts and a clean folder. The [pinned harness](https://github.com/NotMyFault8/AccurateJob/blob/4ebb61f/docs/aj249_replay.py) checks a separate true sentence in every [letter format](../tests/test_aj200_facts.py#L16-L22). I separately checked sentence punctuation in all four files under rejection for all 150 TB and 96 TC cases. No mask changed.

| Original group | Observed on 0966537 |
|---|---|
| P0 Z001–007, 012–013, 028 and Z008–011 | Same program, students, waivers and this position all note (–,6). |
| P0 Z014–017, 018–022, 023–027 | Joint preferences note (–,5), levels note (1,6), benefits keep (–,–). |
| P1 Z029–032, 033–036, 037–041 | Other job and ineffective waivers drop (6,–), hiring before bonus drops (5,–). Z042–065 give 5 keep and 19 note. Z066–090 all drop. Total 10/42/38 keep/note/drop. |
| Earlier filters | Y001–029 and Y060–123 retain all specified routes and exclusions. Y030–035/045–050 drop at 6, Y036–044/051–059 at 5. Y total 12/55/56. AJ-235 gives 29/42/23, X1–48 give 6/24/18 including X3–6, X17–18 and X31–48. |
| P0 TB001–012, 013–020, 021–032, 033–045, 046–052 | Separate purposes, neighboring answers, other actors, join inputs, test cases, method and frequency all give 0000 and own=1. Includes the four Q&A-only leaks. |
| P1 TB053–058, 059–074 and TB075–150 controls | Restored all 22 including TB071 in all modes. Across TB, 93 unsupported give 0000 and own=1, 57 supported give 1111. Includes purpose, actor, multi-action, cadence and reversed-input controls. |
| Earlier files | TA01–47/76–80 give 0000 and own=1 including Q&A, TA48–72 give 1111. AJ-249 gives 33 blocked with original, 20 retained. Inspection only C15–18/27 give 1111 and C25–26/33 give 0000. |
| P0/P1 geography | All 25 earlier Greenhouse labels and 23 AJ-289 labels pass. Six lower-case Canadian labels survive Boston offices, three US labels exclude Toronto, five travel or mode labels recover Toronto. Both office orders pass. |
| Collection | Calgary alone, AB or Alberta resolves in two calls under both searches. Texas stays out. Positive count with jobId alone raises Unreadable, zero stays empty. All nine California feed cases pass including London and Regina. Ontario, CA, 91761 needs an explicit match. Eightfold missing or boolean ID and [None] preserve 1 and 3, partial 2/2 in three calls. Toronto beside None and both huge timestamps give ok 3/3 in four. |
| P1 employer and namesakes | Danaher keeps both conflicting Workday names in two calls. All 12 + 16 Lever cases pass, including nine omissions and three Slack warnings. Original exclusions and eight new names rejected. Explicit Solace and Ritual identities, Super Technologies and the other board pass. |
| P1 waits | Both families persist at 3600.75 and the longer same-family wait wins. Serial calls at 0/1/3600 give 1/0/1. Both 900 and 300 replies respect 3600 locally and on restart. No early calls after ENOTSUP. Lock timeout and ENOLCK preserve side files. The 600, GMT 300, 601, week-plus, 30-day cap and six-writer controls pass. |

## P0 · Unsupported experience

**45/58 reach all four files and lose the approved answer in all three modes.** Both deliveries say VERIFIED_DRAFT under agreement and rejection. With no checker response the letter says EXTRACTIVE and Q&A VERIFIED_DRAFT. The exported answer may still carry a review warning. [Local exact passes survive disagreement](../src/accuratejob/checks/sentence_verifier.py#L124-L155). Require 0000 and own=1 for unsupported edits and 1111 for supported edits.

- **New TC032, 076–079, 081.** For TC078, [the role parser](../src/accuratejob/checks/relations.py#L337-L374) identifies weather data, sales as beneficiary and SQL as method. The parent reports object mismatch. Head reports none. [Recombination](../src/accuratejob/checks/relations.py#L219-L245) permits a noun from “for” to modify the preceding object. Keep the data type tied to the source while preserving the tool. Compare TC080/082–083 and true TC095–096.
- **Inherited TC001–015, 017–024, 026–028, 034–039.** The author reports eight misses. Only five distinct examples are spelled out across the handoff, PR and changelog. All five reproduce as TC001–005. The remaining probes are independent. Managing files becomes managing people, the assistant becomes the CEO, a page becomes an app, and radiologists' training becomes mine. TC038 removes the ambiguity of TC005 with “a tool whose accuracy was 95%”. The model still acquires 95%. Require the same actor, direct object, final recipient and measured entity. Keep TC016/025/029–031 blocked and TC046–053/070 supported.
- **Inherited TC041, 084, 086–087.** “Used SQL to validate invoices and Python to validate claims.” allows SQL on claims while rejecting the true Python sentence TC068. [Compare each action](../src/accuratejob/checks/relations.py#L501-L542) with its own object and tool together. Keep TC067 and block TC085/088.

## P0 · Eligible jobs lost

- **22 new drops.** F001–009 change keep (–,–) to drop (5,–). Employees qualifying for dental coverage and receiving a bonus face no hiring minimum. [The first benefit](../src/accuratejob/filters.py#L245-L261) falls outside a pay list. F023–029/031 change note (–,6) to drop (6,–) even when graduates are invited directly and “outside” describes office hours or Toronto. F033–034/036/038–039 do the same when “different” describes a program manager or budget. [Resolve what is excluded](../src/accuratejob/filters.py#L152-L205). Preserve F010–017, 030, 032 and 035.
- **Ten inherited drops.** F018–019/021–022 are vacation after hire or probation, F041/044/046 waive years for high-GPA groups, F110/113 lose Analyst I before a longer Analyst II label, F117 loses a joint preference. Use the year pairs in the CSV. F119 correctly notes a master's degree preference.
- **Six Greenhouse drops with a Toronto office.** New `Hybrid - ad hoc` and `Hybrid - variable` change ok 1/1 to empty 0/0. Inherited `hybrid (as agreed)`, `Hybrid (As Agreed)`, `Hybrid (No Commute)` and `Hybrid (Quarterly Travel)` drop too. `Hybrid (as agreed)` survives. [Capitalization and splitting](../src/accuratejob/ats.py#L216-L231) still override the office. Preserve Toronto for mode-only labels even if the label is retained too.

## P1 · Hard limits, true edits and sites

- **20 relaxed limits.** F051–056 newly note (–,6) instead of dropping (6,–). [A trailing person](../src/accuratejob/filters.py#L502-L520) turns “the typing speed of applicants” into a waiver of experience. F057–059/061 still relax for no interns or zero applicants, F064–065/067/069 for an excluded job. F075/081/087/093/099/105 still keep (–,–) despite binding employment before “and be eligible for a signing bonus”. Restore drop (5,–), as with “receive” in F072.
- **16 supported edits lost, all 0000 with own=1.** New TC068/089–090/092–094 lose the second tool and action. TC056–061/065/073–074 and TC091 were already lost. Compare the clinic with finance, or move Python before the beneficiary (TC055/057/064–065). Preserve supported reductions. An isolated purpose “to produce” alone does not prove completion. TC054 explicitly states completion and passes.
- **Eight inherited false inclusions.** `Hybrid (boston)` with Toronto returns both, ok 1/1. `Hybrid (Boston)` and `hybrid (boston)` give empty 0/0. Other variants include “in boston”, “boston office” and “On-site (new york)”. [Office fallback](../src/accuratejob/ats.py#L839-L847) must respect explicit geography regardless of case.
- **Seven employer misses.** Six inherited Lever cases still say “role at Wattpad” without a WEBTOON warning, including “Your employer of record is WEBTOON.” and “You will be employed by WEBTOON remotely.” Newly, “You will be paid through PayPal.” suggests PayPal as employer. [Distinguish payment channels from hiring](../src/accuratejob/employer.py#L95-L128). Flag conflicts or use neutral wording.
- **Eleven inherited namesakes.** Dry runs into a missing path return (1, True) for known wrong pairs including Super.com+CA, Super.com Inc.+Canada and Solace.&Canadian Software. [Normalization](../src/accuratejob/directory.py#L194-L211) misses abbreviations, cities and stacked punctuation. Require (0, False) and preserve the explicit identities and alternate board. No shipped entry changed.

## P1 · Deadlines

1. **Two 3600-second replies half a second apart.** A spawned process starts first and answers second. Wall time is simulated time + 0.75. The later deadline 3601.25 is durable in the main file or a fallback note. At simulated 3600, [catch-up](../src/accuratejob/ats.py#L319-L327) ignores the half-second extension. Success [clears the deadline](../src/accuratejob/ats.py#L345-L379) to `{}`, including the note. A fresh client sends at 3600.25. Both must wait until 3600.5. The locked case also fails on the parent. The fallback is new. Both storage paths pass 900/3600 and 3600/3602. Compare actual deadlines without discarding positive extensions.
2. **One simulated EIO erases an unrelated hour.** At 0 Greenhouse stores 3600.75. At 1 a fresh Lever client fails to read the main file once. [The cache](../src/accuratejob/ats.py#L275-L286) remembers an empty mapping with the current file identity. The locked merge writes only Lever 901.75. After clearing process memory, Greenhouse sends at 2. Both trees fail. The no-fault control retains both. Retry the read under lock or keep the new record separately and defer while the prior state is unknown. This is separate from a permanently unwritable disk.

## P2 · Frozen directory and limits

The parent and head share Git blob `f30f4546bb74cc5af1964bd2308ba7e115cff36b`. Rebuilt head into a missing file from `0b4c90a:company-directory.csv`, `docs/directory-sites.csv` and shipped approvals. **1,710 + 26 − 234 = 1,502** (186 large, 489 medium, 827 small). Byte-identical, zero differences, 1,502 registry keys, zero problems. SmartRecruiters Example rejected for import, allowed personally, zero shipped. All unread counts 0–1,502 pass with emphasis from 151. Synthetic manifest and notice distinguish 84 errors, one partial, 1,417 empty.

Membership matches the PR and both languages of README, changelog, release and download pages. Retain existing wording, size, cloud, app and disk caveats. No new P2 request. The author's live observations remain historical. No new sweep, keys, scoring implementation, PR edits, merge, tag or release. G13 stays deferred. AJ-293 is final at `6df7822`.

## Reproduction and self-summary

In this review checkout on Unix, use the project environment with dev, UI and cloud dependencies, plus the pinned Git objects. Run commands independently. The last three intentionally fail on this head with 113 IDs, 32 site checks and three timing checks.

```sh
D="$PWD/docs"
A="$(mktemp -d)"
git archive 4ebb61f docs/aj249_replay.py docs/AJ-249-files.csv docs/AJ-249-filters.csv | tar -x -C "$A"
git archive 7198ff9 docs/aj258_replay.py docs/aj258_sites.py docs/aj258_waits.py docs/AJ-258-files.csv docs/AJ-258-filters.csv | tar -x -C "$A"
git archive 6093213 docs/aj289_replay.py docs/aj289_sites.py docs/aj289_waits.py docs/AJ-289-files.csv docs/AJ-289-filters.csv | tar -x -C "$A"
export PYTHONPATH="$PWD/src:$PWD/tests:$A/docs"
python -m pytest -q -rs
python "$A/docs/aj249_replay.py" target
python "$A/docs/aj258_replay.py" target
python "$A/docs/aj289_replay.py" target
python -m pytest -q "$A/docs/aj258_sites.py" "$A/docs/aj289_sites.py"
python "$A/docs/aj289_waits.py"
python "$D/aj295_replay.py" 0966537 --original
python "$D/aj295_replay.py" target
python -m pytest -q "$D/aj295_sites.py" --tb=short
python -m pytest -q -s "$D/aj295_waits.py" --tb=short
```

For the parent, keep D and A, switch to a separate 79bba33 checkout and reset PYTHONPATH there. Run both AJ-289 and AJ-295 replay scripts with `79bba33` and then `target`, omitting `--original`. Use `-k 'not note'` on AJ-295 waits. For a repair, run target and site/wait checks against the changed tree. Keep the snapshots fixed.

**For Iris and Claude.** I verified the original fixes, compared both trees and supplied paired regressions and controls. Return P0 and P1. The weakest area is assigning each noun, tool and metric to the right action. The same source permits the false SQL edit and suppresses the true Python edit. These are selected English fixtures with simulated checkers and clocks. Only five of the author's eight exact examples were available. Recheck the paired cases together before accepting another change.
