# Synthetic alignment v0

Fictional requirement-to-evidence labels for AJ-302 / AJ-307. All requirements, resume bullets and implied systems are invented; nothing here is a real résumé, a real company, or a real posting. This fictionality notice lives only in the documentation so that the JSONL records contain no disclaimer tags or meta-labels.

## Files

- Generator: `scripts/generate_synthetic_alignment_v0.py`
- Output: `data/synthetic-alignment-v0.jsonl` (exactly 20 lines)

The generator is a fixed enumeration with no random number generator: realistic JD requirement templates × curated skill lexicon × diverse résumé-bullet evidence × one construction rule per sample. Running it twice writes identical bytes, and the script exits with status `1` if any schema, balance, anti-leakage or PII check fails.

## Record

Each line is one JSON object:

| Field | Meaning |
|---|---|
| `id` | `syn-v0-01` … `syn-v0-20` |
| `category` | One of the eight classes below |
| `source_template_id` | Requirement template id, for example `REQ-EQ-01` |
| `requirements` | `[{id: R1, text}]` |
| `evidence` | `[{id: E1, text}, …]` |
| `triples` | `[{requirement_id, evidence_id, tier, depth}]` |
| `rationale` | One sentence naming the rule, tier, behavioral basis and depth |

- `tier` is only `0`, `0.5` or `1`.
- `depth` is `1`, `2`, `3` or `null`. Every `tier: 0` triple and every bare skills-inventory (`LIST`) triple uses `depth: null`; all other triples carry `1`, `2` or `3`.
- Every triple cites existing `R*` / `E*` ids, and every requirement and evidence id is cited.

## Behavioral depth definitions

Evidence text expresses depth through concrete actions rather than explicit markers:

- `1`: coursework, following a tutorial, a local sandbox exercise, or a small personal script.
- `2`: owning a module independently and verifying results (benchmarks, snapshot checks, Lighthouse/integration tests, load tests, cross-checks, or model validation). Periodic/nightly runs or routine dashboard maintenance alone stay at `depth 2`.
- `3`: must show explicit production launch/deployment, live traffic, on-call rotation, SLA/SLO ownership, or leading failure/failover drills.
- `null`: tier `0` (not exposed / other team owns it / no years history) or bare skills inventory (`LIST`) with no project context.

## Anti-leakage and realism checks

`scripts/generate_synthetic_alignment_v0.py` rejects any requirement or evidence string containing meta-labels or leakage phrases, including `Depth marker`, `depth cue`, `registered alias`, `related to but not the same as`, `unrelated to`, `related entry for`, `The depth cue belongs to`, `fictional`, `虚构`, `not a bare skills list`, `rather than only on a skills inventory`, `posting term:`, `English label:`, prompt-style depth requests (`Show the level of`, `Describe the depth of`, `evidence at the level`), `0 years`, or `process supervision scripts`. It also rejects emails, URLs, phone numbers, 4-digit calendar years, and `parameter tuning` on React items.

- `LIST` requirements are written like ordinary JD bullets; evidence is a bare skills line (`Skills: ...` / `Technical Skills: ...`).
- `BI` requirements contain Chinese text only (no Latin letters), while `BI` evidence mixes Chinese and English.
- Related pairs use low-controversy same-task tools (`Tableau` ↔ `Power BI`, `Looker` ↔ `Power BI`, `Apache Spark` ↔ `Hadoop MapReduce` / `pandas`, `PostgreSQL` ↔ `MySQL`, `Kubernetes` ↔ `Docker Compose`).

## Construction rules

A sample is labeled by exactly one rule:

| Rule | Category | Samples | Tier behavior |
|---|---|---:|---|
| `EQ` | 等价 | 3 | `1` when evidence uses the canonical name or registered alias (`K8s`, `Postgres`) in project work |
| `REL` | 相关 | 2 | `0.5` when evidence uses a same-task different tool in project work |
| `NEG` | 否定 | 3 | `0` (`depth: null`) when the candidate had no exposure or another team owned the function |
| `OR` | OR | 2 | `1` when matching one side canonically, `0.5` when matching only a same-task related tool |
| `DEPTH` | 深度区分 | 3 | Two evidences for one requirement at distinct depths (`1`/`2`/`3`); canonical gives `1`, related gives `0.5` |
| `LIST` | 技能表降档 | 2 | One step down for bare skills lists with no project proof: `1 → 0.5`, `0.5 → 0`; `depth: null` |
| `YEARS` | 年限 | 3 | Tier reflects skill only: matching skill → `1` (years gap is computed separately by local rules, not in tier); no evidence for the skill → `0` (`depth: null`) |
| `BI` | 中英混合 | 2 | Chinese-only requirement + mixed zh/en evidence: registered pair → `1`; cross-language related tool → `0.5` |

Across all 20 samples (23 triples): `tier=0`: 5, `tier=0.5`: 7, `tier=1`: 11 (`tier=1` capped at ≤ 11); `depth=null`: 6, `depth=1`: 4, `depth=2`: 7, `depth=3`: 6.

## Rerun

From the repo root:

```bash
.venv/bin/python scripts/generate_synthetic_alignment_v0.py
```
