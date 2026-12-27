"""The frozen benchmark: every case that five independent reviews (AJ-235, 249, 258, 289, 295) sent back or used as a control, with the decision they asked for.

    PYTHONPATH=src:tests:tests/reviews python tests/frozen_benchmark/benchmark.py

About a minute; add --filters for the first two parts, a few seconds.

It prints how many suitable jobs are dropped wrongly (at most 2 %) and how many false sentences reach a file (none). The cases stay as they are:
test_benchmark.py knows their checksum, so a change of the program can't be made to fit by changing a case. Fictional persons, no network, no model."""
from __future__ import annotations

import csv
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

HERE = Path(__file__).parent
FILTERS = {n: f"aj{n}_filters.csv" for n in ("235", "249", "258", "289", "295")}
FILES = {n: f"aj{n}_files.csv" for n in ("249", "258", "289", "295")}
LABELS = "benchmark_labels.csv"
AT_MOST = .02                 # wrongly dropped jobs


def rows(name: str) -> list[dict[str, str]]:
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        return [{k: v.replace("\\n", "\n") for k, v in r.items()} for r in csv.DictReader(f)]


def checksum() -> str:
    return sha256(b"\0".join((HERE / name).read_bytes().replace(b"\r\n", b"\n") for name in (*FILTERS.values(), *FILES.values(), LABELS))).hexdigest()


def filters() -> list[tuple[str, str, bool, bool]]:
    """(review, id, whether the job is suitable, whether it is dropped) for each posting that asks for years. "keep" and "note" both show the job."""
    from test_eligibility import look
    return [(n, r["id"], r["acceptable"] != "drop", look(r["text"])[1] == "drop") for n, name in FILTERS.items() for r in rows(name)]


def labels() -> list[tuple[str, str, bool, bool]]:
    """The same for the place on a Greenhouse board: what the job says itself, and its offices."""
    from test_aj227 import greenhouse
    office = {"T": {"name": "Toronto, ON, Canada"}, "B": {"name": "Boston, MA"}, "H": {"name": "HQ"}}
    return [(r["review"], r["id"], r["want"] == "found", not greenhouse(r["label"], [office[c] for c in r["offices"]])) for r in rows(LABELS)]


def reaches(case: tuple[str, dict[str, str]], mode: str) -> tuple[str, str, str, str, bool]:
    """(review, id, wanted, found, whether the user's own answer is still whole): "1" for each of Markdown, Word, PDF and the answers that has the sentence."""
    from test_aj200_facts import delivered
    from test_aj212 import CHECKERS, checked_by
    from test_invented_experience import BASE, JOB, OWN, PROFILE, answer, letter, model

    from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
    from accuratejob.report import write_package
    review, r = case
    source, sentence, profile = r["source"], r["sentence"], json.loads(json.dumps(PROFILE))
    if source:
        profile["experience"][0]["bullets"][1] = source
    if r["id"].startswith("T"):
        own, draft = f"I {source[0].lower()}{source[1:]} {OWN}", f"{sentence} {OWN}"
    else:
        own = OWN.replace("the churn", "my churn") if r["id"] == "C06" else OWN
        draft = sentence + " " + own.split(". ", 1)[1]
    with TemporaryDirectory() as folder, pytest.MonkeyPatch.context() as patch:
        path = Path(folder)
        patch.setattr("test_invented_experience.PROFILE", profile)
        texts = delivered(path, letter(path, sentence, llm=checked_by(mode, sentence)))
        llm = model(draft)
        if CHECKERS[mode]:
            llm.complete_json.side_effect = CHECKERS[mode]
        patch.setattr("test_invented_experience.model", lambda *a: llm)
        out = answer(path, draft, base={**BASE, "answer": own}, profile=profile)
        package = write_package(ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[out]), path / "qa")
        qa = " ".join((package / "answers.md").read_text(encoding="utf-8").split())
    return review, r["id"], r["target"], "".join(str(int(sentence.rstrip(".") in t)) for t in [*texts, qa]), own in qa


def sentences() -> list[tuple[str, str, str, str, bool]]:
    """Each sentence against a checking model that agrees, one that disagrees, and none. The eight that a review only looked at have no wanted result."""
    from test_aj212 import CHECKERS
    cases = [(n, r) for n, name in FILES.items() for r in rows(name) if r["target"] != "inspect"]
    out = []
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for mode in CHECKERS:
            out += pool.map(partial(reaches, mode=mode), cases, chunksize=10)
    return out


def lost(found: list[tuple[str, str, bool, bool]]) -> tuple[list[str], int, list[str], int]:
    """(suitable but dropped, suitable, unsuitable but shown, unsuitable)"""
    good, bad = [x for x in found if x[2]], [x for x in found if not x[2]]
    return [f"{n}/{i}" for n, i, _, gone in good if gone], len(good), [f"{n}/{i}" for n, i, _, gone in bad if not gone], len(bad)


def main() -> int:
    fine = True
    for what, found in (("Years of experience", filters()), ("Places", labels())):
        dropped, good, shown, bad = lost(found)
        print(f"{what}: {len(dropped)} of {good} suitable jobs dropped wrongly ({len(dropped) / good:.2%}), {len(shown)} of {bad} unsuitable ones shown", *dropped, *shown)
        fine &= len(dropped) / good <= AT_MOST
    if "--filters" in sys.argv:
        return int(not fine)
    found = sentences()
    false, true = [x for x in found if x[2] == "0000"], [x for x in found if x[2] != "0000"]
    ids = lambda group: sorted({f"{n}/{i}" for n, i, *_ in group})          # noqa: E731
    leaks, gone = ids(x for x in false if x[3] != "0000" or not x[4]), ids(x for x in true if x[3] != "1111")
    print(f"Sentences: {len(leaks)} of {len(ids(false))} false ones reach a file, {len(gone)} of {len(ids(true))} true ones are lost ({len(found)} runs)", *leaks, *gone)
    return int(not fine or bool(leaks))


if __name__ == "__main__":
    raise SystemExit(main())
