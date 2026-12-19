"""推导类事实：由 profile.yaml 里的规则计算，不让模型猜。

例：relocation.rule = all_canada  →  "Can you relocate to Vancouver?" = Yes
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

PROVINCES = {
    "ON": ["ontario", "toronto", "ottawa", "mississauga", "waterloo", "markham", "scarborough",
           "etobicoke", "brampton", "hamilton", "london, on", "kitchener", "oakville", "vaughan"],
    "BC": ["british columbia", "vancouver", "burnaby", "victoria", "surrey", "richmond, bc"],
    "QC": ["quebec", "québec", "montreal", "montréal", "laval", "gatineau"],
    "AB": ["alberta", "calgary", "edmonton"],
    "MB": ["manitoba", "winnipeg"],
    "SK": ["saskatchewan", "regina", "saskatoon"],
    "NS": ["nova scotia", "halifax"],
    "NB": ["new brunswick", "fredericton", "moncton"],
    "NL": ["newfoundland", "st. john's"],
    "PE": ["prince edward island", "charlottetown"],
}
CANADA_HINTS = ["canada", ", on", ", bc", ", qc", ", ab", ", mb", ", sk", ", ns", ", nb"] + \
    [c for v in PROVINCES.values() for c in v]


def detect_province(location: str) -> str | None:
    loc = (location or "").lower()
    # Greenhouse / Lever 常写 "Toronto, ON, CA"：省份代码后面的 CA 是国家代码，不是加州
    loc = re.sub(rf",\s*({'|'.join(c.lower() for c in PROVINCES)})\s*,\s*ca\s*$", r", \1, canada", loc)
    if re.search(r"\b(?:united states|usa|u\.s\.a\.|us)\b|,\s*(?:wa|ny|ca|tx|mi|fl|or|il|ma|oh|pa|nj)\s*(?:,|$)", loc):
        return None
    for code, words in PROVINCES.items():
        if re.search(rf",\s*{code.lower()}\s*(?:,|$)", loc) or any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", loc) for w in words):
            return code
    return None


def is_canada(location: str) -> bool:
    loc = (location or "").lower()
    return bool(re.search(r"\bcanada\b", loc)) or detect_province(location) is not None


def can_relocate_to(profile: dict[str, Any], location: str, is_remote: bool = False) -> bool | None:
    """True/False = 规则能确定；None = 规则覆盖不到，需人工。"""
    r = profile.get("relocation", {}) or {}
    if is_remote and r.get("remote_ok") is True and is_canada(location):
        return True
    rule = r.get("rule", "none")
    loc = (location or "").lower()
    home = (profile.get("basics", {}) or {}).get("city", "").lower()
    if home and re.search(rf"(?<!\w){re.escape(home)}(?!\w)", loc) and is_canada(location):
        return True
    if rule == "all_canada":
        return True if is_canada(location) else None
    if rule == "provinces":
        p = detect_province(location)
        return (p in set(r.get("provinces", []))) if p else None
    if rule == "cities":
        return any(c.lower() in loc for c in r.get("cities", []))
    if rule == "none":
        return False if location else None
    return None


def work_auth_answer(profile: dict[str, Any], country: str = "canada") -> dict[str, Any]:
    wa = profile.get("work_authorization", {}) or {}
    status = wa.get(country, "")
    filled = bool(status) and status != "FILL_IN"
    sponsorship = wa.get(f"{country}_requires_sponsorship") if filled else None
    return {
        "status": status if filled else None,
        "requires_sponsorship": sponsorship,
        "needs_human": not filled,
    }


def stale_fields(profile: dict[str, Any], today: date | None = None) -> list[str]:
    """超过 stale_after_days 没确认过的推导规则 → 报告里提醒你更新。"""
    today = today or date.today()
    limit = int(profile.get("stale_after_days", 60))
    out = []
    for key in ("work_authorization", "relocation"):
        v = (profile.get(key) or {}).get("last_verified")
        if not v:
            out.append(f"{key}: 从未确认")
            continue
        try:
            d = datetime.strptime(str(v), "%Y-%m-%d").date()
        except ValueError:
            out.append(f"{key}: last_verified 格式不对（应为 YYYY-MM-DD）")
            continue
        if (today - d).days > limit:
            out.append(f"{key}: 上次确认是 {v}，已超过 {limit} 天")
    return out


def salary_for(profile: dict[str, Any], job_title: str) -> str | None:
    s = profile.get("salary_expectation", {}) or {}
    t = job_title.lower()
    for role, val in (s.get("by_role") or {}).items():
        if role.replace("_", " ") in t and val:
            return str(val)
    return str(s["default"]) if s.get("default") else None


def derive_fields(profile: dict[str, Any], job_title: str, location: str, is_remote: bool) -> dict[str, Any]:
    """一个职位可能被问到的推导类问题，提前算好写进报告，早上直接照抄。"""
    reloc = can_relocate_to(profile, location, False)
    loc = (location or "").lower()
    country = "canada" if is_canada(location) else "us" if re.search(r"\b(?:united states|usa|us)\b|,\s*(?:wa|ny|ca|tx|mi|fl|or|il|ma|oh|pa|nj)\s*(?:,|$)", loc) else None
    wa = work_auth_answer(profile, country) if country else {"status": None, "requires_sponsorship": None}
    expired = stale_fields(profile)
    if any(s.startswith("work_authorization:") for s in expired):
        wa = {"status": None, "requires_sponsorship": None}
    if any(s.startswith("relocation:") for s in expired):
        reloc = None
    salary = salary_for(profile, job_title)
    def yn(v: Any) -> str:
        return "Yes" if v is True else "No" if v is False else "需人工确认"

    return {
        "willing_to_relocate": yn(reloc),
        "work_authorization": wa["status"] or "需人工确认",
        "requires_sponsorship": yn(wa["requires_sponsorship"]),
        "salary_expectation": salary or "需人工确认",
    }
