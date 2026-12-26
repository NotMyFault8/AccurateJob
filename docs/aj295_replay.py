"""Offline comparison of decisions, year pairs and exported files. See aj295-spec.md."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import accuratejob
import aj289_replay
from aj289_replay import CHECKERS, check_originals, experience, files, inputs, look, table


def data(kind):
    return table(Path(__file__).with_name(f"AJ-295-{kind}.csv"))


def original():
    check_originals()
    for kind, fields in [("filters", ["text", "acceptable"]), ("files", ["source", "sentence", "target"])]:
        embedded = table(Path(f"tests/aj289_{kind}.csv"))
        pinned = table(Path(aj289_replay.__file__).with_name(f"AJ-289-{kind}.csv"))
        assert inputs(embedded, fields) == inputs(pinned, fields)
        if kind == "filters":
            for r in embedded:
                assert experience(r["text"]) == tuple(int(r[k]) if r[k] else None for k in ("required", "uncertain")), r
            print("Z", Counter(look(r["text"])[1] for r in embedded))
        else:
            print("TB", Counter(r["target"] for r in embedded))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compare", choices=["79bba33", "0966537", "target"])
    parser.add_argument("--original", action="store_true", help="compare AJ-249/258/289 embedded inputs and year pairs")
    args = parser.parse_args()
    print(accuratejob.__file__)
    assert Path(accuratejob.__file__).resolve().is_relative_to(Path("src").resolve())
    if args.original:
        original()
    version = args.compare
    target = version == "target"
    filters, claims = data("filters"), data("files")
    assert len(inputs(filters, ["text"])) == 119 and len(inputs(claims, ["sentence"])) == 96
    assert len(CHECKERS) == 3
    misses, statuses = Counter(), Counter()
    for r in filters:
        action = look(r["text"])[1]
        years = str(experience(r["text"])).replace(" ", "")
        want = r["acceptable"].split("|") if target else [r[version]]
        if action not in want or years != r["years_" + version]:
            misses["hard limit" if r["acceptable"] == "drop" else "eligible"] += 1
            print(r["id"], action, years, r["text"])
    for r in claims:
        failed = False
        for mode in CHECKERS:
            with TemporaryDirectory() as tmp:
                mask, own, letter, answer = files(r, mode, Path(tmp))
            if r["target"] == "0000" and mask != "0000":
                statuses[mode, mask, own, letter, answer] += 1
            ok = (mask == r["target"] and (mask != "0000" or own == "1")) if target else (
                mask, own) == (r[version], r["own_" + version])
            if not ok:
                failed = True
                print(r["id"], mode, mask, own, letter, answer)
        if failed:
            misses["unsupported" if r["target"] == "0000" else "supported"] += 1
    print("Unsupported deliveries", statuses)
    print("Mismatched IDs", sum(misses.values()), misses)
    return int(bool(misses))


if __name__ == "__main__":
    raise SystemExit(main())
