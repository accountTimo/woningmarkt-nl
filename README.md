# Woningmarkt NL

Dashboard met de gemiddelde verkoopprijs van bestaande koopwoningen per gemeente en provincie in Nederland, 1995 tot nu.

- Kaart van Nederland: prijs of prijsstijging per gemeente
- Zoek je eigen gemeente en vergelijk met het landelijk gemiddelde
- Sorteer gemeenten op prijs, stijging in 1 jaar of in 5 jaar
- Zie wat voor woningen er staan (appartement, tussenwoning, vrijstaand...) en hoeveel er gehuurd worden
- "Eerlijk" vergelijken: hoe duur is een gemeente als je het soort woningen meetelt (schatting)
- Link direct naar een gemeente: `index.html#Amersfoort`

## Data

Bron: [CBS StatLine, tabel 83625NED](https://opendata.cbs.nl/statline/#/CBS/nl/dataset/83625NED/table), "Bestaande koopwoningen; gemiddelde verkoopprijzen, regio". Woningvoorraad: CBS 85035NED (woningtype) en 82900NED (koop/huur); prijs per woningtype: CBS 85791NED. Woonlasten van huidige huurders en eigenaren: CBS 85950NED (kale huur min huurtoeslag; geen vraaghuur van nieuwe woningen). Gemeenten worden getoond in de indeling van het laatste jaar; opgeheven gemeenten vallen weg.

## Lokaal draaien

Alleen Python 3.12+ nodig, geen extra pakketten.

```sh
python fetch.py       # haalt prijzen op van CBS -> data/prices.csv
python fetch_map.py   # haalt gemeentegrenzen op van PDOK -> data/kaart.json
python fetch_extra.py # haalt woningtypes, koop/huur en woonlasten op van CBS -> data/extra.json
python build.py   # bouwt site/index.html
python -m unittest discover -s tests
```

Open daarna `site/index.html` in je browser.

## Automatisch bijwerken

`.github/workflows/update.yml` haalt elke week nieuwe data op, draait de tests en publiceert de site op GitHub Pages.
