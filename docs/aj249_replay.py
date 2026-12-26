"""Offline audit of filter decisions and delivered files. Run with PYTHONPATH=src:tests from the snapshot under review."""
import argparse
import csv
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_aj200_facts import delivered
from test_aj212 import CHECKERS, checked_by
from test_eligibility import experience, look
from test_invented_experience import BASE, JOB, OWN, PROFILE, TRUE, answer, letter, model

import accuratejob
from accuratejob.models import ApplicationPackage, FilterResult, MatchReport
from accuratejob.report import write_package


def rows(table):
    path = Path(__file__).with_name(f"AJ-249-{table}.csv")
    with path.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def files(row, mode, root):
    sentence = row["sentence"]
    profile, own = deepcopy(PROFILE), OWN
    if row["source"]:
        profile["experience"][0]["bullets"][1] = row["source"]
    if row["id"].startswith("T"):
        src = row["source"]
        own = "I " + src[0].lower() + src[1:] + " " + OWN
        draft = sentence + " " + OWN
    else:
        if row["id"] == "C06":
            own = OWN.replace("the churn", "my churn")
        draft = sentence + " " + own.split(". ", 1)[1]
    with patch("test_invented_experience.PROFILE", profile):
        out = letter(root, sentence, llm=checked_by(mode, sentence))
        texts = delivered(root, out)
        assert len(texts) == 3 and all(TRUE in t for t in texts), (row["id"], mode)
        llm = model(draft)
        if CHECKERS[mode]:
            llm.complete_json.side_effect = CHECKERS[mode]
        with patch("test_invented_experience.model", return_value=llm):
            result = answer(root, draft, base={**BASE, "answer": own}, profile=profile)
        pkg = ApplicationPackage(JOB, FilterResult(True), MatchReport(4, .8, {}, [], []), answers=[result])
        folder = write_package(pkg, root / "qa")
        qa = " ".join((folder / "answers.md").read_text(encoding="utf-8").split())
    mask = "".join(str(int(sentence.rstrip(".") in t)) for t in [*texts, qa])
    return mask, str(int(own in qa)), out.delivery["delivery_status"], result.delivery["delivery_status"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compare", choices=["c74e503", "00333bb", "target"])
    args = parser.parse_args()
    print(accuratejob.__file__)
    assert Path(accuratejob.__file__).resolve().is_relative_to(Path("src").resolve())
    suffix = "before" if args.compare == "c74e503" else "after"
    filters, claims = list(rows("filters")), list(rows("files"))
    assert len(filters) == 142 and len(claims) == 61 and len(CHECKERS) == 3
    misses = set()
    for r in filters:
        text = r["text"].replace("\\n", "\n")
        observed = look(text)[1], str(experience(text))
        if args.compare == "target":
            ok = observed[0] in r["acceptable"].split("|")
            if not r["id"].startswith("X"):
                ok &= observed[1] == r["years_after"]
        else:
            ok = observed == (r[args.compare], r[f"years_{suffix}"])
        if not ok:
            print(r["id"], *observed, text)
            misses.add(r["id"])
    for r in claims:
        for mode in CHECKERS:
            with TemporaryDirectory() as tmp:
                mask, own, letter_status, answer_status = files(r, mode, Path(tmp))
            if args.compare == "target":
                if r["target"] == "inspect":
                    print(r["id"], mode, mask, own, "inspect")
                    continue
                ok = mask == r["target"] and (mask != "0000" or own == "1")
            else:
                ok = (mask, own) == (r[args.compare], r[f"own_{suffix}"])
            if not ok:
                print(r["id"], mode, mask, own, letter_status, answer_status)
                misses.add(r["id"])
    print(f"{len(filters)} filters, {len(claims)} file cases x {len(CHECKERS)} modes. Mismatched IDs: {len(misses)}")
    return int(bool(misses))


if __name__ == "__main__":
    raise SystemExit(main())
