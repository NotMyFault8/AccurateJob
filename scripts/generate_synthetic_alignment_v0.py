"""Build the fictional requirement-evidence alignment set.

The 20 samples are a fixed enumeration of requirement templates, skill lexicon
entries, evidence templates and construction rules. There is no RNG. Running
this script twice writes the same bytes.

From the repo root:

    .venv/bin/python scripts/generate_synthetic_alignment_v0.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "synthetic-alignment-v0.jsonl"

# Construction rules. A sample uses exactly one rule, so the tier and depth
# are a function of that rule plus the slots below.
RULES: dict[str, str] = {
    "EQ": "等价技能满足给 1：证据技能是要求技能的规范名或登记别名，且写在项目叙述里",
    "REL": "相关但不等价给 0.5：证据技能在该要求技能的相关词表中，且不是规范名或别名",
    "NEG": "无关或明确否定给 0：证据写明未使用该技能，或证据技能落在无关词表",
    "OR": "OR 替代满足其一给 1：要求写成 A 或 B，证据只等价满足其中一项",
    "DEPTH": "深度只取证据里的唯一标记：1=用过/入门，2=调参或验证/熟练，3=上生产/专家；技能等价时档位为 1",
    "LIST": "仅在技能清单罗列且无项目证据时降一档：等价清单由 1 降为 0.5，相关清单由 0.5 降为 0，深度记为 1",
    "YEARS": "年限门槛按证据年限与要求年限比较：等价且证据年限大于等于要求年限为 1，等价且 0<证据年限<要求年限为 0.5，证据年限为 0 为 0",
    "BI": "中英混合按登记表判定：登记的中英译对视为等价给 1，跨语言相关对给 0.5；深度仍取唯一深度标记",
}

CATEGORIES = (
    "等价",
    "相关",
    "否定",
    "OR",
    "深度区分",
    "技能表降档",
    "年限",
    "中英混合",
)

RULE_CATEGORY = {
    "EQ": "等价",
    "REL": "相关",
    "NEG": "否定",
    "OR": "OR",
    "DEPTH": "深度区分",
    "LIST": "技能表降档",
    "YEARS": "年限",
    "BI": "中英混合",
}

DEPTH_MARKER = {
    1: "Depth marker: introductory use.",
    2: "Depth marker: parameter tuning and validation.",
    3: "Depth marker: production ownership.",
}

# id -> canonical English, registered Chinese translation, aliases, one related
# phrase, one unrelated phrase. Aliases count as the same skill. Related does not.
SKILLS: dict[str, dict[str, object]] = {
    "python": {
        "en": "Python",
        "zh": "Python 编程",
        "aliases": ("CPython",),
        "related": "Bash scripting",
        "unrelated": "watercolor illustration",
    },
    "sql": {
        "en": "SQL",
        "zh": "结构化查询语言",
        "aliases": ("Structured Query Language",),
        "related": "spreadsheet formulas",
        "unrelated": "ceramics glazing",
    },
    "docker": {
        "en": "Docker",
        "zh": "Docker 容器",
        "aliases": ("Docker Engine",),
        "related": "virtual machines",
        "unrelated": "ballet notation",
    },
    "airflow": {
        "en": "Apache Airflow",
        "zh": "Airflow 调度",
        "aliases": ("Airflow DAGs",),
        "related": "cron scheduling",
        "unrelated": "origami folding",
    },
    "react": {
        "en": "React",
        "zh": "React 界面",
        "aliases": ("React.js",),
        "related": "server-rendered templates",
        "unrelated": "marine biology",
    },
    "go": {
        "en": "Go",
        "zh": "Go 语言",
        "aliases": ("Golang",),
        "related": "shell scripts",
        "unrelated": "poetry scansion",
    },
    "spark": {
        "en": "Apache Spark",
        "zh": "Spark 大数据",
        "aliases": ("Spark SQL engine",),
        "related": "single-node dataframe scripts",
        "unrelated": "landscape painting",
    },
    "terraform": {
        "en": "Terraform",
        "zh": "Terraform 配置",
        "aliases": ("Terraform CLI",),
        "related": "hand-edited cloud checklists",
        "unrelated": "flute performance",
    },
    "pytorch": {
        "en": "PyTorch",
        "zh": "PyTorch 框架",
        "aliases": ("PyTorch library",),
        "related": "spreadsheet regression",
        "unrelated": "bookbinding",
    },
    "kubernetes": {
        "en": "Kubernetes",
        "zh": "Kubernetes 编排",
        "aliases": ("K8s",),
        "related": "process supervision scripts",
        "unrelated": "quilt design",
    },
}

REQUIREMENT_TEMPLATES = {
    "REQ-EQ-01": "The role requires delivered work using {skill}.",
    "REQ-EQ-02": "Applicants must show practical experience with {skill}.",
    "REQ-EQ-03": "This opening depends on applied {skill}.",
    "REQ-REL-01": "The posting lists {skill} as required experience.",
    "REQ-REL-02": "Candidates are expected to bring {skill}.",
    "REQ-NEG-01": "The job requires {skill}.",
    "REQ-NEG-02": "Successful work in this role uses {skill}.",
    "REQ-NEG-03": "{skill} is a required part of the job.",
    "REQ-OR-01": "Experience with {skill_a} or {skill_b} satisfies this requirement.",
    "REQ-OR-02": "The team accepts either {skill_a} or {skill_b}.",
    "REQ-DEP-01": "Show the level of {skill} practice.",
    "REQ-DEP-02": "Describe the depth of {skill} work.",
    "REQ-DEP-03": "Provide {skill} evidence at the level it reached.",
    "REQ-LIST-01": "The role needs project evidence of {skill}, not a bare skills list.",
    "REQ-LIST-02": "{skill} must be shown in project work rather than only on a skills inventory.",
    "REQ-YRS-01": "At least {years} years of {skill} are required.",
    "REQ-YRS-02": "The requirement sets a minimum of {years} years using {skill}.",
    "REQ-YRS-03": "This role asks for {years} years or more of {skill}.",
    "REQ-BI-01": "需要{skill_zh}的项目实践（posting term: {skill_en}）。",
    "REQ-BI-02": "要求熟悉 {skill_zh}，English label: {skill_en}.",
}

EVIDENCE_TEMPLATES = {
    "EV-PROJECT": "On the fictional project {project}, the candidate worked with {surface}. {depth}",
    "EV-ALIAS": "On the fictional project {project}, the candidate worked with {surface}, a registered alias of {canonical}. {depth}",
    "EV-RELATED": "On the fictional project {project}, the candidate worked with {surface}, related to but not the same as {canonical}. {depth}",
    "EV-DENY": "On the fictional project {project}, the candidate explicitly did not use {surface}. The depth cue belongs to the note, not to use of that skill. {depth}",
    "EV-UNRELATED": "On the fictional project {project}, the documented work is {surface}, unrelated to {canonical}. The depth cue belongs to that unrelated work. {depth}",
    "EV-OR-ONE": "On the fictional project {project}, the candidate worked with {surface}. {depth}",
    "EV-DEPTH": "On the fictional project {project}, the candidate worked with {surface}. {depth}",
    "EV-LIST": "Fictional skills inventory with no project attached: {surface}.",
    "EV-LIST-RELATED": "Fictional skills inventory with no project attached: {surface}, a related entry for {canonical}.",
    "EV-YEARS": "On the fictional project {project}, the record shows {years} years with {surface}. {depth}",
    "EV-BI": "虚构项目 {project} 记录候选人使用 {surface}。{depth}",
}

# Fixed sample order. Slots only; tier and depth are derived.
SPECS: list[dict[str, object]] = [
    {
        "id": "syn-v0-01",
        "rule": "EQ",
        "template": "REQ-EQ-01",
        "skill": "python",
        "evidence": [
            {"template": "EV-PROJECT", "via": "canonical", "depth": 2, "project": "Lumen Ledger"},
        ],
    },
    {
        "id": "syn-v0-02",
        "rule": "EQ",
        "template": "REQ-EQ-02",
        "skill": "sql",
        "evidence": [
            {"template": "EV-ALIAS", "via": "alias", "depth": 3, "project": "Paper Kite Batch"},
        ],
    },
    {
        "id": "syn-v0-03",
        "rule": "EQ",
        "template": "REQ-EQ-03",
        "skill": "docker",
        "evidence": [
            {"template": "EV-ALIAS", "via": "alias", "depth": 1, "project": "Northglass Queue"},
        ],
    },
    {
        "id": "syn-v0-04",
        "rule": "REL",
        "template": "REQ-REL-01",
        "skill": "python",
        "evidence": [
            {"template": "EV-RELATED", "via": "related", "depth": 2, "project": "Cinder Catalog"},
        ],
    },
    {
        "id": "syn-v0-05",
        "rule": "REL",
        "template": "REQ-REL-02",
        "skill": "spark",
        "evidence": [
            {"template": "EV-RELATED", "via": "related", "depth": 1, "project": "Marrow Metrics"},
        ],
    },
    {
        "id": "syn-v0-06",
        "rule": "NEG",
        "template": "REQ-NEG-01",
        "skill": "airflow",
        "evidence": [
            {"template": "EV-DENY", "via": "negation", "depth": 1, "project": "Yellowboat Index"},
        ],
    },
    {
        "id": "syn-v0-07",
        "rule": "NEG",
        "template": "REQ-NEG-02",
        "skill": "react",
        "evidence": [
            {"template": "EV-UNRELATED", "via": "unrelated", "depth": 3, "project": "Softlantern ETL"},
        ],
    },
    {
        "id": "syn-v0-08",
        "rule": "NEG",
        "template": "REQ-NEG-03",
        "skill": "go",
        "evidence": [
            {"template": "EV-DENY", "via": "negation", "depth": 2, "project": "Kettlebridge UI"},
        ],
    },
    {
        "id": "syn-v0-09",
        "rule": "OR",
        "template": "REQ-OR-01",
        "skill_a": "python",
        "skill_b": "go",
        "hit": "go",
        "evidence": [
            {"template": "EV-OR-ONE", "via": "canonical", "depth": 2, "project": "Osprey Forms", "skill": "go"},
        ],
    },
    {
        "id": "syn-v0-10",
        "rule": "OR",
        "template": "REQ-OR-02",
        "skill_a": "terraform",
        "skill_b": "kubernetes",
        "hit": "terraform",
        "evidence": [
            {"template": "EV-OR-ONE", "via": "canonical", "depth": 1, "project": "Driftglass Inference", "skill": "terraform"},
        ],
    },
    {
        "id": "syn-v0-11",
        "rule": "DEPTH",
        "template": "REQ-DEP-01",
        "skill": "pytorch",
        "evidence": [
            {"template": "EV-DEPTH", "via": "canonical", "depth": 1, "project": "Pondskip Deploy"},
            {"template": "EV-DEPTH", "via": "canonical", "depth": 3, "project": "Amberwick Scheduler"},
        ],
    },
    {
        "id": "syn-v0-12",
        "rule": "DEPTH",
        "template": "REQ-DEP-02",
        "skill": "airflow",
        "evidence": [
            {"template": "EV-DEPTH", "via": "canonical", "depth": 1, "project": "Thimble Trace"},
            {"template": "EV-DEPTH", "via": "canonical", "depth": 2, "project": "Cobalt Notebook"},
        ],
    },
    {
        "id": "syn-v0-13",
        "rule": "DEPTH",
        "template": "REQ-DEP-03",
        "skill": "react",
        "evidence": [
            {"template": "EV-DEPTH", "via": "canonical", "depth": 2, "project": "Fernwheel API"},
            {"template": "EV-DEPTH", "via": "canonical", "depth": 3, "project": "Quartzline Store"},
        ],
    },
    {
        "id": "syn-v0-14",
        "rule": "LIST",
        "template": "REQ-LIST-01",
        "skill": "python",
        "evidence": [
            {"template": "EV-LIST", "via": "canonical", "depth": 1, "project": ""},
        ],
    },
    {
        "id": "syn-v0-15",
        "rule": "LIST",
        "template": "REQ-LIST-02",
        "skill": "kubernetes",
        "evidence": [
            {"template": "EV-LIST-RELATED", "via": "related", "depth": 1, "project": ""},
        ],
    },
    {
        "id": "syn-v0-16",
        "rule": "YEARS",
        "template": "REQ-YRS-01",
        "skill": "sql",
        "min_years": 5,
        "evidence": [
            {"template": "EV-YEARS", "via": "canonical", "depth": 3, "years": 5, "project": "Nimblewick Pipe"},
        ],
    },
    {
        "id": "syn-v0-17",
        "rule": "YEARS",
        "template": "REQ-YRS-02",
        "skill": "docker",
        "min_years": 4,
        "evidence": [
            {"template": "EV-YEARS", "via": "canonical", "depth": 2, "years": 2, "project": "Hearthline Model"},
        ],
    },
    {
        "id": "syn-v0-18",
        "rule": "YEARS",
        "template": "REQ-YRS-03",
        "skill": "pytorch",
        "min_years": 3,
        "evidence": [
            {"template": "EV-YEARS", "via": "canonical", "depth": 1, "years": 0, "project": "Sableclock Jobs"},
        ],
    },
    {
        "id": "syn-v0-19",
        "rule": "BI",
        "template": "REQ-BI-01",
        "skill": "spark",
        "evidence": [
            {"template": "EV-BI", "via": "translation", "depth": 3, "project": "Ivyquartz Mesh"},
        ],
    },
    {
        "id": "syn-v0-20",
        "rule": "BI",
        "template": "REQ-BI-02",
        "skill": "go",
        "evidence": [
            {"template": "EV-BI", "via": "cross_related", "depth": 2, "project": "Bramble Cache"},
        ],
    },
]

CJK = re.compile(r"[\u4e00-\u9fff]")
WORD = re.compile(r"[A-Za-z]")


class ValidationError(Exception):
    pass


def fail(message: str) -> None:
    raise ValidationError(message)


def skill_of(skill_id: str) -> dict[str, object]:
    if skill_id not in SKILLS:
        fail(f"unknown skill {skill_id}")
    return SKILLS[skill_id]


def phrase(text: str, needle: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(needle)}(?![A-Za-z0-9])", text) is not None


def surface_for(skill_id: str, via: str) -> str:
    skill = skill_of(skill_id)
    if via in {"canonical", "translation"}:
        if via == "translation":
            return str(skill["en"])
        return str(skill["en"])
    if via == "alias":
        aliases = skill["aliases"]
        if not isinstance(aliases, tuple) or len(aliases) != 1:
            fail(f"{skill_id} needs exactly one alias")
        return aliases[0]
    if via in {"related", "cross_related"}:
        return str(skill["related"])
    if via == "negation":
        return str(skill["en"])
    if via == "unrelated":
        return str(skill["unrelated"])
    fail(f"unknown via {via}")
    return ""


def norm_tier(value: float) -> int | float:
    if abs(value - 0.5) < 1e-9:
        return 0.5
    if abs(value - 1) < 1e-9:
        return 1
    if abs(value) < 1e-9:
        return 0
    fail(f"tier {value} is outside 0/0.5/1")
    return 0


def derive_tier(spec: dict[str, object], evidence: dict[str, object]) -> int | float:
    """Return the only tier this rule assigns to one evidence slot."""
    rule = str(spec["rule"])
    via = str(evidence["via"])
    if rule == "EQ":
        if via not in {"canonical", "alias"}:
            fail(f"{spec['id']} EQ requires a canonical name or alias")
        return 1
    if rule == "REL":
        if via != "related":
            fail(f"{spec['id']} REL requires the related lexicon entry")
        return 0.5
    if rule == "NEG":
        if via not in {"negation", "unrelated"}:
            fail(f"{spec['id']} NEG requires denial or an unrelated entry")
        return 0
    if rule == "OR":
        hit = str(spec["hit"])
        options = {str(spec["skill_a"]), str(spec["skill_b"])}
        if hit not in options or str(evidence.get("skill")) != hit or via != "canonical":
            fail(f"{spec['id']} OR evidence must canonically match exactly one side")
        return 1
    if rule == "DEPTH":
        if via != "canonical":
            fail(f"{spec['id']} DEPTH requires the canonical skill")
        return 1
    if rule == "LIST":
        if via == "canonical":
            base = 1.0
        elif via == "related":
            base = 0.5
        else:
            fail(f"{spec['id']} LIST requires a canonical or related inventory entry")
            base = 0.0
        if int(evidence["depth"]) != 1:
            fail(f"{spec['id']} LIST depth is fixed at 1")
        return norm_tier(base - 0.5)
    if rule == "YEARS":
        if via != "canonical":
            fail(f"{spec['id']} YEARS compares years of the required skill")
        have = int(evidence["years"])  # type: ignore[arg-type]
        need = int(spec["min_years"])  # type: ignore[arg-type]
        if have < 0 or need <= 0:
            fail(f"{spec['id']} years must be non-negative and the bar positive")
        if have >= need:
            return 1
        if have > 0:
            return 0.5
        return 0
    if rule == "BI":
        if via == "translation":
            return 1
        if via == "cross_related":
            return 0.5
        fail(f"{spec['id']} BI requires a translation pair or a cross-language related entry")
    fail(f"unknown rule {rule}")
    return 0


def derive_depth(spec: dict[str, object], evidence: dict[str, object]) -> int:
    rule = str(spec["rule"])
    depth = int(evidence["depth"])  # type: ignore[arg-type]
    if depth not in {1, 2, 3}:
        fail(f"{spec['id']} depth {depth} is outside 1/2/3")
    if rule == "LIST":
        return 1
    return depth


def render_requirement(spec: dict[str, object]) -> str:
    template_id = str(spec["template"])
    if template_id not in REQUIREMENT_TEMPLATES:
        fail(f"missing requirement template {template_id}")
    rule = str(spec["rule"])
    if rule == "OR":
        skill_a = skill_of(str(spec["skill_a"]))
        skill_b = skill_of(str(spec["skill_b"]))
        return REQUIREMENT_TEMPLATES[template_id].format(
            skill_a=skill_a["en"],
            skill_b=skill_b["en"],
        )
    skill = skill_of(str(spec["skill"]))
    if rule == "BI":
        return REQUIREMENT_TEMPLATES[template_id].format(
            skill_zh=skill["zh"],
            skill_en=skill["en"],
        )
    if rule == "YEARS":
        return REQUIREMENT_TEMPLATES[template_id].format(
            skill=skill["en"],
            years=int(spec["min_years"]),  # type: ignore[arg-type]
        )
    return REQUIREMENT_TEMPLATES[template_id].format(skill=skill["en"])


def render_evidence(spec: dict[str, object], evidence: dict[str, object]) -> str:
    template_id = str(evidence["template"])
    if template_id not in EVIDENCE_TEMPLATES:
        fail(f"missing evidence template {template_id}")
    skill_id = str(evidence.get("skill") or spec.get("skill"))
    skill = skill_of(skill_id)
    via = str(evidence["via"])
    surface = surface_for(skill_id, via)
    depth = derive_depth(spec, evidence)
    text = EVIDENCE_TEMPLATES[template_id].format(
        project=evidence.get("project", ""),
        surface=surface,
        canonical=skill["en"],
        depth=DEPTH_MARKER[depth],
        years=evidence.get("years", ""),
    )
    if "fictional" not in text.lower() and "虚构" not in text:
        fail(f"{spec['id']} evidence must stay fictional")
    return text


def why(spec: dict[str, object], index: int, evidence: dict[str, object], tier: int | float, depth: int) -> str:
    rule = str(spec["rule"])
    slot = f"R1-E{index}"
    tier_text = "0.5" if tier == 0.5 else str(tier)
    skill_id = str(evidence.get("skill") or spec.get("skill"))
    skill = skill_of(skill_id)
    via = str(evidence["via"])
    surface = surface_for(skill_id, via)
    if rule == "EQ":
        kind = "登记别名" if via == "alias" else "规范名"
        return f"{slot} 以{kind} {surface} 指向 {skill['en']}，等价满足，档位 {tier_text}，depth {depth}"
    if rule == "REL":
        return f"{slot} 的 {surface} 在相关词表且不是 {skill['en']} 的别名，档位 {tier_text}，depth {depth}"
    if rule == "NEG" and via == "negation":
        return f"{slot} 写明未使用 {surface}，档位 {tier_text}，depth {depth}"
    if rule == "NEG":
        return f"{slot} 的 {surface} 在无关词表，档位 {tier_text}，depth {depth}"
    if rule == "OR":
        other = str(spec["skill_b"] if spec["hit"] == spec["skill_a"] else spec["skill_a"])
        return (
            f"{slot} 只等价满足 {skill['en']}，未写 {skill_of(other)['en']}，"
            f"满足其一，档位 {tier_text}，depth {depth}"
        )
    if rule == "DEPTH":
        return f"{slot} 技能等价所以档位 {tier_text}，唯一深度标记为 depth {depth}"
    if rule == "LIST" and via == "canonical":
        return f"{slot} 只有技能清单中的 {surface}、无项目证据，由 1 降为 {tier_text}，depth {depth}"
    if rule == "LIST":
        return f"{slot} 只有相关清单项 {surface}、无项目证据，由 0.5 降为 {tier_text}，depth {depth}"
    if rule == "YEARS":
        return (
            f"{slot} 证据年限 {evidence['years']} 与要求年限 {spec['min_years']} 比较，"
            f"档位 {tier_text}，depth {depth}"
        )
    if rule == "BI" and via == "translation":
        return f"{slot} 中{skill['zh']}与 {surface} 是登记译对，档位 {tier_text}，depth {depth}"
    if rule == "BI":
        return f"{slot} 跨语言相关项 {surface} 不是{skill['zh']}的译对，档位 {tier_text}，depth {depth}"
    fail(f"no rationale clause for {rule}")
    return ""


def build_sample(spec: dict[str, object]) -> dict[str, object]:
    rule = str(spec["rule"])
    if RULE_CATEGORY[rule] != spec.get("category", RULE_CATEGORY[rule]):
        fail(f"{spec['id']} category does not match its rule")
    requirement = render_requirement(spec)
    evidences = []
    triples = []
    clauses = []
    raw_evidence = spec["evidence"]
    if not isinstance(raw_evidence, list) or not raw_evidence:
        fail(f"{spec['id']} needs evidence")
    for index, evidence in enumerate(raw_evidence, start=1):
        if not isinstance(evidence, dict):
            fail(f"{spec['id']} evidence {index} is not a slot")
        text = render_evidence(spec, evidence)
        tier = derive_tier(spec, evidence)
        depth = derive_depth(spec, evidence)
        evidences.append({"id": f"E{index}", "text": text})
        triples.append(
            {
                "requirement_id": "R1",
                "evidence_id": f"E{index}",
                "tier": tier,
                "depth": depth,
            }
        )
        clauses.append(why(spec, index, evidence, tier, depth))
    rationale = f"命中构造规则 {rule}（{RULES[rule]}）：" + "；".join(clauses) + "。"
    return {
        "id": spec["id"],
        "category": RULE_CATEGORY[rule],
        "source_template_id": spec["template"],
        "requirements": [{"id": "R1", "text": requirement}],
        "evidence": evidences,
        "triples": triples,
        "rationale": rationale,
    }


def build_samples() -> list[dict[str, object]]:
    check_lexicon()
    if len(SPECS) != 20:
        fail(f"expected 20 specs, found {len(SPECS)}")
    return [build_sample(spec) for spec in SPECS]


def check_lexicon() -> None:
    seen: set[str] = set()
    for skill_id, skill in SKILLS.items():
        tokens = [str(skill["en"]), str(skill["zh"]), str(skill["related"]), str(skill["unrelated"])]
        aliases = skill["aliases"]
        if not isinstance(aliases, tuple):
            fail(f"{skill_id} aliases must be a tuple")
        tokens.extend(aliases)
        if len(tokens) != len(set(tokens)):
            fail(f"{skill_id} lexicon entries overlap")
        for token in tokens:
            if token in seen:
                fail(f"duplicate lexicon surface {token}")
            seen.add(token)
        for depth, marker in DEPTH_MARKER.items():
            if depth not in {1, 2, 3} or marker.count("Depth marker:") != 1:
                fail("depth markers must be unique and explicit")


def valid_tier(value: object) -> bool:
    if isinstance(value, bool):
        return False
    if value == 0.5:
        return isinstance(value, float)
    return value in (0, 1) and isinstance(value, int)


def valid_depth(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value in (1, 2, 3)


def validate(samples: list[dict[str, object]]) -> None:
    if len(samples) != 20:
        fail(f"expected 20 samples, found {len(samples)}")
    ids = [str(sample["id"]) for sample in samples]
    if ids != [f"syn-v0-{index:02d}" for index in range(1, 21)]:
        fail(f"sample ids are not the fixed sequence: {ids}")
    counts: dict[str, int] = {name: 0 for name in CATEGORIES}
    template_ids = [str(sample["source_template_id"]) for sample in samples]
    if len(template_ids) != len(set(template_ids)):
        fail("source_template_id values must be unique in this enumeration")
    if set(template_ids) != set(REQUIREMENT_TEMPLATES):
        fail("samples do not cover the requirement template library exactly once")
    for spec, sample in zip(SPECS, samples, strict=True):
        category = str(sample["category"])
        if category not in counts:
            fail(f"{sample['id']} category {category} is outside the eight classes")
        counts[category] += 1
        if category != RULE_CATEGORY[str(spec["rule"])]:
            fail(f"{sample['id']} category drifted from its rule")
        requirements = sample["requirements"]
        evidences = sample["evidence"]
        triples = sample["triples"]
        if not isinstance(requirements, list) or not isinstance(evidences, list) or not isinstance(triples, list):
            fail(f"{sample['id']} lists are malformed")
        req_ids = [str(item["id"]) for item in requirements]  # type: ignore[index]
        evi_ids = [str(item["id"]) for item in evidences]  # type: ignore[index]
        if req_ids != [f"R{index}" for index in range(1, len(req_ids) + 1)]:
            fail(f"{sample['id']} requirement ids are not contiguous")
        if evi_ids != [f"E{index}" for index in range(1, len(evi_ids) + 1)]:
            fail(f"{sample['id']} evidence ids are not contiguous")
        if len(req_ids) != len(set(req_ids)) or len(evi_ids) != len(set(evi_ids)):
            fail(f"{sample['id']} has duplicate ids")
        seen_pairs: set[tuple[str, str]] = set()
        cited_reqs: set[str] = set()
        cited_evis: set[str] = set()
        for triple in triples:
            if not isinstance(triple, dict):
                fail(f"{sample['id']} triple is malformed")
            req_id = str(triple["requirement_id"])
            evi_id = str(triple["evidence_id"])
            if req_id not in req_ids or evi_id not in evi_ids:
                fail(f"{sample['id']} triple {req_id}-{evi_id} cites a missing id")
            if not valid_tier(triple["tier"]) or not valid_depth(triple["depth"]):
                fail(f"{sample['id']} triple tier/depth out of range: {triple}")
            pair = (req_id, evi_id)
            if pair in seen_pairs:
                fail(f"{sample['id']} repeats {req_id}-{evi_id}")
            seen_pairs.add(pair)
            cited_reqs.add(req_id)
            cited_evis.add(evi_id)
        if cited_reqs != set(req_ids) or cited_evis != set(evi_ids):
            fail(f"{sample['id']} numbered references are incomplete")
        rebuilt = build_sample(spec)
        if rebuilt != sample:
            fail(f"{sample['id']} does not match the rule derivation")
        check_text(spec, sample)
    if any(not 2 <= count <= 3 for count in counts.values()) or sum(counts.values()) != 20:
        fail(f"category balance out of range: {counts}")
    if set(counts) != set(CATEGORIES):
        fail(f"missing category: {counts}")


def check_text(spec: dict[str, object], sample: dict[str, object]) -> None:
    rule = str(spec["rule"])
    requirement = sample["requirements"][0]["text"]  # type: ignore[index]
    evidences = sample["evidence"]
    if not isinstance(requirement, str) or not requirement.strip():
        fail(f"{sample['id']} empty requirement")
    combined = requirement + "\n" + "\n".join(str(item["text"]) for item in evidences)  # type: ignore[index]
    has_cjk = CJK.search(combined) is not None
    has_latin = WORD.search(combined) is not None
    if rule == "BI":
        if not (has_cjk and has_latin):
            fail(f"{sample['id']} bilingual sample is not mixed")
    elif has_cjk:
        fail(f"{sample['id']} monolingual sample contains Chinese")
    rationale = str(sample["rationale"])
    if rationale.count("。") != 1 or not rationale.endswith("。"):
        fail(f"{sample['id']} rationale must be one sentence")
    if f"构造规则 {rule}" not in rationale:
        fail(f"{sample['id']} rationale does not name its rule")
    for triple in sample["triples"]:  # type: ignore[union-attr]
        tier = triple["tier"]
        depth = triple["depth"]
        tier_text = "0.5" if tier == 0.5 else str(tier)
        if tier_text not in rationale or f"depth {depth}" not in rationale:
            fail(f"{sample['id']} rationale misses tier or depth")
    raw = spec["evidence"]
    if not isinstance(raw, list):
        fail(f"{spec['id']} evidence missing")
    for index, (evidence, rendered) in enumerate(zip(raw, evidences, strict=True), start=1):
        text = str(rendered["text"])  # type: ignore[index]
        markers = text.count("Depth marker:")
        if rule == "LIST":
            if markers != 0 or "project" in text.lower() and "no project" not in text.lower():
                fail(f"{sample['id']} skill-list evidence must not carry project proof")
            if "Depth marker:" in text:
                fail(f"{sample['id']} skill-list evidence must not carry a depth marker")
        else:
            depth = int(evidence["depth"])  # type: ignore[arg-type]
            if markers != 1 or DEPTH_MARKER[depth] not in text:
                fail(f"{sample['id']} E{index} depth marker is not unique")
        skill_id = str(evidence.get("skill") or spec.get("skill"))
        surface = surface_for(skill_id, str(evidence["via"]))
        if surface not in text:
            fail(f"{sample['id']} E{index} lost its skill surface")
    if rule == "OR":
        hit = skill_of(str(spec["hit"]))
        other_id = str(spec["skill_b"] if spec["hit"] == spec["skill_a"] else spec["skill_a"])
        other = skill_of(other_id)
        evidence_text = " ".join(str(item["text"]) for item in evidences)  # type: ignore[index]
        if not phrase(evidence_text, str(hit["en"])) or phrase(evidence_text, str(other["en"])):
            fail(f"{sample['id']} OR evidence does not satisfy exactly one side")
        if " or " not in str(requirement):
            fail(f"{sample['id']} OR requirement has no alternative")
    if rule == "YEARS":
        evidence_text = str(evidences[0]["text"])  # type: ignore[index]
        if f"{spec['evidence'][0]['years']} years" not in evidence_text:  # type: ignore[index]
            fail(f"{sample['id']} years evidence lost the year count")
        if f"{spec['min_years']} years" not in str(requirement):
            fail(f"{sample['id']} years requirement lost the year bar")
    if rule == "DEPTH":
        depths = [int(item["depth"]) for item in raw]  # type: ignore[index]
        if len(depths) < 2 or len(set(depths)) < 2:
            fail(f"{sample['id']} depth sample does not distinguish depths")
    if rule == "NEG":
        evidence_text = " ".join(str(item["text"]) for item in evidences)  # type: ignore[index]
        via = str(raw[0]["via"])  # type: ignore[index]
        if via == "negation" and "explicitly did not use" not in evidence_text:
            fail(f"{sample['id']} negation sample is not an explicit denial")
        if via == "unrelated" and "unrelated to" not in evidence_text:
            fail(f"{sample['id']} unrelated sample is not marked unrelated")


def serialize(samples: list[dict[str, object]]) -> str:
    lines = [
        json.dumps(sample, ensure_ascii=False, separators=(",", ":"))
        for sample in samples
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    try:
        samples = build_samples()
        validate(samples)
        text = serialize(samples)
        again = serialize(build_samples())
        if text != again:
            fail("two enumerations disagreed")
        if len(text.splitlines()) != 20 or not text.endswith("\n") or text.endswith("\n\n"):
            fail("JSONL line count is not exactly 20")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8", newline="\n")
        written = OUT.read_text(encoding="utf-8")
        if written != text:
            fail("reread output differs from the generated bytes")
        loaded = [json.loads(line) for line in written.splitlines()]
        validate(loaded)
    except ValidationError as exc:
        print(f"validation failed: {exc}", file=sys.stderr)
        return 1
    except (OSError, TypeError, ValueError, KeyError) as exc:
        print(f"validation failed: {exc}", file=sys.stderr)
        return 1
    counts: dict[str, int] = {}
    for sample in samples:
        counts[str(sample["category"])] = counts.get(str(sample["category"]), 0) + 1
    print(f"wrote {OUT.relative_to(ROOT)}")
    print(f"lines {len(text.splitlines())}")
    print("categories " + ", ".join(f"{name}={counts[name]}" for name in CATEGORIES))
    print("validation ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
