# AJ-289 · Independent review of PR #3 at 79bba33

[简体中文](aj289-spec.zh-CN.md) · [AJ-258 checklist](https://github.com/NotMyFault8/AccurateJob/blob/7198ff9/docs/aj258-spec.md) · [Filter evidence](AJ-289-filters.csv) · [File evidence](AJ-289-files.csv) · [Replay](aj289_replay.py) · [Sites](aj289_sites.py) · [Waits](aj289_waits.py)

**Return for fixes. Keep PR #3 on hold.** AJ-278 closes every reported AJ-258 P0/P1 example under its original conditions. The broader guarantees still fail. Start with TB001, Z001 and the mixed-case Toronto label. Even with a working file lock, a shorter reply can erase a longer wait.

**TB001** starts with “Validated customer records and sales forecasts in separate projects.” The draft says “I validated customer records for sales forecasts.” The new purpose connects two explicitly separate projects. On the parent, none of the four files contains it and Q&A restores the approved answer. On head all four contain it, even when the checker rejects it. TB075 actually states that purpose and must survive.

## Evidence and scope

I fetched PR head `79bba33af0ead89f01c98593b6f6469dc1053fc2` and `codex/aj258-spec` at `7198ff9f82266fa0124ff7fc085ebba8709d28f3`. I read the [diff](https://github.com/NotMyFault8/AccurateJob/compare/67d3491...79bba33), the [PR](https://github.com/NotMyFault8/AccurateJob/pull/3) and [handoff](handoff.md#L144-L179). I used a clean worktree and a parent archive at `67d34919a94d819925dc0fafca918464361f0b69` on December 26, 2026.

- macOS, Python 3.12.16, ReportLab 4.5.1, pypdf 7.4.2. Full offline suite with loopback enabled **6,131 passed, 3 optional DSPy skips**. Ruff on src and tests and `git diff --check 67d3491 79bba33` passed. [Ubuntu and macOS tests](https://github.com/NotMyFault8/AccurateJob/actions/runs/52000227436) both showed success. [App build](https://github.com/NotMyFault8/AccurateJob/actions/runs/52000227548) was queued when checked after two reported queue cancellations. AJ-288 owns it. No wait, rerun or build credit here.
- AJ-278's 865 tests passed on head. Copying its test module and two CSVs alone to the parent gave **429 failed / 436 passed**. The handoff reports 428 failures. I observed 426 outside the five concurrency tests and three in that group, including the six-writer test. Scheduling can affect that count. Use the controlled ordering below.
- The pinned AJ-258 parent snapshot matched. Targets went from **59/123 → 0/123** filter misses and **51/80 → 0/80** file misses. Sites went from **25 failed / 35 passed → 60 passed**. I matched the original IDs, inputs and targets to the embedded tables and checked all 123 + 142 year pairs, including X1–48.
- New tables contain selected offline cases and paired controls, including repeated historical baselines. Each ID counts once across checker modes. A regression means the parent met the target and head missed it. Counts describe these probes, with related variants, and give no estimate of live frequency.

| Additional probes | Parent misses | Head misses | Regressions | Repaired |
|---|---:|---:|---:|---:|
| P0 eligible jobs dropped | 27 | 27 | 11 | 11 |
| P0 unsupported edits delivered | 69 | 52 | 12 | 29 |
| P1 binding years relaxed | 23 | 13 | 4 | 14 |
| P1 supported edits lost | 19 | 22 | 6 | 3 |

The 90 filters and 150 file cases give **40 and 74 misses** on head. Site probes are separate, **34 failed / 27 passed** on head against 31/30 on the parent. Timing probes follow separately.

## P0 · Jobs and years

Three-year ceiling, `note` retains the job. Pairs show required and uncertain years, – for None.

| AJ-258 | Head and closure |
|---|---|
| Y001–004 and Y009–019 | All note (–, 6), including Y002 in Toronto, waivers, application documents and this internship. |
| Y005–008, Y020–025, Y026–029 | Four preferences note (–, 5), six levels note (1, 6), four benefits keep (–, –). |
| Y060–123 controls | 8 keep, 30 note, 26 drop. All 123 including P1 give 12 keep, 55 note, 56 drop. |
| AJ-249 | First 94 give 29/42/23 keep/note/drop. X1–48 give 6/24/18. All match, including X3–6, X17–18 and the X31–48 hard limits. |

**Eleven new drops, all note (–, 6) → drop (6, –).** Z001–006 add “in a different office”, another location or a separate start date to the same program. [The check](../src/accuratejob/filters.py#L177-L191) scans the entire tail for “different” and similar words. Z007 says “that same summer placement program” after “summer internship program”. Resolve what differs before rejecting identity. Z008–010 waive the requirement for high-GPA applicants or top graduates with a high GPA. [The object check](../src/accuratejob/filters.py#L486-L505) treats GPA as the waived requirement. Compare Z046–048. Z011 explicitly invites graduates to “this student position”, excluded by [the job pattern](../src/accuratejob/filters.py#L152-L155).

**Sixteen inherited drops.** Z012–013 still refer to the program. Z014–015 and Z017 have an internal “and” in a joint preference, such as “research and development” (Z016 passes). Z018–022 lose Analyst I before “yrs. Analyst II in Toronto requires …”. Z023–026 tie extra vacation to hiring. Z027–028 confirm the disclosed pay-scale and student cases. Keep the entry route visible, preserve (1, 6) for levels and treat benefit-only thresholds as optional. Guard against Z029–041 below.

## P0 · Delivered experience

Each case uses fictional Northwind data and fresh folders with agreement, explicit rejection and no checker response. Bits mean the draft sentence appears in `cover_letter.md`, extracted DOCX, extracted PDF and `answers.md`, in order. `own=1` means the full approved answer survived. A separate true sentence remained in each letter. [Reader](../tests/test_aj200_facts.py#L16-L22) · [Pinned writer](https://github.com/NotMyFault8/AccurateJob/blob/4ebb61f/docs/aj249_replay.py).

- **AJ-258 closed.** TA01–10 (tool), TA11–14 (frequency), TA15–28 (object), TA29–33 (purpose) and TA76–80 (multiple actions) go 1111 → 0000. TA37 and TA73–75 go 0001 → 0000. TA34–36 and TA38–47 stay closed. All 55 give own=1. All 25 supported TA48–72 give 1111, including restored TA48–56.
- **AJ-249 closed.** 33 unsupported give 0000 with own=1, 20 supported give 1111 including T13–14 and T22. C15–18 and C27 still give 1111, C25–26 and C33 give 0000. Those eight are inspection only.

**48 additional edits reach all four files, four reach Q&A alone.** All 52 lose the approved answer in all three modes. With agreement or rejection both deliveries say VERIFIED_DRAFT. With a missing checker the letter says EXTRACTIVE and Q&A says VERIFIED_DRAFT. A [local exact pass survives disagreement](../src/accuratejob/checks/sentence_verifier.py#L128-L155). Require 0000 and own=1 on every unsupported case.

| Cases | Evidence and acceptance |
|---|---|
| **TB001–012** | 0000 → 1111. TB001 changes from object mismatch to exact. [The purpose check](../src/accuratejob/checks/relations.py#L401-L436) tests “for” against inputs only for joins. Require affirmative evidence connecting the work to that purpose for every verb. Compare TB075–082. |
| **TB013–016**, TB017–020 | Four prior Q&A leaks spread to all letters (0001 → 1111). Four stay 0001. For TB017 the source assigns survey data to marketing and board reports to finance. The single sentence fails on recipient. Adding the approved sentence ending in “for weekly KPI reports” gives exact support for “I cleaned survey data for board reports.” [Neighboring sentences](../src/accuratejob/tailoring/rewriter.py#L391-L398) share a [recipient word](../src/accuratejob/checks/relations.py#L84-L89). Keep recipients and purposes local to the action. |
| TB021–032 | “The agency published” and “prepared by Alex” become first-person work. [Actor patterns](../src/accuratejob/checks/relations.py#L92-L105) miss these subjects. “While the agency …” passes the negative control TB094. Preserve TB138–143. |
| TB033–039 and TB040–045 | “To collate” or “to render” revenue reports makes them join inputs outside [the purpose list](../src/accuratejob/checks/relations.py#L245-L273). Reviewing test cases or reading results becomes testing the API. TB040 reproduces the disclosed example. Preserve TB059–065 and actual testing TB107–108. |
| TB046–049 and TB050–052 | SQL joins “during Python training” acquire Python as the method. A class meeting weekly makes an 800K+ join weekly. Bind method and cadence to their own actions. Compare TB119–124 and TB144–150. |

## P0/P1 · Locations and collection

- **Original Greenhouse labels closed.** All 25 location checks pass including all 12 repairs with Toronto (ok 1 raw / 1 final), both office orders, Multiple Locations and Boston exclusions. **Six new P0 drops** with a Boston office include `Hybrid - toronto`, `Hybrid - canada` and `On-site - vancouver` (ok 1/1 → empty 0/0). **Three new P1 inclusions** with a Toronto office include `Hybrid - boston` (0/0 → 1/1 as Toronto). [Capitalization](../src/accuratejob/ats.py#L201-L208) can discard a lower-case place when “Hybrid” is capitalized. Both `hybrid - toronto` and `Hybrid – Toronto` pass. Five mode labels still drop Toronto, including `Hybrid (Some Travel)` versus passing `Hybrid (some travel)`. Preserve explicit geography regardless of case and use [offices](../src/accuratejob/ats.py#L770-L778) for mode-only labels.
- **Phenom, California and Eightfold closed.** Calgary alone, AB and Alberta with Canadian detail resolve in two calls under defaults and Canada alone. Texas stays out. A positive count with jobId alone raises Unreadable, zero stays empty. All nine historic California feed cases pass, including Canadian Regina and London. Ontario, CA, 91761 requires an explicit match. Missing/boolean ID or [None] locations preserve 1 and 3 (partial 2/2, three calls). Toronto beside None and timestamps 10²⁵ and 10⁴⁰⁰ give ok 3/3, four calls.

## P1 · Binding years, true edits, employer and namesakes

- **Y030–035 and Y045–050** now drop (6, –). **Y036–044 and Y051–059** drop (5, –). **Z029–032 newly relax** from drop to note even for “this internship, not for this role”. Apply the exclusion to the invitation. Z033–036 still note for “absolutely no one” or applicants’ typing speed. Z037–041 keep despite a binding employment condition before a bonus. Compare “full time employment” with hyphenated Z078 in [the pay rule](../src/accuratejob/filters.py#L230-L250).
- **TB053–058 newly lost** (1111 → 0000, own=1). “Cleaned survey data for finance using Python” loses “I cleaned survey data using Python.” Moving “using Python” before “for finance” passes TB136. [Roles](../src/accuratejob/checks/relations.py#L311-L318) keep the tool under purpose after the beneficiary. TB059–074 also lose true edits on both trees, including sales orders, reversed inputs, SQL and regional differences. TB071 alone passes with agreement on both, recorded in the override columns. TB131–135 retain the selected against/between/among controls and TB109–118 block transfers across three actions.
- **Employer.** Workday keeps Danaher and flags Beckman Coulter Diagnostics / Cytiva Sweden AB in two calls. All 12 original Lever checks pass, including six prior omissions and Slack. In nine additional cases on both trees one call produces “role at Wattpad” without the WEBTOON warning. “Your employer will be WEBTOON. You will support Wattpad.” loses the conflict because [the owner occurs elsewhere](../src/accuratejob/employer.py#L105-L122). “Your employer will be WEBTOON for this position.” misses the ending rule. Three channel descriptions still flag Slack. Prefer explicit hiring evidence, ask for confirmation or use neutral wording.
- **Namesakes.** All original exclusions including the six prior misses hold. Solace（医疗导航） and Ritual（加密 AI） remain allowed. Eight further names still yield (added=1, ready=True) on a missing path on both trees, including `Super.com+Canada`, `Super.com. (Canada)` and `Solace&Canadian Software`. [Normalization](../src/accuratejob/directory.py#L194-L209) retains attached signs and trailing periods. Reject the known wrong name/board pairs while preserving explicit identities, Super Technologies and other boards. No shipped row changed.

## P1 · Concurrent waits

**Original races closed.** Parent AJ-258 forces two replaces and gets two early calls. On head the first writer pauses at replace until the second actually hits the lock. Both family deadlines persist at 3600.75, and 3600 wins over 900 within Greenhouse. No calls at 1 or 901 respectively, one at 3600 with wall clock t + 0.75. Serial processes at 0/1/3600 send 1/0/1. The 600 and GMT 300 controls send at [0,600] and [0,300]. At 601 the same client defers at 2, another waits to 601. Pre-existing and restarted clients respect 3600. The 604802 and 30-day cap checks pass.

**Longer deadline erased on both trees.** In [the new probe](aj289_waits.py), an in-flight Greenhouse request receives a short 429 after a spawned process has stored 3600. With 900, [the merge](../src/accuratejob/ats.py#L303-L315) sets `_known=3600.75` but [the local hold](../src/accuratejob/ats.py#L336-L359) ends at 900. [Catch-up](../src/accuratejob/ats.py#L262-L270) sees a known deadline. The original caller sends at 901, success clears the file to `{}`, and a fresh client sends at 902. With 300 the automatic retry sends at 300 and a fresh client at 302. Require silence until 3600 for both and retain the file until expiry. Derive the local hold from the merged deadline.

**Lock unavailable, new loss.** Injecting ENOTSUP on flock logs a warning. The process remembers at 1, the file is absent, and a fresh client after clearing memory sends at 2. The parent persists the deadline in this single-writer case. The documented five-second lock timeout also leaves memory only. Provide durable independent records or defer when persistence fails. This was a simulated filesystem error.

## P2 · Frozen directory and disclosures

Both trees rebuilt from `0b4c90a:company-directory.csv` and `docs/directory-sites.csv` with the shipped approval list into a missing file. **1,710 + 26 − 234 excluded = 1,502** (186 large, 489 medium, 827 small). Zero differences, byte-identical Git blob `f30f4546bb74cc5af1964bd2308ba7e115cff36b`, 1,502 registry keys and zero problems. SmartRecruiters Example is refused for the directory and accepted in personal settings, zero shipped. All 0–1,502 unread counts pass with emphasis from 151. The synthetic manifest and discovery notice separate 84 errors, one partial and 1,417 empty.

The PR and bilingual README, changelog, release and download pages agree on membership. The PR qualifies both earlier assurances and marks AJ-097's 14 items resolved. “1 companies”, the ten-name ellipsis, 30 MB limit, cloud and app caveats remain disclosed. The author's 1,418 responses and 84-company/1,584-posting comparison are historical evidence. No new live sweep, timing or size measurement. No P2 repair requested.

## Reproduction and self-summary

Use the dev, ui and cloud dependencies, Git objects above and a Unix host. Start in the AJ-289 checkout. Run each probe independently. For the parent, switch to a separate checkout before setting PYTHONPATH and substitute 67d3491 for 79bba33. Use the old waits script only on the parent because its barrier is inside the new lock.

```sh
D="$PWD/docs"
A="$(mktemp -d)"
git archive 4ebb61f docs/aj249_replay.py docs/AJ-249-files.csv docs/AJ-249-filters.csv | tar -x -C "$A"
git archive 7198ff9 docs/aj258_replay.py docs/aj258_sites.py docs/aj258_waits.py docs/AJ-258-files.csv docs/AJ-258-filters.csv | tar -x -C "$A"
export PYTHONPATH="$PWD/src:$PWD/tests:$A/docs"
python "$A/docs/aj249_replay.py" target
python "$A/docs/aj258_replay.py" target
python -m pytest -q "$A/docs/aj258_sites.py" --tb=short
python "$D/aj289_replay.py" 79bba33
python "$D/aj289_replay.py" target
python -m pytest -q "$D/aj289_sites.py" --tb=short
python "$D/aj289_waits.py"
```

**For Iris and Claude.** Both AJ-289 snapshots match all recorded values. The last three commands intentionally exit nonzero on head (114 IDs, 34 site checks, four early calls plus one without flock). I verified the original fixes, isolated the new failures and supplied paired controls to catch overcorrection. Return the P0/P1 items, replay both generations and rerun the suite and CI after repair. AJ-288 handles the build. G13 remains deferred without a key request. Scoring parameters await Jimin. Review files only, no PR code, scoring or directory edits, merge, tag or release.
