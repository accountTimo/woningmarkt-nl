"""Static per-municipality pages, sitemap and robots.txt so search engines can find each gemeente."""

from __future__ import annotations

import html
from urllib.parse import quote
import re
import unicodedata

BASE = "https://accounttimo.github.io/woningmarkt-nl/"


def schone_naam(naam: str) -> str:
    return re.sub(r"\s*\((gemeente|PV|CR|LD)\)$", "", naam).strip()


def slug(naam: str) -> str:
    s = unicodedata.normalize("NFKD", schone_naam(naam)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def euro(n: float) -> str:
    return "€ " + f"{round(n):,}".replace(",", ".")


def pct(n: float | None) -> str:
    if n is None:
        return "–"
    return ("+" if n > 0 else "") + f"{n:.1f}".replace(".", ",") + "%"


def grafiek(jaren: list[int], prijzen: list[int], nl: list[int]) -> str:
    """Small inline SVG line chart: municipality vs Netherlands."""
    w, h, p = 600, 240, 36
    top = max(max(prijzen), max(nl)) * 1.05
    x = lambda i: p + i * (w - p - 24) / max(len(jaren) - 1, 1)
    y = lambda v: h - 22 - v / top * (h - 32)
    lijn = lambda vs: " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vs))
    stap = 100000 if top < 800000 else 250000
    grid = "".join(
        f'<line x1="{p}" x2="{w}" y1="{y(v):.1f}" y2="{y(v):.1f}"/><text x="{p - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{v // 1000}k</text>'
        for v in range(0, int(top), stap)
    )
    labels = "".join(
        f'<text x="{x(i):.1f}" y="{h - 4}" text-anchor="middle">{j}</text>' for i, j in enumerate(jaren) if j % 5 == 0
    )
    return (
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Prijsverloop">'
        f'<g class="gr">{grid}{labels}</g>'
        f'<polyline class="nl" points="{lijn(nl)}"/><polyline class="gm" points="{lijn(prijzen)}"/></svg>'
    )


CSS = """
:root{--bg:#f6f1e7;--card:#fff;--ink:#1d1a16;--ink2:#4a443b;--muted:#7a7266;--line:#e8e0d2;--accent:#b8452a;--nl:#a3a8b4;--up:#c2410c;--down:#0f9d6b}
@media(prefers-color-scheme:dark){:root{--bg:#141820;--card:#1d222c;--ink:#f1ede4;--ink2:#cbc5b9;--muted:#9a958b;--line:#2c3240;--accent:#f08a5d;--up:#ff8a4c;--down:#3ddc97}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
.wrap{max-width:760px;margin:0 auto;padding:28px 18px 40px}a{color:var(--accent)}
.top{font-size:13px;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
h1{font-size:clamp(28px,6vw,40px);line-height:1.1;margin:10px 0 6px}
.prijs{font-size:clamp(34px,8vw,52px);font-weight:800;margin:4px 0 14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px;margin:16px 0}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:0}
.stats div{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}
.stats b{display:block;font-size:20px}.stats span{font-size:13px;color:var(--muted)}
.up{color:var(--up)}.down{color:var(--down)}
p{color:var(--ink2)}svg{width:100%;height:auto;display:block}
.gr line{stroke:var(--line)}.gr text{fill:var(--muted);font-size:12px}
polyline{fill:none;stroke-width:3;stroke-linejoin:round}.gm{stroke:var(--accent)}.nl{stroke:var(--nl);stroke-dasharray:6 5}
.leg{font-size:13px;color:var(--muted)}.leg i{display:inline-block;width:18px;height:3px;vertical-align:middle;margin:0 6px 0 12px}
.knop{display:inline-block;background:var(--accent);color:#fff;font-weight:700;text-decoration:none;padding:12px 18px;border-radius:12px}
.buren{display:flex;justify-content:space-between;gap:10px;font-size:14px}
ul.alle{columns:3 160px;padding:0;list-style:none;font-size:14px}ul.alle li{padding:2px 0}
footer{color:var(--muted);font-size:13px;margin-top:28px}
"""


def kop(titel: str, beschrijving: str, url: str) -> str:
    t, b = html.escape(titel), html.escape(beschrijving)
    return (
        '<!DOCTYPE html><html lang="nl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{t}</title><meta name="description" content="{b}"><link rel="canonical" href="{url}">'
        f'<meta property="og:title" content="{t}"><meta property="og:description" content="{b}">'
        f'<meta property="og:url" content="{url}"><meta property="og:type" content="website">'
        f'<meta property="og:image" content="{BASE}og.png"><meta name="twitter:card" content="summary_large_image">'
        f"<style>{CSS}</style>__TELLER__</head><body><main class=\"wrap\">"
    )


def gemeente_pagina(r: dict, nl: dict, jaar: int, vorige: dict | None, volgende: dict | None, map_: str = "gemeente") -> str:
    naam = schone_naam(r["naam"])
    url = f"{BASE}{map_}/{slug(r['naam'])}/"
    soort = "gemeenten" if map_ == "gemeente" else "provincies"
    kopnaam = naam if map_ == "gemeente" else f"provincie {naam}"
    vs = (r["prijs"] / nl["prijs"] - 1) * 100
    titel = f"Huizenprijs {kopnaam} {jaar}: gemiddeld {euro(r['prijs'])} | Woningmarkt NL"
    beschr = (
        f"Een koopwoning in {naam} kostte in {jaar} gemiddeld {euro(r['prijs'])}, {pct(r['d1'])} in een jaar. "
        f"Nummer {r['rang']} van {r['van']} {soort}. Met prijsverloop sinds {r['jaren'][0]} en huurlasten. Bron: CBS."
    )
    kl = lambda v: "" if v is None else ("up" if v > 0 else "down")
    nl_prijzen = [nl["prijzen"][nl["jaren"].index(j)] for j in r["jaren"]]
    huur = ""
    lasten = r.get("lasten") or {}
    if lasten.get("huurder") is not None:
        huur = (
            f"<p>Huurders in {html.escape(naam)} betalen gemiddeld <b>{euro(lasten['huurder'])}</b> per maand"
            + (f" (bij een woningcorporatie {euro(lasten['corporatie'])})" if lasten.get("corporatie") is not None else "")
            + ". Dat is wat zittende huurders betalen na huurtoeslag, niet de vraagprijs van een nieuwe huurwoning.</p>"
        )
    buur = lambda b, pijl: (
        f'<a href="../{slug(b["naam"])}/">'
        + (f'{pijl} {html.escape(schone_naam(b["naam"]))}' if pijl == "←" else f'{html.escape(schone_naam(b["naam"]))} {pijl}')
        + "</a>" if b else "<span></span>"
    )
    return (
        kop(titel, beschr, url)
        + f'<div class="top"><a href="../../">Woningmarkt NL</a> · {jaar}</div>'
        + f"<h1>Huizenprijs {html.escape(kopnaam)}</h1>"
        + f'<div class="prijs">{euro(r["prijs"])}</div>'
        + f"<p>Een bestaande koopwoning in <b>{html.escape(naam)}</b> werd in {jaar} gemiddeld verkocht voor {euro(r['prijs'])}. "
        + f"Dat is {abs(vs):.0f}% {'duurder' if vs >= 0 else 'goedkoper'} dan gemiddeld in Nederland ({euro(nl['prijs'])}). "
        + f"{html.escape(naam)} staat op plek <b>{r['rang']}</b> van de {r['van']} duurste {soort}.</p>"
        + '<div class="stats">'
        + "".join(
            f'<div><b class="{kl(v)}">{pct(v)}</b><span>{lbl}</span></div>'
            for v, lbl in ((r["d1"], "in 1 jaar"), (r["d5"], "in 5 jaar"), (r["d10"], "in 10 jaar"))
        )
        + "</div>"
        + f'<div class="card"><b>Prijsverloop {r["jaren"][0]}–{jaar}</b>'
        + f'<div class="leg"><i style="background:var(--accent)"></i>{html.escape(naam)}<i style="background:var(--nl)"></i>Nederland</div>'
        + grafiek(r["jaren"], r["prijzen"], nl_prijzen)
        + "</div>"
        + huur
        + f'<p><a class="knop" href="../../#{quote(r["naam"])}">Bekijk {html.escape(naam)} op de kaart →</a></p>'
        + f'<div class="buren">{buur(vorige, "←")}<a href="../../gemeente/">Alle {soort}</a>{buur(volgende, "→")}</div>'
        + '<footer>Bron: CBS (tabellen 83625NED en 85950NED). Wordt elke week automatisch bijgewerkt.</footer>'
        + "</main></body></html>"
    )


def overzicht(gm: list[dict], pv: list[dict], jaar: int) -> str:
    url = f"{BASE}gemeente/"
    items = "".join(
        f'<li><a href="{slug(r["naam"])}/">{html.escape(schone_naam(r["naam"]))}</a> {euro(r["prijs"])}</li>'
        for r in sorted(gm, key=lambda r: slug(r["naam"]))
    )
    return (
        kop(f"Huizenprijzen per gemeente {jaar} | Woningmarkt NL",
            f"De gemiddelde huizenprijs van alle {len(gm)} gemeenten in Nederland in {jaar}. Bron: CBS.", url)
        + f'<div class="top"><a href="../">Woningmarkt NL</a> · {jaar}</div>'
        + f"<h1>Huizenprijzen per gemeente</h1><p>Gemiddelde verkoopprijs van bestaande koopwoningen in {jaar}, alle {len(gm)} gemeenten.</p>"
        + "<h2>Provincies</h2><ul class=\"alle\">"
        + "".join(
            f'<li><a href="../provincie/{slug(r["naam"])}/">{html.escape(schone_naam(r["naam"]))}</a> {euro(r["prijs"])}</li>'
            for r in sorted(pv, key=lambda r: slug(r["naam"]))
        )
        + f'</ul><h2>Gemeenten</h2><ul class="alle">{items}</ul></main></body></html>'
    )


def bestanden(regions: list[dict], jaar: int, teller: str = "") -> dict[str, str]:
    """Return {relative path: content} for all SEO files."""
    nl = next(r for r in regions if r["type"] == "land")
    gm = sorted((r for r in regions if r["type"] == "gemeente"), key=lambda r: r["rang"])
    out: dict[str, str] = {}
    for i, r in enumerate(gm):
        out[f"gemeente/{slug(r['naam'])}/index.html"] = gemeente_pagina(
            r, nl, jaar, gm[i - 1] if i else None, gm[i + 1] if i + 1 < len(gm) else None
        )
    pv = sorted((r for r in regions if r["type"] == "provincie"), key=lambda r: r["rang"])
    for i, r in enumerate(pv):
        out[f"provincie/{slug(r['naam'])}/index.html"] = gemeente_pagina(
            r, nl, jaar, pv[i - 1] if i else None, pv[i + 1] if i + 1 < len(pv) else None, "provincie"
        )
    out["gemeente/index.html"] = overzicht(gm, pv, jaar)
    out = {k: v.replace("__TELLER__", teller) for k, v in out.items()}
    urls = [BASE, f"{BASE}gemeente/"] + [f"{BASE}gemeente/{slug(r['naam'])}/" for r in gm] + [f"{BASE}provincie/{slug(r['naam'])}/" for r in pv]
    out["sitemap.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls)
        + "</urlset>\n"
    )
    out["robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n"
    return out
