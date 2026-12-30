"""The frozen benchmark (benchmark.py): it is still the same one, and the program still keeps to its limits. The files are checked case by case in test_aj249, 258, 289 and 295."""
import benchmark
import pytest


def test_nobody_changed_the_cases():
    assert benchmark.checksum() == "fc678a683c025ac07e797504bc8f9509b48324959ecd7d7553a25407d7d71fc7"
    wanted = [r["target"] for name in benchmark.FILES.values() for r in benchmark.rows(name)]
    assert (len(wanted), wanted.count("0000"), wanted.count("inspect")) == (387, 239, 8)


@pytest.mark.parametrize("found,sizes", [(benchmark.filters, (281, 193)), (benchmark.labels, (54, 27))])
def test_suitable_jobs_are_not_dropped(found, sizes):
    dropped, good, shown, bad = benchmark.lost(found())
    assert (good, bad) == sizes and len(dropped) / good <= benchmark.AT_MOST, dropped
    assert shown == []


def test_the_rate_counts_what_it_says():
    assert benchmark.lost([("1", "a", True, True), ("1", "b", True, False), ("1", "c", False, True), ("1", "d", False, False)]) == (["1/a"], 2, ["1/d"], 2)


def test_a_false_sentence_would_be_seen(monkeypatch):
    from accuratejob.checks import grounding
    case = next(("295", r) for r in benchmark.rows("aj295_files.csv") if r["id"] == "TC078")
    assert benchmark.reaches(case, "disagrees")[2:] == ("0000", "0000", True)
    monkeypatch.setattr(grounding, "mismatch", lambda *a, **k: "")
    assert benchmark.reaches(case, "disagrees")[2:] == ("0000", "1111", False)
