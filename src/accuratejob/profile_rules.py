"""Derived facts: computed from the rules in profile.yaml, never guessed by the model.

e.g. relocation.rule = all_canada  →  "Can you relocate to Vancouver?" = Yes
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


# Places that share a name with a Canadian city or province: "Victoria, Australia", "Surrey, UK", "Hamilton, New Zealand", "Ontario, California"
_ELSEWHERE = re.compile(r"\b(?:uk|u\.k\.|united kingdom|england|scotland|wales|ireland|australia|new south wales|nsw|vic|queensland|tasmania|new zealand|nz|india|"
                        r"south africa|bermuda|belgium|jamaica|seychelles|malta|philippines|singapore|germany|france|spain|portugal|italy|netherlands|poland|"
                        r"brazil|mexico|chile|argentina|japan|china|hong kong|california|washington|oregon|iowa|ohio|texas|virginia|new york|new jersey|"
                        r"illinois|kansas|montana|alabama|minnesota|wisconsin|indiana|michigan|maine|vermont)\b"
                        r"|,\s*(?:al|ak|az|ar|co|ct|de|ga|hi|id|in|ia|ks|ky|la|me|md|mn|ms|mo|mt|ne|nv|nh|nm|nc|nd|ok|ri|sc|sd|tn|ut|vt|va|wv|wi|wy)\s*(?:,|$)")
_SEVERAL = re.compile(r"[;/|]|\b(?:or|and)\b")


def provinces_in(location: str) -> set[str]:
    """Every province a location names: "Toronto, ON or Vancouver, BC" is two places, and either may suit you."""
    parts = re.split(r"[;/|\n]|(?i:\s+or\s+)", location or "")
    return {p for part in [location or "", *parts] if (p := _province(part))}


def detect_province(location: str) -> str | None:
    """The province of a location, the first one when it names several places."""
    return _province(location) or next((p for part in re.split(r"[;/|\n]|(?i:\s+or\s+)", location or "") if (p := _province(part))), None)


def _province(location: str) -> str | None:
    loc = (location or "").lower()
    # Greenhouse / Lever often write "Toronto, ON, CA": the CA after a province code is the country, not California
    loc = re.sub(rf",\s*({'|'.join(c.lower() for c in PROVINCES)})\s*,\s*ca\s*$", r", \1, canada", loc)
    # "Toronto, CA": no city of that name in California
    loc = re.sub(r"\b(toronto|ottawa|mississauga|markham|scarborough|etobicoke|brampton|kitchener|montr[eé]al|vancouver|burnaby|calgary|edmonton|winnipeg|halifax)\s*,\s*ca\s*$", r"\1, canada", loc)
    if re.search(r"\b(?:united states|usa|u\.s\.a\.|us)\b|,\s*(?:wa|ny|ca|tx|mi|fl|or|il|ma|oh|pa|nj)\s*(?:,|$)", loc):
        return None
    if _ELSEWHERE.search(loc) and not _SEVERAL.search(loc) and not re.search(rf"\bcanada\b|,\s*(?:{'|'.join(c.lower() for c in PROVINCES)})\s*(?:,|$)", loc):
        return None
    for code, words in PROVINCES.items():
        if re.search(rf",\s*{code.lower()}\s*(?:,|$)", loc) or any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", loc) for w in words):
            return code
    return None


def is_canada(location: str) -> bool:
    loc = (location or "").lower()
    return bool(re.search(r"\bcanada\b", loc)) or detect_province(location) is not None


# Words of a location that name no city: "Remote - Ontario, Canada", "Multiple locations"
NO_CITY = re.compile(r"\b(?:remote|hybrid|on-?site|in-?office|flexible|virtual|work from home|wfh|anywhere|worldwide|global|multiple|various|several|locations?|"
                     r"north america|canada|can|ca|province|region|within|in|or|and|the|across|office|based|"
                     + "|".join([re.escape(v[0]) for v in PROVINCES.values()] + ["québec", *(c.lower() for c in PROVINCES)]) + r")\b", re.I)


def names_a_city(location: str) -> bool:
    return bool(re.search(r"\w{2}", NO_CITY.sub(" ", location or "")))


def can_relocate_to(profile: dict[str, Any], location: str, is_remote: bool = False) -> bool | None:
    """True/False = the rules can tell; None = not covered by the rules, needs a person."""
    r = profile.get("relocation", {}) or {}
    if is_remote and r.get("remote_ok") is True and is_canada(location):
        return True
    rule = r.get("rule", "none")
    loc = (location or "").lower()
    home = (profile.get("basics", {}) or {}).get("city", "").lower()
    if home and re.search(rf"(?<!\w){re.escape(home)}(?!\w)", loc) and is_canada(location):
        return True
    if rule == "all_canada":
        return True if is_canada(location) or is_remote and re.search(r"\bnorth america\b", loc) and r.get("remote_ok") is True else None
    if rule == "provinces":
        found = provinces_in(location)
        return bool(found & set(r.get("provinces") or [])) if found else None
    if rule == "cities":
        if any(re.search(rf"(?<!\w)(?<!new ){re.escape(str(c).lower())}(?!\w)", loc) for c in r.get("cities") or [] if c):
            return True
        return False if names_a_city(location) else None
    if rule == "none":
        return False if home and names_a_city(location) else None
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
    """Rule fields not confirmed within stale_after_days → the report reminds you to update them."""
    today = today or date.today()
    limit = int(profile.get("stale_after_days") or 60)
    out = []
    for key in ("work_authorization", "relocation"):
        v = (profile.get(key) or {}).get("last_verified")
        if not v:
            out.append(f"{key}: never confirmed")
            continue
        try:
            d = datetime.strptime(str(v), "%Y-%m-%d").date()
        except ValueError:
            out.append(f"{key}: last_verified has the wrong format (should be YYYY-MM-DD)")
            continue
        if (today - d).days > limit:
            out.append(f"{key}: last confirmed {v}, over {limit} days ago")
    return out


def salary_for(profile: dict[str, Any], job_title: str) -> str | None:
    s = profile.get("salary_expectation", {}) or {}
    t = job_title.lower()
    for role, val in (s.get("by_role") or {}).items():
        if role.replace("_", " ") in t and val:
            return str(val)
    return str(s["default"]) if s.get("default") else None


FIELD_LABELS = {"willing_to_relocate": "Willing to relocate", "work_authorization": "Work authorization",
                "requires_sponsorship": "Requires sponsorship", "salary_expectation": "Salary expectation"}


def derive_fields(profile: dict[str, Any], job_title: str, location: str, is_remote: bool) -> dict[str, Any]:
    """Derived questions a job may ask, worked out in advance and put in the report for you to copy."""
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
        return "Yes" if v is True else "No" if v is False else "Needs your confirmation"

    return {
        "willing_to_relocate": yn(reloc),
        "work_authorization": wa["status"] or "Needs your confirmation",
        "requires_sponsorship": yn(wa["requires_sponsorship"]),
        "salary_expectation": salary or "Needs your confirmation",
    }
