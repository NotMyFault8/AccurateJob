# B1 · Matching scores with sparse skill evidence

English · [简体中文](b1-spec.zh-CN.md)

**AJ-099 · Decision pending.** This is an implementation proposal against [PR #3 at 4e35c72](https://github.com/NotMyFault8/AccurateJob/tree/4e35c7239f47ad7451cabdc5d88c9ca2dd0be582). The original AJ-012 specification was unavailable (`docs/handoff.md:230`). Record the model owner’s choices before changing production scores. This document selects no formula, new weights, cutoff or rollout. Keep current behavior until a decision is recorded.

## 1. Reproducible baseline

In a temporary workspace use `score_job` and `route` with no model, no target roles or discovery searches, no experience gap, no overqualification and no calibration file. Give the candidate SQL, Python, Excel, Tableau and Docker. For a Data Analyst job list the first 1, 4 or 5 of these under `Nice to have:`. Fix the TF-IDF similarity at 0.11, which maps to 0.50 under the default bounds. Every listed skill matches directly. Scores below use default weights and cutoffs.

| Nice-only terms | Skill coverage | Overall raw | Score | Route |
|---:|---:|---:|---:|---|
| 1 | 0.600 | 0.558 | 3 | quick |
| 4 | 0.600 | 0.558 | 3 | quick |
| 5 | 1.000 | 0.792 | 4 | focus |

`skill_evidence.py:382–399` puts every missing row at 0.5 into the required group. With nice-only evidence that creates a synthetic required group, weighted 0.8 until the fifth row. For required-only jobs, coverage instead rises 0.6, 0.7, 0.8, 0.9, 1.0. An inactive group can also count toward the minimum. At weights (1,0) nice-only coverage jumps from 0.5 at four matches to 1 at five. These are observed results. Whether to change their ranking effect is a model decision.

## 2. Inputs and decisions

Source paths below are relative to `src/accuratejob/`. Retain the `matching.py:163–167` → `skill_evidence.py:317–399` path. Resolve aliases and negation first. Use one row per distinct canonical requirement in the posting. An explicit required mention wins over preferred mentions. Choose the single strongest supported link for each term. Repeated text, synonyms, multiple bullets and stories do not create additional votes. Count an explicitly requested skill with no evidence as zero. Never invent a row for a requirement the job does not contain.

For each group g in {must, nice}, let nᵍ count rows including gaps, and xᵍ be their arithmetic mean coverage in [0,1]. A missing group has no mean. Use existing minima M = 3 when a verified, countable checklist exists and M = 5 on the rules path, including empty or unusable checklists. Distinguish this from model availability. The following comparisons hold the neutral point 0.5 and both minima fixed.

For both candidates, retain only nonempty groups of positive weight, then normalize their weights to sum to 1 (pᵍ). Only retained rows count toward confidence. Empty input returns 0.5. When all present groups have zero weight, choose **observed** (use the sole present group with weight 1, preserving the intent of the current zero-denominator fallback) or **neutral** (return 0.5 so an ignored group contributes no preference). A configured pair (0,0) is always invalid. An omitted weight inherits its own default.

Define `S(x,n) = 0.5 + min(1, n/M) × (x − 0.5)`. Shrink toward neutral for sparse data, including sparse negative evidence. All three choices below remain open.

| Candidate | Skill score | Benefit | Cost |
|---|---|---|---|
| Existing | Current padding in must | Preserves historical order | Nice-only discontinuity and inactive rows affect padding |
| A · pooled count | `S(Σ pᵍ xᵍ, Σ nᵍ)` | Same treatment for either single group. Existing group averages take full effect at M total rows | Many nice rows can give a single must row full influence |
| B · per-group count | `Σ pᵍ S(xᵍ,nᵍ)` | A large group cannot inflate confidence in a small one | More shrinkage for mixed jobs. One missing must may be softened even with many nice matches |

Before activation, record the formula (existing/A/B), zero policy, M and neutral point, cross-component overlap policy (§5), scoring version, comparison cohort, acceptable changes in tier counts and held-out outcomes, owner and date. Compare all options on the same frozen rows and calibration bounds. Report the jobs crossing 3 or 4, top-k churn, missing-must cases and sample size. With too few labeled outcomes, report uncertainty. No automatic promotion.

## 3. Expected skill scores

Every cell is **existing / A / B**. Values are displayed to four decimals. Inputs are per-term coverages, ∅ means absent, weights are must then nice. The table uses observed fallback. Under neutral fallback both candidate values in rows 15–17 become 0.5000 for both minima. All other candidate values stay unchanged. These are skill components before overall scoring and caps.

| # | must | nice | weights | M=3 | M=5 |
|---:|---|---|---|---|---|
| 1 | ∅ | ∅ | 0.8,0.2 | 0.5000 / 0.5000 / 0.5000 | 0.5000 / 0.5000 / 0.5000 |
| 2 | 1 | ∅ | 0.8,0.2 | 0.6667 / 0.6667 / 0.6667 | 0.6000 / 0.6000 / 0.6000 |
| 3 | ∅ | 1 | 0.8,0.2 | 0.6000 / 0.6667 / 0.6667 | 0.6000 / 0.6000 / 0.6000 |
| 4 | 0 | ∅ | 0.8,0.2 | 0.3333 / 0.3333 / 0.3333 | 0.4000 / 0.4000 / 0.4000 |
| 5 | ∅ | 0 | 0.8,0.2 | 0.4000 / 0.3333 / 0.3333 | 0.4000 / 0.4000 / 0.4000 |
| 6 | 1,1,1,1 | ∅ | 0.8,0.2 | 1.0000 / 1.0000 / 1.0000 | 0.9000 / 0.9000 / 0.9000 |
| 7 | ∅ | 1,1,1,1 | 0.8,0.2 | 1.0000 / 1.0000 / 1.0000 | 0.6000 / 0.9000 / 0.9000 |
| 8 | ∅ | 1,1,1,1,1 | 0.8,0.2 | 1.0000 / 1.0000 / 1.0000 | 1.0000 / 1.0000 / 1.0000 |
| 9 | 1 | 0 | 0.8,0.2 | 0.6000 / 0.7000 / 0.6000 | 0.5000 / 0.6200 / 0.5600 |
| 10 | 1,1,1 | 0 | 0.8,0.2 | 0.8000 / 0.8000 / 0.8667 | 0.7000 / 0.7400 / 0.7200 |
| 11 | 0 | 1,1,1,1 | 0.8,0.2 | 0.2000 / 0.2000 / 0.4667 | 0.2000 / 0.2000 / 0.5000 |
| 12 | 1,0,0.5 | 1,0.5 | 0.8,0.2 | 0.5500 / 0.5500 / 0.5333 | 0.5500 / 0.5500 / 0.5200 |
| 13 | 1 | 0 | 1,0 | 0.7500 / 0.6667 / 0.6667 | 0.6250 / 0.6000 / 0.6000 |
| 14 | 1 | 0 | 0,1 | 0.0000 / 0.3333 / 0.3333 | 0.0000 / 0.4000 / 0.4000 |
| 15 | 1,1,1 | ∅ | 0,1 | 1.0000 / 1.0000 / 1.0000 | 0.8000 / 0.8000 / 0.8000 |
| 16 | ∅ | 1,1,1,1 | 1,0 | 1.0000 / 1.0000 / 1.0000 | 0.5000 / 0.9000 / 0.9000 |
| 17 | ∅ | 0 | 1,0 | 0.5000 / 0.3333 / 0.3333 | 0.5000 / 0.4000 / 0.4000 |
| 18 | 1,1,1 | 0,0,0 | 0.5,0.5 | 0.5000 / 0.5000 / 0.5000 | 0.5000 / 0.5000 / 0.5000 |
| 19 | 1 | 0 | 0.4,0.1 | 0.6000 / 0.7000 / 0.6000 | 0.5000 / 0.6200 / 0.5600 |

Use rows 7–8 to detect the discontinuity, 9–11 to distinguish the two formulas, 13–14 to isolate zero-weight rows, and 9 versus 19 to check scale invariance. In row 7 at M=5, A and B yield 0.9. The §1 fixture then yields `(0.35×0.9 + 0.25×0.5)/0.60 = 0.73333…`, score 4 and focus. A change can therefore increase the number of focus jobs even with unchanged weights. For row 11 at M=5, A yields 0.2 and B yields 0.5, crossing the rules-only coverage cap at 0.4. Other caps can still apply.

## 4. Configuration and integration

`config.py:99–104` currently applies `or {}` before validation. Reproduced silent acceptance of `false`, `0`, `[]` and `""`. Default only a missing key or explicit null to an empty mapping, preserving current null compatibility. Accept `{}` and partial mappings, filling must=0.8 and nice=0.2 independently. Reject non-mappings, unknown or duplicate keys, booleans as numbers, strings, null members, nonfinite or out-of-range numbers and zero total after filling defaults. Do not require a sum of 1. For example `{must: 0}` means (0,0.2). Reject malformed settings before backup or mutation and identify the field without echoing its contents. Apply the same validation to CLI, UI and programmatic settings. Include `local_models._set_top` and `settings_form.apply` in duplicate-key tests before parsing loses the first occurrence.

Keep `skill_evidence.coverage_score` the shared calculation. `matching.skill_coverage` is a compatibility helper. `matching.score_job:630–714` is the final scorer. Build the skill rows once, use the minimum for the actual path, and expose diagnostics through a trailing optional field in `models.MatchReport` or `match_detail` with a legacy default. Suggested fields include version, policy, minimum, group counts and means, effective weights, fallback, pre-cap score and applied caps. Keep `components` numeric because `report.py:121–125` formats every value as a number. No extra profile text, prompts or provider calls.

Keep the existing integration fixed in comparison runs. Skills/semantic/checklist weights are 0.35/0.25/0.40. Normalize available components only. Under three counted checklist rows multiply the checklist weight by row count divided by 3. Without a countable checklist, use the rules path and add the existing 0.20 title weight only when available. Keep the separate 70/20/10 checklist calculation unchanged. Preserve current component rounding to three decimals, then compute `min(cap, 1 + int(4 × raw + 0.5))` from the unrounded aggregate. Store the existing three-decimal raw result. Never derive stars again from the displayed value.

## 5. Double counting and facts

Keep `matching._once`, `check_requirements` and the skill resolver. A row updates one skill mean once. Mark overlapping skill and checklist rows by canonical term and source for inspection. Keep the current component blend as the control. Do not add a bonus for a linked checklist row or another penalty for the same missing skill. For an optional separate comparison, exclude only pure duplicate skill rows from checklist scoring, keep the evidence visible and recompute count, reliability, caps and fallback from remaining rows. This changes the model path and requires a separate decision. Never remove a compound requirement solely because one word overlaps.

Keep hard filters upstream. Retain waivers, years fit and the existing experience ceiling. Take the lowest applicable cap once. Preserve the rules coverage cap below 0.4, the no-evidence cap, unavailable degree and at-least-half-unmet required checks. Test exact boundaries. Neither a high similarity nor a new skills formula may override an eligibility exclusion.

`skill_evidence.tier` uses have ≥0.8, related ≥0.3 and <0.8, gap <0.3. Preserve the exact quote and `via` source. Related can affect numeric coverage only. It must stay out of matched skills, addable claims, direct proof, the fact allow-list and letter selection. Even a derived have link does not authorize new wording. Keep `routing.py:153–191`, `tailoring/__init__.py:55–60`, `checks/facts.py` and `tests/test_skill_evidence.py:191–225` aligned. For an XGBoost project, show the original source and keep the inferred forecasting label out of claims. Never mutate the profile or add an invented skill to an export.

## 6. Cache and safe rescoring

1. **Separate extraction from scoring.** `skill_evidence.py:179–181,213–226,257–275` caches model evidence by model directory, prompt version and term. `matching.py:600–628` caches requirements by model, system prompt and input prompt. Reuse valid extraction results when only aggregation changes. Recheck every quote against current materials. Change extraction keys or versions for changed extraction semantics or schema. Do not assume `--refresh-llm` also refreshes the evidence table. Verify the two caches independently. A failed extraction must not write a valid empty answer.

2. **Identify stale results.** Missing score version means legacy. Store an effective scoring version plus a local fingerprint of scoring inputs in `match_detail`. Include policy, minima, weights, evidence rules, aliases, model identity, job and relevant candidate revisions, semantic bounds and caps. Track route settings separately. Changes to thresholds alone require rerouting. Compare policies with the same semantic bounds since `pipeline.py:152–156` can recalibrate after scoring. Separate calibration cohorts by version and backend. Do not overwrite historical outcomes.

3. **Enumerate unfinished work explicitly.** `db.py:133–161` can omit low-scoring rows. `pipeline.py:109–118` expands `--rescore` over rediscovered jobs. To migrate an approved version, union ordinary pending jobs with stale, unpackaged new/scored/deferred/filtered_out rows, including older scores below the current threshold even when absent from the latest fetch. Deduplicate by canonical ID. Recheck filters and closed state before scoring. Preserve form details. Record counts and skipped reasons. Separate comparison runs from live queue generation.

4. **Commit consistent results.** Preserve `db.update(..., pending_only=True)` and guard against a newly attached package or a manual status change at write time. Persist score, raw value, components, detail and route from one computation. A newly failed filter clears stale scores and route. Never change closed, tailored, applied, interview, rejected, offer, skipped or packaged rows in the migration. Retry only unfinished stale rows after interruption. A second pass with frozen inputs yields identical results and no duplicate packages. Roll back by selecting the previous version and rescoring only eligible rows. Keep a comparison snapshot.

5. **One route for every surface.** `routing.py:195–221` normally gives focus at 4 or above unless overqualified, quick at 3 or above when focus does not apply, otherwise skip. Honor configured cutoffs. Keep `pipeline.py:139–165` ordering by stars and raw value, focus and quick quotas, then the global limit. Preserve the current tie order. Check database, UI, CLI, package and report against the same result. Quota deferral must not silently change the computed tier.

## 7. Acceptance plan

Use temporary workspaces, fictional jobs, offline doubles and pinned dependencies. No credentials, live services or scheduling. Each defect test must first fail on the affected snapshot for its intended reason. Keep baseline characterization tests passing. For policy changes compare both candidate outputs before enabling expectations for the selected policy. Preserve the existing default test when no decision has been made.

| Test area | Required assertions |
|---|---|
| `tests/test_settings_files.py` | Reject `false`, `0`, `[]`, empty string, both zero, negative, >1, NaN, infinity, bool member, bad key and duplicate mapping. Accept omitted, null, `{}`, partial and unequal positive weights. No write on error. |
| `tests/test_skill_evidence.py` | Parametrize §3 at both minima and both zero policies. Compare unrounded reference with absolute tolerance 1e-9. Check order, alias and repeated-line invariance, nondecreasing coverage for a fixed row set when evidence improves, valid range, zero-weight group isolation and tiers at 0.2999/0.3/0.7999/0.8. |
| Matching and `tests/test_routing.py` | Replay §1. Cover local checklist counts 0/1/2/3, model absent or failed, title present/absent, below/at 0.4, half unmet, degree waiver, experience ceilings, raw values around 0.375 and 0.625, overqualification, ties and quota deferral. Verify scores stay in 1–5. |
| `tests/test_regressions.py`, cache and DB | Seed a stale below-threshold job absent from the input, filtered and packaged jobs, a manual transition during scoring and a model failure. Compare cold/warm, rescore/refresh, interruption/restart and rollback. Count model calls and verify protected rows byte-for-byte. |
| Writing, UI, reports and calibration | Trace a related-only match through requirements, resume selection, draft and export. Verify no unsupported claim, unchanged profile and matching scores across views. Read a legacy row with no metadata. Compare ranking and outcome metrics on separate cohorts. |

Run `.venv/bin/python -m pytest -q tests/test_skill_evidence.py tests/test_settings_files.py tests/test_routing.py tests/test_regressions.py`, then the complete offline suite and the same-commit Ubuntu, macOS and macOS app checks. Attach baseline and candidate deltas, test counts and remaining uncertainties to the decision record.

## Appendix · Executable comparison reference

Use only for isolated comparisons. The caller must supply both decisions explicitly. Inputs have already passed canonicalization and configuration validation. Example for row 9, `candidate([1], [0], (.8, .2), 5, 'A', 'observed')` returns approximately 0.62.

```python
from math import isfinite


def candidate(must, nice, weights, minimum, option, zero):
    """Reference for discussion only. Input lists contain unique requirement coverages."""
    if option not in ("A", "B") or zero not in ("observed", "neutral"):
        raise ValueError("explicit policy required")
    if type(minimum) is not int or minimum < 1 or len(weights) != 2:
        raise ValueError("invalid parameters")
    if any(type(x) not in (int, float) or not 0 <= x <= 1 or not isfinite(x)
           for x in (*must, *nice, *weights)) or sum(weights) <= 0:
        raise ValueError("invalid score inputs")
    present = [(w, len(xs), sum(xs) / len(xs))
               for xs, w in zip((must, nice), weights) if xs]
    active = [g for g in present if g[0] > 0]
    if not active:
        if not present or zero == "neutral":
            return 0.5
        active = [(1.0, n, x) for _, n, x in present]

    def shrink(x, n):
        return 0.5 + min(1.0, n / minimum) * (x - 0.5)

    total = sum(w for w, _, _ in active)
    if option == "A":
        mean = sum(w * x for w, _, x in active) / total
        return shrink(mean, sum(n for _, n, _ in active))
    return sum(w * shrink(x, n) for w, n, x in active) / total
```
