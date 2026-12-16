import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import build  # noqa: E402
import fetch  # noqa: E402


def raw(code, period, price):
    return {"RegioS": code.ljust(6), "Perioden": period, "GemiddeldeVerkoopprijs_1": price}


class ToRecordsTest(unittest.TestCase):
    def test_cleans_codes_names_and_types(self):
        rows = [raw("GM0307", "2025JJ00", 551639), raw("PV26", "2025JJ00", 500000)]
        recs = fetch.to_records(rows, {"GM0307": "Amersfoort", "PV26": "Utrecht (PV)"})
        self.assertEqual(
            recs[0], {"code": "GM0307", "naam": "Amersfoort", "type": "gemeente", "jaar": 2025, "prijs": 551639}
        )
        self.assertEqual(recs[1]["type"], "provincie")

    def test_skips_missing_prices_and_non_yearly_periods(self):
        rows = [raw("GM0307", "2025JJ00", None), raw("GM0307", "2025KW01", 1)]
        self.assertEqual(fetch.to_records(rows, {}), [])


class BuildRegionsTest(unittest.TestCase):
    def rec(self, code, typ, jaar, prijs):
        return {"code": code, "naam": code, "type": typ, "jaar": jaar, "prijs": prijs}

    def test_changes_and_merged_municipalities(self):
        records = [
            self.rec("NL01", "land", 2020, 100),
            self.rec("NL01", "land", 2024, 200),
            self.rec("NL01", "land", 2025, 220),
            # Merged away before 2025: must not show up.
            self.rec("GM0001", "gemeente", 2020, 50),
            # Only exists in 2025: no change figures.
            self.rec("GM0002", "gemeente", 2025, 80),
        ]
        latest, regions = build.build_regions(records)
        self.assertEqual(latest, 2025)
        self.assertEqual([r["code"] for r in regions], ["NL01", "GM0002"])
        nl = regions[0]
        self.assertEqual((nl["d1"], nl["d5"]), (10.0, 120.0))
        self.assertEqual(nl["jaren"], [2020, 2024, 2025])
        self.assertEqual((regions[1]["d1"], regions[1]["d5"]), (None, None))

    def test_render_embeds_valid_json_that_cannot_close_the_script(self):
        regions = [{"naam": "</script><b>x", "type": "land"}]
        html = build.render(2025, regions, '<script id="data">__DATA__</script> __JAAR__')
        body = re.search(r'<script id="data">(.*)</script>', html, re.S).group(1)
        self.assertNotIn("</script>", body)
        self.assertEqual(json.loads(body)["regios"][0]["naam"], "</script><b>x")
        self.assertTrue(html.endswith("2025"))


class AddExtraTest(unittest.TestCase):
    def test_mix_correction_and_tenure(self):
        regions = [
            {"code": "NL01", "type": "land", "prijs": 300},
            # Only detached homes, priced exactly at the national detached price:
            # pricier than average, but 0% once corrected for the mix.
            {"code": "GM0001", "type": "gemeente", "prijs": 400},
            {"code": "GM0002", "type": "gemeente", "prijs": 220},
        ]
        extra = {
            "mix": {"jaar": 2026, "regios": {
                "NL01": {"appartement": 50, "vrijstaand": 50},
                "GM0001": {"vrijstaand": 100},
                "GM0002": {"appartement": 100},
            }},
            "huur": {"jaar": 2025, "regios": {"GM0001": {"koop": 80, "huur": 20, "corporatie": 15, "particulier": 5}}},
            "typeprijs": {"jaar": 2025, "prijzen": {"totaal": 300, "appartement": 200, "vrijstaand": 400}},
            "lasten": {"jaar": 2024, "regios": {"GM0002": {"huurder": 700, "corporatie": 500}}},
        }
        info = build.add_extra(regions, extra)
        nl, a, b = regions
        self.assertEqual(nl["gecorr"], 0.0)
        self.assertEqual(a["verwacht"], 400)
        self.assertEqual(a["gecorr"], 0.0)
        self.assertEqual(b["gecorr"], 10.0)
        self.assertEqual(a["huur"]["huur"], 20)
        self.assertNotIn("huur", b)
        self.assertEqual(info["typejaar"], 2025)
        self.assertEqual(b["lasten"], {"huurder": 700, "corporatie": 500})
        self.assertNotIn("lasten", a)
        self.assertEqual(info["lastenjaar"], 2024)


if __name__ == "__main__":
    unittest.main()


class SeoTest(unittest.TestCase):
    def test_pages_and_sitemap(self):
        import seo
        nl = {"code": "NL01", "naam": "Nederland", "type": "land", "prijs": 400000, "jaren": [2024, 2025], "prijzen": [380000, 400000]}
        g = {"code": "GM0518", "naam": "'s-Gravenhage (gemeente)", "type": "gemeente", "prijs": 450000, "d1": 4.0, "d5": None,
             "d10": None, "rang": 1, "van": 1, "jaren": [2024, 2025], "prijzen": [430000, 450000]}
        out = seo.bestanden([nl, g], 2025)
        self.assertIn("gemeente/s-gravenhage/index.html", out)
        self.assertIn("Huizenprijs &#x27;s-Gravenhage", out["gemeente/s-gravenhage/index.html"])
        self.assertIn("gemeente/s-gravenhage/</loc>", out["sitemap.xml"])
        self.assertIn("Sitemap:", out["robots.txt"])
