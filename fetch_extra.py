"""Download housing stock details per region from CBS.

- 85035NED: homes per type (apartment, terraced, ...) per region, latest year
- 82900NED: owner-occupied vs rented homes per region, latest year
- 85791NED: national average sale price per home type, latest full year
- 85950NED: what households pay per month for their home per region, latest year

Writes data/extra.json.
"""

import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://opendata.cbs.nl/ODataApi/odata"
FEED = "https://opendata.cbs.nl/ODataFeed/odata"
OUT = Path(__file__).parent / "data" / "extra.json"

# CBS type codes -> our keys. Apartments are "meergezinswoningen" in the stock table
# and "appartement" in the price table.
STOCK_TYPES = {
    "ZW10340": "appartement",
    "ZW25805": "tussenwoning",
    "ZW25806": "hoekwoning",
    "ZW10300": "twee_onder_een_kap",
    "ZW10320": "vrijstaand",
}
PRICE_TYPES = {
    "T001100": "totaal",
    "ZW25810": "appartement",
    "ZW25805": "tussenwoning",
    "ZW25806": "hoekwoning",
    "ZW10300": "twee_onder_een_kap",
    "ZW10320": "vrijstaand",
}
REGION_PREFIXES = ("NL", "PV", "GM")


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=120) as resp:
        return json.load(resp)


def rows(table: str, flt: str) -> list[dict]:
    """All rows of a table matching an OData filter, following feed pages."""
    url = f"{FEED}/{table}/TypedDataSet?$format=json&$filter={urllib.parse.quote(flt)}"
    out = []
    while url:
        page = get(url)
        out += page["value"]
        url = page.get("odata.nextLink")
    return out


def latest_year(table: str) -> str:
    periods = [p["Key"] for p in get(f"{API}/{table}/Perioden?$format=json")["value"] if p["Key"].endswith("JJ00")]
    return max(periods)


def wanted(code: str) -> bool:
    return code.strip().startswith(REGION_PREFIXES)


def woningmix() -> tuple[int, dict]:
    year = latest_year("85035NED")
    mix: dict[str, dict] = {}
    for r in rows("85035NED", f"Perioden eq '{year}' and Woningkenmerk eq 'T001727'"):
        code, typ, n = r["RegioS"].strip(), r["Woningtype"].strip(), r["BeginstandWoningvoorraad_1"]
        if wanted(code) and typ in STOCK_TYPES and n is not None:
            mix.setdefault(code, {})[STOCK_TYPES[typ]] = n
    shares = {}
    for code, counts in mix.items():
        total = sum(counts.values())
        if total:
            shares[code] = {k: round(v / total * 100, 1) for k, v in counts.items()}
    return int(year[:4]), shares


def huur() -> tuple[int, dict]:
    year = latest_year("82900NED")
    out = {}
    for r in rows("82900NED", f"Perioden eq '{year}' and StatusVanBewoning eq 'T001235'"):
        code, total = r["RegioS"].strip(), r["TotaleWoningvoorraad_1"]
        if wanted(code) and total:
            pct = lambda v: round((v or 0) / total * 100, 1)  # noqa: E731
            out[code] = {
                "koop": pct(r["Koopwoningen_2"]),
                "huur": pct(r["TotaalHuurwoningen_3"]),
                "corporatie": pct(r["EigendomWoningcorporatie_4"]),
                "particulier": pct(r["EigendomOverigeVerhuurders_5"]),
            }
    return int(year[:4]), out


def typeprijzen() -> tuple[int, dict]:
    year = latest_year("85791NED")
    prices = {}
    for r in rows("85791NED", f"Perioden eq '{year}'"):
        typ = r["TypeWoning"].strip()
        if typ in PRICE_TYPES and r["GemiddeldeVerkoopprijs_7"]:
            prices[PRICE_TYPES[typ]] = r["GemiddeldeVerkoopprijs_7"]
    return int(year[:4]), prices


# Monthly net housing cost: for renters the bare rent minus rent allowance,
# for owners mortgage costs plus property tax, insurance and maintenance.
LASTEN_GROUPS = {
    "T001096": "alle",
    "A025403": "eigenaar",
    "A025404": "huurder",
    "A047047": "corporatie",
    "A047048": "particulier",
}


def woonlasten() -> tuple[int, dict]:
    year = latest_year("85950NED")
    out: dict[str, dict] = {}
    for r in rows("85950NED", f"Perioden eq '{year}' and HuishoudensEnWoningkenmerken eq 'T001139'"):
        code, group = r["RegioS"].strip(), r["EigenaarHuurder"].strip()
        value = r["NettoWoonlasten_3"]
        if wanted(code) and group in LASTEN_GROUPS and value is not None:
            out.setdefault(code, {})[LASTEN_GROUPS[group]] = value
    return int(year[:4]), out


def main() -> int:
    mix_year, mix = woningmix()
    huur_year, tenure = huur()
    prijs_year, prices = typeprijzen()
    lasten_year, lasten = woonlasten()
    if not (mix and tenure and prices and lasten):
        print("Missing data from CBS", file=sys.stderr)
        return 1
    extra = {
        "mix": {"jaar": mix_year, "regios": mix},
        "huur": {"jaar": huur_year, "regios": tenure},
        "typeprijs": {"jaar": prijs_year, "prijzen": prices},
        "lasten": {"jaar": lasten_year, "regios": lasten},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(extra, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT}: mix {mix_year} ({len(mix)} regions), huur {huur_year} ({len(tenure)}), prices {prijs_year}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
