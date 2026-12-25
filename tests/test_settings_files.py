"""AJ-082 P1-05, P1-07, P2-02 and P1-08: which settings file is changed, that no key gets into a backup, what the commands say about it, and which weights may be used."""
import math

import pytest
import yaml

from accuratejob import cli, config
from accuratejob.config import Settings, load_settings, skill_priority_weights
from accuratejob.privacy import has_secret, hide_settings, hide_values, repeated_name, secret_in_comment
from accuratejob.skill_evidence import coverage_score
from accuratejob.ui.api import ApiError, App

MARK, LONG = "DUMMY-CANARY", "-12ab34cd"
CLEAN = "# my notes\nactive_model_profile: auto   # keep\nfilters:\n  max_years_required: 3\n"
KEYS = {"a field": f"llm:\n  cloud:\n    api_key: {MARK}\n", "a list": f"boards:\n  - {{name: x, password: '{MARK}'}}\n", "a comment": f"# sk-{MARK}-0123456789\n",
        "an address": f"proxy: http://me:{MARK}@proxy.example\n", "a broken file": f"llm: [\n  api_key: {MARK}\n",
        # AJ-106
        "a comment with its name": f"# api_key: {MARK}{LONG}\n", "a comment behind a line": f"boards: []   # my password = '{MARK}{LONG}'\n", "a token": f"llm: {{token: {MARK}}}\n",
        "a token with a name": f"hf_token: {MARK}\n", "a short name": f"passwd: {MARK}\n", "a service's key": f"llm: {{openai_key: {MARK}}}\n", "a number": "password: 12345678901\n",
        "a section": f"credentials:\n  openai: {MARK}\n", "the next line": f"api_key:\n  {MARK}\n", "the next line of a broken file": f"api_key:\n  {MARK}\nllm: [\n",
        "an alias": f"x: &a {MARK}\napi_key: *a\n", "an escaped name": f'"api\\x5fkey": {MARK}\n', "a second document": f"---\ntoken: {MARK}\n"}
SHOWN = {**KEYS, "asked for": f"? api_key\n: {MARK}\n", "two lines": f"api_key: abc\n  {MARK}\n", "quoted": f'api_key: "abc\n  {MARK}"\n', "a list below": f"api_key:\n- {MARK}\n",
         "a list in a line": f"a: {{api_key: [1, {MARK}]}}\n", "a block": f"api_key: |\n  {MARK}\nx: 1\n", "replaced": f"api_key: {MARK}\napi_key: null\n"}


@pytest.fixture
def app(tmp_path):
    (tmp_path / "config").mkdir()
    app = App(tmp_path, probe_ollama=False)
    yield app
    app.tasks.close()


SAVES = {
    "cloud model": lambda a: a.use_cloud_model({"backend": "openai"}),
    "local model": lambda a: a.use_local_model({"backend": "ollama", "model": "qwen3:8b"}),
    "editor": lambda a: a.save_config(CLEAN),
    "search page": lambda a: a.save_search_form({"changes": {"max_years_required": 5}}),
}


def backups(root):
    return sorted((root / ".backups").glob("*"))


@pytest.mark.parametrize("where", SHOWN)
def test_it_is_not_shown_either(where):
    text = CLEAN + SHOWN[where]
    shown = hide_settings(text)
    assert MARK not in shown and "12345678901" not in shown and shown.startswith(CLEAN) and hide_settings(shown) == shown


def test_what_only_looks_like_a_key():
    text = ("# api_key goes into .env, never in here. password: see docs/network.md\nats: {title_keywords: [data analyst]}\nllm:\n  max_tokens: 8000\n  api_key: null\n  token:\n"
            "monkey: a\nkeywords: [key, token]\n")
    data = yaml.safe_load(text)
    assert hide_settings(text) == text and hide_values(data) == data and not has_secret(data) and not secret_in_comment(text)


@pytest.mark.parametrize("way", SAVES)
@pytest.mark.parametrize("where", KEYS)
def test_a_key_that_is_already_there_is_never_copied(app, way, where):
    path = app.root / "config/settings.yaml"
    path.write_text(CLEAN + KEYS[where], encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises((ApiError, yaml.YAMLError)) as error:
        SAVES[way](app)
    assert MARK not in str(error.value)
    assert path.read_bytes() == before and [p.name for p in path.parent.iterdir()] == ["settings.yaml"]


# AJ-091: reading keeps the last value of a repeated name, a backup would keep both
TWICE = {"a field": f"llm:\n  cloud:\n    api_key: {MARK}\n    api_key: null\n", "the section around it": f"llm: {{cloud: {{api_key: {MARK}}}}}\nllm: {{}}\n",
         "in a list": f"boards:\n  - {{name: x, password: '{MARK}', \"password\": null}}\n", "without a key in it": "filters: {max_years_required: 4}\n",
         "a merged value": f"base: &b {{x: 1}}\nllm:\n  <<: {{api_key: {MARK}}}\n  api_key: null\n"}


@pytest.mark.parametrize("way", SAVES)
@pytest.mark.parametrize("where", TWICE)
def test_a_replaced_value_is_found_too(app, caplog, way, where):
    path = app.root / "config/settings.yaml"
    path.write_text(CLEAN + TWICE[where], encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(ApiError) as error:
        SAVES[way](app)
    assert MARK not in str(error.value) + caplog.text
    assert ("Line " in str(error.value)) is (where != "a merged value") or "Edit it under System" in str(error.value)
    assert path.read_bytes() == before and [p.name for p in path.parent.iterdir()] == ["settings.yaml"]


@pytest.mark.parametrize("where", TWICE)
def test_nor_can_it_be_saved(app, where):
    path = app.root / "config/settings.yaml"
    path.write_text(CLEAN, encoding="utf-8")
    with pytest.raises(ApiError) as error:
        app.save_config(CLEAN + TWICE[where])
    assert MARK not in str(error.value) and path.read_text(encoding="utf-8") == CLEAN and not backups(path.parent)


def test_the_line_of_a_repeated_name():
    assert repeated_name("a: 1\nb: {a: 1}\nc: [{a: 1}, {a: 2}]\n") == repeated_name("") == repeated_name("a: [") == repeated_name("x: &x [*x]") == 0
    assert repeated_name("a: 1\nb: 2\n\"a\": 3\n") == 3 and repeated_name("a:\n  - b: 1\n    b: 2\n") == 3 and repeated_name("? {k: 1, k: 2}\n: 1\n") == 1
    assert repeated_name("1: a\n0x1: b\n") == 2 and repeated_name("1: a\n'1': b\n") == 0


@pytest.mark.parametrize("body", [{"backend": "openai", "model": f"ghp_{MARK}123456"}, {"backend": "openai", "escalate_model": "http://me:DUMMY-CANARY@x"}])
def test_a_key_typed_as_a_model_name_is_not_saved(app, body):
    path = app.root / "config/settings.yaml"
    path.write_text(CLEAN, encoding="utf-8")
    with pytest.raises(ApiError) as error:
        app.use_cloud_model(body)
    assert MARK not in str(error.value) and path.read_text(encoding="utf-8") == CLEAN and not backups(path.parent)


@pytest.mark.parametrize("way", SAVES)
def test_a_clean_file_is_saved_with_a_backup(app, way):
    path = app.root / "config/settings.yaml"
    before = CLEAN + "extra: 1\nkey_dates: none\n"
    path.write_text(before, encoding="utf-8")
    out = SAVES[way](app)
    assert out["saved"] == "config/settings.yaml" and [b.read_text(encoding="utf-8") for b in backups(path.parent)] == [before]
    assert "# my notes" in path.read_text(encoding="utf-8") and yaml.safe_load(path.read_text(encoding="utf-8"))
    assert sorted(p.name for p in path.parent.iterdir()) == [".backups", "settings.yaml"]


# ---------------------------------------------------------------- --config
@pytest.fixture
def command(tmp_path, monkeypatch, capsys):
    main, other = tmp_path / "config/settings.yaml", tmp_path / "elsewhere/other.yaml"
    for p in (main, other):
        p.parent.mkdir()
        p.write_text(CLEAN, encoding="utf-8")

    def read(path=None):
        s = load_settings(path or main)
        s.root = tmp_path
        return s
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "_setup_logging", lambda *_: None)
    monkeypatch.setattr(cli, "load_settings", read)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    def run(*args):
        cli.main(list(args))
        return capsys.readouterr().out
    return run, main, other


@pytest.mark.parametrize("args,key", [(["setup-cloud", "--use", "openai"], "cloud_model"), (["setup-model", "--use", "my-model:7b"], "local_model")])
def test_the_file_you_name_is_the_one_that_changes(command, args, key):
    run, main, other = command
    out = run("--config", str(other), *args)
    assert "elsewhere/other.yaml" in out and main.read_text(encoding="utf-8") == CLEAN and not backups(main.parent)
    assert yaml.safe_load(other.read_text(encoding="utf-8"))[key] and [b.read_text(encoding="utf-8") for b in backups(other.parent)] == [CLEAN]
    run(*args)
    assert yaml.safe_load(main.read_text(encoding="utf-8"))[key] and len(backups(main.parent)) == 1


def test_a_name_relative_to_where_you_are(command, monkeypatch):
    run, main, other = command
    monkeypatch.chdir(other.parent)
    run("--config", "other.yaml", "setup-cloud", "--use", "openai")
    assert "cloud_model" in other.read_text(encoding="utf-8") and main.read_text(encoding="utf-8") == CLEAN


def test_the_interface_uses_the_named_file_too(tmp_path):
    other = tmp_path / "other.yaml"
    other.write_text(CLEAN.replace("3", "9"), encoding="utf-8")
    app = App(tmp_path, probe_ollama=False, config=other)
    try:
        assert app.settings().get("filters.max_years_required") == 9 and app.workspace_info()["config"] == str(other)
        app.use_cloud_model({"backend": "openai"})
        assert "cloud_model" in other.read_text(encoding="utf-8") and not (tmp_path / "config").exists()
    finally:
        app.tasks.close()


@pytest.mark.parametrize("profile", ["auto", "hybrid", "cloud", "local"])
@pytest.mark.parametrize("how", ["file", "flag"])
def test_saved_is_not_the_same_as_used_now(command, profile, how):
    run, main, _ = command
    if how == "file":
        main.write_text(CLEAN.replace("auto", profile), encoding="utf-8")
    for args in (["setup-cloud", "--use", "openai"], ["setup-cloud"]):
        out = run(*(["--profile", profile] if how == "flag" else []), *args)
        last = out.strip().splitlines()[-2]
        if profile == "local":
            assert last.startswith("Nothing is written in the cloud now: the profile local") and "OpenAI is saved for" in last and "→" not in out.split("billed separately.")[1].split("Nothing")[0]
        else:
            assert last.startswith("Models now: gpt-") and "→ openai" in out
    assert "writes in the cloud" not in out.split("Never sent")[0].split("Cloud writing is optional")[0]


def test_the_page_says_it_too(app):
    path = app.root / "config/settings.yaml"
    path.write_text(CLEAN.replace("auto", "local"), encoding="utf-8")
    out = app.use_cloud_model({"backend": "openai"})
    assert out["writes_in_cloud"] is False and out["profile"] == "local" and app.cloud_model()["writes_in_cloud"] is False
    path.write_text(CLEAN, encoding="utf-8")
    assert app.use_cloud_model({"backend": "openai"})["writes_in_cloud"] is True


# ---------------------------------------------------------------- matching.skill_priority_weights
def weights(tmp_path, value):
    path = tmp_path / "s.yaml"
    path.write_text(yaml.safe_dump({"matching": {"skill_priority_weights": value}}), encoding="utf-8")
    return load_settings(path).get("matching.skill_priority_weights")


@pytest.mark.parametrize("bad", [{"must": -1, "nice": 1}, {"must": 0, "nice": 0}, {"must": "0.8"}, {"must": True}, {"must": math.nan}, {"nice": math.inf}, {"must": 2}, {"other": 1}, {"must": None}, [0.8, 0.2], "x",
                                 False, 0, [], "", {"must": False}, {"nice": "MARKED"}, {"must": -0.1}, {True: 1}])
def test_weights_that_make_no_sense_are_refused(tmp_path, bad):
    with pytest.raises(ValueError, match="skill_priority_weights") as error:
        weights(tmp_path, bad)
    assert "MARKED" not in str(error.value)
    with pytest.raises(ValueError, match="skill_priority_weights"):          # settings made in the program, as in an experiment
        skill_priority_weights(Settings({"matching": {"skill_priority_weights": bad}}))


@pytest.mark.parametrize("own,used", [(None, (.8, .2)), ({}, (.8, .2)), ({"must": 0}, (0, .2)), ({"nice": 0}, (.8, 0)), ({"must": .4, "nice": .1}, (.4, .1)), ({"must": 1, "nice": 1}, (1, 1))])
def test_a_weight_that_isnt_set_keeps_its_default(own, used):
    assert skill_priority_weights(Settings({"matching": {"skill_priority_weights": own}})) == dict(zip(("must", "nice"), used)) and skill_priority_weights(Settings({})) == {"must": .8, "nice": .2}


@pytest.mark.parametrize("text", ["matching:\n  skill_priority_weights: {must: 0.5, must: 0.9}\n", "matching:\n  skill_priority_weights:\n    nice: 0.1\n    \"nice\": 0.3\n",
                                  "matching:\n  skill_priority_weights: {must: 0.5}\n  skill_priority_weights: {must: 0.9}\n", "matching:\n  skill_priority_weights: {must: 0.5}\nmatching: {}\n"])
def test_a_weight_given_twice_is_refused(app, text):
    path = app.root / "config/settings.yaml"
    path.write_text(CLEAN, encoding="utf-8")
    with pytest.raises(ApiError, match="repeats a name"):
        app.save_config(text)
    assert path.read_text(encoding="utf-8") == CLEAN and not backups(path.parent)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="skill_priority_weights; line"):
        load_settings(path)


def test_no_other_page_saves_over_a_weight_given_twice(app):
    path = app.root / "config/settings.yaml"
    twice = CLEAN + "matching:\n  skill_priority_weights: {must: 0.5, must: 0.9}\n"
    path.write_text(twice, encoding="utf-8")
    for save in (lambda: app.save_search_form({"changes": {"max_years_required": 9}}), lambda: app.use_cloud_model({"backend": "openai"})):
        with pytest.raises(ApiError, match="repeats a name"):
            save()
        assert path.read_text(encoding="utf-8") == twice and not backups(path.parent)


@pytest.mark.parametrize("bad", ["false", "0", "[]", "''", "{must: 0, nice: 0}", "{must: .nan}", "{other: 1}"])
def test_nothing_is_saved_when_a_weight_is_wrong(app, bad):
    path = app.root / "config/settings.yaml"
    path.write_text(CLEAN, encoding="utf-8")
    with pytest.raises(ApiError, match="skill_priority_weights"):
        app.save_config(CLEAN + f"matching:\n  skill_priority_weights: {bad}\n")
    assert path.read_text(encoding="utf-8") == CLEAN and not backups(path.parent)


@pytest.mark.parametrize("good", [None, {}, {"must": 0, "nice": 1}, {"must": 1, "nice": 0}, {"must": 0}, {"nice": 0}, {"must": .5, "nice": .5}])
def test_every_mix_of_skills_gives_a_share_between_0_and_1(tmp_path, good):
    w = weights(tmp_path, good)
    for must in ([], [1.0], [0.0] * 3, [1.0] * 5):
        for nice in ([], [1.0], [0.0] * 3, [1.0] * 5):
            rows = [{"priority": "must", "coverage": c} for c in must] + [{"priority": "nice", "coverage": c} for c in nice]
            assert 0 <= coverage_score(rows, weights=w) <= 1, (must, nice)
    assert coverage_score([{"priority": "must", "coverage": 1.0}] * 3, weights={"must": 0, "nice": 1}) == 1 and coverage_score([{"priority": "must", "coverage": 0.0}] * 3, weights={"must": 0, "nice": 1}) == 0


@pytest.mark.parametrize("w", [{"must": 0, "nice": 1}, {"must": 1, "nice": 0}, {}])
@pytest.mark.parametrize("jd", ["Requirements:\n- SQL, Python and Excel are required", "Nice to have:\n- Tableau, Snowflake, dbt", "Requirements:\n- SQL\nNice to have:\n- Tableau", "We are a friendly team."])
def test_the_score_stays_between_1_and_5(tmp_path, w, jd):
    from unittest.mock import Mock

    import numpy as np

    from accuratejob.config import PersonalData, Settings
    from accuratejob.llm import LLMRouter
    from accuratejob.matching import score_job
    from accuratejob.models import Job
    s = Settings({"matching": {"skill_priority_weights": w}, "llm": {}, "embeddings": {"backend": "tfidf"}}, root=tmp_path)
    pd = PersonalData(profile={"skills": ["SQL", "Python"], "experience": [{"title": "Analyst", "company": "N", "bullets": ["Built reports in SQL and Python"]}]})
    emb = Mock(backend="tfidf", **{"similarity.side_effect": lambda q, d: np.full((len(q), len(d)), .4)})
    m = score_job(Job("j", "Data Analyst", "Acme", "Toronto", "u", jd), pd, s, LLMRouter(s), emb)
    assert 1 <= m.score <= 5


# ------------------------------------------------------------ a file with a mistake: its text is in no answer and in no log
SECRET_TEXT = "Zmarkerpw7Q"
DAMAGED = {"an open quote": f"a: 1\nb: \"{SECRET_TEXT}\nc: 2\n", "indentation": f"a: 1\n  {SECRET_TEXT}: x\n b: 2\n", "two colons": f"a: {SECRET_TEXT}: x: y\n", "a tab": f"a:\n\t{SECRET_TEXT}: 1\n",
           "an alias": f"a: *{SECRET_TEXT}\n", "a tag": f"a: !{SECRET_TEXT} x\n", "a list": f"a: [1, {SECRET_TEXT}\nb: 2\n", "a merge": f"<<: {SECRET_TEXT}\n", "a key": f"? [{SECRET_TEXT}]\n: 1\n",
           "no number": f"a: !!int {SECRET_TEXT}\n", "no date": f"a: !!timestamp {SECRET_TEXT}\n", "no bytes": f"a: !!binary {SECRET_TEXT}é\n", "another encoding": f"a: é {SECRET_TEXT}\n".encode("latin-1")}


@pytest.mark.parametrize("case", DAMAGED)
def test_a_damaged_file_is_reported_without_its_text(tmp_path, caplog, case):
    import json
    import logging
    import threading
    from http.client import HTTPConnection

    from accuratejob.privacy import SafeFormatter
    from accuratejob.ui.server import make_server
    text = DAMAGED[case]
    for name in ("config/settings.yaml", "data/profile.yaml", "data/answer_bank.yaml", "data/story_bank.yaml", "data/style_profile.yaml"):
        root = tmp_path / name.replace("/", "_")
        (root / name).parent.mkdir(parents=True)
        (root / "config").mkdir(exist_ok=True)
        (root / "config/settings.yaml").write_text(CLEAN, encoding="utf-8")
        (root / name).write_bytes(text if isinstance(text, bytes) else text.encode())
        app = App(root, probe_ollama=False)
        server, token = make_server(app, 0)
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
        try:
            for method, path, body in [("GET", "/api/overview", {}), ("GET", "/api/profile", {}), ("GET", "/api/answers", {}), ("GET", "/api/stories", {}), ("GET", "/api/writing", {}), ("GET", "/api/architecture", {}),
                                       ("GET", "/api/settings/search", {}), ("POST", "/api/settings/search", {"changes": {"max_years_required": 4}}), ("POST", "/api/settings/internships", {"enabled": True}),
                                       ("POST", "/api/cloud-model/use", {"backend": "openai"}), ("POST", "/api/config", {"text": text if isinstance(text, str) else ""}), ("POST", "/api/style/build", {"offline": True})]:
                c = HTTPConnection("127.0.0.1", server.server_address[1], timeout=20)
                with caplog.at_level(logging.INFO):
                    c.request(method, path, json.dumps(body), {"X-AccurateJob-Token": token})
                    r = c.getresponse()
                    said = r.read().decode()
                assert SECRET_TEXT not in said and r.status != 500, (name, path, r.status, said[:300])
        finally:
            server.shutdown()
            server.server_close()
            app.tasks.close()
        logged = "\n".join(SafeFormatter("%(message)s").format(r) for r in caplog.records)
        assert SECRET_TEXT not in logged + json.dumps(app.tasks.list(app.workspace)), name


# ------------------------------------------------------------ AJ-139 F1-F3: a wrong value is named by its field, never quoted, and said the same way when reading and saving
@pytest.fixture
def web(tmp_path, caplog):
    """The interface on a folder of its own: ask(method, path, body) → (status, answer); .said() has everything that was answered or logged."""
    import json
    import logging
    import threading
    from http.client import HTTPConnection
    from types import SimpleNamespace

    from accuratejob.db import JobDB
    from accuratejob.privacy import SafeFormatter
    from accuratejob.ui.server import make_server
    for d in ("config", "data", "output"):
        (tmp_path / d).mkdir()
    (tmp_path / "config/settings.yaml").write_text("{}\n", encoding="utf-8")
    with JobDB(tmp_path / "output/jobs.sqlite"):
        pass
    app = App(tmp_path, probe_ollama=False)
    server, token = make_server(app, 0)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
    heard = []

    def ask(method, path, body=None):
        c = HTTPConnection("127.0.0.1", server.server_address[1], timeout=20)
        with caplog.at_level(logging.INFO):
            c.request(method, path, json.dumps(body or {}), {"X-AccurateJob-Token": token})
            r = c.getresponse()
            text = r.read().decode()
        c.close()
        heard.append(text)
        return r.status, json.loads(text).get("error", "")
    yield SimpleNamespace(root=tmp_path, app=app, ask=ask, settings=tmp_path / "config/settings.yaml",
                          said=lambda: "\n".join(heard + [SafeFormatter("%(message)s").format(r) for r in caplog.records]) + json.dumps(app.tasks.list(app.workspace)))
    server.shutdown()
    server.server_close()
    app.tasks.close()


WRONG = ["routing: {quick_min_score: M}", "tracking: {follow_up_days: M}", "tracking: {follow_up_days: -1}", "tracking: {follow_up_days: true}", "routing: {focus_min_score: [M]}", "queue: {max_checks: M}",
         "filters: {max_years_required: M}", "filters: {stale_posting_days: M}", "filters: {title_exclude: M}", "filters: {company_blocklist: [{M: 1}]}", "filters: M", "tracking: [M]", "ats: M", "ats: {boards: M}",
         "ats: {boards: [M]}", "ats: {max_pages: M}", "ats: {min_interval_s: M}", "dedupe: {max_web_fetches: M}", "dedupe: {fuzzy_window_days: M}", "tailoring: {fact_check_seconds: M}", "tailoring: {min_retention: M}",
         "resume: {max_projects: M}", "matching: {weights: {skills: M}}", "matching: {experience_cap: {1: M}}", "model_profiles: [M]", "active_model_profile: M", "cloud_model: {backend: M}\nactive_model_profile: auto", "llm: M",
         "paths: {db_path: [M]}", "paths: {data_dir: }", "active_model_profile: [M]", "model_profiles: {local: M}"]


@pytest.mark.parametrize("text", WRONG)
def test_a_wrong_setting_is_named_but_not_quoted(web, text, capsys, monkeypatch):
    text = text.replace("M", SECRET_TEXT) + "\n"
    field = text.split(":")[0]
    status, error = web.ask("POST", "/api/config", {"text": text})
    assert status == 400 and field in error, error
    assert web.settings.read_text(encoding="utf-8") == "{}\n" and not backups(web.root), "a refused change leaves the file and the backups alone"
    web.settings.write_text(text, encoding="utf-8")
    status, read = web.ask("GET", "/api/overview")
    assert status == 400 and field in read and read in error, (read, error)
    with pytest.raises(SystemExit) as stop:
        cli.main(["--config", str(web.settings), "models"])
    assert SECRET_TEXT not in web.said() + str(stop.value) + "".join(capsys.readouterr()) and field in str(stop.value)


def test_a_follow_up_day_may_be_left_out(web):
    for text in ("tracking: {follow_up_days: }", "tracking: {follow_up_days: 0}", "tracking:", "filters:", "ats: {boards: }"):
        web.settings.write_text(text + "\n", encoding="utf-8")
        assert web.ask("GET", "/api/overview")[0] == 200, text


@pytest.mark.parametrize("name,key,paths", [("story_bank", "stories", ["/api/overview", "/api/stories"]), ("answer_bank", "answers", ["/api/overview", "/api/answers"])])
@pytest.mark.parametrize("text,words", [("{key}: [M]", "item 1 of {key}"), ("{key}: [{{id: a}}, M]", "item 2 of {key}"), ("{key}: M", "{key} must be a list"), ("{key}: {{a: M}}", "{key} must be a list"),
                                        ("[]", "names with values"), ("- M", "names with values"), ("M", "names with values")])
def test_a_wrong_record_is_named_by_its_place(web, name, key, paths, text, words):
    (web.root / f"data/{name}.yaml").write_text(text.format(key=key).replace("M", SECRET_TEXT) + "\n", encoding="utf-8")
    for path in paths:
        status, error = web.ask("GET", path)
        assert status == 400 and f"{name}.yaml" in error and words.format(key=key) in error, (path, status, error)
    assert SECRET_TEXT not in web.said()


@pytest.mark.parametrize("name,text,words", [
    ("story_bank", "stories: [{id: a, situation: [M]}]", "situation in item 1 of stories"), ("story_bank", "stories: [{id: a}, {id: b, result: 7}]", "result in item 2 of stories"),
    ("answer_bank", "answers: [{id: a, answer: {M: 1}}]", "answer in item 1 of answers"), ("profile", "basics: M", "basics must"), ("profile", "work_authorization: [M]", "work_authorization must"),
    ("profile", "experience: [{company: a}, M]", "item 2 of experience"), ("profile", "projects: M", "projects must be a list"), ("profile", "experience: [{company: a, bullets: [2024]}]", "bullets in item 1 of experience"),
    ("profile", "stale_after_days: M", "stale_after_days must")])
def test_a_wrong_part_of_your_files_is_named(web, name, text, words):
    (web.root / f"data/{name}.yaml").write_text(text.replace("M", SECRET_TEXT) + "\n", encoding="utf-8")
    status, error = web.ask("GET", "/api/overview")
    assert status == 400 and words in error and SECRET_TEXT not in web.said(), error


@pytest.mark.parametrize("text", ["[]", "- a", "a", "false", "0"])
def test_settings_that_are_no_mapping_are_refused_alike(web, text):
    saved = web.ask("POST", "/api/config", {"text": text})
    web.settings.write_text(text, encoding="utf-8")
    read = web.ask("GET", "/api/overview")
    assert saved[0] == read[0] == 400 and all("must hold names with values" in e for _, e in (saved, read))


def test_an_empty_file_is_not_a_list(web):
    web.settings.write_text("# nothing yet\n", encoding="utf-8")
    assert web.ask("GET", "/api/overview")[0] == 200
    status, error = web.ask("POST", "/api/config", {"text": ""})
    assert status == 400 and "empty" in error                       # saving nothing over your settings is a slip
    assert web.ask("POST", "/api/config", {"text": "{}\n"})[0] == 200


ASK = [("GET", "/api/overview", {}), ("GET", "/api/config", {}), ("GET", "/api/settings/search", {}), ("POST", "/api/settings/search", {"changes": {"max_years_required": 4}}),
       ("POST", "/api/settings/internships", {"enabled": True}), ("POST", "/api/config", {"text": "{}\n"}), ("POST", "/api/cloud-model/use", {"backend": "openai"})]


def test_another_encoding_is_explained_everywhere(web):
    web.settings.write_bytes(b"a: \x20\xff")
    for method, path, body in ASK:
        status, error = web.ask(method, path, body)
        assert status == 400 and "UTF-8" in error, (path, status, error)
    assert "0xff" not in web.said() and "UnicodeDecodeError" not in web.said() and "Traceback" not in web.said()


@pytest.mark.parametrize("text,line", [("a: !!int M", 1), ("x: 1\nb:\n  - 2\n  - !!int M", 4), ("a: 1\nb: !!timestamp M", 2), ("a: 1\n\nb: !M x", 3)])
def test_a_value_of_the_wrong_type_is_found_by_its_line(web, text, line):
    text = text.replace("M", SECRET_TEXT)
    saved = web.ask("POST", "/api/config", {"text": text})
    web.settings.write_text(text, encoding="utf-8")
    for status, error in (saved, web.ask("GET", "/api/overview")):
        assert status == 400 and f"line {line} doesn't fit its type" in error and "indentation" not in error, error
    assert SECRET_TEXT not in web.said()


# ------------------------------------------------------------ AJ-150: what a page saves can be read again, and a refused change writes nothing
def files(root):
    return {p: p.read_bytes() for d in ("config", "data") for p in (root / d).rglob("*") if p.is_file()}


@pytest.mark.parametrize("text", ["{}\n", "{}", "# mine\n{}  # none yet\n", "{routing: {focus_min_score: 4}}\n", "{routing: {focus_min_score: 4},}\n", "---\n{}\n", ""])
@pytest.mark.parametrize("path,body,key", [("/api/cloud-model/use", {"backend": "openai"}, "cloud_model"), ("/api/local-model/use", {"backend": "ollama", "model": "qwen3:8b"}, "local_model"),
                                           ("/api/settings/internships", {"enabled": True}, "filters"), ("/api/settings/search", {"changes": {"max_years_required": 4}}, "filters")])
def test_settings_in_braces_stay_readable(web, text, path, body, key):
    """The settings {} are what an empty file is asked to be; a line after the brace broke the file."""
    web.settings.write_text(text, encoding="utf-8")
    before = files(web.root)
    status, error = web.ask("POST", path, body)
    if status == 200:
        saved = yaml.safe_load(web.settings.read_text(encoding="utf-8"))
        assert key in saved and ("routing" in saved) == ("routing" in text)
    else:                                       # a form that can't change such a file says so
        assert error and files(web.root) == before
    assert web.ask("GET", "/api/overview")[0] == 200
    if path.endswith("/use") or key == "filters" and "internships" in path:
        assert status == 200, error


def test_a_model_is_not_saved_over_settings_with_a_mistake(web):
    web.settings.write_text(f"routing: {{quick_min_score: {SECRET_TEXT}}}\n", encoding="utf-8")
    before = files(web.root)
    for path, body in (("/api/cloud-model/use", {"backend": "openai"}), ("/api/local-model/use", {"backend": "ollama", "model": "qwen3:8b"}), ("/api/settings/internships", {"enabled": True})):
        status, error = web.ask("POST", path, body)
        assert status == 400 and "routing.quick_min_score" in error and files(web.root) == before
    assert SECRET_TEXT not in web.said()


@pytest.mark.parametrize("path,body", [
    ("/api/profile", {"profile": {"basics": "x"}}), ("/api/profile", {"profile": {"work_authorization": ["x"]}}), ("/api/profile", {"profile": {"experience": ["x"]}}), ("/api/profile", {"profile": {"skills": 7}}),
    ("/api/profile", {"profile": {"experience": [{"company": "a", "bullets": [7]}]}}), ("/api/profile", {"profile": {"stale_after_days": "x"}}), ("/api/profile", {"profile": {"basics": {"city": "\ud83d"}}}),
    ("/api/stories", {"stories": ["x"]}), ("/api/stories", {"stories": [{"id": "ab", "facts": 7}]}), ("/api/answers", {"answers": [{"id": "ab", "story_ids": 7}]}), ("/api/answers", {"answers": [{"id": "ab", "question_type": ["x"]}]}),
    ("/api/config", {"text": 7}), ("/api/config", {"text": "a: \ud83d"})])
def test_a_refused_save_writes_nothing(web, path, body):
    before = files(web.root)
    status, error = web.ask("POST", path, body)
    assert status == 400 and "Error" not in error and files(web.root) == before, (status, error)


def test_a_whole_emoji_is_fine(web):
    assert web.ask("POST", "/api/profile", {"profile": {"basics": {"city": "Toronto \U0001F600"}}})[0] == 200
    assert web.ask("GET", "/api/profile")[0] == 200
