"""AJ-208, P0-5: two true lines about the same job don't add up to a third. Checked with a model that agrees with everything, down to the files you send."""
import io

import pytest
from test_export import docx_text
from test_invented_experience import JOB, OWN, PROFILE, TRUE, answer, letter

from accuratejob.checks.grounding import actions, ground_sentences
from accuratejob.export import export
from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
from accuratejob.report import write_package

SOURCE = "I presented churn findings to the product team."


def delivered(tmp_path, out):
    """The text of the letter in the Markdown, Word and PDF files."""
    pypdf = pytest.importorskip("pypdf")
    folder = write_package(ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), cover_letter=out), tmp_path / "out")
    word, pdf = (export(folder, PROFILE, "cover_letter", kind)["path"] for kind in ("docx", "pdf"))
    read = "\n".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(pdf.read_bytes())).pages)
    return [" ".join(t.split()).replace("’", "'") for t in ((folder / "cover_letter.md").read_text(encoding="utf-8"), "\n".join(docx_text(word)), read)]


@pytest.mark.parametrize("sentence", [
    "I presented the weather data to the product team.", "I wrote weekly reports for the product team.",           # the two of the review
    "I presented weekly KPI reports to the product team.", "I presented sensor readings to the product team.", "I joined churn findings with weather tables.",
    "I wrote churn findings for weekly KPI reports.", "I wrote SQL for the product team.", "I presented it to the product team.",
    "I wrote Snowflake SQL and presented it to the product team.",
])
def test_a_sentence_put_together_from_two_lines_reaches_no_file(tmp_path, sentence):
    out = letter(tmp_path, sentence)
    assert sentence not in out.text and TRUE in out.text
    for text in delivered(tmp_path, out):
        assert sentence.rstrip(".") not in text and TRUE.rstrip(".") in text


@pytest.mark.parametrize("sentence", [
    SOURCE, "At Northwind I presented churn findings to the product team.", "I joined sensor readings with weather tables.",
    "I wrote Snowflake SQL to join sensor readings, and I presented churn findings to the product team.",
    "I wrote Snowflake SQL for weekly KPI reports and presented churn findings to the product team.",
])
def test_a_true_sentence_reaches_every_file(tmp_path, sentence):
    out = letter(tmp_path, sentence)
    assert sentence in out.text
    assert all(sentence.rstrip(".") in text for text in delivered(tmp_path, out))


@pytest.mark.parametrize("was,now", [("Then I presented the churn findings", "Then I presented the joins"), ("Then I presented the churn findings", "Then I presented the sensor readings"),
                                     ("I checked the joins by hand first", "I checked the churn findings by hand first")])
def test_an_answer_with_swapped_objects_becomes_your_own_text(tmp_path, was, now):
    assert was in OWN and answer(tmp_path, OWN.replace(was, now)).text == OWN


def test_a_sentence_that_speaks_of_a_removed_one_goes_too(tmp_path):
    out = letter(tmp_path, "I wrote weekly reports for the product team. I presented them to the product team.")
    assert "them" not in out.text and "for the product team" not in out.text


def test_one_line_with_two_actions_does_not_lend_objects_either():
    line = "Wrote the pricing report and presented churn findings to the product team."
    ok = lambda s: ground_sentences(s, [line], "Acme")[0]["supported"]            # noqa: E731
    assert ok("I wrote the pricing report.") and ok("I presented churn findings to the product team.")
    assert not ok("I presented the pricing report to the product team.") and not ok("I wrote churn findings.")


@pytest.mark.parametrize("text,count", [("I built and deployed the API.", 1), ("I wrote the report and presented the findings to the team.", 2), ("I wrote the report and presented it to the team.", 1),
                                        ("I trained the model, and I packaged the training script in Docker so teammates could rerun it.", 2)])
def test_where_another_action_begins(text, count):
    assert len(actions(text)) == count
