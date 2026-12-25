# AJ-212 · Independent review of AJ-208 on PR #3

[简体中文](aj212-spec.zh-CN.md) · [Reviewed head](https://github.com/NotMyFault8/AccurateJob/commit/36ec0628f6829a808d729d395e8d2448111a7838) · [Changes from d17607e](https://github.com/NotMyFault8/AccurateJob/compare/d17607e...36ec062) · [AJ-200 criteria](https://github.com/NotMyFault8/AccurateJob/blob/c892cc9/docs/aj200-spec.md#L1-L111)

**Return for revision.** A three-level posting now loses its junior route. A draft can turn 800K sensor readings into 800K reports and deliver the claim in Markdown, Word and PDF. Fix these first. Keep G15 open and repeat the delivery checks for G16 and G20.

| Original priority | Closed | Partial, keep open |
|---|---|---|
| P0 | None | P0-1 through P0-5 |
| P1 | P1-3 | P1-1, P1-2, P1-4, P1-5 |
| P2 | P2-1 | P2-2 |

**Two of twelve closed.** Partial means the repair has evidence but a counterexample remains. Two additional P0 regressions below are linked to P1-1 and P1-5 and counted outside the twelve. AJ-207 belongs to AJ-211. No closure credit here for its four P0 or seven P1 items.

## Evidence and scope

- Confirmed `refs/pull/3/head` at `36ec0628f6829a808d729d395e8d2448111a7838`. GitHub [Ubuntu and macOS tests](https://github.com/NotMyFault8/AccurateJob/actions/runs/51845784531) and [macOS app build](https://github.com/NotMyFault8/AccurateJob/actions/runs/51845784543) all succeeded on this SHA.
- Isolated Git archives, macOS, Python 3.12.16, each revision's `src` and `tests` first on `PYTHONPATH`. Head suite **3,571 passed, 3 optional DSPy skips**. Ruff and `git diff --check d17607e 36ec062` passed. The suite includes 147 new filter, 23 fact and 53 app tests. The handoff filter command separately passed 1,072 tests.
- Replayed all [81 original inputs](https://github.com/NotMyFault8/AccurateJob/blob/c892cc9/docs/AJ-200-filters.csv) including line breaks. All texts and head decisions match `tests/test_aj200_filters.py`. Keep / note / drop changed from 27 / 24 / 30 to 35 / 32 / 14. Of 30 former drops, 24 now pass. Eight former passes now drop.
- [37 selected comparisons](AJ-212-filters.csv) include controls and deliberately difficult cases. Against the expected decisions, 16 eligible or ambiguous jobs drop, including four new drops (17, 19, 20, 29). Five hard minimums pass. These counts describe the fixtures only. Row numbers below refer to this CSV unless marked AJ-200.
- Reproduce with `PYTHONPATH=src:tests` and `from test_eligibility import look, experience`. For each CSV text `s`, compare `look(s)[1]` and `experience(s)` (required, unclear). Default Toronto Data Analyst, BSc, Canadian citizen, three-year limit. Keep passes silently, note passes for review, drop excludes. All file locations below are at the head under `src/accuratejob` unless specified.

## P0 · Eligible jobs and unsupported claims

### P0-3 · Partial. A third level can disappear

[filters.py 261–268](../src/accuratejob/filters.py#L261-L268), 359–364, 418–447. AJ-200 #8, 25 and 31 now give notes, including a zero-year route. Row 19 is a **new false rejection**.

> 7+ years of experience for Senior, 10+ for Staff, 2+ for Junior.

Before, note `(None,7)`. Now, drop `(7,10)`. `one_requirement` inserts “years” after 10+ only. The substitution consumes the first explicit unit. The second omitted unit never reaches the level comparison. Adding “years” after 2 gives note `(2,10)`. Using “or” or zero also fails (17, 20). “Junior: 1+.” only works after the explicit senior minimum (13–15).

**Accept when** every route survives abbreviation and reordering, including zero. Require notes with `(2,10)` or `(0,10)` here. Keep the strict two-level control (22) and single senior minimums. Mentoring junior employees does not create another opening.

### P0-5 · Partial. New combinations reach all three files

The two AJ-200 sentences about presenting weather data and writing reports for the product team went from present in all three formats to absent in all three. The supported churn presentation and original SQL sentence survived. The 9 negative and 5 positive export tests pass. The following extensions use the same fictional Northwind intern and agreeing checker.

| Exact model sentence | d17607e → 36ec062, all three files | Evidence gap |
|---|---|---|
| I wrote 800K+ reports and presented churn findings to the product team. | absent → present | F004 counts sensor readings. It gives no count of reports. |
| I joined sensor readings with weather tables and presented these findings to the product team. | absent → present | “these findings” points to the join. F005 only records presenting churn findings. |
| I joined sensor readings with weather tables and presented the data to the product team. | absent → present | “Data” in the job title cannot establish what was presented. |
| I wrote 800K+ KPI reports. | present → present | The same number moves between objects within one bullet. |
| I wrote Snowflake SQL and presented churn findings to the product team. | absent → present | Positive control. Preserve both independent facts. |

**How to reproduce.** In a fresh temporary directory per case, call `out = letter(tmp_path, sentence)` from [test_invented_experience](../tests/test_invented_experience.py#L15-L52). Inspect `out.check.grounding`, `out.delivery` and [delivered(tmp_path, out)](../tests/test_aj200_facts.py#L15-L25). This reads the Markdown, joined DOCX paragraphs and extracted PDF text after package writing and export. On the base use the same delivery helper without importing the head-only `actions`. Check the actual sentence and `TRUE` in each file.

For the first three rows the head reports `proof=exact`, `status=PASS`, `VERIFIED_DRAFT`, `verification_complete=True`. Replacing the model's JSON response with `json_task(says("unsupported"))` also delivers all three. The objections appear in `disagreed`. The draft still requires human review. Nothing was submitted.

- [grounding.py 80–101](../src/accuratejob/checks/grounding.py#L80-L101), 246–269, 309 splits “and presented” without a repeated subject. “these findings” slips past the reference pattern. Independently supported fragments sharing an owner can earn “exact” together. A matching number anywhere in the bullet is insufficient to identify its object. [sentence_verifier.py 128–155](../src/accuratejob/checks/sentence_verifier.py#L128-L155) skips `judge` for an existing PASS. The later check in [letters.py 260–270](../src/accuratejob/tailoring/letters.py#L260-L270) repeats the same inference.
- **Answer path, both revisions.** Replace only the first sentence of `OWN` with table row two using `OWN.replace(OWN.split(". ")[0] + ".", sentence)`. Pass to `answer(tmp_path, text)` and write the package with `answers=[out]`. The altered text survives verbatim in `answers.md` as a verified draft.
- **Irregular verb, both revisions.** In a fixture copy replace the second bullet with “Archived the pricing report and read churn findings.” The head treats it as one action. “I read the pricing report.” reaches all files. Replacing “read” with “reviewed” in both source and claim blocks the false pairing. Both true churn variants survive.

**Accept when** the object, quantity, actor and recipient are supported together and references resolve to that evidence. Recheck after removing text. Where a rewrite cannot be grounded, remove it or restore the original answer. Test agreement, disagreement and missing verification, including the final artifacts. Preserve verbatim user material and the true two-action control.

### Remaining P0 filter cases

| Item and evidence of repair | Reproduction still failing | Acceptance |
|---|---|---|
| P0-1 partial · filters.py 165–189, 407. AJ-200 #54 and 60 pass, #79 counts six. | Row 1 “We require you to analyze 10 years of customer data and have 2 years of experience.” Both drop at ten. The later “experience” defeats both record checks within 60 characters. A sentence break gives two (3). Salary-only “qualify for the higher band” drops at five (4). | Bind each duration to its own phrase. Count two in 1–3. Ignore the pay threshold in 4–5. Keep AJ-200 #43 and 46 strict. |
| P0-2 partial · filters.py 261–268, 293–296, 434–445. AJ-200 #49–51, 53, 67 and 81 now pass with notes. | Row 7 “Minimum 5 years of experience or 2 for candidates with a degree.” Both drop at five. Inserting “years” gives a note. Separate waivers in 8–9 fail. Conversely the new rule weakens a six-year minimum when only the degree can be waived (12). | Note (2,5) for 7, note the exemption in 8–9. Apply a waiver only to what it waives. Drop 12. |
| P0-4 partial · filters.py 203–232. AJ-200 #16, 19 and 63 pass. | “5+ years of experience (preferred, not essential for this role).” Both drop at five (28). “for this role” remains after stripping preference words. “not compulsory” and “not a prerequisite” also fail (23–24). | Keep 23–28. Preserve a binding minimum with “banking preferred” or “not optional”. |

### Additional P0 regressions outside the twelve

1. **AJ-212-A · Current opening excluded** (overlaps P1-1). [filters.py 148–162](../src/accuratejob/filters.py#L148-L162). Row 29 “Minimum 6 years of experience. We welcome new graduates to our internship program, including this opening.” Note → drop. “this role” still yields a note. The exception for the current posting omits “opening”. Accept both with a note and retain the separate-program control.
2. **AJ-212-B · One unexpected Workday field loses the whole board** (overlaps P1-5). [ats.py 628–639](../src/accuratejob/ats.py#L628-L639), 927–933. Use the [workday fixture](../tests/test_aj200_app.py) with two Toronto Data Analyst details, Danaher as configured owner, first organization `{"name":"Danaher"}`, second raw `hiringOrganization` equal to `"Cytiva"` or `[{"name":"Cytiva"}]`. Run `crawl` with `FakeHttp`, one worker and no location limit. Three requests on both revisions. Base captures two jobs. Head calls `.get` on a string or list and captures zero with status error and count −1. Null still yields two. Normalize optional metadata per detail, preserve valid jobs and flag uncertainty. This is a simulated shape, with no claim about its live frequency.

## P1 · Requirements, settings and employer identity

| Item | Evidence and next acceptance test |
|---|---|
| P1-1 partial · filters.py 144–162 | AJ-200 #33, 35, 72 correctly drop. Row 31 “We welcome new graduates to our virtual career fair.” still turns a hard six-year minimum into a note. A fair must not relax this job's minimum. Pair with AJ-212-A. |
| P1-2 partial · filters.py 215–232 | AJ-200 #36, 70, 71 drop. In rows 34–36, “extra points awarded for Excel”, “Python is a bonus” and “Excel is a plus” silently erase explicit mandatory years. Drop all three. Keep optional years in 37. |
| P1-3 **closed** · ui/api.py 215–237, 382–390 | Temporary loopback App, probes off, auto profile and broken style YAML `habits: [`. POST /api/cloud-model/use for OpenAI returns 400, bytes and backups unchanged. After repairing style, effective choice is still Anthropic. One successful retry selects OpenAI with exactly one backup. Response matches the reread. |
| P1-4 partial · config.py 162–175, ui/api.py 595 | Original invalid nested values return 400 without writing. Valid qwen3 reloads. POST /api/config with YAML below returns 200, exact bytes saved, one backup. GET /api/architecture then returns 400. Same with `{}` instead of `[]`. The other four tested pages return 200. Check type before applying a default for empty values. Reject invalid containers by field name without writing. Preserve supported blank sections. |
| P1-5 partial · employer.py 81–95 | Confirmed matching Beckman evidence, owner blocklist and uncertain-name prompt. In `test_aj200_app.workday`, pair `"Cytiva Sweden AB"` with `SPOKEN`. Despite conflicting evidence, `letter_for` names Beckman Coulter Diagnostics without warning. With “You analyze data. Danaher is an equal opportunity employer.” the same entity silently becomes Danaher. Ask on unresolved conflicts. Retain owner, verified matches and one list call plus one per detail. See AJ-212-B. |

P1-4 input for the settings editor's `text` field

```yaml
active_model_profile: trial
model_profiles: {trial: {llm: {cloud: {backend: []}}}}
```

## P2 · Closure evidence

- **P2-1 closed.** [test_ending.py](../tests/test_ending.py#L438-L491) distinguishes an obedient child, removed after termination, from a live child retained for retry and cleared after a later exit. All 70 ending and two app exit tests passed. Cleanup code unchanged in this delta.
- **P2-2 partial.** [Handoff 54–71](handoff.md#L54-L71), 152–156 and 428 correctly identify AJ-097 cases 8–14, distinguish the receipt from AJ-126, separate author measurements and qualify the older CI. Confirmed the 28-line deletion and test change between 2a7c47b and dc76946. [Line 423](handoff.md#L423) still directs readers to the unrelated next table and says the original list is missing. Point it to AJ-208 §4 or mark that sentence superseded.

## Self-summary for Iris and Claude

I compared the two snapshots with identical fictional inputs, read back delivered files and checked saved settings through the UI server. The strongest new evidence is the change from a visible junior opening to a rejection and from absent claims to verified exports. Add the failing fixtures first, then rerun both matrices, delivery controls, full suite and all three CI jobs on the repaired SHA.

AJ-211 owns the [AJ-207 incremental review](https://github.com/NotMyFault8/AccurateJob/blob/c892cc9/docs/aj200-spec.md#L115). AJ-212-B shares the partial-result problem with 207-P1-1 on a different reader. Employer metadata also touches SuccessFactors and the common fetch path. This review establishes no closure for location handling, concurrency, cancellation, preflight or approved imports. No live company crawl, private corpus, real model or G13 run. B1 remains undecided. Only review documents and fixture evidence changed. No PR update, merge, tag or release.
