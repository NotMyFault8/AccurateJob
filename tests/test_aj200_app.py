"""AJ-208, P1-3 to P1-5: a refused save changes nothing, settings that can be saved can be read, and a letter names the company whose job it is."""
import pytest
import yaml
from test_extensions import fetch
from test_invented_experience import PROFILE, model, setup
from test_settings_files import files, web  # noqa: F401

from accuratejob.config import PersonalData, Settings
from accuratejob.discovery import _row_to_job
from accuratejob.employer import settle
from accuratejob.filters import apply_filters
from accuratejob.model_profiles import apply_profile
from accuratejob.tailoring import AnswerBank, cover_letter_from_facts


# ---------------------------------------------------------------- P1-3: the answer is worked out before anything is written
def backups(root):
    return sorted(p for p in root.rglob("*") if p.is_file() and "backup" in str(p.relative_to(root)).lower())


@pytest.mark.parametrize("path,body", [("/api/cloud-model/use", {"backend": "openai"})])
def test_a_cloud_choice_that_ends_in_an_error_changes_nothing(web, path, body):       # noqa: F811
    web.settings.write_text("active_model_profile: auto\n", encoding="utf-8")
    style = web.root / "data/style_profile.yaml"
    style.write_text("habits: [", encoding="utf-8")
    before, kept = files(web.root), backups(web.root)
    status, error = web.ask("POST", path, body)
    assert status == 400 and "Nothing was saved" in error and "style_profile" in error
    assert files(web.root) == before and backups(web.root) == kept
    style.write_text("{}\n", encoding="utf-8")
    assert web.app.cloud_model()["current"]["backend"] == "anthropic"
    assert web.ask("POST", path, body) == (200, "") and web.app.cloud_model()["current"]["backend"] == "openai"
    assert yaml.safe_load(web.settings.read_text(encoding="utf-8"))["cloud_model"] == {"backend": "openai"} and len(backups(web.root)) == len(kept) + 1


# ---------------------------------------------------------------- P1-4: what is saved can be shown
PAGES = ("/api/overview", "/api/system", "/api/architecture", "/api/cloud-model", "/api/local-model")
SECRET = "Zebra7"


@pytest.mark.parametrize("text,field", [
    (f"model_profiles: {{trial: {{llm: {{local: {SECRET}}}}}}}", "model_profiles.trial.llm.local"), (f"model_profiles: {{trial: {{embeddings: {SECRET}}}}}", "model_profiles.trial.embeddings"),
    (f"model_profiles: {{trial: {{llm: {SECRET}}}}}", "model_profiles.trial.llm"), (f"model_profiles: {{trial: {{llm: {{cloud: {{backend: [{SECRET}]}}}}}}}}", "model_profiles.trial.llm.cloud.backend"),
    (f"model_profiles: {{local: {{llm: {{local: {{model: [{SECRET}]}}}}}}}}", "model_profiles.local.llm.local.model"), (f"model_profiles: {{trial: {{description: [{SECRET}]}}}}", "model_profiles.trial.description"),
    (f"model_profiles: {{trial: {{llm: {{writing_tier: [{SECRET}]}}}}}}", "model_profiles.trial.llm.writing_tier"), ("model_profiles: {7: {llm: {}}}", "model_profiles"),
    (f"llm: {{cloud: {{backend: [{SECRET}]}}}}", "llm.cloud.backend"), (f"llm: {{local: {SECRET}}}", "llm.local"), (f"embeddings: {{backend: [{SECRET}]}}", "embeddings.backend"),
    (f"cloud_model: {{backend: [{SECRET}]}}", "cloud_model.backend"), (f"local_model: [{SECRET}]", "local_model"),
])
def test_a_wrong_value_in_any_model_setting_is_refused_by_its_name(web, text, field):   # noqa: F811
    before = files(web.root)
    status, error = web.ask("POST", "/api/config", {"text": text + "\n"})
    assert status == 400 and field in error and SECRET not in web.said() and files(web.root) == before
    web.settings.write_text(text + "\n", encoding="utf-8")               # written by hand: every page says the same, and none breaks
    for page in PAGES:
        status, error = web.ask("GET", page)
        assert status == 400 and field in error, (page, status)
    assert SECRET not in web.said()


@pytest.mark.parametrize("text", ["model_profiles: {trial: {llm: {local: {model: qwen3}}}}", "model_profiles: {trial: {}}", "model_profiles: {trial: }", "model_profiles: {trial: {llm: , embeddings: }}",
                                  "model_profiles: {local: {llm: , embeddings: }}", "model_profiles: {trial: {llm: {local: , cloud: }}}", "llm: {cloud: , local: }", "llm: {cloud: {backend: other}}"])
@pytest.mark.parametrize("active", ["", "active_model_profile: trial\n", "active_model_profile: local\n"])
def test_what_can_be_saved_can_be_shown(web, text, active):              # noqa: F811
    if "trial" in active and "trial" not in text:
        active = ""
    status, saved = web.ask("POST", "/api/config", {"text": f"{active}{text}\n"})
    assert status == 200, saved
    assert [web.ask("GET", page)[0] for page in PAGES] == [200] * len(PAGES)
    assert yaml.safe_load(web.settings.read_text(encoding="utf-8")) == yaml.safe_load(active + text)


def test_the_answer_to_a_saved_choice_is_the_one_the_page_shows(web):         # noqa: F811
    web.settings.write_text("active_model_profile: auto\n", encoding="utf-8")
    answer, now = web.app.use_cloud_model({"backend": "openai"}), web.app.cloud_model()
    assert {k: answer[k] for k in ("current", "writes_in_cloud", "profile")} == {k: now[k] for k in ("current", "writes_in_cloud", "profile")} and answer["backup"] and answer["saved"]
    assert web.app.use_local_model({"backend": "ollama", "model": "qwen3:14b"})["current"]["model"] == "qwen3:14b" == web.app.local_model()["current"]["model"]


def test_an_empty_section_of_a_profile_keeps_the_built_in_one():
    s = apply_profile(Settings({"model_profiles": {"local": {"llm": None, "embeddings": None}}}, root=None), "local")
    assert s.get("llm.local.model") == "qwen3:8b" and s.get("embeddings.model") == "nomic-embed-text"


# ---------------------------------------------------------------- P1-5: whose board, whose job
SITE = "https://danaher.wd1.myworkdayjobs.com/DanaherJobs"
API = "https://danaher.wd1.myworkdayjobs.com/wday/cxs/danaher/DanaherJobs"
SPOKEN = "At Beckman Coulter Diagnostics, one of Danaher’s 15+ operating companies, our work saves lives. SQL and Python."


def workday(jobs, company="Danaher"):
    """jobs: (hiring organization, description). The rows, and how often each address was asked."""
    routes = {f"{API}/jobs": {"total": len(jobs), "jobPostings": [{"title": "Data Analyst", "externalPath": f"/job/x_{i}"} for i in range(len(jobs))]}}
    for i, (org, text) in enumerate(jobs):
        routes[f"{API}/job/x_{i}"] = {"jobPostingInfo": {"title": "Data Analyst", "jobDescription": f"<p>{text}</p>", "location": "Toronto", "jobReqId": f"R{i}", "externalUrl": f"{SITE}/job/x_{i}"},
                                      "hiringOrganization": {"name": org} if org else None}
    return fetch("workday", routes, {"url": SITE, "company": company}, search_terms=["data"])


def test_a_job_of_another_company_on_the_board_gets_its_name():
    rows, http = workday([("Beckman Coulter Diagnostics", SPOKEN), ("GB10 Pall Europe Limited", "At Pall Corporation, one of Danaher's operating companies, you analyze data."),
                          ("Danaher Corporation", "At Danaher, you analyze data."), ("Beckman Coulter, Inc.", "Beckman Coulter is looking for an analyst.")])
    assert [r["company"] for r in rows] == ["Beckman Coulter Diagnostics", "Pall Corporation", "Danaher", "Beckman Coulter"]
    assert [r.get("board_owner") for r in rows] == ["Danaher", "Danaher", None, "Danaher"] and not any("employer_unsure" in r or "employer_named" in r for r in rows)
    assert len(http.calls) == 1 + len(rows)                              # the list once and each job once


@pytest.mark.parametrize("owner,org,text", [
    ("Clio", "Themis Solutions Inc.", "Clio is the global leader in legal technology."), ("GSK", "841 GlaxoSmithKline Pakistan Limited", "Why GSK? Uniting science and technology."),
    ("Broadcom", "5034 Avago Technologies (Malaysia) Sdn. Bhd.", "Broadcom is proud to be an equal opportunity employer."), ("Adobe", "NDIN-Adobe Systems India Private Limited", "Adobe is changing the world."),
    ("Aviva Canada", "Aviva Services Sp. z o. o.", "We look for an analyst."), ("Bayer", "", "The Senior Data Engineer is a member of the Bayer team."), ("Cloudflare", "", "Austin is one of Cloudflare's offices, a part of Cloudflare."),
    ("Alimentation Couche-Tard", "MC1 Mac's Convenience Stores, Inc", "At Couche-Tard/Circle K, our mission is simple."),
])
def test_the_name_of_a_legal_entity_does_not_replace_the_company(owner, org, text):
    got = settle({"company": owner, "description": text, "title": "Senior Data Engineer"}, owner, org)
    assert got["company"] == owner and "employer_unsure" not in got and "board_owner" not in got


@pytest.mark.parametrize("owner,org,text,other", [("BlackBerry", "BlackBerry Limited", "QNX, a division of BlackBerry, builds software for cars.", "QNX"), ("Danaher", "Cytiva Sweden AB", "You analyze data for our plants.", "Cytiva Sweden AB"),
                                                  ("Danaher", "Danaher Corporation", "You analyze data. Radiometer is a subsidiary of Danaher.", "Radiometer")])
def test_what_is_not_sure_is_asked(owner, org, text, other):
    got = settle({"company": owner, "description": text, "title": "Data Analyst"}, owner, org)
    assert got["company"] == owner and got["employer_unsure"] == other


def letter_for(tmp_path, row):
    settings, emb = setup(tmp_path)
    job = _row_to_job(row)
    text = f"Dear Hiring Team,\n\nI’m applying for the Data Analyst role at {job.company}. I presented churn findings to the product team.\n\nBest regards,\nSam Example"
    return job, cover_letter_from_facts(job, settings, PersonalData(profile=PROFILE), model(text), AnswerBank([], [], emb), highlights=["Data Analyst Intern at Northwind"], hook="analyze data with SQL")


def test_the_letter_names_the_employer_or_asks(tmp_path):
    rows, _ = workday([("Beckman Coulter Diagnostics", SPOKEN), ("Radiometer Medical ApS", "You analyze data with SQL for our plants.")])
    job, out = letter_for(tmp_path, rows[0])
    assert "role at Beckman Coulter Diagnostics" in out.text and "Danaher" not in out.text and not any("employer may be" in p for p in out.check.problems)
    look = lambda j, **f: apply_filters(j, Settings({"filters": f}), {})         # noqa: E731
    assert any("on the board of Danaher" in n for n in look(job).notes) and "Company is blocklisted" in look(job, company_blocklist=["Danaher"]).reasons
    job, out = letter_for(tmp_path, rows[1])
    assert out.needs_review and any("the employer may be Radiometer Medical" in p for p in out.check.problems) and any("may be Radiometer Medical" in n for n in look(job).notes)
