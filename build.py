"""Build the static dashboard (site/index.html) from data/prices.csv."""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "prices.csv"
TEMPLATE = ROOT / "template.html"
OUT = ROOT / "site" / "index.html"

SHOWN_TYPES = ("land", "provincie", "gemeente")


def load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [
            {**row, "jaar": int(row["jaar"]), "prijs": int(row["prijs"])}
            for row in csv.DictReader(f)
        ]


def pct(new: int, old: int | None) -> float | None:
    if not old:
        return None
    return round((new - old) / old * 100, 1)


def build_regions(records: list[dict]) -> tuple[int, list[dict]]:
    """Group per region and keep only regions that still exist in the latest year.

    Municipalities merge often; CBS keeps the old ones with history that stops.
    """
    latest = max(r["jaar"] for r in records)
    by_code: dict[str, dict] = {}
    for r in records:
        if r["type"] not in SHOWN_TYPES:
            continue
        region = by_code.setdefault(
            r["code"], {"code": r["code"], "naam": r["naam"], "type": r["type"], "reeks": {}}
        )
        region["reeks"][r["jaar"]] = r["prijs"]

    regions = []
    for region in by_code.values():
        reeks = region["reeks"]
        if latest not in reeks:
            continue
        now = reeks[latest]
        regions.append(
            {
                "code": region["code"],
                "naam": region["naam"],
                "type": region["type"],
                "prijs": now,
                "d1": pct(now, reeks.get(latest - 1)),
                "d5": pct(now, reeks.get(latest - 5)),
                "jaren": sorted(reeks),
                "prijzen": [reeks[j] for j in sorted(reeks)],
            }
        )
    regions.sort(key=lambda r: (SHOWN_TYPES.index(r["type"]), r["naam"]))
    return latest, regions


def render(latest: int, regions: list[dict], template: str) -> str:
    payload = json.dumps({"jaar": latest, "regios": regions}, ensure_ascii=False)
    # Keep the JSON from closing the <script> tag early.
    payload = payload.replace("</", "<\\/")
    return template.replace("__DATA__", payload).replace("__JAAR__", str(latest))


def main() -> int:
    records = load(DATA)
    if not records:
        print(f"{DATA} is empty, run fetch.py first", file=sys.stderr)
        return 1
    latest, regions = build_regions(records)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(latest, regions, TEMPLATE.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Built {OUT} with {len(regions)} regions for {latest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
