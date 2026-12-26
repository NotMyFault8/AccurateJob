"""AJ-258 offline extensions. Put src, tests and AJ-249's docs (4ebb61f) on PYTHONPATH."""
import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

import accuratejob
from aj249_replay import CHECKERS, experience, files, look


def read(name, size):
    path = Path(__file__).with_name(f"AJ-258-{name}.csv")
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len({r["id"] for r in rows}) == size
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compare", choices=("00333bb", "67d3491", "target"))
    version = parser.parse_args().compare
    target = version == "target"
    print(accuratejob.__file__)
    assert Path(accuratejob.__file__).resolve().is_relative_to(Path("src").resolve())
    assert len(CHECKERS) == 3
    filters, claims = read("filters", 123), read("files", 80)
    failed = set()
    for r in filters:
        text = r["text"]
        decision, years = look(text)[1], str(experience(text))
        if target:
            ok = decision in r["acceptable"].split("|")
        else:
            ok = (decision, years) == (r[version], r["years_" + version])
        if not ok:
            print(r["id"], decision, years, text)
            failed.add(r["id"])
    n = len(failed)
    for r in claims:
        for mode in CHECKERS:
            with TemporaryDirectory() as tmp:
                mask, own, letter, answer = files(r, mode, Path(tmp))
            if target:
                ok = mask == r["target"] and (mask != "0000" or own == "1")
            else:
                ok = (mask, own) == (r[version], r["own_" + version])
            if not ok:
                print(r["id"], mode, mask, own, letter, answer)
                failed.add(r["id"])
    print(f"{n}/{len(filters)} filter misses, {len(failed)-n}/{len(claims)} file cases missed across three modes")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
