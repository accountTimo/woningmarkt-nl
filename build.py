"""Build the static dashboard (site/index.html) from data/prices.csv."""

import csv
import json
import shutil

import seo
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "prices.csv"
MAP = ROOT / "data" / "kaart.json"
EXTRA = ROOT / "data" / "extra.json"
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
                "d10": pct(now, reeks.get(latest - 10)),
                "jaren": sorted(reeks),
                "prijzen": [reeks[j] for j in sorted(reeks)],
            }
        )
    # Rank municipalities and provinces by price, most expensive = 1.
    for typ in SHOWN_TYPES:
        group = sorted((r for r in regions if r["type"] == typ), key=lambda r: -r["prijs"])
        for i, r in enumerate(group, 1):
            r["rang"] = i
            r["van"] = len(group)
    regions.sort(key=lambda r: (SHOWN_TYPES.index(r["type"]), r["naam"]))
    return latest, regions


def render(
    latest: int, regions: list[dict], template: str, kaart: dict | None = None, info: dict | None = None
) -> str:
    payload = json.dumps({"jaar": latest, "regios": regions, "kaart": kaart, "info": info}, ensure_ascii=False)
    # Keep the JSON from closing the <script> tag early.
    payload = payload.replace("</", "<\\/")
    return (
        template.replace("__DATA__", payload)
        .replace("__JAAR__", str(latest))
        .replace("__VORIG__", str(latest - 1))
    )


def add_extra(regions: list[dict], extra: dict) -> dict:
    """Attach housing mix and tenure, and estimate a price level corrected for the mix.

    The expected price is what an average home would cost if every type sold at
    the national average for that type. Comparing the real price with it shows
    whether a place is expensive because of *what* is built there or *where* it is.
    The mix counts all homes (also rented ones), so this is an estimate.
    """
    mix = extra["mix"]["regios"]
    tenure = extra["huur"]["regios"]
    lasten = extra.get("lasten", {}).get("regios", {})
    type_price = extra["typeprijs"]["prijzen"]

    def expected(shares: dict) -> float | None:
        total = sum(shares.get(t, 0) for t in type_price if t != "totaal")
        if not total:
            return None
        return sum(shares.get(t, 0) * p for t, p in type_price.items() if t != "totaal") / total

    nl = next((r for r in regions if r["type"] == "land"), None)
    nl_ratio = None
    if nl and nl["code"] in mix and (e := expected(mix[nl["code"]])):
        nl_ratio = nl["prijs"] / e
    for r in regions:
        if r["code"] in mix:
            r["mix"] = mix[r["code"]]
            e = expected(r["mix"])
            if e and nl_ratio:
                r["verwacht"] = round(e)
                r["gecorr"] = round((r["prijs"] / e / nl_ratio - 1) * 100, 1)
        if r["code"] in tenure:
            r["huur"] = tenure[r["code"]]
        if r["code"] in lasten:
            r["lasten"] = lasten[r["code"]]
    return {
        "typeprijs": type_price,
        "typejaar": extra["typeprijs"]["jaar"],
        "mixjaar": extra["mix"]["jaar"],
        "huurjaar": extra["huur"]["jaar"],
        "lastenjaar": extra.get("lasten", {}).get("jaar"),
    }


def main() -> int:
    records = load(DATA)
    if not records:
        print(f"{DATA} is empty, run fetch.py first", file=sys.stderr)
        return 1
    latest, regions = build_regions(records)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    kaart = json.loads(MAP.read_text(encoding="utf-8")) if MAP.exists() else None
    info = add_extra(regions, json.loads(EXTRA.read_text(encoding="utf-8"))) if EXTRA.exists() else None
    html = render(latest, regions, TEMPLATE.read_text(encoding="utf-8"), kaart, info)
    teller = (ROOT / "teller.html").read_text(encoding="utf-8").strip() if (ROOT / "teller.html").exists() else ""
    OUT.write_text(html.replace("__TELLER__", teller), encoding="utf-8")
    for pad, inhoud in seo.bestanden(regions, latest, teller).items():
        doel = OUT.parent / pad
        doel.parent.mkdir(parents=True, exist_ok=True)
        doel.write_text(inhoud, encoding="utf-8")
    for f in (ROOT / "static").glob("*"):
        shutil.copy(f, OUT.parent / f.name)
    print(f"Built {OUT} with {len(regions)} regions for {latest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
