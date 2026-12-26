"""Offline AJ-289 probes. Put the pinned AJ-249 and AJ-258 scripts and CSVs on PYTHONPATH."""
import argparse
import csv
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import accuratejob
from aj249_replay import CHECKERS, experience, files, look, rows
from aj258_replay import read


def table(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def inputs(records, fields):
    result = {}
    for row in records:
        assert row["id"] not in result
        result[row["id"]] = tuple(row[k].replace("\\n", "\n") for k in fields)
    return result


def check_originals():
    """The review scripts check decisions. Also compare the embedded rows and every year pair."""
    for nums, pinned, claims in [([235, 249], list(rows("filters")), list(rows("files"))),
                                ([258], read("filters", 123), read("files", 80))]:
        filters = [r for n in nums for r in table(Path(f"tests/aj{n}_filters.csv"))]
        embedded = table(Path(f"tests/aj{nums[-1]}_files.csv"))
        for left, right, keys in [(filters, pinned, ["text", "acceptable"]),
                                  (embedded, claims, ["source", "sentence", "target"])]:
            assert inputs(left, keys) == inputs(right, keys)
        counts = Counter()
        for row in filters:
            text = row["text"].replace("\\n", "\n")
            pair = tuple(int(row[k]) if row[k] else None for k in ("required", "uncertain"))
            assert experience(text) == pair, row
            counts[(row["id"].startswith("X"), look(text)[1])] += 1
        print(nums, counts, Counter(r["target"] for r in claims))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compare", choices=("67d3491", "79bba33", "target"))
    version = parser.parse_args().compare
    print(accuratejob.__file__)
    assert Path(accuratejob.__file__).resolve().is_relative_to(Path("src").resolve())
    if version == "79bba33":
        check_originals()
    target = version == "target"
    filters, claims = [table(Path(__file__).with_name(f"AJ-289-{t}.csv")) for t in ("filters", "files")]
    assert len(inputs(filters, ["text"])) == 90 and len(inputs(claims, ["sentence"])) == 150
    assert len(CHECKERS) == 3
    misses, modes = Counter(), Counter()
    for row in filters:
        text = row["text"]
        result, years = look(text)[1], str(experience(text))
        if target:
            ok = result in row["acceptable"].split("|")
        else:
            ok = (result, years) == (row[version], row["years_" + version])
        if not ok:
            print(row["id"], result, years, text)
            misses["wrong drop" if result == "drop" else "relaxed"] += 1
    for row in claims:
        failed = False
        for mode in CHECKERS:
            with TemporaryDirectory() as tmp:
                mask, own, letter, answer = files(row, mode, Path(tmp))
            if target:
                ok = mask == row["target"] and (mask != "0000" or own == "1")
            else:
                key = "agrees_override_both" if mode == "agrees" and row["agrees_override_both"] else version
                ok = (mask, own) == (row[key], row["own_" + key])
            if not ok:
                failed = True
                print(row["id"], mode, mask, own, letter, answer)
            if row["target"] == "0000" and mask != "0000":
                modes[mode, mask, own, letter, answer] += 1
        if failed:
            misses["unsupported" if row["target"] == "0000" else "supported"] += 1
    print("Unsupported deliveries", modes)
    print("Misses by ID", sum(misses.values()), misses)
    return int(bool(misses))


if __name__ == "__main__":
    raise SystemExit(main())
