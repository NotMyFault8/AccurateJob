"""一篇样本学写作习惯 → 按习惯扩写的离线验收测试。

样本是虚构的（Sam Example 的课程论文），格式模仿真实的课程作业：
抬头、题号、引用别人的原话、括号页码、参考文献。全部离线，模型用假实现。
"""
from unittest.mock import Mock

import pytest

from accuratejob.config import PersonalData, Settings
from accuratejob.models import Job


SAMPLE = """Sam Example
Prof. Rivera
URB101
April 2, 2026
Final Paper
Question 1:
The 2019 city report calls the new branch libraries "a living room for every neighbourhood" (City Report, 12). According to this, we can see that the library is presented as a social project, not only a building. However, it's not the whole story. The report also admits that most new branches opened in wealthier areas (14). Therefore, in this case, it's about access rather than architecture. This is the main point.

At the same time, the report doesn't say the old system failed. It says the city's budget was planned around cars, so libraries were built near highways instead of bus stops. This shows how a funding rule can shape daily life. Visitors will mostly notice the opening photos. They won't see the bus transfers that people's trips required. Even so, the report remains useful because it records where each library branch was built.

Question 2:
From another perspective, Dana Lee argues that "public space is never neutral" (Lee, 40). This connects to the library case. A library is open to everyone in theory. However, the walk from the station decides who really comes. Therefore, we can understand that access is a design choice, not a natural result. It's simple but important.

Works Cited
City of Example. Branch Library Report. 2019.
Lee, Dana. Streets and Rooms. Example Press, 2021.
"""

# 同样的习惯，换了话题
SIMILAR = ("The team report says delivery times went down. However, it's not the whole story. Most of the gain came "
           "from two warehouses near the highway. Therefore, in this case, it's about location rather than effort. "
           "This is the main point. At the same time, the report doesn't explain why the other sites stayed slow. "
           "Even so, it remains useful because it records each site's numbers.")
# 典型 AI 求职信腔
GENERIC = ("I am thrilled to apply for this exciting opportunity; my robust background in data-driven decision-making "
           "uniquely positions me to deliver transformative, scalable solutions — leveraging cutting-edge analytics to "
           "empower cross-functional stakeholders. Furthermore, my multifaceted experience spearheading innovative "
           "initiatives demonstrates an unwavering commitment to excellence. Moreover, I am confident that my holistic "
           "approach will seamlessly align with your organization's dynamic, fast-paced environment.")

BULLETS = ["Wrote Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports.",
           "Presented churn findings to the product team."]


# ---------------------------------------------------------------- V1 样本清洗
def test_prepare_sample_keeps_only_the_writers_own_sentences():
    from accuratejob.tailoring.voice import prepare_sample
    r = prepare_sample(SAMPLE)
    t = r["text"]
    for gone in ["Sam Example", "URB101", "April 2, 2026", "Question 1:", "Works Cited", "Example Press",
                 "living room for every neighbourhood", "public space is never neutral",      # 别人的原话
                 "(City Report, 12)", "(14)", "(Lee, 40)"]:                                     # 引文页码
        assert gone not in t, gone
    assert "Therefore, in this case, it's about access rather than architecture." in t
    assert "Even so, the report remains useful because it records where each library branch was built." in t
    assert r["removed"]["quotes"] == 2 and r["removed"]["citations"] == 3
    assert r["removed"]["references"] is True and r["removed"]["header"] >= 4


# ---------------------------------------------------------------- V2 学习习惯
def test_learn_habits_separates_style_from_topic():
    from accuratejob.tailoring.voice import learn_habits, prepare_sample
    h = learn_habits(prepare_sample(SAMPLE)["text"])
    assert {"however", "therefore", "at the same time", "even so"} <= set(h["markers"])
    assert h["rhythm"]["short_share"] > 0.1                        # 有不少 ≤8 词的短判断句
    assert h["contractions"]["count"] == 5                         # it's ×3、doesn't、won't；city's / people's 是所有格
    assert {"library", "libraries"} & set(h["topic_terms"])
    assert "however" not in h["topic_terms"] and "the" not in h["topic_terms"]
    topic = set(h["topic_terms"])
    assert all(not topic & set(p.split()) for p in h["signature_phrases"])   # 签名短语里没有话题词
    assert "first_person" in h["cannot_learn"]                     # 这篇没有 I，学不到怎么写自己


def test_contraction_rate_ignores_possessives():
    from accuratejob.checks.style_metrics import features
    assert features("The city's budget and people's trips. It's late.")["contraction_rate"] == pytest.approx(100 / 8, 0.01)


def test_habit_card_and_exemplars_carry_habits_not_content():
    from accuratejob.tailoring.voice import habit_card, learn_habits, prepare_sample, select_exemplars
    clean = prepare_sample(SAMPLE)["text"]
    h = learn_habits(clean)
    card = habit_card(h)
    assert "However" in card and "Therefore" in card
    assert "library" in card.lower()                               # 出现在“不要照搬的话题词”里
    assert "living room" not in card
    ex = select_exemplars(clean, k=2)
    assert len(ex) == 2 and all(p in clean for p in ex)


# ---------------------------------------------------------------- V3 核验：像不像本人、有没有串题
def test_voice_score_prefers_the_writers_habits():
    from accuratejob.tailoring.voice import prepare_sample, voice_distance
    samples = [prepare_sample(SAMPLE)["text"]]
    near, far = voice_distance(SIMILAR, samples), voice_distance(GENERIC, samples)
    assert 0 <= far["score"] < near["score"] <= 1
    assert near["closer_to_writer"] is True and far["closer_to_writer"] is False


def test_topic_leaks_flag_sample_words_not_in_posting():
    from accuratejob.tailoring.voice import learn_habits, prepare_sample, topic_leaks
    h = learn_habits(prepare_sample(SAMPLE)["text"])
    text = "At the same time, the library branch work showed me why access matters."
    assert "library" in topic_leaks(text, h, allowed="SQL dashboards for product teams")
    assert topic_leaks(text, h, allowed="library branch access") == []


# ---------------------------------------------------------------- V4 按习惯扩写
DRAFT = "I like data work because the numbers have to match what people see. At Northwind I wrote SQL for weekly KPI reports."
REWRITES_DRAFT = ("I enjoy data work because numbers must match what people see. At Northwind I wrote SQL for weekly KPI "
                  "reports. However, trust matters.")
GOOD_BUT_ONE_INVENTION = (DRAFT + " However, a report is only useful when people trust it. I presented churn findings to "
                          "the product team. I also built a forecasting model in R. Therefore, the checking step matters "
                          "as much as the query.")


def llm_returning(*texts):
    llm = Mock()
    llm.writing_tier = "local"
    llm.complete.side_effect = [(t, "fake") for t in texts]
    llm.complete_json.return_value = None
    return llm


def habits():
    from accuratejob.tailoring.voice import learn_habits, prepare_sample
    return learn_habits(prepare_sample(SAMPLE)["text"])


def test_expand_keeps_every_original_sentence_and_drops_inventions():
    from accuratejob.tailoring.voice import expand_text, prepare_sample, select_exemplars
    llm = llm_returning(REWRITES_DRAFT, GOOD_BUT_ONE_INVENTION)
    out = expand_text(DRAFT, facts=BULLETS, llm=llm, habits=habits(),
                      exemplars=select_exemplars(prepare_sample(SAMPLE)["text"], k=2), target=(40, 120), n=2)
    assert llm.complete.call_count == 2
    assert out.text.startswith(DRAFT)                              # 原句一字不改、顺序不变
    assert "I presented churn findings to the product team." in out.text
    assert "forecasting model in R" not in out.text
    assert any("已删除无出处的句子" in p and "forecasting model in R" in p for p in out.check.problems)
    assert out.model == "fake" and out.needs_review is True and "voice_score" in out.check.metrics
    system = llm.complete.call_args.args[1]
    assert "However" in system and "living room" not in system   # 带了习惯卡，没带别人的原话


def test_expand_falls_back_to_draft_when_every_candidate_rewrites_it():
    from accuratejob.tailoring.voice import expand_text
    out = expand_text(DRAFT, facts=BULLETS, llm=llm_returning(REWRITES_DRAFT, REWRITES_DRAFT), habits=habits(),
                      target=(40, 120), n=2)
    assert out.text == DRAFT and out.model == "none"
    assert any("改动了你的原句" in p for p in out.check.problems)


# ---------------------------------------------------------------- V5 接入：风格档案、求职信
def test_style_profile_records_habits_from_pdf_like_sample(tmp_path):
    from accuratejob.tailoring.style import build_style_profile
    (tmp_path / "data" / "writing_samples").mkdir(parents=True)
    (tmp_path / "data" / "writing_samples" / "paper.md").write_text(SAMPLE)
    s = Settings({"paths": {"data_dir": "data", "output_dir": "output"}}, root=tmp_path)
    llm = Mock()
    llm.complete.return_value = ("", "none")
    prof = build_style_profile(s, PersonalData(), llm)
    assert "however" in prof["habits"]["markers"]
    assert not {"library", "libraries"} & {w for p in prof["signature_phrases"] for w in p.split()}
    assert prof["stats"]["contraction_rate"] == round(100 * 5 / 183, 2)  # 5 个缩写，正文 183 词


def test_writing_sample_upload_accepts_pdf_text_and_reports_cleaning(tmp_path, monkeypatch):
    from accuratejob.ui.api import App
    import accuratejob.resume_parse as rp
    monkeypatch.setattr(rp, "extract_text", lambda data, filename, **kw: SAMPLE)
    app = App(tmp_path, probe_ollama=False)
    r = app.upload_writing(b"%PDF-1.4 fake", "final paper.pdf")
    saved = (tmp_path / "data" / "writing_samples" / r["saved"]).read_text()
    assert r["saved"].endswith(".md") and "Works Cited" not in saved and "living room" not in saved
    assert r["removed"]["quotes"] == 2 and "first_person" in r["cannot_learn"]


def test_facts_letter_uses_habits_and_users_own_opening(tmp_path):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    opening = "I studied physics first, so I tend to check a number before I trust a chart."
    pd = PersonalData(profile={"basics": {"first_name": "Sam", "last_name": "Example"}, "skills": ["SQL", "Snowflake"],
                               "experience": [{"title": "Data Analyst Intern", "company": "Northwind",
                                               "bullets": list(BULLETS)}]},
                      style={"habits": habits()})
    body = ("Dear Hiring Team,\n\nI’m applying for the Data Analyst role at Acme. At Northwind I wrote Snowflake SQL to "
            "join 800K+ sensor readings with weather tables for weekly KPI reports. However, a report only helps when "
            "people trust it.\n\nBest regards,\nSam Example")
    llm = Mock()
    llm.writing_tier = "local"
    llm.complete.return_value = (body, "fake")
    llm.complete_json.side_effect = lambda task, *a, **k: {"unsupported": []} if task == "fact_check" else None

    class Emb:
        backend = "mock"

        def similarity(self, q, d):
            return [[0.5] * len(d) for _ in q]
    bank = AnswerBank([{"id": "o1", "approved": True, "question": "How do you open a cover letter?",
                        "question_type": "letter_opening", "answer": opening, "story_ids": []}], [], Emb())
    job = Job("j1", "Data Analyst", "Acme", "Toronto, ON", "https://example.org/jobs/1",
              "You will build weekly KPI reports with SQL and present findings to product teams.")
    s = Settings({"paths": {"output_dir": str(tmp_path)}}, root=tmp_path)
    letter = cover_letter_from_facts(job, s, pd, llm, bank, highlights=["Data Analyst Intern at Northwind"], hook="weekly KPI reports")
    assert opening in letter.text                                  # 本人写的开头原样放进去
    assert not any(opening in p for p in letter.check.problems if "已删除" in p)
    assert "However" in llm.complete.call_args.args[1]   # 提示词里带习惯卡
    assert "voice_score" in letter.check.metrics


# ---------------------------------------------------------------- 实测后补充：习惯不能用成公式
# 实测：给了习惯卡，模型每段都写 “This means… This shows… However… Therefore…”，连接词密度是本人的 1.5–2 倍
FORMULAIC = ("The report says delivery times went down. This means the team improved. This shows the process works. "
             "However, some sites were slow. Therefore, the process matters. This means effort pays off. "
             "This shows planning helps. However, data was late. Therefore, checks matter.")


def test_overused_habits_are_penalized_and_reported():
    from accuratejob.tailoring.voice import prepare_sample, style_problems, voice_distance
    samples = [prepare_sample(SAMPLE)["text"]]
    near, formula = voice_distance(SIMILAR, samples), voice_distance(FORMULAIC, samples)
    assert formula["feature_gap"]["marker_rate"] > near["feature_gap"]["marker_rate"]
    assert formula["score"] < near["score"]
    problems = style_problems(FORMULAIC, habits())
    assert any("句首重复" in p and "This means" in p for p in problems)
    assert any("连接词" in p for p in problems)
    assert not style_problems(SIMILAR, habits())


def test_local_only_and_truncated_output_is_rejected(tmp_path):
    from accuratejob.llm import LLMRouter
    from accuratejob.ollama_api import OllamaError
    settings = Settings({"llm": {"local": {"backend": "ollama", "host": "http://example.org"}}}, root=tmp_path)
    router = LLMRouter(settings)
    router.cloud = Mock()
    router.local.api.request = Mock()
    for task in ("style_describe", "voice_letter", "voice_expand"):
        assert router.complete(task, "style", "text") == (None, "none")
    router.cloud.complete.assert_not_called()
    router.local.api.request.assert_not_called()
    settings.raw["llm"]["local"]["host"] = "http://127.0.0.1:11434"
    router = LLMRouter(settings)
    router.local._ok = True
    router.local.api.request = Mock(return_value={"done": True, "done_reason": "length",
                                                  "message": {"content": "Partial text"}})
    router.require_local = True
    with pytest.raises(OllamaError, match="incomplete"):
        router.complete("voice_letter", "style", "text")
    assert router.local.api.request.call_args.args[1]["options"]["num_predict"] == 768


def test_writing_upload_guards_and_backup(tmp_path):
    from accuratejob.ui.api import App, ApiError
    with pytest.raises(ApiError):
        App(tmp_path, workspace="demo", probe_ollama=False).upload_writing(SAMPLE.encode(), "paper.md")
    app = App(tmp_path, probe_ollama=False)
    for name in ("readme.txt", "test.html"):
        with pytest.raises(ApiError):
            app.upload_writing(SAMPLE.encode(), name)
    for _ in range(2):
        app.upload_writing(SAMPLE.encode(), "../paper.txt")
    folder = tmp_path / "data/writing_samples"
    assert len(list((folder / ".backups").glob("paper.*.md"))) == 1
    (folder / "redirect.md").symlink_to(tmp_path / "outside.md")
    with pytest.raises(ApiError):
        app.upload_writing(SAMPLE.encode(), "redirect.md")


def test_expansion_removes_topic_and_unsupported_outcome():
    from accuratejob.tailoring.voice import expand_text
    text = DRAFT + " The libraries are open. This reduced operating costs by 35%. Quality matters."
    out = expand_text(DRAFT, facts=BULLETS, llm=llm_returning(text), habits=habits(), n=1)
    assert out.text == DRAFT + " Quality matters."
    assert any("混入" in p for p in out.check.problems)
    assert any("空泛句" in p for p in out.check.problems)
    assert any("35%" in p for p in out.check.problems)


def test_experiment_aggregates_only(tmp_path, monkeypatch):
    import json
    from accuratejob import voice_experiment as exp
    data = tmp_path / "data/writing_samples"
    data.mkdir(parents=True)
    (data / "sample.md").write_text(SAMPLE)
    pd = PersonalData(profile={"experience": [{"title": "Analyst", "company": "Northwind", "bullets": BULLETS}]})
    monkeypatch.setattr(exp, "load_personal", lambda settings: pd)
    model = llm_returning(*([DRAFT] * 3))
    monkeypatch.setattr(exp, "LLMRouter", lambda settings, require_local: model)
    for day in ("1", "2"):
        p = tmp_path / "output/queue" / day / "job"
        p.mkdir(parents=True)
        (p / "package.json").write_text(json.dumps(dict(
            job=dict(id="job", company="Acme", title="Analyst", description="SQL"),
            cover_letter=dict(base_answer_id="facts"))))
    dest = exp.run_voice(Settings({}, root=tmp_path))
    results = json.loads((dest / "results.json").read_text())
    assert results["jobs"] == 1 and set(results["groups"]) == {"A", "B", "C"}
    assert model.complete.call_count == 3
    for file in dest.iterdir():
        assert "Northwind" not in file.read_text() and "libraries" not in file.read_text()


def test_pdf_double_apostrophes_do_not_swallow_authors_paragraphs():
    from accuratejob.tailoring.voice import prepare_sample
    sample = ("The first writer noted ''a very old idea'' (Smith, 20–21). "
              "It's important to keep the author's own words between quotes. "
              "A second source says ''one more idea'' (Brown, 3, 18).")
    clean = prepare_sample(sample)
    assert clean["removed"]["quotes"] == 2 and clean["removed"]["citations"] == 2
    assert "It's important to keep the author's own words between quotes." in clean["text"]
    assert prepare_sample(clean["text"])["text"] == clean["text"]


def test_style_and_expand_commands(tmp_path, monkeypatch, capsys):
    from accuratejob import cli, llm
    from accuratejob.config import load_personal
    settings = Settings({}, root=tmp_path)
    monkeypatch.setattr(cli, "load_settings", lambda path: settings)
    paper = tmp_path / "paper.txt"
    paper.write_text(SAMPLE)
    cli.main(["style", "add", str(paper)])
    cli.main(["style", "build", "--offline"])
    cli.main(["style", "show"])
    assert "However" in capsys.readouterr().out
    assert load_personal(settings).style["habits"]["cannot_learn"]
    draft = tmp_path / "draft.txt"
    draft.write_text(DRAFT)
    monkeypatch.setattr(llm, "LLMRouter", lambda settings, require_local: llm_returning(DRAFT, DRAFT))
    cli.main(["expand", "--file", str(draft), "--target", "20-50"])
    result, = (settings.output_dir / "expanded").glob("*.txt")
    assert result.read_text() == DRAFT
    with pytest.raises(SystemExit):
        cli.main(["expand", "--file", str(draft), "--target", "70-40"])


def test_open_question_expands_only_approved_original(tmp_path):
    from accuratejob.tailoring import AnswerBank, Rewriter
    pd = PersonalData(profile={"experience": [{"company": "Northwind", "title": "Analyst", "bullets": BULLETS}]},
                      style={"habits": habits()})
    opening = dict(id="o1", question="Opening", answer="Never insert this line.", question_type="letter_opening",
                   approved=True)
    answer = dict(id="a1", question="Why this work?", answer=DRAFT, question_type="why_role", approved=True)
    emb = Mock()
    emb.similarity.side_effect = lambda queries, docs: [[0.5] * len(docs)]
    bank = AnswerBank([opening, answer], [], emb)
    llm = llm_returning(GOOD_BUT_ONE_INVENTION, REWRITES_DRAFT)
    job = Job("demo", "Analyst", "Example", "", "", "Report churn to the product team.")
    rw = Rewriter(Settings({}, root=tmp_path), pd, llm, bank)
    result = rw.tailor("Why this work?", "why_role", job, "")
    assert result.text.startswith(DRAFT) and "forecasting model" not in result.text
    assert result.needs_review and result.source_ids == ["a1"] and result.base_answer_id == "a1"
    assert "voice_score" in result.check.metrics
    assert opening["answer"] not in str(llm.complete.call_args_list)


def test_topic_words_exclude_generic_verbs():
    from accuratejob.tailoring.voice import learn_habits
    h = learn_habits("We need samples. We need records. We make records. We make samples.")
    assert not {"need", "make"} & set(h["topic_terms"])
    assert {"samples", "records"} <= set(h["topic_terms"])


def test_structured_letter_anchors_and_approved_opening(tmp_path):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    from accuratejob.report import _check_line
    opening = dict(id="opening", question="Opening", question_type="letter_opening", approved=True,
                   answer="I check the numbers before I draw a conclusion.")
    profile = {"basics": {"first_name": "Sam", "last_name": "Example"}, "experience": [
        {"title": "Analyst", "company": "Northwind", "bullets": BULLETS}]}
    pd = PersonalData(profile=profile, style={"habits": habits()})
    emb = Mock()
    emb.similarity.side_effect = lambda queries, docs: [[0.4] * len(docs)]
    bank = AnswerBank([opening], [], emb)
    llm = llm_returning("Weekly checks keep reports consistent.\n\nHow can we verify 120 reports?",
                        "I led the Acme product team.\n\nHow can we verify 120 reports?")
    job = Job("j", "Analyst", "Acme", "", "", "Weekly reports and churn findings.")
    settings = Settings({"routing": {"focus_letter_words": [25, 150]}}, root=tmp_path)
    result = cover_letter_from_facts(job, settings, pd, llm, bank, [], hook="weekly reports")
    assert result.text.count(opening["answer"]) == 1
    assert result.text.index("applying") < result.text.index(opening["answer"]) < result.text.index("I wrote")
    assert "I presented" in result.text and "I led" not in result.text
    assert result.text.endswith("Best regards,\nSam Example")
    assert "贴近你的写法" in _check_line(result)
    assert all(call.args[0] == "voice_letter" for call in llm.complete.call_args_list)


# ---------------------------------------------------------------- 第二轮验收（2026-12-17，真实样本实测后）
# 实测：真实论文的话题词里混进了 they / she / themselves / itself 和 role。
# role 几乎每封信都要用（I’m applying for the … role），被当成“样本话题词”报泄漏。
PRONOUN_HEAVY = (SAMPLE + "\nThey said the role of the library changed. She argued they saw it themselves. "
                 "They knew the role itself was public. She wrote that they trusted the role.\n")
POSTINGS = ["We are hiring a Data Analyst. In this role you will build dashboards and work with stakeholders.",
            "The role reports to the analytics manager and supports weekly KPI reviews.",
            "This role partners with product teams to define metrics."]


def test_topic_terms_exclude_pronouns_and_job_posting_words():
    from accuratejob.tailoring.voice import learn_habits, prepare_sample, topic_leaks
    h = learn_habits(prepare_sample(PRONOUN_HEAVY)["text"], background=POSTINGS)
    topics = set(h["topic_terms"])
    assert not topics & {"they", "she", "themselves", "itself", "it", "he", "them", "her", "his", "their"}
    assert "role" not in topics                                  # 招聘文本里常见，不是样本独有话题
    assert {"library", "libraries"} & topics                     # 真正的话题仍然在
    assert topic_leaks("I’m applying for the Data Analyst role at Acme.", h, allowed="") == []


# ---------------------------------------------------------------- 第三轮验收（2026-12-17，4 个真实职位读信后）
# 实测三封信 100% 有出处、151–183 词，但读起来是机器拼的：
# 1) 代码插入的第一人称 bullet 后，模型又用无主语碎片复述一遍（“I wrote … Wrote …”）；
# 2) 解释句变成对招聘方下指令（“Review the data sources… Check that…”）；
# 3) 被动句 / 名词主语编出成果（“… was reduced through automation”），没有 I，溯源没当成陈述；
# 4) 代码插入的资料原句仍被模型核查报“无依据”；5) “Acme Inc..” 双句点。
COMMENTARY = ("Wrote Snowflake SQL to join 800K+ sensor readings with weather tables. Review the data sources for "
              "consistency before analysis. Weekly report preparation was reduced through automation.\n\n"
              "Presented churn findings to the product team. Check that every chart uses the same definitions. "
              "How does the team decide which churn signals to act on?")


def structured_letter(tmp_path, commentary, fact_check):
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    profile = {"basics": {"first_name": "Sam", "last_name": "Example"}, "experience": [
        {"title": "Analyst", "company": "Northwind", "bullets": BULLETS}]}
    pd = PersonalData(profile=profile, style={"habits": habits()})
    emb = Mock()
    emb.similarity.side_effect = lambda queries, docs: [[0.4] * len(docs)]
    llm = llm_returning(commentary, commentary)
    llm.complete_json.side_effect = lambda task, *a, **k: fact_check if task == "fact_check" else None
    job = Job("j", "Analyst", "Acme Inc.", "", "", "Weekly KPI reports and churn findings for product teams.")
    settings = Settings({"routing": {"focus_letter_words": [20, 200]}}, root=tmp_path)
    return cover_letter_from_facts(job, settings, pd, llm, AnswerBank([], [], emb), [], hook="weekly KPI reports")


def test_assembled_letter_reads_like_a_letter(tmp_path):
    anchor = "I wrote Snowflake SQL to join 800K+ sensor readings with weather tables for weekly KPI reports."
    out = structured_letter(tmp_path, COMMENTARY, {"unsupported": [anchor]})
    t = out.text
    assert t.count("Snowflake SQL") == 1 and t.count("hurn findings to the product team") == 1   # W2 不复述
    assert "Review the data sources" not in t and "Check that every chart" not in t              # W3 不下指令
    assert any("指令" in p and "Review the data sources" in p for p in out.check.problems)
    assert "reduced through automation" not in t                                                 # W4 被动编造
    assert any("已删除无出处的句子" in p and "reduced through automation" in p for p in out.check.problems)
    assert "How does the team decide which churn signals to act on?" in t                        # 提问保留
    assert "Acme Inc.." not in t and "at Acme Inc." in t                                          # W5 双句点
    assert not any(("无依据" in p) and "Snowflake" in p for p in out.check.problems)              # 代码插入的原句不再交给模型核查


def test_passive_or_noun_subject_outcomes_are_claims():
    from accuratejob.checks.grounding import ground_sentences
    rows = ground_sentences("Weekly report preparation was reduced through automation. "
                            "Dashboard updates improved stakeholder access to real-time insights. "
                            "Clean data reduces errors in weekly reports.", BULLETS)
    assert [r["kind"] for r in rows[:2]] == ["claim", "claim"] and not rows[0]["supported"] and not rows[1]["supported"]
    assert rows[2]["kind"] != "claim"                     # 现在时的一般道理不是个人陈述


def test_plan_sentences_are_allowed_but_cannot_smuggle_experience():
    """W3：“我会先看什么”是信里本人的声音；但不能带出资料里没有的工具、数字或过去经历。"""
    from accuratejob.checks.grounding import ground_sentences
    cases = {"I would first look at how the weekly KPI reports define an active user.": ("plan", True),
             "I’m curious how the team handles late data.": ("plan", True),
             "I’d start with the weather tables in Tableau.": ("plan", False),       # 资料里没有 Tableau
             "I would rebuild the 40 reports in a week.": ("plan", False),             # 资料里没有 40
             "I would again lead the reporting work.": ("claim", False),               # again = 过去经历
             "I would use my experience leading teams.": ("claim", False)}
    for sentence, (kind, ok) in cases.items():
        row, = ground_sentences(sentence, BULLETS)
        assert (row["kind"], row["supported"]) == (kind, ok), sentence


def test_expand_drops_commands_and_restatements():
    from accuratejob.tailoring.voice import expand_text
    draft = "I presented churn findings to the product team."
    added = (draft + " Review every chart before the meeting. Presented churn findings to the product team. "
             "Churn findings are only useful when the team can act on them.")
    out = expand_text(draft, facts=BULLETS, llm=llm_returning(added), habits=habits(), target=(5, 60), n=1)
    assert out.text == draft + " Churn findings are only useful when the team can act on them."
    assert any("指令" in p for p in out.check.problems) and any("复述" in p for p in out.check.problems)


# ---------------------------------------------------------------- 第四轮（2026-12-17，第三轮实测读信后）
# 1) 没有 I 的句子把简历里的工具/领域说成岗位要求（JD 里没有）；2) 空话；3) AI 式 This 开头；
# 4) 每段同一个模板开头（The task involves…）。
COMMENTARY4 = ("I would first look at how weekly KPI reports are defined, because every later chart depends on it. "
               "The task requires joining sensor readings in Snowflake. "
               "Therefore, ensuring data quality is key to driving business strategy. "
               "This ensures the numbers stay consistent.\n\n"
               "I’m curious how the product team uses churn findings today. "
               "Acme reviews KPI reports with product teams every week. "
               "This means each review starts from the same definitions. This implies the definitions matter. "
               "How does the team decide which churn signals to act on?")


def test_letter_keeps_job_talk_and_drops_projection_filler_and_this_openers(tmp_path):
    out = structured_letter(tmp_path, COMMENTARY4, {"unsupported": []})
    t, problems = out.text, out.check.problems
    for kept in ("I would first look at how weekly KPI reports are defined",
                 "I’m curious how the product team uses churn findings today.",
                 "Acme reviews KPI reports with product teams every week.",
                 "This means each review starts from the same definitions.",        # 本人也偶尔用，留一句
                 "How does the team decide which churn signals to act on?"):
        assert kept in t, kept
    assert "Snowflake" not in t.split("\n\n", 2)[2].split(".", 1)[1]                 # 锚句之外不再出现
    assert any("岗位要求" in p and "joining sensor readings in Snowflake" in p for p in problems)
    assert "key to driving business strategy" not in t and any("空话" in p for p in problems)
    assert "This ensures" not in t and "This implies" not in t
    assert any("This 开头" in p for p in problems)


def test_projection_rule_ignores_terms_the_job_itself_uses():
    from accuratejob.tailoring.letters import projects
    job = "Analyst at Acme. Weekly KPI reports in Snowflake and churn findings for product teams."
    assert projects("The work depends on clean Snowflake tables for weekly KPI reports.", BULLETS, job, ["snowflake"]) == ""
    assert "岗位要求" in projects("The task requires joining sensor readings in weather tables.", BULLETS, job, [])


# 第四轮实测补充：提示词标签泄漏、把 JD 念回给招聘方、问团队“你自己做过的事”。
COMMENTARY4B = ("I would first look at how weekly KPI reports are defined. The job line asks for weekly KPI reports. "
                "The role requires someone who can support product teams.\n\n"
                "I’m curious how the churn findings helped the product team. "
                "Acme shares churn findings with product teams every week. "
                "How did the churn findings change the product team’s plans?")


def test_letter_drops_prompt_labels_posting_echo_and_questions_about_own_past(tmp_path):
    out = structured_letter(tmp_path, COMMENTARY4B, {"unsupported": []})
    t, problems = out.text, out.check.problems
    assert "job line" not in t.lower() and any("标签" in p for p in problems)
    assert "The role requires" not in t and any("招聘启事" in p for p in problems)
    assert "helped the product team" not in t                     # 打算句里讲过去 = 经历陈述，要溯源
    assert "How did the churn findings" not in t and any("你自己的经历" in p for p in problems)
    assert "Acme shares churn findings with product teams every week." in t
    assert "I would first look at how weekly KPI reports are defined." in t


def test_one_block_of_commentary_is_split_between_both_facts():
    from accuratejob.tailoring.letters import assemble_body
    anchors = ["I wrote SQL for weekly reports.", "I presented churn findings."]
    body = assemble_body(anchors, "I would start with the report definitions. Acme reviews reports weekly. "
                                  "I’m curious how churn is defined. How does the team act on churn?")
    first, second = body.split("\n\n")
    assert first.startswith(anchors[0]) and second.startswith(anchors[1])
    assert second.endswith("How does the team act on churn?")


def test_expand_keeps_paragraph_breaks_of_the_draft():
    from accuratejob.tailoring.voice import expand_text
    draft = "I presented churn findings to the product team.\n\nI wrote Snowflake SQL for weekly KPI reports."
    merged = ("I presented churn findings to the product team. Churn findings are only useful when a team can act "
              "on them. I wrote Snowflake SQL for weekly KPI reports. Weekly reports are useful when definitions stay fixed.")
    out = expand_text(draft, facts=BULLETS, llm=llm_returning(merged), habits=habits(), target=(5, 80), n=1)
    assert "\n\nI wrote Snowflake SQL for weekly KPI reports." in out.text


def test_speculation_about_the_posting_is_dropped():
    from accuratejob.tailoring.voice import tone_problem
    for s in ("The focus on innovation suggests a need for clear solutions.",
              "The emphasis on AI solutions implies a need for innovation.",
              "The mention of digital products shows the scale of the work.",
              "The posting mentions SQL and Power BI.",
              "The job mentions using SQL, Python/R, Excel, and Power BI, which are all important for data analysis.",
              "The team’s focus on innovation suggests working on faster pipelines."):
        assert tone_problem(s, False), s
    assert tone_problem("Acme reviews reports with product teams every week.", False) == ""


def test_posting_guesses_are_caught_behind_a_transition():
    from accuratejob.tailoring.voice import tone_problem
    assert tone_problem("However, the emphasis on operational performance suggests a need for scalable solutions.", False)
    assert tone_problem("Although the role emphasizes data-driven decisions, the team may face challenges.", False)
    assert tone_problem("However, Acme reviews reports every week.", False) == ""


def test_short_letter_is_not_expanded(tmp_path):
    """本人要求：求职信 110–130 词，太短也不为凑字数扩写，只在报告里提示。"""
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    profile = {"basics": {"first_name": "Sam", "last_name": "Example"}, "experience": [
        {"title": "Analyst", "company": "Northwind", "bullets": BULLETS}]}
    pd = PersonalData(profile=profile, style={"habits": habits()})
    emb = Mock()
    emb.similarity.side_effect = lambda queries, docs: [[0.4] * len(docs)]
    short = "I would start with the KPI report definitions.\n\nHow does the team decide which churn signals to act on?"
    llm = llm_returning(short, short, "SHOULD NOT BE USED")
    job = Job("j", "Analyst", "Acme", "", "", "Weekly KPI reports and churn findings for product teams.")
    out = cover_letter_from_facts(job, Settings({}, root=tmp_path), pd, llm, AnswerBank([], [], emb), [], hook="KPI")
    assert [c.args[0] for c in llm.complete.call_args_list] == ["voice_letter", "voice_letter"]
    assert "I would start with the KPI report definitions." in out.text
    assert any("110–130" in p for p in out.check.problems)


LONG = ("I would start with how weekly KPI reports are defined, because every later chart depends on those definitions. "
        "Acme reviews KPI reports with product teams every week, and each review compares the same metrics over time. "
        "How are KPI definitions agreed today?\n\n"
        "I am curious how the product team turns churn findings into roadmap decisions each quarter. "
        "The interest in product analytics suggests a need for faster churn reporting. "
        "Acme shares churn findings with product teams every week, so the timing of each report shapes what gets discussed. "
        "Product teams at Acme usually decide which churn signals deserve follow-up within a few days of each review. "
        "How does the team decide which churn signals to act on?")


def test_long_letter_is_trimmed_by_code_with_one_question(tmp_path):
    """改短：超长时由代码删模型写的句子（从后往前），资料原句不删；只留最后一个提问；猜测启事的句子删除。"""
    from accuratejob.tailoring import AnswerBank, cover_letter_from_facts
    from accuratejob.checks.style_metrics import words
    profile = {"basics": {"first_name": "Sam", "last_name": "Example"}, "experience": [
        {"title": "Analyst", "company": "Northwind", "bullets": BULLETS}]}
    pd = PersonalData(profile=profile, style={"habits": habits()})
    emb = Mock()
    emb.similarity.side_effect = lambda queries, docs: [[0.4] * len(docs)]
    job = Job("j", "Analyst", "Acme", "", "", "Weekly KPI reports and churn findings for product teams.")
    out = cover_letter_from_facts(job, Settings({}, root=tmp_path), pd, llm_returning(LONG, LONG),
                                  AnswerBank([], [], emb), [], hook="KPI")
    t = out.text
    assert len(words(t)) <= 130
    assert t.count("?") == 1 and t.rstrip().split("\n\nBest regards")[0].endswith("act on?")
    assert "I wrote Snowflake SQL" in t and "I presented churn findings" in t
    assert "suggests" not in t
    assert "I would start with how weekly KPI reports are defined" in t
    assert any("字数" in p for p in out.check.problems)


def test_third_person_narration_and_abstract_evaluations_are_dropped():
    """模型当旁白（The candidate's experience…）或空评价（The use of X highlights the need for Y）都删掉；
    你自己的第一人称句和打算句不受影响。"""
    from accuratejob.tailoring.voice import tone_problem
    bad = ["The candidate’s experience with Excel and SQL shows a strong foundation in data handling.",
           "The applicant brings hands-on SQL work.",
           "Their background in reporting fits the team.",
           "The use of SQL and Excel highlights the need for automation in data processes.",
           "Reconciliation work underscores the importance of clean data."]
    for s in bad:
        assert tone_problem(s, False), s
    assert "第三人称" in tone_problem(bad[0], False)
    good = ["I used SQL to reconcile study data before each review.",
            "I would start by learning how the team tracks purchase orders today.",
            "How does the team handle reconciliation at month end?"]
    for s in good:
        assert not tone_problem(s, False), s
