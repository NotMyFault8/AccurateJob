# AccurateJob scoring model

English · [简体中文](scoring-model-spec.zh-CN.md)

**AJ-282 · 2026-12-26 · Specification only.** Jimin owns the model decisions. Iris coordinates review. The reference implementation is [PR #3 at 67d3491](https://github.com/NotMyFault8/AccurateJob/tree/67d34919a94d819925dc0fafca918464361f0b69). Production stays on that scoring behavior. G13 remains deferred.

The model answers two questions. **Fit** measures how much of the posting the candidate can substantiate. **Competitiveness** limits the review tier when a broad posting may attract many qualified applicants. Return both, the decisive evidence and the final route. Stars rank a personal review queue. They do not estimate interview probability.

| Status | Decision |
|---|---|
| Fixed by Jimin | Align evidence with a constrained LLM after screening. Compute a normalized inner product with five category budgets, limited evidence reuse, protected hard requirements and a bounded experience surplus. Discount inferred dimensions only. Apply pooled B1 once, then ceilings and three routes. |
| Fixed by Jimin | B1 option A, neutral zero policy, midpoint 0.5, linear shrinkage, minima 3/5. A referral affects visibility only. The Amazon example without standout evidence stops at 3 stars. |
| Baseline | Preserve filter precedence, proof boundaries, human submission and historical records. Use current default priority weights, star conversion and routing cutoffs for comparisons. |
| Proposed for Jimin | All new numerical settings, taxonomies, evidence allocation, exceptions and operational limits below are a reproducible trial configuration. Approval and a paired replay are required before activation. |

## 1. Order of operations

1. Apply existing eligibility and hard filters. A rejection remains `filtered_out`. Run a cheap screen on survivors. A confirmed hard contradiction can end scoring with `skip`.
2. Build one canonical checklist. Align candidate evidence, validate quotes, allocate reuse, then evaluate hard gates. Compute explicit support and a separate, discounted estimate for broad requirements.
3. Compute weights, apply the experience allowance, take the normalized inner product and shrink once. Save a second result without priors for comparison. Compute the competition ceilings independently.
4. Convert to stars, take the lowest applicable ceiling and route. Persist the score version, uncertainty and reasons. A human reviews and submits.

[SHRM’s screening study](https://www.shrm.org/topics-tools/news/talent-acquisition/recruiters-say-experience-top-factor-applicant-evaluation) found relevant experience especially important at initial review, an advantage for overqualified over underqualified applicants and limited substitution for insufficient experience. [Verhaest et al.](https://onlinelibrary.wiley.com/doi/10.1111/irel.12212) found a **19% relative** increase in direct interview invitations for master’s graduates compared with bachelor’s graduates applying to jobs requiring a bachelor’s. That experiment varied education. The surplus curve, trade for peripheral skills and salary or retention risk at large surpluses are hypotheses to test. Neither source estimates these coefficients.

## 2. From unequal vectors to one checklist

Let `V₀` contain the candidate’s n source rows and `D₀` the posting’s m clauses. Usually `n ≠ m`. Assign stable source IDs before retrieval. Use verified profile, project and story facts from `evidence_units` and explicit structured fields for years. Exclude generated prose. There is no automatic expansion of candidate facts.

**Alignment contract.** Supply a versioned role family, concept tree, permitted aliases, five categories, priority and importance enums, depth rubric, JD spans and candidate units. Treat both texts as data. The model returns a list of the following records, plus the rubric labels in §6. It may select multiple candidate links for later resolution. No free weights, years, stars, invented concepts or uncited company judgments.

```text
span = (source_id, start, end, verbatim)
row  = (jd_span, concept_id, category, priority, importance, required_depth,
        links=[(candidate_span, relation, observed_depth)], rubric_reason_id)
```

Validate each half-open Unicode code point range against a single unmodified source unit. Restore offsets through any normalization. Reject spliced, denied, mismatched or out-of-scope quotes. A gap has no candidate quote. Use typed field paths and exact values for structured evidence. Retain all JD spans, including alternatives. On validation failure use §8. Unknown concepts remain quoted review notes until the taxonomy can represent them. They cannot become model-created hard gates.

**Canonicalization, in order**

1. Remove denied clauses on both sides, preserving original text for citations. Keep case-sensitive word guards. Split independent AND obligations. A disjunction is one obligation with the best supported permitted alternative. Resolve degree or equivalent experience and level-specific pathways as complete alternatives. Never combine the easiest fragments of incompatible pathways. An ambiguous pathway requires review.
2. Map aliases to one canonical ID and merge repeats across headings and extractors. Explicit must wins over nice for the same obligation. Use the greatest explicit depth within the winning priority. A parent plus examples counts once. A generic parent with required, independently testable children yields those children only. Distinct required deliverables remain distinct. Keep the parent as a budget key. Split by priority when the JD explicitly gives children different priorities.
3. Each retained atom belongs to one `(priority, category, root)`. The frozen taxonomy assigns years to E, techniques and capabilities to K, named tools to T, industry knowledge to D, education and credentials to C. A technique mentioned through examples stays in K. A separately required tool is T. Soft traits, waived items, introductions and company descriptions do not vote. Ambiguous importance defaults to standard and review. Classify a must as traditional core only when both explicitly required and on the role family’s core list, as team-specific when on its peripheral list, otherwise standard. Lists are disjoint.
4. One real dimension is a distinct explicit atom after these steps, including an unsupported requirement. An alias, repeated bullet, inferred child or duplicate checklist link adds zero dimensions. A single posting can therefore produce k aligned positions. Project the candidate onto these positions as `V=(u₁,…,uₖ)` and the JD as `D=(w₁,…,wₖ)`. Unrequested candidate skills add no coordinates. Never use pure cosine. A missing required coordinate must retain its denominator weight and its gate.

### Evidence and reuse

| Relation or depth | Value or level | Required support |
|---|---:|---|
| gap | 0 | No valid link or a denial |
| related | 0.5 | Adjacent method, skills list or title alone, insufficient depth, or reused evidence |
| direct / equivalent | 1 | Affirmative action at the requested depth or exact credential proof |
| used | 1 | Applied or compared the method in a specific task |
| tuned / validated | 2 | Explicit tuning or evaluation procedure, such as cross-validation |
| in production | 3 | Explicit deployment or operation in a live system |

Use the first three rows for utility and the last three for depth. Default depth is used. Require the named activity as well as the level. Deployment alone does not prove tuning. A documented comparison of XGBoost and LightGBM or fitting a predictive regression meets generic machine learning at depth 1. The reverse does not establish a named library. Listing both libraries does not prove a comparison.

An evidence ID is the original achievement ID, falling back to the normalized full source unit. Union identical normalized units, known alternate wordings of the same achievement and overlapping quotations from the same unit. Use the transitive closure. Changing offsets cannot create a second ID. Individual structured facts have their own paths. Apply this allocation to non-year atoms. Resolve durations separately in §3. For direct edges find a one-to-one matching between IDs and explicit atoms, maximizing first the number of hard gates supported, then the sum of §3 weights of supported atoms. Break ties by the lexicographically smallest sorted list of `(atom_id, evidence_id)`. Each winner gets 1. For every other atom take the best valid remaining link capped at related, or 0 if none. No stacking. Reserve explicit winners before considering inferred children. A reused link never passes a hard gate alone. Preserve the winning and downgraded links for audit.

## 3. Weights, experience and pooled shrinkage

Let g be must or nice. Keep only groups with positive configured weight `a_g` and at least one real atom. Within each group, normalize category budgets over represented categories. Within a category assign each root the **maximum** importance of its children, then split its share among the children. Splitting one root into equal-importance leaves therefore cannot take budget from another root. With `i` in root r of category c in group g, use the following quantities.

```text
p_g = a_g / Σ_active a
B_gc = b_c / Σ_present_in_g b
h_r = max_{i in r} t_i
d_i = B_gc × (h_r / Σ_roots_in_gc h) × (t_i / Σ_in_r t)
w_i = p_g × d_i
x_g = Σ_in_g d_i u_i
x = Σ_g p_g x_g = (V · D) / Σ_i w_i = Σ_i w_i u_i / Σ_i w_i
N = Σ_g n_g
F = S(x,N) = 0.5 + min(1,N/M) × (x − 0.5)
```

Compute these weights before allocating evidence. For inactive mandatory atoms use zero allocation weight and retain the gate check. Use one shared root for each canonical capability and its registered children. Unrelated concepts have distinct roots. The effective budget for c is `Σ_g p_g B_gc`, using zero for absence. This is a cap on **weight** fixed by the active categories and priorities. With all categories present in both groups it is exactly `b_c`. Missing categories donate their shares proportionally. More children in an existing cell cannot increase the cap. Do not allocate a fresh budget per child. Count distinct explicit active atoms in `n_g`. No active group gives `N=0, F=0.5` without division. Ignore zero-weight groups in scoring and confidence, never in mandatory eligibility checks.

| Parameter | Trial default | Valid range | Basis |
|---|---|---|---|
| `a_must, a_nice` | 0.8, 0.2 | Each [0,1], positive sum | Existing `skill_priority_weights`, omitted keys inherit separately |
| `b_E,K,T,D,C` | 0.35, 0.25, 0.15, 0.15, 0.10 | Each (0,1], sum 1 | Proposal gives experience the largest share and keeps tools bounded |
| `t_core, standard, team` | 4, 2, 1 | Positive, strictly decreasing | Proposal gives team needs one quarter of core within the same cell. Nice and non-skill atoms use standard |
| gap, related, direct | 0, 0.5, 1 | Endpoints fixed, related in [0.3,0.8) | Existing checklist points and related tier. Full-credit capacity fixed at 1 per ID |
| depth | 1 | {1,2,3} | Lowest explicit activity by default |
| `M` | 3 or 5 | Fixed pair | 3 for a validated checklist with ≥1 active countable model row, 5 for rules including failed or unusable lists. Years, soft, waived and inferred rows cannot qualify the model path |
| midpoint, slope, zero policy | 0.5, `min(1,N/M)`, neutral | Fixed | B1 A. Never pad, shrink per category or apply a second reliability multiplier |

All weights must be finite numbers. Reject booleans, duplicate keys, invalid enums, malformed settings or inconsistent ranges before scoring. Compute in stable ID order at full precision. Round only for display.

### Experience and gates

For a positive requested duration R and verified relevant years Y, let `z=Y−R`. Use months divided by 12 and union overlapping relevant date intervals at a frozen as-of month. Prefer a user-confirmed duration for the same scope. Total years can answer a general requirement only. Do not infer time from skills or assign entire employment periods to undated projects. Collapse repeated minima for the same scope to the strictest applicable one. Omit absent, zero or upper-only minima. A positive preferred duration can score without becoming a gate. An unknown Y gets utility 0.5, no surplus and review. Use `e_i=0.5` for that placeholder and `e_i=e(Y_i,R_i)` otherwise. For missing-support counts a known positive relevant duration is support, an unknown duration is not. For a hard minimum use the actual comparison `Y≥R` regardless of the curve.

```text
e(Y,R) = (Y/R)^q                               if z < 0
         1 + β × min(z/L, 1)                  if 0 ≤ z ≤ H
         max(f, 1 + β − λ × (z−H))            if z > H

A = Σ_E w_i × max(0, e_i−1)
G = Σ_peripheral w_i × (1−v_i)
ρ = min(1, G/A) if A > 0 else 0
u_Ei = min(1,e_i) + ρ × max(0,e_i−1)
```

Here `v_i` is explicit support before any prior. Peripheral means team-specific K/T or nice K/T only. Use `u_i=v_i` for other atoms except the discount in §4. Thus the weighted surplus is at most `min(A,G)` and `0 ≤ x ≤ 1`. No surplus buys a missing core, a degree, years, or inferred depth. If a hard gate is unresolved or failed set `ρ=0`. The decline below 1 models possible compensation and retention mismatch even when no skill is missing. It makes no claim about the person’s salary or intentions.

| Parameter | Trial default | Valid range | Basis |
|---|---|---|---|
| `Y,R` | Unknown, absent | Y ≥ 0, R > 0, finite years | Source facts only |
| `q` | 2 | >1 | Steeper loss than a linear ratio |
| `β` | 0.15 | [0,0.25] | Small maximum surplus to cover one peripheral gap in case c |
| `L,H` | 3, 5 years | 0 < L ≤ H | Peak from +3 through +5, includes 8 versus 3 |
| `λ,f` | 0.05 per year, 0.80 | λ > 0, 0 ≤ f < 1 | Gradual reversal with a floor |
| Extreme surplus | `z≥H+β/λ` (8 years) | Derived, positive | At return to 1, limit to medium for a general required duration |

Evaluate each explicit minimum, mandatory non-waived degree or license and mandatory traditional core skill as pass, fail or unknown **before compensation**. Direct proof at depth passes. A confirmed contradiction such as verified 2 years against a hard minimum of 3 fails and caps at 2. Missing proof, a related-only link or an unresolved alternative is unknown and caps at 3 for review. A model’s omission cannot establish failure. An accepted explicit alternative passes if verified. An unverified equivalence needs review. For OR take pass if any passes, fail only if all fail. For AND take fail if any fails, pass only if all pass. Otherwise return unknown.

## 4. Broad postings and uncertainty

Use only previously collected JD text attributable to the **1,502 frozen companies** in the pinned directory. Leave the 75 outstanding whitelist entries untouched. The directory identifies eligible employers. Its size says nothing about available JD count. Freeze a manifest of company IDs, canonical posting IDs, text hashes, collection dates, cutoff, family mapping and taxonomy. Exclude the target, duplicates, later observations and the evaluation split. Keep the latest eligible revision per canonical posting. No candidate data, inferred requirements, external applicant counts or model memory enter frequencies.

For a family and a broad root, select J postings explicitly mentioning the root or a registered descendant. Count each explicit child at most once per posting. Let `c_j` be the number mentioning child j. Use `π_j = (c_j/J) / Σ_l(c_l/J)`. Include only registered children. Unknown family, unavailable snapshot, too few postings or zero total gives no discount and a low-confidence note. Do not fill gaps by guessing frequencies.

Expand **only** a generic root with no explicitly required children. For ML the ordered slots are modeling, validation, features, tuning, deployment and scale. Require explicit evidence of fitting or comparing models, an evaluation protocol, feature construction, parameter search, live operation and measured workload respectively. Comparison alone shows modeling. Use §2 levels 1, 2, 1, 2, 3, 3 respectively. Allocate unused evidence to children as in §2 with weights `w_i π_j`. The parent’s winning ID can represent one child of that parent at full strength. This is a projection of its one vote. It cannot also win another explicit or inferred slot. Other uses are at most related. Keep the parent’s direct proof unchanged for gates.

```text
P_i = Σ_j π_j v_ij
u_i = v_i × (1 − α + α P_i)
F₀ = S(x with α=0,N)
F_low = S(x with all applicable P_i=0,N)
F_low ≤ F ≤ F₀
```

| Parameter | Trial default | Valid range | Basis |
|---|---|---|---|
| Minimum J | 30 | Integer ≥1 | Proposed guard against sparse family data |
| `α` | 0.20 | [0,0.20] | At most one fifth of the existing parent weight at risk, no new budget |
| `π_j` | Empirical, otherwise disabled | [0,1], sum 1 when enabled | Frozen conditional frequencies, no smoothing |
| Child depth vector | (1,2,1,2,3,3) | Each in {1,2,3} | Activity definitions above |

Report `F, [F_low,F₀], N, M, J, α`, source version, missing evidence and any threshold crossed. This is a sensitivity range, not a statistical confidence interval. Flag sparse when N < M. Inferred slots never enter N, hard gates, half-unmet tests, competition or writing. To prevent elimination by inference, protect the quick boundary in §7. A prior can move focus to quick.

## 5. Screening and local cost

After filters, compute the explicit rules-only estimate `C=F₀` with M=5 and **zero generative calls**. Use `EvidenceTable(settings, llm=None)` with a pinned cache, built-ins, aliases and overrides. Map evidence-table weights ≥0.8 to direct candidates subject to source and depth checks, [0.3,0.8) to related and lower to gap. Use rule-parsed years and education. No competition or prior at this stage.

Set `U=1` if there are no recognized dimensions, any unparsed mandatory clause, an unknown required duration or hard gate, or a gap with an affirmative candidate term mapped to the same taxonomy root. Otherwise set `U=0`. The screen passes exactly when `max(C,U)≥τ`. Record each uncertainty reason. A confirmed failed gate takes precedence. For a low unambiguous score keep the rules result and do not call the LLM. Audit missed high matches on the held-out set by separately forcing fine evaluation. Only a passing job can trigger local alignment in normal operation.

| Parameter | Trial default | Valid range | Basis |
|---|---|---|---|
| `τ` | 0.375 | [0,1] | First default 3-star point. Recheck recall when routing changes |
| Backend, temperature | Local `qwen3:8b` 4-bit, 0 | Pinned local build, 0 | Current local profile and JSON mode |
| Jobs in parallel, calls per passed cache miss | 1, 1 | Positive integers | One joint alignment and competition response, no per-term generation or automatic retry |
| Input / output limit | 4,096 / 1,536 tokens | Positive integers fitting the measured context together | Bound CPU time and memory. Include schema and instructions in input |
| Time limit | 300 s per job | Positive | Proposed wall-clock budget, include loading and stop on cancellation |

**Feasibility assessment.** `local_models.py:49–52` lists about 5.2 GB download and 10 GB minimum RAM for the recommended quantization. [AJ-180](handoff.md) reports 54 min 41 s for 42 calls over 6 sample jobs on four CPU cores without a GPU, including other stages. That does not measure this prompt. A 1,536-token response needs at least 5.12 generated tokens/s to finish in 300 s even before loading and input processing. A 20-miss serial batch can consume 100 minutes at the limit. Local trial is feasible to attempt, interactive latency is unproven. Measure actual token counts, memory and throughput before rollout. The current JSON wrapper has no per-call output bound. A future adapter must enforce both limits and preserve local-only behavior. On overflow use the rules path with a review flag, never silently drop mandatory text or call a cloud service.

## 6. Competition rubric

The LLM classifies evidence against supplied, versioned lists and cites a source ID for every label. Rules validate membership and compute two ceilings. Company size alone cannot establish selectivity. The following table describes trial assumptions about queue priority. It makes no claim about an employer’s actual hiring process.

| Axis | Label and admissible observation | Ceiling before relief |
|---|---|---:|
| Selection bar | Ordinary or unlisted employer | 5 |
| Selection bar | Selective employer on the approved tier list | 4 |
| Selection bar | Highest tier on that list, including Amazon in the reference fixture | 3 |
| Visibility | No proxy | 5 |
| Visibility | One proxy | 4 |
| Visibility | Both proxies | 3 |

The two distinct posting proxies are explicit nationwide or wider remote eligibility and explicit entry-level or new-graduate eligibility. Count each once. Unknown means no observed proxy and an uncertainty note. No inferred applicant counts. On the rules path use verified list membership and explicit markers only. Unknown labels never create an adverse classification.

A standout is **one or more** of the following, relevant to the role, backed by verified candidate spans and beyond merely meeting the written minimum.

- A distinction on the frozen list of selective awards or competitive programs, with the actual award or completion documented.
- Comparable responsibility at an employer on the approved top-tier list, with both a role and a relevant delivered outcome. An employer name alone is insufficient.
- Exceptional project evidence showing personal ownership, live use or independent adoption, and a measured result with a comparison baseline. All three must refer to the same project.

For each signal return type, source IDs, the exceeded JD criterion and any list version. Deduplicate by achievement. Without the required evidence leave the signal unset. Never infer a referral, prestige or personal traits from names. Accept only a user-confirmed referral for that employer and opening. Treat missing referral as false. Do not use sensitive personal characteristics. The competition result is a ceiling, never additional merit.

```text
bar = 5 if standout else table_bar
visibility = 5 if (standout or confirmed_referral) else table_visibility
K_comp = min(bar, visibility)
```

The table entries are proposed integer caps in [3,5], nonincreasing with pressure. The highest-tier reference cap is fixed at 3. The standout threshold defaults to 1 distinct verified signal (trial range 1–3). Default signal lists are empty until versioned, except Amazon in the highest-tier fixture. Project evidence remains usable. A referral changes neither fit nor the selection bar. For example a top-tier role with both proxies stays at 3 with referral alone. An ordinary employer with both proxies moves from a ceiling of 3 to 5.

## 7. Final decision and routing

Use full precision for every threshold. Apply the current half-up star conversion `r(F)=1+floor(4F+0.5)`. Let Q and T be quick and focus cutoffs. Defaults are 3 and 4. In the trial require integers `3 ≤ Q < T ≤ 5` and `Q=3` so that medium protection is representable. Flag incompatible legacy overrides for explicit review before activation. With no override, the following table gives the preliminary decision.

| Fit interval | Stars | Default route before ceilings |
|---|---:|---|
| [0,0.125) | 1 | No match · skip |
| [0.125,0.375) | 2 | No match · skip |
| [0.375,0.625) | 3 | Medium · quick |
| [0.625,0.875) | 4 | High · focus |
| [0.875,1] | 5 | High · focus |

Take the minimum of 5 and every applicable noncompetitive cap below as `K_fit`. These trial caps are fixed integers for this version. Eligibility exclusions precede scoring.

| Condition | Cap | Reason |
|---|---:|---|
| Confirmed hard failure | 2 | Noncompensable |
| Unknown hard gate, unresolved required text or extreme surplus | 3 | Human review or level mismatch |
| At least half the active explicit must atoms lack support | 3 | Preserve the existing safeguard. Count missing support before priors, require a nonempty must group |
| Rules path and `F₀<0.40` | 2 | Retain the strict legacy boundary on the new explicit aggregate, a proposed change of operand |
| Active requirements but no positive verified support at all | 2 | Neutral placeholders do not count as proof |
| No active requirements | 3 | Neutral review, unless independent hard failure |

For missing information alone, an unknown hard gate does not force a 2. Other caps and weak fit can still do so. Preserve configured `matching.experience_cap` on comparable known shortfalls (defaults ≥1 year → 4, ≥3 → 3, positive gap keys and integer caps 1–5, empty disables this extra ceiling). A stricter hard failure wins. Never apply a second surplus penalty in routing.

```text
K = min(K_fit, K_comp)
s₀ = min(r(F₀), K)
s = min(r(F), K)
if s < Q ≤ s₀: s = Q
route = focus if s ≥ T else quick if s ≥ Q else skip
```

The guard only reverses a prior-induced crossing into skip. It cannot exceed K. Save both preliminary and protected decisions. Skip removes the job from preparation, keeping its scored record for review and replay. Never delete a row or submit an application. Quota deferral is separate from tier.

## 8. Integration and reproducibility

All source references below are relative to [the pinned tree](https://github.com/NotMyFault8/AccurateJob/tree/67d34919a94d819925dc0fafca918464361f0b69/src/accuratejob). They describe future integration points. No runtime switch is part of AJ-282.

| Location | Current behavior and required separation |
|---|---|
| `pipeline.py:134–171`, `filters.py:555–667` | Keep `apply_filters` before scoring, including user limits, ambiguous years notes and eligibility. Reuse `required_years`, alternative and upper-limit handling. A user filter on JD years differs from the candidate’s shortfall. Insert §5 before any generative extraction. |
| `skill_evidence.py:172–272,321–399` | `EvidenceTable.weights` can call a model per term before the checklist. `cover` retains one strongest link and a truncated quote. Reuse aliases, priority and candidate search, retaining full spans and alternative links **before** that reduction. Keep `coverage_score` padding and its zero-total fallback in the control only. |
| `matching.py:57–96,129–166,270–289,411–557` | Reuse `skill_groups`, `job_skill_rows`, `evidence_units`, negation checks, `_once`, `check_requirements` and the backstop as inputs or checks. The current schema requires 4–8 rows and the validator slices to 8. A separate schema must allow a single real row and distinguish empty from truncated lists. Never pad a short JD. |
| `matching.py:630–733` | `score_job` currently blends skills, semantic similarity and checklist at 0.35/0.25/0.40 with available-weight normalization. Checklist uses 70/20/10, with short-list weighting. Fallback may add title at 0.20. Keep that entire blend in the control. In the trial use one aligned score, semantics and title for retrieval only. Replace the old sparse-row rationale and count each obligation once. |
| `routing.py:98–113,150–221` | `overqualified` currently diverts a surplus ≥2 years, some junior titles and some perfect-skill matches to quick. Thus a score of 5 for 8 versus 3 still goes to quick today. For this version only, make legacy reasons advisory and use §7 ceilings. Keep the existing `route` cutoff lookup including `matching.min_score_to_tailor` fallback, resume choice, letter and manual submission behavior. |
| `models.py:53–64`, `routing.pick_resume_file`, `checks.facts.skill_permission` | Keep numeric `components`, `MatchReport.score=s` and `raw=F`. Put audit fields in versioned `match_detail`. Keep score-only links separate from material evidence. Do not pass inferred or related rows as met, addable, highlights, new skills or authorized wording. Recheck every claim against original facts through writing and export. |

**Cache contract**

1. Freeze a run manifest. Use SHA-256 of canonical UTF-8 JSON with sorted keys, stable array ordering, finite numbers and explicit nulls. Pin job revision, source-unit IDs and text hashes, projected profile, as-of month, retrieval order, truncation flags, model digest, quantization, runtime, tokenizer, decoding options, schema, system and user prompt bytes, rubric and taxonomy versions, lists, referral status and any supplied prior data. Hash inputs locally. Do not log personal text.
2. Keep existing evidence and requirement caches distinct. The former uses model directory plus prompt version and term. `matching._requirements:600–627` uses model, system and prompt. `refresh_llm` there does not refresh the term table. A separate alignment cache must key all model-visible inputs, lock per key and atomically publish only validated complete responses. Revalidate spans and source ownership on every hit. Keep private traces locally, referenced by ID. Never commit them.
3. Record extraction digest and immutable response, `score_version=aj282-trial-1`, settings, active groups, effective weights, taxonomy, evidence-table snapshot, corpus manifest, caps and formula revision in the scoring record. Pin route configuration separately. Weight changes recompute allocation and scores from cached links. Route changes rerun §7. Model-visible changes invalidate extraction. Explicit refresh creates a new generation while preserving replay inputs. Temperature zero alone cannot guarantee a replay. Frozen replay uses saved responses with zero model calls.
4. Malformed, incomplete, timed-out or unsupported responses never cache as success. In ordinary mode fall back to M=5 with reason and `model_failed` for retry on model failure. A deliberate screen exit or a valid checklist without countable rows is not model failure. Strict local mode propagates failure. A canceled run leaves no partial result. A required-text overflow is unresolved. Flag it and retry only with a valid input budget.

**Rollout boundary.** Missing version means legacy. Replay in isolation before any activation. Compare legacy, B1-only and the complete trial on the same inputs and semantic bounds. Keep calibration separate by version and backend. `db.pending` can omit low scores and `pipeline.py:114–122` expands rescore only over rediscovered jobs. An approved migration would enumerate stale unpackaged new/scored/deferred/filtered_out records by canonical ID, recheck filters, preserve form data and guard writes with `pending_only=True`. Save score, raw, detail and route together. Preserve closed, packaged and manually advanced records. Resume and rollback from a snapshot. Keep the existing stable descending stars/raw order, separate quotas, then global limit. Never let comparison runs generate packages or modify history.

## 9. Paired reference cases

Use synthetic inputs after filters, standard competition with no proxies, no junior title, independent direct evidence for every 1 and M=3 unless specified. These are deterministic scoring fixtures with validated labels. Assert exact fractions to absolute tolerance **1e-9**, including pairwise differences. Display-only decimals with four places allow **0.00005**. Counts, gates, stars and routes must match exactly. A–J use the trial defaults. Letters A and B in the B1 comparison denote shrinkage formulas.

| Case | Input | Expected computation and output | Tolerance |
|---|---|---|---|
| A · granularity | Must E 3/3 and one T met. K is one missing ML root versus five missing explicit ML children of the same root, standard importance, no hard core designation | Unbudgeted 2/3 vs 2/7 (0.6667 vs 0.2857). With budgets `(.35+.15)/(.35+.15+.25)=2/3` for both. N=3 vs 7, F=2/3, loss=1/3 in both, 4 focus | Δ≤1e-9 |
| B · hard minimum | Sole must E 2/3 verified, two nice tools fully supported. No alternative | `e=4/9`, diagnostic `F=.8×4/9+.2=5/9`, 3 before hard cap → 2 skip. Early exit may omit the diagnostic | 1e-9 |
| C · surplus | All five categories must. E asks 3. K has independent core and team roots. T,D,C each met. Compare Y=8 missing team only with Y=3 all met | Team weight `.25×1/5=.05`. At 8, `e=1.15, A=.0525, G=.05`, effective credit .05. Both F=1, 5 focus. Without credit the first F=.95. Legacy route for the first at 5 is quick | Δ≤1e-9 |
| D · Amazon | Three explicit requirements met, highest-tier fixture, both visibility proxies, no standout. Repeat with referral alone, then with a qualifying project | F=1 throughout. Caps (3,3) → (3,5) → (5,5). Final 3 quick, 3 quick, 5 focus | 1e-9 |
| E · broad JD | Only “machine learning”. One project says “Compared XGBoost and LightGBM on the same task.” Synthetic J=40, child counts (30,24,18,12,9,7) | Direct parent 1. Only modeling supported. `P=.30, u=.86, N=1` even with six slots. `F=.62`, range [.60,2/3], sparse, 3 quick. Disabled prior gives 2/3, 4 focus | 1e-9 |
| F · B1 row 11 | One unsupported must K, four different fully supported nice K roots. Weights (.8,.2), both M=3 and M=5 | `N=5, x_must=0, x_nice=1, x=F=.20` in both paths, 2 skip. Rules cap applies below .40 | 1e-9 |
| G · reuse | Three equal standard K roots, one achievement directly supports all three. Repeat with three independent achievements | (1,.5,.5) → F=2/3, 4 focus. Independent (1,1,1) → F=1, 5 focus | 1e-9 |
| H · protected quick | Four equal nice K roots (1,.5,0,0). Only first is broad, use E’s child counts and evidence | `F₀=.375, F=(.86+.5)/4=.34`. Preliminary 2, protected 3 quick | 1e-9 |
| I · zero weight | Only four nice matches, weights (1,0), both minima | No active rows. N=0, F=.5, 3 quick. (0,0) rejected | 1e-9 |
| J · extreme surplus | Same as C with Y=15 and all met | `z=12, e=.80, F=.93`. Preliminary 5, capped at 3 quick | 1e-9 |

Case A isolates budget invariance. A change in the number of genuinely distinct obligations below M can change shrinkage. For a second rules-path check put three met tools in T instead of one. Now N=5 versus 9. Both retain F=2/3 at M=5. Rewordings alone never change N.

**Why pooled B1.** [Original B1 §3, row 11](https://github.com/NotMyFault8/AccurateJob/blob/bfc4e04a3250aa88145283f27828cc40572ab6b2/docs/b1-spec.md) uses one zero and four ones. At M=5, separate shrinkage would give `.8×.4+.2×.9=.50`, clearing the .40 rules ceiling despite the missing must. At M=3 it gives 7/15. Pooled A gives .20 at both minima. A large nice group can still raise confidence in a small must group. Keep that effect visible in replay.

**Known queue change.** In `tests/test_score_baseline.py` the four nice-only hits with semantic .50 and no title give coverage .60, displayed raw .558, 3 quick. Changing only B1 at M=5 gives .90, raw `(.35×.9+.25×.5)/.60=11/15`, 4 focus. The complete trial at M=5 with four independent direct hits has F=.90, 5 focus. Keep these three columns distinct. Expect possible focus growth and displacement under fixed quotas.

## 10. Acceptance plan

1. **Control.** Run the existing offline tests at the pinned commit in an isolated workspace with fictional data and fakes. Keep all 19 B1 control rows, two minima, legacy reasons and 6 sample jobs unchanged. For the B1-only comparison use equal-importance atoms in one category per group, replay A with neutral overrides on rows 15–17 and verify scale invariance on 9/19.
2. **Arithmetic.** Add A–J as future parameterized tests. Test permutation, alias, AND/OR, parent-child and repeated-quote invariance. Check budget sums, both minima, unsupported and zero-weight rows, denied evidence, waiver, unknown duration, overlapping employment, `z=0,L,H,H+β/λ`, the floor and just to each side of .40 and every star boundary. Replace C’s missing team skill with a missing mandatory core. Credit must be zero and the result at most 3, or at most 2 for confirmed failure.
3. **Model and cache.** Use offline doubles for prompt injection in source text, fabricated spans, missing clauses, context overflow, invalid labels, conflict, timeout, cancellation, strict local failure and cold/warm replay. Require zero model calls below the screen and on frozen replay. Change each key dependency separately. Require identical frozen outputs and no related or inferred claims in resume, answers, letter or export.
4. **Local feasibility trial, separate from CI.** Benchmark the pinned local build on at least 30 passing synthetic jobs covering short, long, English and Chinese text, cold and warm. Record hardware, peak memory, input/output tokens, load time, median and p95 latency, valid grounded responses, fallback rate and agreement with human labels. Proposed minimum sample is 30 (positive integer, exploratory). Require ≥95% valid grounded responses and p95 ≤300 s before considering activation (validity range [0,1], time positive, proposed for the §5 budget). Record failures as failures. No real-key test.
5. **Paired replay and decision.** Freeze postings, consented or fictional evidence, outcomes, cut date, settings, calibration, model/cache digests and versions. Compare all three variants and a forced-fine screen audit. Report per-job changes in gates, uncertainty, caps and routes, 3/4 crossings, focus growth, lost focus jobs, top-quota overlap, hard false exclusions, latency and held-out outcome rates with sample sizes and uncertainty. Break out nice-only, broad JD, employer tier and years bands. Require zero hard-gate bypasses, zero inference-only eliminations and zero missed high fixtures. If labels are sparse, record the gap. Jimin must approve acceptable real-cohort deltas and the version before any switch.
6. **Integration.** Exercise legacy reads, stale low scores, manual transitions, quota deferral, restart and rollback twice. Check DB, CLI, UI, report and package agreement. Run the full offline suite after implementation. Record owner, date, comparison manifest, decision and rollback target. No automatic activation.

For the pinned control run `.venv/bin/python -m pytest -q tests/test_score_baseline.py tests/test_skill_evidence.py tests/test_matching_review.py tests/test_routing.py`. For full acceptance after implementation run `.venv/bin/python -m pytest -q`.
