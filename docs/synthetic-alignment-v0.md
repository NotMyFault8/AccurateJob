# Synthetic alignment v0

Fictional requirement-to-evidence labels for AJ-302. People and projects in the file are invented. Nothing here is a real résumé or a real posting.

## Files

- Generator: `scripts/generate_synthetic_alignment_v0.py`
- Output: `data/synthetic-alignment-v0.jsonl` (exactly 20 lines)

The generator is a fixed enumeration: requirement templates × skill lexicon × evidence templates × one construction rule per sample. It does not use a random number generator. A second run writes the same bytes, and the script exits with status 1 if a check fails.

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
| `rationale` | One sentence naming the rule, the tier and the depth |

`tier` is only `0`, `0.5` or `1`. `depth` is only `1`, `2` or `3`. Every triple cites an existing `R*` / `E*` id, and every requirement and evidence id is cited.

## Template library

- Requirement templates `REQ-EQ-*`, `REQ-REL-*`, `REQ-NEG-*`, `REQ-OR-*`, `REQ-DEP-*`, `REQ-LIST-*`, `REQ-YRS-*`, `REQ-BI-*`. Each template is used once.
- Evidence templates `EV-PROJECT`, `EV-ALIAS`, `EV-RELATED`, `EV-DENY`, `EV-UNRELATED`, `EV-OR-ONE`, `EV-DEPTH`, `EV-LIST`, `EV-LIST-RELATED`, `EV-YEARS`, `EV-BI`.
- Skill lexicon: canonical English name, registered Chinese translation, one alias, one related phrase, one unrelated phrase.

## Construction rules

A sample is labeled by exactly one rule. Depth is the single `Depth marker` on that evidence, except a skills-inventory sample, which has no project and is depth 1.

| Rule | Category | Tier |
|---|---|---|
| `EQ` | 等价 | 1 when the evidence uses the canonical name or the registered alias in a project sentence |
| `REL` | 相关 | 0.5 when the evidence uses the related phrase and not the name or alias |
| `NEG` | 否定 | 0 for an explicit denial or an unrelated phrase |
| `OR` | OR | 1 when the requirement says A or B and the evidence matches exactly one side |
| `DEPTH` | 深度区分 | 1, because the skill matches; depth is 1 introductory use, 2 tuning or validation, 3 production ownership |
| `LIST` | 技能表降档 | one step down from the inventory match: equivalent 1 → 0.5, related 0.5 → 0; depth 1 |
| `YEARS` | 年限 | equivalent skill, then compare years: evidence ≥ required → 1; `0 < evidence < required` → 0.5; evidence `0` → 0 |
| `BI` | 中英混合 | registered Chinese/English pair → 1; cross-language related phrase → 0.5 |

Counts are 3, 2, 3, 2, 3, 2, 3, 2 in the category order above (each class 2 or 3, total 20).

## Rerun

From the repo root:

```bash
.venv/bin/python scripts/generate_synthetic_alignment_v0.py
```
