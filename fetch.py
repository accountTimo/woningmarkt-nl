"""Download average house prices per region from CBS open data.

Source: CBS table 83625NED, "Bestaande koopwoningen; gemiddelde verkoopprijzen, regio".
Writes data/prices.csv with one row per region per year.
"""

import csv
import json
import sys
import urllib.request
from pathlib import Path

TABLE = "83625NED"
BASE = f"https://opendata.cbs.nl/ODataApi/odata/{TABLE}"
# The feed endpoint pages through large tables via "odata.nextLink";
# the plain API refuses queries over 10,000 rows.
FEED = f"https://opendata.cbs.nl/ODataFeed/odata/{TABLE}"
OUT = Path(__file__).parent / "data" / "prices.csv"

# Region key prefixes CBS uses in this table.
REGION_TYPES = {
    "NL": "land",
    "LD": "landsdeel",
    "PV": "provincie",
    "CR": "corop",
    "GM": "gemeente",
}


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=60) as resp:
        return json.load(resp)


def fetch_rows() -> list[dict]:
    rows = []
    url = f"{FEED}/TypedDataSet?$format=json"
    while url:
        page = get_json(url)
        rows.extend(page["value"])
        url = page.get("odata.nextLink")
    return rows


def fetch_region_names() -> dict[str, str]:
    regions = get_json(f"{BASE}/RegioS?$format=json")["value"]
    return {r["Key"].strip(): r["Title"].strip() for r in regions}


def to_records(rows: list[dict], names: dict[str, str]) -> list[dict]:
    """Turn raw CBS rows into clean records, dropping empty values."""
    records = []
    for row in rows:
        price = row["GemiddeldeVerkoopprijs_1"]
        period = row["Perioden"]
        # Yearly figures look like "2024JJ00"; skip anything else.
        if price is None or not period.endswith("JJ00"):
            continue
        code = row["RegioS"].strip()
        records.append(
            {
                "code": code,
                "naam": names.get(code, code),
                "type": REGION_TYPES.get(code[:2], "overig"),
                "jaar": int(period[:4]),
                "prijs": int(price),
            }
        )
    records.sort(key=lambda r: (r["code"], r["jaar"]))
    return records


def write_csv(records: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["code", "naam", "type", "jaar", "prijs"])
        writer.writeheader()
        writer.writerows(records)


def main() -> int:
    rows = fetch_rows()
    names = fetch_region_names()
    records = to_records(rows, names)
    if not records:
        print("No data received from CBS", file=sys.stderr)
        return 1
    write_csv(records, OUT)
    years = sorted({r["jaar"] for r in records})
    print(f"Wrote {len(records)} rows ({years[0]}-{years[-1]}) to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
