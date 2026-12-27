"""Build the fictional requirement-evidence alignment set (v0).

The 20 samples are a fixed enumeration of realistic JD requirement templates,
a curated skill lexicon, diverse resume-bullet evidence texts and explicit
construction rules. There is no RNG. Running this script twice writes the same
bytes.

All fictionality disclaimers live in docs/synthetic-alignment-v0.md and its
Chinese copy; the JSONL records intentionally omit meta-labels such as
"fictional", "Depth marker:", "registered alias of" or "unrelated to".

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

# Explicit depth criteria referenced by the rules and docs.
# depth 3 requires explicit production launch/deployment, live traffic,
# on-call rotation, SLA/SLO ownership, or leading failure drills; periodic
# batch runs or routine dashboard maintenance alone stay at depth 2.
DEPTH_RULES = (
    "depth 1=探索/课程/自用小脚本，depth 2=负责模块并验证（仅周期运行或日常维护算 depth 2），"
    "depth 3=必须有明确上线、线上流量、值班、SLA/SLO 或主导故障演练"
)

# Construction rules. A sample uses exactly one rule, so tier and depth are a
# deterministic function of that rule plus the structured slot values below.
RULES: dict[str, str] = {
    "EQ": f"等价技能满足给 1：证据在具体项目中体现要求技能的规范名或登记别名（{DEPTH_RULES}）",
    "REL": f"相关但不等价给 0.5：证据在具体项目中使用与要求同任务但不同工具的相关技能（{DEPTH_RULES}）",
    "NEG": "未接触或由其他团队承担给 0：证据表明候选人未使用该技能或该职能由他人负责，depth 记为 null",
    "OR": f"OR 替代满足其一给 1、仅命中同任务相关工具给 0.5：要求写成 A 或 B，证据未命中另一侧（{DEPTH_RULES}）",
    "DEPTH": f"同一要求下比较不同深度证据：技能等价给 1、相关技能给 0.5（{DEPTH_RULES}）",
    "LIST": "仅在技能清单罗列且无项目证据时降一档：等价清单由 1 降为 0.5，相关清单由 0.5 降为 0，depth 记为 null",
    "YEARS": "年限类样本的档位只看技能：等价给 1，完全无该技能证据给 0 且 depth 为 null；年限差距由本地规则单独计算、不进档位",
    "BI": f"中英混合（要求纯中文、证据中英混合）：命中登记译对给 1，命中同任务跨语言相关工具给 0.5（{DEPTH_RULES}）",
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

# Forbidden leakage, meta-label and disclaimer phrases inside JSONL requirement
# and evidence text. Fictionality statements belong only in docs/.
FORBIDDEN_TEXT_PATTERNS: tuple[tuple[str, str], ...] = (
    ("depth marker", r"depth\s*marker"),
    ("depth cue", r"depth\s*cue"),
    ("registered alias", r"registered\s+alias"),
    ("related to but not the same as", r"related\s+to\s+but\s+not\s+the\s+same\s+as"),
    ("unrelated to", r"unrelated\s+to"),
    ("related entry for", r"related\s+entry\s+for"),
    ("the depth cue belongs to", r"the\s+depth\s+cue\s+belongs\s+to"),
    ("fictional disclaimer", r"\bfictional\b"),
    ("Chinese fictional disclaimer", r"虚构"),
    ("bare skills list meta-hint", r"not\s+a\s+bare\s+skills\s+list"),
    ("skills inventory meta-hint", r"rather\s+than\s+only\s+on\s+a\s+skills\s+inventory"),
    ("posting term meta-hint", r"posting\s+term\s*:"),
    ("english label meta-hint", r"english\s+label\s*:"),
    ("prompt-style depth request", r"(show\s+the\s+level\s+of|describe\s+the\s+depth\s+of|evidence\s+at\s+the\s+level)"),
    ("zero years phrasing", r"\b0\s+years?\b"),
    ("forbidden bash-python/shell-go/proc-k8s label", r"process\s+supervision\s+scripts"),
)

# Light PII guards (no emails, URLs, phone numbers or 4-digit calendar years).
PII_PATTERNS: tuple[tuple[str, str], ...] = (
    ("email", r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    ("url", r"https?://|www\."),
    ("phone", r"\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b"),
    ("calendar year", r"\b(?:19|20)\d{2}\b"),
)

# id -> canonical English, registered Chinese phrase, optional resume alias,
# optional low-controversy same-task related tool.
SKILLS: dict[str, dict[str, object]] = {
    "python": {
        "en": "Python",
        "zh": "Python 编程",
        "aliases": ("CPython",),
        "related": "",
    },
    "kubernetes": {
        "en": "Kubernetes",
        "zh": "多节点容器编排",
        "aliases": ("K8s",),
        "related": "Docker Compose",
    },
    "postgresql": {
        "en": "PostgreSQL",
        "zh": "关系型数据库",
        "aliases": ("Postgres",),
        "related": "MySQL",
    },
    "tableau": {
        "en": "Tableau",
        "zh": "商业智能报表工具",
        "aliases": (),
        "related": "Power BI",
    },
    "looker": {
        "en": "Looker",
        "zh": "指标看板工具",
        "aliases": (),
        "related": "Power BI",
    },
    "spark": {
        "en": "Apache Spark",
        "zh": "分布式批处理框架",
        "aliases": (),
        "related": "pandas",
    },
    "airflow": {
        "en": "Apache Airflow",
        "zh": "工作流编排工具",
        "aliases": (),
        "related": "",
    },
    "react": {
        "en": "React",
        "zh": "前端组件框架",
        "aliases": ("React.js",),
        "related": "",
    },
    "terraform": {
        "en": "Terraform",
        "zh": "基础设施即代码",
        "aliases": (),
        "related": "AWS CloudFormation",
    },
    "go": {
        "en": "Go",
        "zh": "Go 语言",
        "aliases": ("Golang",),
        "related": "",
    },
    "pytorch": {
        "en": "PyTorch",
        "zh": "深度学习框架",
        "aliases": (),
        "related": "",
    },
    "docker": {
        "en": "Docker",
        "zh": "容器镜像工具",
        "aliases": (),
        "related": "",
    },
    "sql": {
        "en": "SQL",
        "zh": "结构化查询语言",
        "aliases": (),
        "related": "",
    },
}

# Realistic JD requirement templates (no meta-hints, no English inside BI).
REQUIREMENT_TEMPLATES: dict[str, str] = {
    "REQ-EQ-01": "Build and maintain backend data-processing services in {skill}.",
    "REQ-EQ-02": "Operate production workloads on {skill} with reliable scaling and rollout practices.",
    "REQ-EQ-03": "Experience working with {skill} for application data storage.",
    "REQ-REL-01": "Design executive KPI dashboards and recurring analytics views in {skill}.",
    "REQ-REL-02": "Develop large-scale batch transformations and aggregations with {skill}.",
    "REQ-NEG-01": "Schedule and monitor multi-step ETL workflows using {skill}.",
    "REQ-NEG-02": "Develop interactive single-page web interfaces with {skill}.",
    "REQ-NEG-03": "Provision and manage cloud networking infrastructure using {skill}.",
    "REQ-OR-01": "Strong software engineering experience in either {skill_a} or {skill_b}.",
    "REQ-OR-02": "Build self-serve business reporting using {skill_a} or {skill_b}.",
    "REQ-DEP-01": "Develop and train deep learning models in {skill} for ranking or classification tasks.",
    "REQ-DEP-02": "Build responsive web interfaces and user workflows in {skill}.",
    "REQ-DEP-03": "Design schemas, optimize indexing, and operate transactional databases in {skill}.",
    "REQ-LIST-01": "Package and run application services using {skill} containers.",
    "REQ-LIST-02": "Build distributed ETL transformations with {skill}.",
    "REQ-YRS-01": "At least {years} years of production software engineering experience with {skill}.",
    "REQ-YRS-02": "Minimum of {years} years of backend development experience using {skill}.",
    "REQ-YRS-03": "At least {years} years of experience managing cloud infrastructure with {skill}.",
    "REQ-BI-01": "需要能够使用{skill_zh}编写复杂分析查询，保障核心业务报表稳定产出。",
    "REQ-BI-02": "需要具备{skill_zh}经验，支撑微服务稳定运行。",
}

# Fixed sample order. Slots hold concrete resume bullets and derived metadata.
SPECS: list[dict[str, object]] = [
    {
        "id": "syn-v0-01",
        "rule": "EQ",
        "template": "REQ-EQ-01",
        "skill": "python",
        "evidence": [
            {
                "via": "canonical",
                "depth": 2,
                "depth_basis": "独立负责模块并对照账本快照校验结果",
                "text": (
                    "Owned the nightly invoice reconciliation module written in Python, "
                    "tuning batch chunk sizes and verifying output totals against ledger "
                    "snapshots to cut runtime by 40%."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-02",
        "rule": "EQ",
        "template": "REQ-EQ-02",
        "skill": "kubernetes",
        "evidence": [
            {
                "via": "alias",
                "surface": "K8s",
                "depth": 3,
                "depth_basis": "主导迁移上线、维持 99.95% SLA 并参与值班",
                "text": (
                    "Led cluster migrations onto K8s for customer-facing checkout APIs, "
                    "maintaining a 99.95% uptime SLA and participating in the weekly on-call rotation."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-03",
        "rule": "EQ",
        "template": "REQ-EQ-03",
        "skill": "postgresql",
        "evidence": [
            {
                "via": "alias",
                "surface": "Postgres",
                "depth": 1,
                "depth_basis": "课堂实验与教程基础练习",
                "text": (
                    "Completed a database fundamentals course lab that loaded sample catalog "
                    "records into Postgres and ran basic CRUD exercises from the tutorial guide."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-04",
        "rule": "REL",
        "template": "REQ-REL-01",
        "skill": "tableau",
        "evidence": [
            {
                "via": "related",
                "surface": "Power BI",
                "depth": 2,
                "depth_basis": "独立负责周报看板并与财务校验口径差异",
                "text": (
                    "Owned the weekly revenue dashboard in Power BI, consolidating three source "
                    "tables and validating metric deltas with finance analysts before each release."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-05",
        "rule": "REL",
        "template": "REQ-REL-02",
        "skill": "spark",
        "evidence": [
            {
                "via": "related",
                "surface": "Hadoop MapReduce",
                "depth": 1,
                "depth_basis": "在本地测试数据集上编写 Hadoop MapReduce 小练习作业",
                "text": (
                    "Built a small sandbox Hadoop MapReduce job to summarize local test logs "
                    "while first exploring distributed batch processing."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-06",
        "rule": "NEG",
        "template": "REQ-NEG-01",
        "skill": "airflow",
        "evidence": [
            {
                "via": "negation",
                "depth": None,
                "depth_basis": "由其他工程小组负责编排与 DAG 维护",
                "text": (
                    "Prepared upstream CSV extract files for the data platform team; a separate "
                    "engineering group owned workflow orchestration and Apache Airflow DAG maintenance."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-07",
        "rule": "NEG",
        "template": "REQ-NEG-02",
        "skill": "react",
        "evidence": [
            {
                "via": "other_function",
                "depth": None,
                "depth_basis": "候选人仅做后端服务，前端由独立 UI 团队承担",
                "text": (
                    "Focused exclusively on backend Go microservices and gRPC APIs for the billing "
                    "domain; frontend web interface work was handled by a dedicated UI team."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-08",
        "rule": "NEG",
        "template": "REQ-NEG-03",
        "skill": "terraform",
        "evidence": [
            {
                "via": "other_function",
                "depth": None,
                "depth_basis": "仅提单，云资源与网络规则由基础设施组手工配置",
                "text": (
                    "Filed change tickets for new staging servers and VPC rules, which the "
                    "infrastructure group configured manually in the cloud console."
                ),
            },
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
            {
                "via": "canonical",
                "skill": "go",
                "depth": 3,
                "depth_basis": "主导线上 webhook 服务、支撑大促流量并主持故障注入演练",
                "text": (
                    "Primary owner of a Go webhook delivery service processing 15,000 live events "
                    "per minute during peak campaigns, leading production rollouts and quarterly "
                    "failure-injection drills."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-10",
        "rule": "OR",
        "template": "REQ-OR-02",
        "skill_a": "tableau",
        "skill_b": "looker",
        "hit": "tableau",
        "evidence": [
            {
                "via": "related",
                "skill": "tableau",
                "surface": "Power BI",
                "depth": 2,
                "depth_basis": "维护报表模块并调优筛选查询、复核 KPI 指标（仅日常维护，未达 depth 3）",
                "text": (
                    "Maintained the regional operations dashboard in Power BI, tuning filter queries "
                    "and cross-checking KPI numbers against raw exports prior to stakeholder sign-off."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-11",
        "rule": "DEPTH",
        "template": "REQ-DEP-01",
        "skill": "pytorch",
        "evidence": [
            {
                "via": "canonical",
                "depth": 1,
                "depth_basis": "自用小脚本在本机样本目录体验张量操作与基础分类",
                "text": (
                    "Wrote a standalone PyTorch prototype script to classify a small folder of "
                    "personal sample photos on a laptop to get familiar with tensor operations."
                ),
            },
            {
                "via": "canonical",
                "depth": 3,
                "depth_basis": "训练并上线 PyTorch 模型、支撑大促实时流量并主导故障恢复演练",
                "text": (
                    "Trained and deployed a PyTorch churn-scoring model into production to serve "
                    "live API traffic during peak sales campaigns, owning latency budgets and "
                    "leading failure-recovery drills."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-12",
        "rule": "DEPTH",
        "template": "REQ-DEP-02",
        "skill": "react",
        "evidence": [
            {
                "via": "canonical",
                "depth": 1,
                "depth_basis": "自用书签整理小页面，练习组件与本地状态",
                "text": (
                    "Built a personal bookmark organizer page in React for everyday use, wiring "
                    "up basic components and local state."
                ),
            },
            {
                "via": "canonical",
                "depth": 2,
                "depth_basis": "独立负责计费设置模块并以 Lighthouse 与集成测试验证性能收益",
                "text": (
                    "Owned the self-serve billing settings module in React, reducing unnecessary "
                    "re-renders and cutting Largest Contentful Paint by 28% as verified by Lighthouse "
                    "checks and integration tests."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-13",
        "rule": "DEPTH",
        "template": "REQ-DEP-03",
        "skill": "postgresql",
        "evidence": [
            {
                "via": "related",
                "surface": "MySQL",
                "depth": 2,
                "depth_basis": "独立负责订阅表模块并基于压测基准验证索引优化",
                "text": (
                    "Owned the subscription schema module in MySQL, rewriting slow composite indexes "
                    "and verifying query latency dropped by 45% in staging benchmark runs."
                ),
            },
            {
                "via": "related",
                "surface": "MySQL",
                "depth": 3,
                "depth_basis": "主导主从集群生产运维、支撑大促结账流量并主持切主演练与零停机升级",
                "text": (
                    "Directed production operations for the order-fulfillment MySQL primary-replica "
                    "cluster serving holiday checkout traffic, running live failover rehearsals and "
                    "zero-downtime upgrades."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-14",
        "rule": "LIST",
        "template": "REQ-LIST-01",
        "skill": "docker",
        "evidence": [
            {
                "via": "canonical",
                "depth": None,
                "depth_basis": "纯技能清单，无项目叙述",
                "text": "Skills: Docker, Linux, Git",
            },
        ],
    },
    {
        "id": "syn-v0-15",
        "rule": "LIST",
        "template": "REQ-LIST-02",
        "skill": "spark",
        "evidence": [
            {
                "via": "related",
                "surface": "pandas",
                "depth": None,
                "depth_basis": "纯技能清单，无项目叙述",
                "text": "Technical Skills: pandas, NumPy, Matplotlib",
            },
        ],
    },
    {
        "id": "syn-v0-16",
        "rule": "YEARS",
        "template": "REQ-YRS-01",
        "skill": "python",
        "min_years": 5,
        "evidence": [
            {
                "via": "canonical",
                "years": 6,
                "depth": 3,
                "depth_basis": "主导线上支付后端、支撑高峰流量并带领重大发布与故障复盘",
                "text": (
                    "Spent 6 years leading production Python payment services handling peak seasonal "
                    "traffic, directing major release rollouts and mentoring engineers through live "
                    "outage postmortems."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-17",
        "rule": "YEARS",
        "template": "REQ-YRS-02",
        "skill": "go",
        "min_years": 4,
        "evidence": [
            {
                "via": "canonical",
                "years": 2,
                "depth": 2,
                "depth_basis": "独立负责通知微服务并以压测指标验证并发吞吐优化",
                "text": (
                    "Spent 2 years owning an internal notification microservice in Go, optimizing "
                    "worker-pool concurrency and verifying throughput gains with load-test metrics."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-18",
        "rule": "YEARS",
        "template": "REQ-YRS-03",
        "skill": "terraform",
        "min_years": 3,
        "evidence": [
            {
                "via": "missing_years",
                "depth": None,
                "depth_basis": "四年经验均为监控告警与 JVM 排障，云资源由其他团队配置，无该技能证据",
                "text": (
                    "Four years of experience configuring application monitoring alerts and triaging "
                    "JVM garbage-collection incidents; cloud resources were provisioned by a separate "
                    "infrastructure team."
                ),
            },
        ],
    },
    {
        "id": "syn-v0-19",
        "rule": "BI",
        "template": "REQ-BI-01",
        "skill": "sql",
        "evidence": [
            {
                "via": "translation",
                "surface": "SQL",
                "depth": 3,
                "depth_basis": "主导数仓报表层、上线慢查询告警、值班保障 99.9% 准点 SLA",
                "text": (
                    "主导核心订单数仓报表层，使用 SQL 重构日终多表关联视图并上线慢查询告警，"
                    "参与值班排查，保障早高峰看板 99.9% 准点 SLA。"
                ),
            },
        ],
    },
    {
        "id": "syn-v0-20",
        "rule": "BI",
        "template": "REQ-BI-02",
        "skill": "kubernetes",
        "evidence": [
            {
                "via": "cross_related",
                "surface": "Docker Compose",
                "depth": 2,
                "depth_basis": "独立维护联调环境并用健康检查与压测脚本验证故障重启恢复率",
                "text": (
                    "独立维护内部联调环境，使用 Docker Compose 编排网关、API 与数据库多容器服务，"
                    "并编写健康检查与压测脚本验证故障重启恢复率。"
                ),
            },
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


def surface_for(skill_id: str, evidence: dict[str, object]) -> str:
    skill = skill_of(skill_id)
    via = str(evidence["via"])
    if "surface" in evidence:
        return str(evidence["surface"])
    if via in {"canonical", "translation", "negation", "missing_years"}:
        return str(skill["en"])
    if via == "alias":
        aliases = skill["aliases"]
        if not isinstance(aliases, tuple) or not aliases:
            fail(f"{skill_id} has no registered alias")
        return str(aliases[0])
    if via in {"related", "cross_related"}:
        rel = str(skill["related"])
        if not rel:
            fail(f"{skill_id} has no registered related tool")
        return rel
    if via == "other_function":
        return ""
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
    """Return the tier assigned by this rule to one evidence slot."""
    rule = str(spec["rule"])
    via = str(evidence["via"])
    if rule == "EQ":
        if via not in {"canonical", "alias"}:
            fail(f"{spec['id']} EQ requires a canonical name or alias")
        return 1
    if rule == "REL":
        if via != "related":
            fail(f"{spec['id']} REL requires a related same-task tool")
        return 0.5
    if rule == "NEG":
        if via not in {"negation", "other_function"}:
            fail(f"{spec['id']} NEG requires non-exposure or other-team ownership")
        return 0
    if rule == "OR":
        hit = str(spec["hit"])
        options = {str(spec["skill_a"]), str(spec["skill_b"])}
        if hit not in options or str(evidence.get("skill")) != hit:
            fail(f"{spec['id']} OR evidence must target exactly one option")
        if via == "canonical":
            return 1
        if via == "related":
            return 0.5
        fail(f"{spec['id']} OR requires canonical or related evidence")
    if rule == "DEPTH":
        if via == "canonical":
            return 1
        if via == "related":
            return 0.5
        fail(f"{spec['id']} DEPTH requires canonical or related evidence")
    if rule == "LIST":
        if via == "canonical":
            base = 1.0
        elif via == "related":
            base = 0.5
        else:
            fail(f"{spec['id']} LIST requires a canonical or related inventory entry")
            base = 0.0
        return norm_tier(base - 0.5)
    if rule == "YEARS":
        if via == "missing_years":
            return 0
        if via != "canonical":
            fail(f"{spec['id']} YEARS expects canonical years or missing_years")
        have = int(evidence["years"])  # type: ignore[arg-type]
        need = int(spec["min_years"])  # type: ignore[arg-type]
        if have <= 0 or need <= 0:
            fail(f"{spec['id']} years must be positive (use missing_years when absent)")
        # Tier reflects skill match only; the years gap is computed separately by local rules.
        return 1
    if rule == "BI":
        if via == "translation":
            return 1
        if via == "cross_related":
            return 0.5
        fail(f"{spec['id']} BI requires a translation pair or cross-language related tool")
    fail(f"unknown rule {rule}")
    return 0


def derive_depth(spec: dict[str, object], evidence: dict[str, object], tier: int | float) -> int | None:
    rule = str(spec["rule"])
    raw_depth = evidence.get("depth")
    if tier == 0 or rule == "LIST":
        if raw_depth is not None:
            fail(f"{spec['id']} tier 0 and LIST samples must have depth=None")
        return None
    if isinstance(raw_depth, bool) or not isinstance(raw_depth, int) or raw_depth not in {1, 2, 3}:
        fail(f"{spec['id']} depth {raw_depth!r} must be 1/2/3 when tier > 0 and not LIST")
    return raw_depth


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
        return REQUIREMENT_TEMPLATES[template_id].format(skill_zh=skill["zh"])
    if rule == "YEARS":
        return REQUIREMENT_TEMPLATES[template_id].format(
            skill=skill["en"],
            years=int(spec["min_years"]),  # type: ignore[arg-type]
        )
    return REQUIREMENT_TEMPLATES[template_id].format(skill=skill["en"])


def depth_text(depth: int | None) -> str:
    return "null" if depth is None else str(depth)


def why(
    spec: dict[str, object],
    index: int,
    evidence: dict[str, object],
    tier: int | float,
    depth: int | None,
) -> str:
    rule = str(spec["rule"])
    slot = f"R1-E{index}"
    tier_str = "0.5" if tier == 0.5 else str(tier)
    d_str = depth_text(depth)
    skill_id = str(evidence.get("skill") or spec.get("skill"))
    skill = skill_of(skill_id)
    via = str(evidence["via"])
    surface = surface_for(skill_id, evidence)
    basis = str(evidence["depth_basis"])
    if rule == "EQ":
        kind = "登记别名" if via == "alias" else "规范名"
        return f"{slot} 以{kind} {surface} 指向 {skill['en']}，档位 {tier_str}；{basis}，depth {d_str}"
    if rule == "REL":
        return f"{slot} 使用同任务不同工具 {surface}（对应 {skill['en']}），档位 {tier_str}；{basis}，depth {d_str}"
    if rule == "NEG" and via == "negation":
        return f"{slot} 表明未接触 {skill['en']} 或由他人维护，档位 {tier_str}；{basis}，depth {d_str}"
    if rule == "NEG":
        return f"{slot} 仅覆盖其他职能、未涉及 {skill['en']}，档位 {tier_str}；{basis}，depth {d_str}"
    if rule == "OR":
        other_id = str(spec["skill_b"] if spec["hit"] == spec["skill_a"] else spec["skill_a"])
        other_en = skill_of(other_id)["en"]
        if via == "canonical":
            return f"{slot} 命中备选项 {skill['en']}（未涉及 {other_en}），档位 {tier_str}；{basis}，depth {d_str}"
        return f"{slot} 未直接命中 {skill['en']} 或 {other_en}，但使用同任务工具 {surface}，档位 {tier_str}；{basis}，depth {d_str}"
    if rule == "DEPTH":
        if via == "canonical":
            return f"{slot} 命中 {skill['en']}，档位 {tier_str}；{basis}，depth {d_str}"
        return f"{slot} 使用同任务相关工具 {surface}（对应 {skill['en']}），档位 {tier_str}；{basis}，depth {d_str}"
    if rule == "LIST" and via == "canonical":
        return f"{slot} 仅在技能清单列出 {surface}、无项目证据，由 1 降为档位 {tier_str}，depth {d_str}"
    if rule == "LIST":
        return f"{slot} 仅在技能清单列出相关工具 {surface}、无项目证据，由 0.5 降为档位 {tier_str}，depth {d_str}"
    if rule == "YEARS":
        if via == "missing_years":
            return f"{slot} 完全缺乏 {skill['en']} 的年限与实践证据，档位 {tier_str}；{basis}，depth {d_str}"
        return (
            f"{slot} 命中技能 {skill['en']}，档位 {tier_str}；"
            f"证据年限 {evidence['years']} 年与要求 {spec['min_years']} 年的年限差距由本地规则单独计算、不进档位；"
            f"{basis}，depth {d_str}"
        )
    if rule == "BI" and via == "translation":
        return f"{slot} 证据中的 {surface} 与要求里的 {skill['zh']} 为登记译对，档位 {tier_str}；{basis}，depth {d_str}"
    if rule == "BI":
        return f"{slot} 证据中的 {surface} 属于单机多容器编排，只部分对应要求里的{skill['zh']}，档位 {tier_str}；{basis}，depth {d_str}"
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
        text = str(evidence["text"]).strip()
        if not text:
            fail(f"{spec['id']} E{index} text is empty")
        tier = derive_tier(spec, evidence)
        depth = derive_depth(spec, evidence, tier)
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
    rationale = f"命中规则 {rule}（{RULES[rule]}）：" + "；".join(clauses) + "。"
    return {
        "id": spec["id"],
        "category": RULE_CATEGORY[rule],
        "source_template_id": spec["template"],
        "requirements": [{"id": "R1", "text": requirement}],
        "evidence": evidences,
        "triples": triples,
        "rationale": rationale,
    }


def check_lexicon() -> None:
    seen_en: set[str] = set()
    seen_zh: set[str] = set()
    for skill_id, skill in SKILLS.items():
        en = str(skill["en"])
        zh = str(skill["zh"])
        if en in seen_en:
            fail(f"duplicate canonical English skill {en}")
        seen_en.add(en)
        if zh in seen_zh:
            fail(f"duplicate Chinese skill label {zh}")
        seen_zh.add(zh)
        if WORD.search(zh):
            # BI requirements must remain pure Chinese; checked per BI sample too.
            pass
        aliases = skill["aliases"]
        if not isinstance(aliases, tuple):
            fail(f"{skill_id} aliases must be a tuple")
        for alias in aliases:
            if alias in seen_en:
                fail(f"alias {alias} overlaps a canonical skill name")
        rel = str(skill["related"])
        if rel and (rel == en or rel in aliases):
            fail(f"{skill_id} related tool {rel} overlaps canonical/alias")


def build_samples() -> list[dict[str, object]]:
    check_lexicon()
    if len(SPECS) != 20:
        fail(f"expected 20 specs, found {len(SPECS)}")
    return [build_sample(spec) for spec in SPECS]


def valid_tier(value: object) -> bool:
    if isinstance(value, bool):
        return False
    if value == 0.5:
        return isinstance(value, float)
    return value in (0, 1) and isinstance(value, int)


def valid_depth(value: object) -> bool:
    if value is None:
        return True
    return isinstance(value, int) and not isinstance(value, bool) and value in (1, 2, 3)


def validate(samples: list[dict[str, object]]) -> None:
    if len(samples) != 20:
        fail(f"expected 20 samples, found {len(samples)}")
    ids = [str(sample["id"]) for sample in samples]
    if ids != [f"syn-v0-{index:02d}" for index in range(1, 21)]:
        fail(f"sample ids are not the fixed sequence: {ids}")
    counts: dict[str, int] = {name: 0 for name in CATEGORIES}
    tier_counts: dict[int | float, int] = {0: 0, 0.5: 0, 1: 0}
    template_ids = [str(sample["source_template_id"]) for sample in samples]
    if len(template_ids) != len(set(template_ids)):
        fail("source_template_id values must be unique in this enumeration")
    if set(template_ids) != set(REQUIREMENT_TEMPLATES):
        fail("samples do not cover the requirement template library exactly once")
    for spec, sample in zip(SPECS, samples, strict=True):
        expected_keys = {
            "id",
            "category",
            "source_template_id",
            "requirements",
            "evidence",
            "triples",
            "rationale",
        }
        if set(sample.keys()) != expected_keys:
            fail(f"{sample['id']} keys drifted: {sorted(sample.keys())}")
        rule = str(spec["rule"])
        category = str(sample["category"])
        if category not in counts:
            fail(f"{sample['id']} category {category} is outside the eight classes")
        counts[category] += 1
        if category != RULE_CATEGORY[rule]:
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
            tier = triple["tier"]
            depth = triple["depth"]
            if not valid_tier(tier) or not valid_depth(depth):
                fail(f"{sample['id']} triple tier/depth out of range: {triple}")
            if (tier == 0 or rule == "LIST") and depth is not None:
                fail(f"{sample['id']} tier 0 / LIST must set depth=null: {triple}")
            if tier != 0 and rule != "LIST" and depth is None:
                fail(f"{sample['id']} positive non-LIST triple must set depth 1/2/3: {triple}")
            pair = (req_id, evi_id)
            if pair in seen_pairs:
                fail(f"{sample['id']} repeats {req_id}-{evi_id}")
            seen_pairs.add(pair)
            cited_reqs.add(req_id)
            cited_evis.add(evi_id)
            tier_counts[tier] += 1  # type: ignore[index]
        if cited_reqs != set(req_ids) or cited_evis != set(evi_ids):
            fail(f"{sample['id']} numbered references are incomplete")
        if build_sample(spec) != sample:
            fail(f"{sample['id']} does not match rule derivation")
        check_text(spec, sample)
    if any(not 2 <= count <= 3 for count in counts.values()) or sum(counts.values()) != 20:
        fail(f"category balance out of range: {counts}")
    if set(counts) != set(CATEGORIES):
        fail(f"missing category: {counts}")
    if tier_counts[1] > 11:
        fail(f"tier=1 triples skewed above 11: {tier_counts}")


def check_text(spec: dict[str, object], sample: dict[str, object]) -> None:
    rule = str(spec["rule"])
    requirement = str(sample["requirements"][0]["text"])  # type: ignore[index]
    evidences = sample["evidence"]
    if not requirement.strip():
        fail(f"{sample['id']} empty requirement")

    # Anti-leakage and PII checks across every requirement and evidence string.
    all_fields = [("R1", requirement)] + [
        (str(item["id"]), str(item["text"])) for item in evidences  # type: ignore[index]
    ]
    for field_id, text in all_fields:
        for label, pattern in FORBIDDEN_TEXT_PATTERNS:
            if re.search(pattern, text, re.I):
                fail(f"{sample['id']} {field_id} contains forbidden phrase ({label}): {text}")
        for label, pattern in PII_PATTERNS:
            if re.search(pattern, text, re.I):
                fail(f"{sample['id']} {field_id} matched PII pattern ({label}): {text}")
        if str(spec.get("skill")) == "react" and re.search(r"parameter\s+tuning", text, re.I):
            fail(f"{sample['id']} {field_id} must not use parameter tuning for React")

    # Language rules: BI keeps Chinese-only requirement and mixed zh/en evidence.
    if rule == "BI":
        if not CJK.search(requirement) or WORD.search(requirement):
            fail(f"{sample['id']} BI requirement must be Chinese-only (no Latin letters): {requirement}")
        for item in evidences:  # type: ignore[union-attr]
            etext = str(item["text"])  # type: ignore[index]
            if not (CJK.search(etext) and WORD.search(etext)):
                fail(f"{sample['id']} BI evidence must mix Chinese and English: {etext}")
    else:
        combined = "\n".join(text for _, text in all_fields)
        if CJK.search(combined):
            fail(f"{sample['id']} monolingual sample contains Chinese characters")

    # Rationale sanity.
    rationale = str(sample["rationale"])
    if rationale.count("。") != 1 or not rationale.endswith("。"):
        fail(f"{sample['id']} rationale must be one sentence")
    if f"命中规则 {rule}" not in rationale:
        fail(f"{sample['id']} rationale does not name its rule")
    for triple in sample["triples"]:  # type: ignore[union-attr]
        tier = triple["tier"]
        d_str = depth_text(triple["depth"])
        tier_str = "0.5" if tier == 0.5 else str(tier)
        if f"档位 {tier_str}" not in rationale or f"depth {d_str}" not in rationale:
            fail(f"{sample['id']} rationale misses tier or depth for {triple}")

    # Rule-specific semantic guards.
    raw = spec["evidence"]
    if not isinstance(raw, list):
        fail(f"{spec['id']} evidence missing")
    for index, (evidence, rendered) in enumerate(zip(raw, evidences, strict=True), start=1):
        text = str(rendered["text"])  # type: ignore[index]
        skill_id = str(evidence.get("skill") or spec.get("skill"))
        via = str(evidence["via"])
        if via not in {"other_function", "missing_years"}:
            surface = surface_for(skill_id, evidence)
            if not phrase(text, surface):
                fail(f"{sample['id']} E{index} missing expected skill surface {surface!r}")
        if rule == "LIST" and not text.startswith(("Skills:", "Technical Skills:")):
            fail(f"{sample['id']} LIST evidence must be a bare skills line")

    if rule == "OR":
        hit_id = str(spec["hit"])
        other_id = str(spec["skill_b"] if hit_id == spec["skill_a"] else spec["skill_a"])
        other_en = str(skill_of(other_id)["en"])
        ev_text = " ".join(str(item["text"]) for item in evidences)  # type: ignore[index]
        if " or " not in requirement:
            fail(f"{sample['id']} OR requirement must contain ' or '")
        if phrase(ev_text, other_en):
            fail(f"{sample['id']} OR evidence must not mention unhit option {other_en}")
        if str(raw[0]["via"]) == "related" and phrase(ev_text, str(skill_of(hit_id)["en"])):
            fail(f"{sample['id']} related OR evidence must not name the exact requirement option")

    if rule == "YEARS":
        ev_text = str(evidences[0]["text"])  # type: ignore[index]
        need = int(spec["min_years"])  # type: ignore[arg-type]
        if f"{need} years" not in requirement:
            fail(f"{sample['id']} YEARS requirement missing '{need} years'")
        if str(raw[0]["via"]) == "canonical":
            have = int(raw[0]["years"])  # type: ignore[index]
            if f"{have} years" not in ev_text:
                fail(f"{sample['id']} YEARS evidence missing '{have} years'")

    if rule == "DEPTH":
        depths = [triple["depth"] for triple in sample["triples"]]  # type: ignore[union-attr]
        if len(depths) < 2 or len(set(depths)) < 2 or any(d is None for d in depths):
            fail(f"{sample['id']} DEPTH sample must distinguish at least two non-null depths")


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
    tier_counts: dict[str, int] = {"0": 0, "0.5": 0, "1": 0}
    depth_counts: dict[str, int] = {"null": 0, "1": 0, "2": 0, "3": 0}
    for sample in samples:
        counts[str(sample["category"])] = counts.get(str(sample["category"]), 0) + 1
        for triple in sample["triples"]:  # type: ignore[union-attr]
            t = triple["tier"]
            tier_counts["0.5" if t == 0.5 else str(t)] += 1
            depth_counts[depth_text(triple["depth"])] += 1
    print(f"wrote {OUT.relative_to(ROOT)}")
    print(f"lines {len(text.splitlines())}")
    print("categories " + ", ".join(f"{name}={counts[name]}" for name in CATEGORIES))
    print("tiers " + ", ".join(f"{k}={tier_counts[k]}" for k in ("0", "0.5", "1")))
    print("depths " + ", ".join(f"{k}={depth_counts[k]}" for k in ("null", "1", "2", "3")))
    print("validation ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
