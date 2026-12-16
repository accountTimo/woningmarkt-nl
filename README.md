# Woningmarkt NL

Dashboard met de gemiddelde verkoopprijs van bestaande koopwoningen per gemeente en provincie in Nederland, 1995 tot nu.

- Zoek je eigen gemeente en vergelijk met het landelijk gemiddelde
- Sorteer gemeenten op prijs, stijging in 1 jaar of in 5 jaar
- Link direct naar een gemeente: `index.html#Amersfoort`

## Data

Bron: [CBS StatLine, tabel 83625NED](https://opendata.cbs.nl/statline/#/CBS/nl/dataset/83625NED/table), "Bestaande koopwoningen; gemiddelde verkoopprijzen, regio". Gemeenten worden getoond in de indeling van het laatste jaar; opgeheven gemeenten vallen weg.

## Lokaal draaien

Alleen Python 3.12+ nodig, geen extra pakketten.

```sh
python fetch.py   # haalt data op van CBS -> data/prices.csv
python build.py   # bouwt site/index.html
python -m unittest discover -s tests
```

Open daarna `site/index.html` in je browser.

## Automatisch bijwerken

`.github/workflows/update.yml` haalt elke week nieuwe data op, draait de tests en publiceert de site op GitHub Pages.
