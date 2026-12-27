# AccurateJob scoring model

English · [简体中文](scoring-model-spec.zh-CN.md)

**AJ-298 · Integrated review of [AJ-293 at 6df7822](https://github.com/NotMyFault8/AccurateJob/commit/6df782282bba31903c134e539a792b9148b62cfa).** Keep the `aj293-v1` arithmetic and A–N reference results. Identify the revised pipeline separately as `aj298-v1`. Earlier runs retain their original meaning. This is a specification only. G13 stays deferred, no keys are needed and the directory stays frozen at 1,502 entries.

The model answers two questions. **Fit** measures how much of the posting the candidate can substantiate. **Competitiveness** limits the review tier when a broad posting may attract many qualified applicants. Return both, the decisive evidence and the final route. Stars rank a personal review queue. They do not estimate interview probability.

| Status | Decision |
|---|---|
| Fixed by Jimin | Align evidence with a constrained LLM after screening. Compute a normalized inner product with five category budgets, limited evidence reuse, protected hard requirements and a bounded experience surplus. Discount inferred dimensions only. Apply pooled B1 once, then ceilings and three routes. |
| Fixed by Jimin | B1 option A, neutral zero policy, midpoint 0.5, linear shrinkage, minima 3/5. A referral affects visibility only. The Amazon example without standout evidence stops at 3 stars. |
| Baseline | Preserve filter precedence, proof boundaries, human submission and historical records. Use current default priority weights, star conversion and routing cutoffs for comparisons. |
| AJ-293 scoring formula | Keep the scoring constants in §§3, 4, 6 and 7. Ranges are validation bounds. Only existing settings explicitly named as overrides remain configurable. Changing other constants requires a new score version and paired replay. |

**AJ-293 review of [AJ-282](https://github.com/NotMyFault8/AccurateJob/commit/93cc4e1).** The original five shares and experience curve pass the numerical cases. Two interactions failed. With only tools required and the other four categories preferred, AJ-282 gave tools 80% despite a 15% budget. In A, five missing ML children also triggered the half-unmet cap (5/7), dropping a 4 to a 3 despite identical fit. §§3 and 7 fix both. §§2, 4–6 and 8 define the missing vocabulary, data checks, operating limits and replay contract. §9 gives counterexamples and expected decisions.

## 1. Order of operations

1. **Hard filters.** Apply existing eligibility and user filters. Rejections stay `filtered_out`. No scoring or preparation.
2. **Rules screen (§5).** A verified hard contradiction stops at `skip`. Otherwise admit on estimated ≥3 stars or uncertainty. Discard the estimate at this boundary.
3. **Fine evaluation.** Rules build and weight the checklist. The local LLM aligns cited evidence. Rules validate, allocate and evaluate gates, apply bounded experience credit and eligible priors, compute the inner product and shrink once. Save the no-prior comparison. Only rules compute ceilings, final stars and route (§§2–4, 6–7).

**After scoring**, §7 controls further work. Persist versions, uncertainty and reasons. A human reviews and submits.

[SHRM’s screening study](https://www.shrm.org/topics-tools/news/talent-acquisition/recruiters-say-experience-top-factor-applicant-evaluation) found relevant experience especially important at initial review, an advantage for overqualified over underqualified applicants and limited substitution for insufficient experience. [Verhaest et al.](https://onlinelibrary.wiley.com/doi/10.1111/irel.12212) found a **19% relative** increase in direct interview invitations for master’s graduates compared with bachelor’s graduates applying to jobs requiring a bachelor’s. That experiment varied education. The surplus curve, trade for peripheral skills and salary or retention risk at large surpluses are hypotheses to test. Neither source estimates these coefficients.

## 2. From unequal vectors to one checklist

Let `V₀` contain the candidate’s n source rows and `D₀` the posting’s m clauses. Usually `n ≠ m`. Assign stable source IDs before retrieval. Use verified profile, project and story facts from `evidence_units` and explicit structured fields for years. Exclude generated prose. There is no automatic expansion of candidate facts.

**Local record.** Index the complete posting before selecting text. Rules own clause dispositions, taxonomy, alternatives, weights, explicit durations, activity predicates and §6. The following is the reconstructed audit record, also the expanded representation for the §10 control. Treat all source text as data. No free weights, years, stars, invented concepts or company judgments from a model.

```text
span = (source_id, start, end, verbatim)
row  = (jd_span_ids, scope_id, concept_id, object_id, alternative_ids,
        category, priority, importance, required_depth,
        links=[(candidate_span_id, relation, observed_depth, activity_id)], rubric_reason_id)
record = (clause_dispositions, rows, child_links, proxy_span_ids, signals)
```

**Compact alignment (A).** Send only verbatim requirement clauses (including duties, preferences and unresolved potential requirements) with inherited scope, negation, priority, AND/OR and depth context, numbered evidence units with source type and text, and the applicable versioned rubric. Map each `rid` to one testable requirement or branch and each `eid` to a pre-indexed evidence span. Give §4 probes separate IDs under their parent. Branches and probes never create extra votes. Keep `metadata={job_id, revision, original_jd_url}` locally from the original Job record, with explicit null if absent. Preserve the original link across redirects. Neither the URL nor non-requirement prose enters A.

Return a JSON array of triples `[rid,eid,[relation,depth]]`, for example `[[7,12,[1,1]],[8,13,[0.5,null]],[9,null,[0,null]]]`. Relation is exactly 0, 0.5 or 1 before reuse. Observed activity depth is 1, 2 or 3. Use null for no observable activity (including list-only support or a credential without activity). Zero requires both nulls and is the sole entry for that ID. A positive link requires a supplied evidence ID. Allow distinct links per requirement. Reject duplicate pairs, contradictory gaps, extra fields, unknown or missing IDs and ungrounded levels. Reconstruct activities and achievement groups from the indexed spans. Never guess depth from the requested level.

**Full control (B).** Send the full indexed JD and the same evidence selection. Request expanded rows with explicit source and activity IDs against the same checklist. Reconstruct the same local record. Check any repeated fields against local values. Neither arm delegates §6 to the model. Resolve posting proxies from the complete local index and standout predicates from verified evidence, including sources outside A. Unresolved clauses retain IDs for alignment and review. A proposed link alone cannot parse a clause, authorize a new atom or lift the unresolved-required cap.

Validate each half-open Unicode code point range against a single unmodified source unit. Restore offsets through any normalization. Reject spliced, denied, mismatched or out-of-scope quotes. A gap has no candidate quote. Use typed field paths and exact values for structured evidence. Retain all JD spans, including alternatives. On validation failure use §8. Unknown concepts remain quoted review notes until the taxonomy can represent them. They cannot become model-created hard gates.

**Coverage check.** Before generation, index nonempty lines and sentences in original order. Preserve headings and list scope. Give every clause a disposition (`atom_ids`, `excluded(reason)` or `unresolved`). Require a local disposition for every original clause and a model answer for every supplied requirement ID and coverage of every affirmative rule hit, even on a zero-link row. Reject a silent omission or an unsupported exclusion. Keep validated rule links when the model misses them. On conflict preserve the source, mark unresolved and fall back. A requirement with no candidate link stays a gap. Align even when n=m.

**Canonicalization, in order**

1. Remove denied clauses on both sides, preserving original text for citations. Keep case-sensitive word guards. Split independent AND obligations. A disjunction is one obligation with the best supported permitted alternative. Resolve degree or equivalent experience and level-specific pathways as complete alternatives. Never combine the easiest fragments of incompatible pathways. An ambiguous pathway requires review.
2. Map aliases to one canonical ID and merge repeats across headings and extractors. Explicit must wins over nice for the same obligation. Use the greatest explicit depth within the winning priority. A parent plus examples counts once. A generic parent with required, independently testable children yields those children only. Distinct required deliverables remain distinct. Keep the parent as a budget key. Split by priority when the JD explicitly gives children different priorities.
3. Each retained atom belongs to one `(priority, category, root)`. The frozen taxonomy assigns years to E, techniques and capabilities to K, named tools to T, industry knowledge to D, education and credentials to C. A technique mentioned through examples stays in K. A separately required tool is T. Soft traits, waived items, introductions and company descriptions do not vote. Ambiguous importance defaults to standard and review. Classify a must as traditional core only when both explicitly required and on the role family’s core list, as team-specific under the marker rule below, otherwise standard.
4. One real dimension is a distinct explicit atom after these steps, including an unsupported requirement. An alias, repeated bullet, inferred child or duplicate checklist link adds zero dimensions. A single posting can therefore produce k aligned positions. Project the candidate onto these positions as `V=(u₁,…,uₖ)` and the JD as `D=(w₁,…,wₖ)`. Unrequested candidate skills add no coordinates. Never use pure cosine. A missing required coordinate must retain its denominator weight and its gate.

**Frozen vocabulary v1.** Normalize lookup keys with NFKC, case folding and whitespace collapse after case guards. Use `skill_evidence.canon` and nonconflicting configured synonym groups. Preserve punctuation in C++, C# and .NET. Map standalone ML in technical context and 机器学习 to machine learning. The atom key is (scope, canonical activity or sorted alternative set, object). Keep source offsets, evidence and priority outside the key. Distinguish validation from tuning. Resolve a cross-category degree-or-experience route as one C obligation with value 1 on a verified pass, otherwise 0 and its three-state gate. Do not award an E surplus for this branch. Other mixed-category alternatives without a unique governing requirement stay unresolved.

| Lookup | Deterministic assignment |
|---|---|
| Family by title | Match whole phrases, including within a longer title. Machine learning engineer, ML engineer, 机器学习工程师 → ML. Data scientist, 数据科学家 → DS. Data engineer, 数据工程师 → DE. Data analyst, 数据分析师 → DA. None or multiple families → unknown. |
| Core for explicit musts | ML and DS → machine learning, Python. DS also statistics. DE → SQL, ETL. DA → SQL. An explicit ML child inherits the root. Unknown family has no inferred core. |
| Team-specific | An explicitly team-specific K/T with a same-clause marker such as “our team’s internal” or “本团队专用” and no core match. Core wins. Unmarked needs stay standard. |
| Categories | Apply E and C first. An explicit industry qualifier with a named sector is D. K includes the ML root and §4 activities, statistics, A/B testing, forecasting, time series, demand planning, regression, data visualization, predictive modeling, hypothesis testing, econometrics, deep learning, NLP, LLM, MLOps, ETL, CI/CD, data modeling, data warehouse, big data, RAG, vector database, computer vision, reinforcement learning, recommender systems, causal inference, generative AI, REST API and microservices. Other named tools and languages in the pinned `EvidenceTable.terms()` are T. Unclassified requirements go to review. |
| Priority and gates | Local required or preferred wording overrides the heading. Apply the existing must default to duties with neither, without creating a hard gate. An explicit non-negotiable condition (“must hold”, “mandatory”, “必须具备”) is hard even outside the core list. A model label alone cannot set it. |

For “ML (e.g. XGBoost or LightGBM) and SQL, SQL preferred elsewhere”, an explicit must heading gives one K and one T. “Train and validate ML models” gives two K atoms sharing one root. “XGBoost or LightGBM required” gives one T with two alternatives. Fix the JD side before using any candidate evidence.

### Evidence and reuse

| Relation or depth | Value or level | Required support |
|---|---:|---|
| gap | 0 | No valid link or a denial |
| related | 0.5 | Adjacent method, skills list or title alone, insufficient depth, or reused evidence |
| direct / equivalent | 1 | Affirmative action at the requested depth or exact credential proof |
| used | 1 | Applied or compared the method in a specific task |
| tuned / validated | 2 | Explicit tuning or evaluation procedure, such as cross-validation |
| in production | 3 | Explicit deployment or operation in a live system |

Use the first three rows for utility and the last three for depth. A related link without an observed activity has null depth. Default depth is used. Require the named activity as well as the level. Deployment alone does not prove tuning. A documented comparison of XGBoost and LightGBM or fitting a predictive regression meets generic machine learning at depth 1. The reverse does not establish a named library. Listing both libraries does not prove a comparison.

The [directional equivalences](scoring-equivalences.v1.json) apply on both paths. An affirmative project tech entry for XGBoost or LightGBM or explicit predictive regression fitting supports generic ML at depth 1. A skills list alone gives at most .5. Apply scoped denials first. No reverse or transitive expansion. No deployment or validation from a tool name. The old .85 link serves retrieval only.

An evidence ID is the original achievement ID, falling back to the normalized full source unit. Union identical normalized units, known alternate wordings of the same achievement and overlapping quotations from the same unit. Use the transitive closure. Changing offsets cannot create a second ID. Individual structured facts have their own paths. Apply this allocation to non-year atoms. Resolve durations separately in §3. Exclude inactive non-gate rows from allocation. For direct edges find a one-to-one matching between IDs and explicit atoms, maximizing first the number of hard gates supported, then the sum of §3 weights of supported atoms. Break ties by the lexicographically smallest sorted list of `(atom_id, evidence_id)`. Each winner gets 1. For every other atom take the best valid remaining link capped at related, or 0 if none. No stacking. Reserve explicit winners before considering inferred children. A reused link never passes a hard gate alone. Preserve the winning and downgraded links for audit.

Use original record paths, never rendered owner names as IDs. Group a project’s title and tech with its supporting bullet when they describe one action. A story’s action and result share one ID. Use the §2 normalization for duplicate text. If independence is uncertain within the same action, share capacity and flag it. Preserve separate dated deliverables. Resolve direct alternatives jointly with matching, including the alternative ID in the final tie-break.

## 3. Weights, experience and pooled shrinkage

Allocate **one budget per category across the posting**. First drop zero-weight priorities from scoring. Divide by the sum of the represented base shares once. Within each category split between its present priorities g, then roots r, then atoms i. Each root gets the maximum importance of its active children within that priority. Compute before allocating evidence.

```text
B_c = b_c / Σ_present_categories b
p_cg = a_g / Σ_present_in_c a
h_cgr = max_{i in (c,g,r)} t_i
w_i = B_c × p_cg × (h_cgr / Σ_roots_in_cg h_cgr) × (t_i / Σ_in_cgr t)
p_g = Σ_in_g w_i
x_g = Σ_in_g w_i u_i / p_g                 (p_g > 0)
x = Σ_g p_g x_g = (V · D) / Σ_i w_i = Σ_i w_i u_i / Σ_i w_i
N = Σ_g n_g
F = S(x,N) = 0.5 + min(1,N/M) × (x − 0.5)
```

Hence `Σ_in_c w_i = B_c` and `Σ_i w_i = 1`. An equal-importance split within a root and priority preserves every other root’s weight. Adding a priority redistributes only that category. A sole active category receives 100%. With all five each gets exactly its published share. The default 80/20 split applies **within a shared category**. A global 80/20 split is impossible with fixed category shares when the two groups occupy disjoint categories. Record the effective group totals. Count distinct active explicit atoms, including years and gaps, in `n_g`. Zero-weight atoms have no vote or confidence, but mandatory gates survive. With no active atom set `N=0, x=F=F₀=F_low=0.5` directly.

| Parameter | Final value | Valid range | Basis |
|---|---|---|---|
| `a_must, a_nice` | 0.8, 0.2 | Each [0,1], positive sum | Existing `skill_priority_weights`, omitted keys inherit separately |
| `b_E,K,T,D,C` | 0.35, 0.25, 0.15, 0.15, 0.10 | Fixed | Largest share to experience. E+T=2K fixes A. K+T=40% for capabilities and tools. D equals T, C has an independent mandatory gate. These design constraints carry no estimate of hiring rates. |
| `t_core, standard, team` | 4, 2, 1 | Positive, strictly decreasing | Gives team needs one quarter of core within the same cell. Nice and non-skill atoms use standard |
| gap, related, direct | 0, 0.5, 1 | Endpoints fixed, related in [0.3,0.8) | Existing checklist points and related tier. Full-credit capacity fixed at 1 per ID |
| depth | 1 | {1,2,3} | Lowest explicit activity by default |
| `M` | 3 or 5 | Fixed pair | 3 for a validated checklist with ≥1 active countable model row, 5 for rules including failed or unusable lists. Years, soft, waived and inferred rows cannot qualify the model path |
| midpoint, slope, zero policy | 0.5, `min(1,N/M)`, neutral | Fixed | B1 A. Never pad, shrink per category or apply a second reliability multiplier |

All weights must be finite numbers. Reject booleans, duplicate keys, invalid enums, malformed settings or inconsistent ranges before scoring. Compute in stable ID order at full precision. Round only for display.

Use `config.skill_priority_weights` for missing, null and partial mappings, including (0.4,0.1). Reject (0,0). The 4:2:1 ladder halves influence per step inside a comparable cell. Compare exact rational values at boundaries (parse decimals as written). For example, a binary float rounding .375 down cannot change quick to skip.

### Experience and gates

For a positive requested duration R and verified relevant years Y, let `z=Y−R`. Use months divided by 12 and union overlapping relevant date intervals at a frozen as-of month. Prefer a user-confirmed duration for the same scope. Total years can answer a general requirement only. Do not infer time from skills or assign entire employment periods to undated projects. Collapse repeated minima for the same scope to the strictest applicable one. Omit absent, zero or upper-only minima. A positive preferred duration can score without becoming a gate. An unknown Y gets utility 0.5, no surplus and review. Use `e_i=0.5` for that placeholder and `e_i=e(Y_i,R_i)` otherwise. For missing-support counts a known positive relevant duration is support, an unknown duration is not. For a hard minimum use the actual comparison `Y≥R` regardless of the curve.

Use `target.years_of_experience` only for general experience. For dated evidence use completed months, inclusive stated end month, current roles through the last completed month. Require complete coverage or an explicit total to prove a shortfall. A partial timeline proves only a lower bound. If it clears R, credit 1 without surplus, otherwise mark unknown. Attribute a duration only once per scope. For “3 required, 5 preferred” use R=3 and retain 5 as a note. A preferred-only minimum has no hard or extreme-surplus cap. Never fail a candidate on an ambiguous parse.

```text
e(Y,R) = (Y/R)^q                               if z < 0
         1 + β × min(z/L, 1)                  if 0 ≤ z ≤ H
         max(f, 1 + β − λ × (z−H))            if z > H

A = Σ_must_E w_i × max(0, e_i−1)
G = Σ_peripheral w_i × (1−v_i)
ρ = min(1, G/A, 0.0525/A) if A > 0 and all hard gates pass else 0
u_Ei = min(1,e_i) + ρ × max(0,e_i−1) × 1[priority_i=must]
```

Use pre-prior support `v_i` for non-year atoms except for §4. Eligible gaps are non-hard team-specific K/T or nice K/T outside the family core. Use only verified mandatory E surplus in A and in the bonus term of `u_Ei`. Clip preferred-only E at 1. The weighted credit is bounded by `min(A,G,.0525)`. The extra bound is `.35×.15`, preserving C while preventing redistributed E from buying a larger gap in a sparse posting. Thus `0 ≤ x ≤ 1`. Keep actual gaps visible. No bonus covers a hard, core, degree, duration or inferred gap. The decline below 1 represents a possible level mismatch. It says nothing about personal salary or intent.

| Parameter | Final value | Valid range | Basis |
|---|---|---|---|
| `Y,R` | Unknown, absent | Y ≥ 0, R > 0, finite years | Source facts only |
| `q` | 2 | >1 | Steeper loss than a linear ratio |
| `β` | 0.15 | [0,0.25] | Small maximum surplus to cover one peripheral gap in case C |
| `L,H` | 3, 5 years | 0 < L ≤ H | Peak from +3 through +5, includes 8 versus 3 |
| `λ,f` | 0.05 per year, 0.80 | λ > 0, 0 ≤ f < 1 | Gradual reversal with a floor |
| Extreme surplus | `z≥H+β/λ` (8 years) | Derived, positive | At return to 1, limit to medium for a general required duration |

The square is the simplest integer power that penalizes shortfalls more than a linear ratio (2/3 becomes 4/9). Gain and decline both move .05 per year. The plateau spans +3 to +5. At +8 the bonus is gone. At +12 the floor limits the loss to .07 with all categories present. Only a known general mandatory surplus of at least 8 years caps at 3. These anchors implement a bounded preference, independent of the education study’s 19%.

Evaluate each explicit minimum, mandatory non-waived degree or license and mandatory traditional core skill as pass, fail or unknown **before compensation**. Direct proof at depth passes. A confirmed contradiction such as verified 2 years against a hard minimum of 3 fails and caps at 2. Missing proof, a related-only link or an unresolved alternative is unknown and caps at 3 for review. A model’s omission cannot establish failure. An accepted explicit alternative passes if verified. An unverified equivalence needs review. For OR take pass if any passes, fail only if all fail. For AND take fail if any fails, pass only if all pass. Otherwise return unknown.

## 4. Broad postings and uncertainty

**Default on this tree is disabled** (`prior=none, J=unknown, α=0`). The tracked [directory](../src/accuratejob/companies.json) has 1,502 rows, 1,496 case-folded names and 1,502 distinct (ats, board or url) pairs. Freeze those pairs and the file SHA-256 `5ac5139244a43c652339e1d86f9f53445b104cf42287ef83599850238368a4fb`. Never join on name alone. [AJ-220](handoff.md) reports 1,418 readable job lists and 75 blocked by the environment. The 1,887 descriptions mentioned in the handoff are historical observations. No verified JD snapshot ships with this tree. The six fictional jobs do not qualify. No directory expansion, collection or access changes.

For a supplied historical batch, require `bronze.load_bronze` verification. Read `clean/jobs.jsonl`, trace `source_refs` to a unique board and capture time. Exclude ambiguous employers, incomplete text, imports without provenance, target and evaluation IDs and their duplicates, and captures at or after the frozen cutoff. Keep the latest eligible revision per canonical posting, then collapse equal normalized text hashes. Break ties by smallest source key. Freeze batch checksums, IDs, hashes, cutoff, family, vocabulary and child spans. Use only affirmative explicit JD activities. No inferred labels, candidate information or model memory.

For a family and a broad root, select J postings explicitly mentioning the root or a registered descendant. Count each explicit child at most once per posting. Let `c_j` be the number mentioning child j. Use `π_j = (c_j/J) / Σ_l(c_l/J)`. Include only registered children. Unknown family, unavailable snapshot, too few postings or zero total gives no discount and a low-confidence note. Do not fill gaps by guessing frequencies.

Expand **only** a generic root with no explicitly required children. For ML the ordered slots are modeling, validation, features, tuning, deployment and scale. Require explicit evidence of fitting or comparing models, an evaluation protocol, feature construction, parameter search, live operation and measured workload respectively. Comparison alone shows modeling. Use §2 levels 1, 2, 1, 2, 3, 3 respectively. Allocate unused evidence to children as in §2 with weights `w_i π_j`. The parent’s winning ID can represent one child of that parent at full strength. This is a projection of its one vote. It cannot also win another explicit or inferred slot. Other uses are at most related. Keep the parent’s direct proof unchanged for gates.

```text
P_i = Σ_j π_j v_ij
u_i = v_i × (1 − α + α P_i)
F₀ = S(x with α=0,N)
F_low = S(x with all applicable P_i=0,N)
F_low ≤ F ≤ F₀
```

| Parameter | Final value | Valid range | Basis |
|---|---|---|---|
| ML or DS family separately | J ≥ 30, ≥30 distinct postings with a child, ≥5 distinct boards among those | All required | Thirty generic mentions plus one child would otherwise give that child 100%. Each contributing posting changes a single child count by at most 1/30 of contributing jobs. Five boards exclude single-source pilots. |
| `α` | 0.20 | [0,0.20] | At most one fifth of the existing parent weight at risk, no new budget |
| `π_j` | Empirical, otherwise disabled | [0,1], sum 1 when enabled | Frozen conditional frequencies, no smoothing |
| Child depth vector | (1,2,1,2,3,3) | Each in {1,2,3} | Activity definitions above |

Report `F, [F_low,F₀], N, M, J, α`, source version, missing evidence and any threshold crossed. This is a sensitivity range, not a statistical confidence interval. Flag sparse when N < M. Inferred slots never enter N, hard gates, half-unmet tests, competition or writing. To prevent elimination by inference, protect the quick boundary in §7. A prior can move focus to quick.

Enable only for the generic ML root in these two families. Keep all six child links in the extraction independent of frequencies. An activity requires ML context, so a generic deployment of a web service cannot count. Zero-count children have zero weight. With insufficient data keep F=F₀ and flag unknown prior, even though the computed band collapses. At full coverage the .20 discount risks at most .05 when K=.25. With N=1 and M=3 it moves F by at most 1/15. For case L the data guard binds even if the 40 postings come from different boards.

## 5. Screening and local cost

Use the §2 checklist and §3 budgets with M=5. Compute a temporary estimate `C=S(min(1,Σ w_i c_i),N)`, neutral .5 when empty. Start with explicit pre-prior utilities including §3 experience and reuse, without competition or final caps. For each skill let `c_i=max(v_i, strongest eligible channel)`, default channel zero. All other utilities stay unchanged. Clip the total at 1 in case experience credit and a channel cover the same gap. Channels never pass gates, reduce G, resolve a same-root gap, or carry into fine evaluation, rules fallback or writing.

Use the [screen channels](scoring-channels.v1.json) and §2 equivalences as separate specification files. Match affirmative evidence → requested concept, one hop. For generic ML the example Python .20 and SQL .10 yield .20 together. AJ-293 would map the built-in Python .40 to .5. A channel alone never earns related credit. Require finite strengths in [0,1] and exclude denied sources. Do not import legacy strengths, overrides or cached model edges as support. Use only verified aliases, equivalents and independently verified §2 relations for discrete credit. Match by frozen concept and source conditions. Reject duplicate keys, unknown IDs, conflicting aliases, invalid ranges or a missing pinned file. Pin each file’s version and SHA-256, and record the matched rule IDs, sources, direction and winning channel in local audit data. No term generation, embeddings or network calls.

After a confirmed hard failure takes precedence, admit iff `C≥τ OR U=1`. At τ=.375 this means `r(C)≥3` even below the .40 rules ceiling. Set U for any unparsed required clause, unknown hard gate or required duration, gap sharing a taxonomy root with an affirmative candidate term, or no recognized dimension. Check uncertainty before channel credit. Save admission, reason codes and input fingerprint only. A low certain exit is `screened_out` with no final score or model call. Never store C as raw, blend it, sort by it or substitute it on failure. Audit screen misses separately via forced fine replay.

| Parameter | Final value | Valid range | Basis |
|---|---|---|---|
| `τ` | 0.375 | [0,1] | First default 3-star point. Recheck recall when routing changes |
| Primary benchmark, temperature | Local Qwen3 4B, 0 | Pinned local build, 0 | Compare with three alternatives in §10 before selection |
| Jobs in parallel, calls per admitted cache miss | 1, 1 | Positive integers | One alignment response, no per-term generation or automatic retry |
| Input / output limit | 4,096 / 1,536 tokens | Positive integers fitting the measured context together | Bound CPU time and memory. Include schema and instructions in input |
| Time limit | 300 s per job | Positive | Wall-clock budget, include loading and stop on cancellation |

**Feasibility assessment.** `local_models.py:49–52` lists about 5.2 GB download and 10 GB minimum RAM for the existing 8B control only. [AJ-180](handoff.md) reports 54 min 41 s for 42 calls over 6 sample jobs on four CPU cores without a GPU, including other stages. That does not measure this prompt. A 1,536-token response needs at least 5.12 generated tokens/s to finish in 300 s even before loading and input processing. A 20-miss serial batch can consume 100 minutes at the limit. Interactive latency remains unproven. Measure actual token counts, memory and throughput before rollout. The current JSON wrapper has no per-call output bound. A future adapter must enforce both limits and preserve local-only behavior. On overflow use the rules path with a review flag, never silently drop mandatory text or call a cloud service.

**Execution limits.** Use an 8,192-token context, temperature 0, seed 0, thinking off and one constrained JSON completion. Pin the actual local model digest and chat template. Include template and schema in the 4,096 input tokens. Reserve 1,536 output tokens, leaving 2,560 for runtime overhead. Use compact source IDs pointing to exact pre-indexed spans. Materialize verbatim quotes locally. Use the §2 arm-specific JD input. Retrieve complete units by exact alias, directed equivalent, related, then stable ID. Scan the entire evidence set by rules. Missing required context, unverified token count, truncation or an incomplete response invalidates the fine path. Never silently score a cut list. Save overflow reason and unresolved mandatory links. The existing `LLMRouter.complete_json` does not enforce this contract. Do not fall through to a different backend.

Screen the batch first. Resolve hits without calls. Schedule misses by oldest deferred run then canonical ID. Keep the ordinary limit of **6 attempts or 1,800 s including load**, whichever comes first. Count failures and use the smaller remaining deadline. Untouched passes are `fine_pending=true` with null stars, raw and route. Resume by ID even below the DB threshold. Keep budget deferral separate from failure, quota deferral and skip. Record attempted, hit, failed, overflow, deferred and completed counts and backlog growth.

On ordinary failure, overflow or explicit rules-only evaluation, recompute from original evidence with §2 discrete tiers and M=5. Keep labels and diagnostics distinct from successful alignment. A failed attempt yields a provisional review result only. Deliberate rules-only runs can finalize a rules score for comparison. Neither authorizes automated deep checks or writing. Use §8 for strict mode and retry. With no alignable IDs record an empty checklist outcome without generation, retaining structured rules and unresolved flags.

## 6. Competition rubric

The LLM only aligns evidence. Rules check the employer, marker and evidence predicates independently of F. These are queue preferences. Neither employer size nor model reputation judgments establish pressure.

| Axis | Label and admissible observation | Ceiling before relief |
|---|---|---:|
| Selection bar | Ordinary or unlisted employer | 5 |
| Selection bar | Selective employer on the approved tier list | 4 |
| Selection bar | Highest tier on that list, including Amazon in the reference fixture | 3 |
| Visibility | No proxy | 5 |
| Visibility | One proxy | 4 |
| Visibility | Both proxies | 3 |

The two distinct posting proxies are explicit nationwide or wider remote eligibility and explicit entry-level or new-graduate eligibility. Count each once. Unknown means no observed proxy and an uncertainty note. No inferred applicant counts. On the rules path use verified list membership and explicit markers only. Unknown labels never create an adverse classification.

Bind markers to this opening. “Remote anywhere in Canada” and “new graduates may apply to this role” qualify. Hybrid, province-only, a generic remote flag, internships elsewhere, denied statements and corporate boilerplate do not. Store both marker spans or explicit unknowns.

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

**Rubric v1.** The highest tier is exactly `{amazon}`. The selective and distinction lists are empty. Match normalized verified employer identity exactly, including on a supplied single posting. Amazon is absent from the frozen directory. This rule covers the named example without adding a board. A vendor serving Amazon, AWS mention, ambiguous subsidiary or unverified name is insufficient. No employer tiers from model memory. A list change requires a new version. One proxy removes one star of headroom. Both remove two. A confirmed referral removes only that visibility limit. It leaves Amazon at 3 absent a standout.

A single verified signal suffices. Require a direct link to an explicit criterion and one verifiable excess on the same achievement, either a higher relevant activity level or a quantified improvement beyond the text. For comparable responsibility require a verified employer, title mapped to the same family and delivered outcome in that role. For a project require evidence IDs for ownership, production or independent adoption, and a metric with units, baseline, outcome and direction. A listed threshold must be exceeded in the correct direction. Without a threshold require an explicitly beneficial change beyond the stated activity. Reject team-only attribution, incomparable units, a metric without baseline or a result merely equal to the minimum. Record `signal_type, atom_id, source_ids, excess_kind, list_version`. Project “I built, owned and deployed the live model, reducing latency from 200 ms to 120 ms” qualifies for a modeling-only requirement. “Our model runs at 120 ms” fails. Rules fallback accepts only the same demonstrable predicates. Relief never lifts a fit gate.

## 7. Final decision and routing

Use full precision for every threshold. Apply the current half-up star conversion `r(F)=1+floor(4F+0.5)`. Let Q and T be quick and focus cutoffs. Defaults are 3 and 4. In v1 require `Q=3, T=4` to bind preparation to final stars. Flag incompatible legacy overrides for explicit review before activation. With no override, the following table gives the preliminary decision.

| Fit interval | Stars | Default route before ceilings |
|---|---:|---|
| [0,0.125) | 1 | No match · skip |
| [0.125,0.375) | 2 | No match · skip |
| [0.375,0.625) | 3 | Medium · quick |
| [0.625,0.875) | 4 | High · focus |
| [0.875,1] | 5 | High · focus |

Take the minimum of 5 and every applicable noncompetitive cap below as `K_fit`. These caps are fixed integers for this version. Eligibility exclusions precede scoring.

| Condition | Cap | Reason |
|---|---:|---|
| Confirmed hard failure | 2 | Noncompensable |
| Unknown hard gate, unresolved required text or extreme surplus | 3 | Human review or level mismatch |
| Missing weight ≥ half the active must weight | 3 | For nonempty musts test `2 × Σ_missing_must w_i ≥ Σ_must w_i` before priors and compensation. Use gaps and unknown durations. Related is partial support. This prevents child count inflation in A. |
| Rules path and `F₀<0.40` | 2 | Retain the strict legacy boundary on the new explicit aggregate |
| Active requirements but no positive verified support and at least one assessed gap | 2 | Neutral placeholders alone warrant review. A verified zero duration is a gap. |
| No active requirements | 3 | Neutral review, unless independent hard failure |

For missing information alone, an unknown hard gate does not force a 2. Other caps and weak fit can still do so. Preserve configured `matching.experience_cap` on comparable known shortfalls (defaults ≥1 year → 4, ≥3 → 3, positive gap keys and integer caps 1–5, empty disables this extra ceiling). A stricter hard failure wins. Never apply a second surplus penalty in routing.

Apply the legacy gap map only to comparable mandatory minima, using positive integer year thresholds. Reject a zero key even though the legacy digit check permits it. Do not apply it to an unused OR branch. If the only active item is unknown Y, F=.5 and the result is 3 quick. A required skill without any evidence is still a gap. Persist the reason separately from a verified contradiction.

```text
K = min(K_fit, K_comp)
s₀ = min(r(F₀), K)
s = min(r(F), K)
if s < Q ≤ s₀: s = Q
route = focus if s ≥ T else quick if s ≥ Q else skip
```

The guard only reverses a prior-induced crossing into skip. It cannot exceed K. Save both preliminary and protected decisions. Skip removes the job from preparation, keeping its scored record for review and replay. Never delete a row or submit an application. Quota deferral is separate from tier.

**Action boundary.** Test the final protected and capped s on a completed, validated fine result, after quotas and before any side effect. At 3 stars show the original JD link only, with a missing-link notice if unavailable. No automatic visit, resume selection, answers, short letter or package. Below 3 keep the audit record only. Scores, reasons and review alerts remain available for inspection. Never promote a pending, failed or review-queue entry through this boundary.

Only 4–5 stars qualify for a deeper JD check and LLM cover letter. Where preparation is enabled, recheck the original employer link first through existing approved ATS access and redirect rules. No broader discovery or job-site access. Missing, disallowed, unavailable or ambiguous links require review. Stop on closure or wrong identity. A materially changed JD starts a new revision at §1 and invalidates the old authorization. Reuse a verified check only within the same preparation attempt and revision. Recheck eligibility, version and score before writing. Respect letter fields, local privacy, source permissions and delivery checks. No letter for an absent field. A human always submits. Replay has no live visits or writing.

## 8. Integration and reproducibility

All source references below are relative to [the pinned tree](https://github.com/NotMyFault8/AccurateJob/tree/67d34919a94d819925dc0fafca918464361f0b69/src/accuratejob). They describe future integration points. No runtime switch is part of AJ-298.

At [PR #3 revision 79bba33](https://github.com/NotMyFault8/AccurateJob/tree/79bba33af0ead89f01c98593b6f6469dc1053fc2), `matching.py`, `skill_evidence.py`, `routing.py`, `pipeline.py`, `llm.py` and `db.py` match the baseline byte-for-byte. The filters changed. Pin the filter revision and paired survivor IDs, report any exclusions separately. `filters.required_years` returns one number, losing scope and alternatives. Use its underlying clause evidence and uncertainty, never fan the maximum out to all scopes. The current degree waiver on any work history cannot prove an equivalent qualification.

| Location | Current behavior and required separation |
|---|---|
| `pipeline.py:134–171`, `filters.py:555–667,829` | Keep `apply_filters` before scoring, including user limits, ambiguous years notes and eligibility. Reuse `required_years`, alternative and upper-limit handling. A user filter on JD years differs from the candidate’s shortfall. Insert §5 before any generative extraction. |
| `skill_evidence.py:172–272,321–399` | `EvidenceTable.weights` can call a model per term before the checklist. `cover` retains one strongest link and a truncated quote. Reuse aliases, priority and candidate search, retaining full spans and alternative links **before** that reduction. Keep `coverage_score` padding and its zero-total fallback in the control only. |
| `matching.py:57–96,129–166,270–289,411–557` | Reuse `skill_groups`, `job_skill_rows`, `evidence_units`, negation checks, `_once`, `check_requirements` and the backstop as inputs or checks. The current schema requires 4–8 rows and the validator slices to 8. A separate schema must allow a single real row and distinguish empty from truncated lists. Never pad a short JD. |
| `matching.py:630–733` | `score_job` currently blends skills, semantic similarity and checklist at 0.35/0.25/0.40 with available-weight normalization. Checklist uses 70/20/10, with short-list weighting. Fallback may add title at 0.20. Keep that entire blend in the control. In v1 use one aligned score, semantics and title for retrieval only. Replace the old sparse-row rationale and count each obligation once. |
| `routing.py:98–113,150–221`, `pipeline.py:172–228` | Legacy surplus routing can demote 8 vs 3 to quick even at 5 stars. Legacy quick can select a resume and write a short letter. Keep these behaviors only in controls. Use §7 before selection or packaging. Preserve manual submission. |
| `models.py:53–64`, `routing.pick_resume_file`, `checks.facts.skill_permission` | Create a MatchReport only for scored rows. Keep numeric `components`, `MatchReport.score=s` and `raw=F`. Put audit fields in versioned `match_detail`. Keep score-only links separate from material evidence. Do not pass inferred or related rows as met, addable, highlights, new skills or authorized wording. Recheck every claim against original facts through writing and export. |

**Compatibility.** `_once` can merge by shared skill names and status, and `_skill_backstop` can promote a tool mention. Do not let either rewrite the new atom graph. The old highlights path admits partial rows. Export only independently permitted direct source links to downstream consumers, including resume selection. Keep alignment details and trace IDs outside legacy requirement rows. `pipeline` serializes `asdict(m)`, so extend the serializer explicitly. Store exact score inputs and F before display rounding. Preserve the legacy rounded raw and blend only in legacy and B1-only comparisons.

**Cache contract**

1. Freeze a run manifest. Use SHA-256 of canonical UTF-8 JSON with sorted keys, stable array ordering, finite numbers and explicit nulls. Pin job revision, source-unit IDs and text hashes, projected profile, as-of month, retrieval order, truncation flags, model digest, quantization, runtime, tokenizer, decoding options, schema, system and user prompt bytes, rubric and taxonomy versions, lists, referral status and any supplied prior data. Hash inputs locally. Do not log personal text.
2. Keep existing evidence and requirement caches distinct. The former uses model directory plus prompt version and term. `matching._requirements:600–627` uses model, system and prompt. `refresh_llm` there does not refresh the term table. A separate alignment cache must key all model-visible inputs, lock per key and atomically publish only validated complete responses. Revalidate spans and source ownership on every hit. Keep private traces locally, referenced by ID. Never commit them.
3. Record extraction digest and immutable response, `score_version=aj293-v1`, `pipeline_version=aj298-v1`, arm, screen and manifest digests, settings, active groups, effective weights, taxonomy, evidence-table snapshot, corpus manifest, caps and formula revision in the scoring record. Pin route configuration separately. Weight changes recompute allocation and scores from cached links. Route changes rerun §7. Model-visible changes invalidate extraction. Explicit refresh creates a new generation while preserving replay inputs. Temperature zero alone cannot guarantee a replay. Frozen replay uses saved responses with zero model calls.
4. Malformed, incomplete, timed-out or unsupported responses never cache as success. In ordinary mode fall back to M=5 with reason and `model_failed` for retry on model failure. A deliberate screen exit or a valid checklist without countable rows is not model failure. Strict local mode propagates failure. A canceled run leaves no partial result. A required-text overflow is unresolved. Flag it and retry only with a valid input budget.

Pin extraction, score and route fingerprints separately. Keep numeric weights, child frequencies, referral and caps out of the prompt. A change to those alone reuses the same validated links for rescoring under the same path. Recheck the screen if its inputs changed. A frozen cache miss is an unreplayable row, never a fresh call. Record fallback snapshots too. Store immutable responses locally by digest, with only the digest and reason codes in shared summaries.

**Rollout boundary.** Missing score version means legacy. Read `aj293-v1` without a pipeline version under the original AJ-293 contract. Replay in isolation before any activation. Compare legacy, B1-only and full v1 on the same inputs and semantic bounds. Keep calibration separate by version and backend. `db.pending` can omit low scores and `pipeline.py:114–122` expands rescore only over rediscovered jobs. An approved migration would enumerate stale unpackaged new/scored/deferred/filtered_out records by canonical ID, recheck filters, preserve form data and guard writes with `pending_only=True`. Save score, raw, detail and route together. Preserve closed, packaged and manually advanced records. Resume and rollback from a snapshot. Keep stable descending stars/raw order. Only focus draws on the preparation quota, then apply the global limit. Quick display is independent. Never let comparison runs generate packages or modify history.

The existing `db.update` pending guard checks status only. Require a single conditional write also checking an empty package path and unchanged input revision. Clear stale route and score on filter failure, screen rejection or deferral to fine evaluation. For a confirmed screen contradiction keep skip and reason without a MatchReport. Include `fine_pending` explicitly in resumption. Disable packaging and `calibrate_semantic` writes during replay. `tailor=False` alone still enters package preparation. A manual transition wins any race.

### Batch health and review

Freeze B distinct input job IDs before gate 1. Count each once across retries. Count focus only from finalized fine decisions in this batch. Show `focus/B` before preparation quotas, plus survivor and finalized fine counts and their focus rates (empty denominators are unavailable). For **B ≥ 50 and zero focus** raise a visible model anomaly in CLI, UI and report, even if all jobs were filtered. Show pending counts and mark the diagnosis provisional while incomplete. Update the same batch after resumption. Quota exhaustion cannot cause the alert. A zero yield warrants investigation, never automatic retuning.

Show gate counts and first exit reasons, screen uncertainty passes, token/time/attempt limits, fallback and deferral. For scored rows report lost support by E/K/T/D/C and priority, evidence reuse, experience credit, prior effect, x→F shrinkage and N/M, each binding fit or competition cap and 3/4 crossings. Distinguish actual low fit from unavailable evaluation. Include version and comparable previous yield when available.

On alert offer **Top 10 by unrounded raw F** before ceilings, descending then canonical ID. Use at most one finalized fine result per job, including capped quick/skip. Exclude confirmed hard failures, filtered, pending and provisional records. Show fewer or zero when necessary with the missing-score reasons. No C substitution, promotion, additional calls or automatic preparation. The queue is for human review only.

### Controlled calibration

Only rule tables and parameters can change through feedback. Use local user actions, application outcomes and explicit corrections with provenance. Separate observed outcomes from preference and missing outcomes. Never treat non-application as rejection. No telemetry or model weight updates.

1. **Propose** a diff to equivalences, channels, screen threshold or budget parameters with examples, support counts, uncertainty and baseline versions.
2. **Replay** the frozen pairs in §10 including screen misses, report gains, regressions and limits. Block failed or incomplete comparisons.
3. **Confirm** the exact diff and replay with the user. Record decision, date and actor. Rejection or silence leaves active versions unchanged.
4. **Version** approved changes with immutable manifests, new affected fingerprints and a rollback snapshot. Advance score version for changed score semantics. Keep history intact. Never let background calibration write active settings.

## 9. Paired reference cases

Use synthetic inputs after filters, standard competition with no proxies, no junior title, independent direct evidence for every 1 and M=3 unless specified. These are deterministic scoring fixtures with validated labels. Assert exact fractions to absolute tolerance **1e-9**, including pairwise differences. Display-only decimals with four places allow **0.00005**. Counts, gates, stars and routes must match exactly. A–N use v1 defaults. Letters A and B in the B1 comparison denote shrinkage formulas.

| Case | Input | Expected computation and output | Tolerance |
|---|---|---|---|
| A · granularity | Must E 3/3 and one T met. K is one missing ML root versus five missing explicit ML children of the same root, standard importance, no hard core designation | Unbudgeted 2/3 vs 2/7 (0.6667 vs 0.2857). With budgets `(.35+.15)/(.35+.15+.25)=2/3` for both. N=3 vs 7, F=2/3, loss=1/3 in both, 4 focus | Δ≤1e-9 |
| B · hard minimum | Sole must E 2/3 verified, two nice tools fully supported. No alternative | `e=4/9`, diagnostic `F=.7×4/9+.3=11/18`, 3 before hard cap → 2 skip. Early exit may omit the diagnostic | 1e-9 |
| C · surplus | All five categories must. E asks 3. K has independent core and team roots. T,D,C each met. Compare Y=8 missing team only with Y=3 all met | Team weight `.25×1/5=.05`. At 8, `e=1.15, A=.0525, G=.05`, effective credit .05. Both F=1, 5 focus. Without credit the first F=.95. Legacy route for the first at 5 is quick | Δ≤1e-9 |
| D · Amazon | Three explicit requirements met, including modeling, highest-tier fixture, both visibility proxies, no standout. Repeat with referral alone, then with a qualifying project | F=1 throughout. Caps (3,3) → (3,5) → (5,5). Final 3 quick, 3 quick, 5 focus | 1e-9 |
| E · broad JD | Only “machine learning”. One project says “Compared XGBoost and LightGBM on the same task.” ML family, synthetic J=40, 40 contributing jobs on 5 boards, child counts (30,24,18,12,9,7) | Direct parent 1. Only modeling supported. `P=.30, u=.86, N=1` even with six slots. `F=.62`, range [.60,2/3], sparse, 3 quick. Disabled prior gives 2/3, 4 focus | 1e-9 |
| F · B1 row 11 | One unsupported must K, four different fully supported nice K roots. Weights (.8,.2), both M=3 and M=5 | `N=5, x_must=0, x_nice=1, x=F=.20` in both paths, 2 skip. Rules cap applies below .40 | 1e-9 |
| G · reuse | Three equal standard K roots, one achievement directly supports all three. Repeat with three independent achievements | (1,.5,.5) → F=2/3, 4 focus. Independent (1,1,1) → F=1, 5 focus | 1e-9 |
| H · protected quick | Four equal nice K roots (1,.5,0,0). Only first is broad, use E’s family, snapshot and evidence | `F₀=.375, F=(.86+.5)/4=.34`. Preliminary 2, protected 3 quick | 1e-9 |
| I · zero weight | Only four nice matches, weights (1,0), both minima | No active rows. N=0, F=.5, 3 quick. (0,0) rejected | 1e-9 |
| J · extreme surplus | Same as C with Y=15 and all met | `z=12, e=.80, F=.93`. Preliminary 5, capped at 3 quick | 1e-9 |
| K · cross-priority budget | Only T required, missing. E,K,D,C nice, each met. M=5 | Legacy proposal x=.20. Final x=F=.85, missing must weight .15/.15, capped at 3 quick. Repeating T cannot change its share | 1e-9 |
| L · weak prior | E’s example with 40 generic mentions but just one mention of deployment | Disabled. F=F₀=2/3, low confidence, 4 focus | 1e-9 |
| M · sparse surplus | Must E 8/3, two missing nice tools. No hard failure | E=.70, T=.30. A=.105, G=.30, credit=.0525. F=.7525, 4 focus | 1e-9 |
| N · only unknown duration | One general hard minimum, Y unknown, rules | N=1, M=5, F=.5, 3 quick. Verified zero instead gives F=.4, hard cap 2 skip | 1e-9 |

Case A isolates budget invariance. A change in the number of genuinely distinct obligations below M can change shrinkage. For a second rules-path check put three met tools in T instead of one. Now N=5 versus 9. Both retain F=2/3 at M=5. Rewordings alone never change N.

**Why pooled B1.** [Original B1 §3, row 11](https://github.com/NotMyFault8/AccurateJob/blob/bfc4e04a3250aa88145283f27828cc40572ab6b2/docs/b1-spec.md) uses one zero and four ones. At M=5, separate shrinkage would give `.8×.4+.2×.9=.50`, clearing the .40 rules ceiling despite the missing must. At M=3 it gives 7/15. Pooled A gives .20 at both minima. A large nice group can still raise confidence in a small must group. Keep that effect visible in replay.

**Same-input comparison.** In `tests/test_score_baseline.py` the four nice-only hits with semantic .50 and no title give coverage .60, displayed raw .558, 3 quick. B1-only at M=5 gives .90, raw `(.35×.9+.25×.5)/.60=11/15`, 4 focus. On that same input SQL, Python and Excel share one achievement. Tableau is listed only. Full v1 gives (1,.5,.5,.5) up to permutation, x=.625 and F=.60, 3 quick. Four independent direct proofs instead would produce F=.90, 5 focus. Keep the changed-evidence case separate.

**B1-only control.** Change just `coverage_score` in an isolated comparison. Use the original continuous best-link coverages and arithmetic means within active groups, global normalized priority weights, the legacy countable checklist test for M and one S on the skill component. Leave legacy blending, rounding, caps and routing intact. In full v1 the input to S is the budgeted inner product instead. The [AJ-180 replay](handoff.md) used observed fallback, two fictional profiles and no model. Its 159+184 comparisons with zero crossings at 3/4 cannot validate this version.

**Offline replay on 67d3491.** Using the six jobs and demo profile from `test_the_sample_jobs`, force offline TF-IDF, call scoring and routing directly without filters or packaging and substitute only the B1-only control in memory. In sample order both runs returned the same displayed raw scores (.725, .320, .627, .185, .546, .767), stars (4,2,4,2,3,4) and routes (3 focus, 1 quick, 2 skip). This small fixture does not exercise the same-input counterexample above.

**Pipeline boundary tests (AJ-298).** Assert .3749 with U=0 exits without a score, .375 passes, and each uncertainty reason independently admits .20 unless a hard failure wins. Change C while holding admission and fine inputs fixed. Final F, route and scheduling must be identical. Check the two channel strengths alone, together and denied. Test inverse equivalence, a list-only link, null gap, malformed triple, unresolved OR, missing URL and proxy outside A. Spy on visits and writing at final 3 versus 4, including raw 5 capped at 3, pending, failure and changed JD. For zero focus test 49/50 jobs, all filtered, backlog resumption and tied F. One focus with zero quota must suppress the anomaly. Reject unconfirmed, stale or failed calibration and reproduce the previous snapshot on rollback.

## 10. Acceptance plan

1. **Control.** Run the existing offline tests at the pinned commit in an isolated workspace with fictional data and fakes. Keep all 19 B1 control rows, two minima, legacy reasons and 6 sample jobs unchanged. For the B1-only comparison use equal-importance atoms in one category per group, replay A with neutral overrides on rows 15–17 and verify scale invariance on 9/19.
2. **Arithmetic.** Add A–N as future parameterized tests. Test permutation, alias, AND/OR, parent-child and repeated-quote invariance. Check budget sums, both minima, unsupported and zero-weight rows, denied evidence, waiver, unknown duration, overlapping employment, `z=0,L,H,H+β/λ`, the floor and just to each side of .40 and every star boundary. Replace C’s missing team skill with a missing mandatory core. Credit must be zero and the result at most 3, or at most 2 for confirmed failure.
3. **Model and cache.** Use offline doubles for prompt injection in source text, fabricated spans, missing clauses, context overflow, invalid labels, conflict, timeout, cancellation, strict local failure and cold/warm replay. Require zero model calls below the screen and on frozen replay. Change each key dependency separately. Require identical frozen outputs and no related or inferred claims in resume, answers, letter or export.
4. **Local benchmark outside CI.** Follow the paired experiment below. Run it separately from the ordinary six-attempt queue. No real key.
5. **Paired replay and decision.** Freeze postings, consented or fictional evidence, outcomes, cut date, settings, calibration, model/cache digests and versions. Compare all three variants and a forced-fine screen audit. Report per-job changes in gates, uncertainty, caps and routes, 3/4 crossings, focus growth, lost focus jobs, top-quota overlap, hard false exclusions, latency and held-out outcome rates with sample sizes and uncertainty. Break out nice-only, broad JD, employer tier and years bands. Require zero hard-gate bypasses, zero inference-only eliminations and zero missed high fixtures. If labels are sparse, record the gap. Require a reason code for every tier change and audit every displaced focus job. Block rollout on any unexplained change, missed adjudicated high match, unsupported claim or replay mismatch. A change in tier volume alone is not a quality label.
6. **Integration.** Exercise legacy reads, stale low scores, manual transitions, quota deferral, restart and rollback twice. Check DB, CLI, UI, report and package agreement. Run the full offline suite after implementation. Record owner, date, comparison manifest, decision and rollback target. No automatic activation.

### Data and benchmark protocol

- Wait for **AJ-297** to finalize its 20 three-party-checked examples independently. Do not modify or relabel them here. Then expand to 400–600 synthetic examples with template-derived truth and meaning-preserving variants. Recheck labels after edits, balance categories, tiers and difficulty, manually sample 20% stratified by class and reject inconsistent families until corrected. Use fictional evidence only. Exclude Jimin’s real information.
- Freeze 30 distinct screen passes with adjudicated clauses, accepted evidence alternatives, relation, depth, stars and routes before any comparisons. Use 15 English and 15 Chinese with short and long postings in each. Deliberately oversample negation, OR, depth and difficult Chinese wording. Freeze overlapping tags and report each subset and their union. Reserve a separate **30–50 manually labelled real JDs** for held-out validation including screen misses. Split by source, template family and near-duplicate group before expansion. No benchmark or holdout leakage into tuning, demonstrations or priors.
- Cross **Qwen3 4B** (primary), **Phi-4-mini 3.8B**, **Gemma 3 4B** and existing **`qwen3:8b`** with §2 A/B on those same 30 IDs. Run every cell twice with independent empty response caches, cold then warm runtime (480 scheduled evaluations). Pin hardware, runtime, quantization, template, tokenizer, prompt, order and §5 limits. Freeze the same set of complete evidence units for both arms. Count overflow against the affected arm without reducing A to fit B. Record unsupported settings or builds as untested and block selection of that cell. No silent substitutions. Replay saved outputs without calls.
- For each model, arm and pass report exact alignment accuracy overall and on each hard subset (correct jobs / all assigned jobs, accepted ID sets and relation/depth must agree), separate star and route accuracy, per-label errors, paired disagreements, complete grounded count, failure and overflow counts. Invalid responses count as misses even if fallback agrees. Report input/output tokens, load, peak memory, generation time and end-to-end median and nearest-rank p95 with timeouts included. Require ≥29/30 complete grounded, ≥27/30 correct routes and p95 ≤300 s **per pass**, ≥29/30 identical routes across passes and exact frozen replay. Inspect every A/B loss against gold before selection. No activation on a failed paired replay.
- If 4B quality still falls short, consider a **separate, explicitly approved offline LoRA experiment** using synthetic distillation and consented de-identified correction records. Freeze the base, adapter, data lineage and auditable rules. Repeat the comparisons and held-out checks under a new model version. This is outside routine self-updates. No training is authorized here.

### Cost hypotheses, unmeasured

For **100 jobs per batch**, test approximately **90% less input**, **96% less output** and **25× generation speed**. A 96% output reduction implies 25× only at equal decoding throughput with negligible fixed costs. Compare the proposed screen + compact alignment with a frozen full-input, full-output pass on every hard-filter survivor using the same model and hardware. Also isolate A/B on identical admitted jobs and report the legacy control separately. Measure total tokens and elapsed generation across attempts, cache state, failures, loads, queue delay and time to drain the same cohort across runs. Exclude discovery and writing. Report reductions as `1−new/base` and speed as `base_seconds/new_seconds`, undefined for zero denominators. Never count a deferred job as saved work. The accuracy hypothesis rests on screen recall and constrained alignment. Speed cannot waive the paired quality checks.

### Verification record

For the pinned control run `.venv/bin/python -m pytest -q tests/test_score_baseline.py tests/test_skill_evidence.py tests/test_matching_review.py tests/test_routing.py`. For full acceptance after implementation run `.venv/bin/python -m pytest -q`.

**Checks completed in AJ-293.** The four offline suites passed all 101 tests on each of 67d3491 and 79bba33. Independent arithmetic checks covered A–N, the 19 B1 rows at both minima with neutral fallback, and all 1,023 nonempty combinations of category and priority presence. These checks validate the reference calculations only. The new adapter, live local timing, empirical priors and end-to-end paired rollout replay remain unmeasured.

**AJ-298 self-review.** The scoring arithmetic remains intact. This revision separates admission from ranking, limits the compact JD input and removes low-star preparation. The main risks are missed clauses, small-model errors on negation and depth, and backlog under the run limits. Validate them by forced fine replay, the four-model A/B benchmark and the holdout. Accuracy, latency and savings for this pipeline remain unmeasured.
