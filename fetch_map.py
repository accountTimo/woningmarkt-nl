"""Download municipality borders from PDOK and turn them into light SVG paths.

Source: PDOK "CBS gebiedsindelingen", generalised municipalities of 2025, in
Rijksdriehoek coordinates (metres). Writes data/kaart.json: {"viewBox": ..., "paden": {code: d}}.
"""

import json
import sys
import urllib.request
from pathlib import Path

YEAR = 2025
URL = (
    f"https://service.pdok.nl/cbs/gebiedsindelingen/{YEAR}/wfs/v1_0"
    "?request=GetFeature&service=WFS&version=2.0.0"
    "&typeName=gemeente_gegeneraliseerd&outputFormat=json&srsName=EPSG:28992"
)
OUT = Path(__file__).parent / "data" / "kaart.json"
GRID = 250  # metres; snap points to this grid to keep the file small
SCALE = 1000  # SVG units are kilometres


def perpendicular(p, a, b):
    (x, y), (x1, y1), (x2, y2) = p, a, b
    dx, dy = x2 - x1, y2 - y1
    if dx == dy == 0:
        return ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / (dx * dx + dy * dy) ** 0.5


def simplify(points, tolerance):
    """Douglas-Peucker line simplification (iterative)."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        lo, hi = stack.pop()
        best, idx = 0.0, None
        for i in range(lo + 1, hi):
            d = perpendicular(points[i], points[lo], points[hi])
            if d > best:
                best, idx = d, i
        if idx is not None and best > tolerance:
            keep[idx] = True
            stack += [(lo, idx), (idx, hi)]
    return [p for p, k in zip(points, keep) if k]


def ring_to_path(ring, max_y):
    pts = []
    for x, y in ring:
        p = (round(x / GRID) * GRID, round(y / GRID) * GRID)
        if not pts or p != pts[-1]:
            pts.append(p)
    pts = simplify(pts, GRID * 1.2)
    if len(pts) < 4:
        return ""
    # Flip y: RD grows north, SVG grows down.
    coords = [f"{x / SCALE:g},{(max_y - y) / SCALE:g}" for x, y in pts]
    return "M" + "L".join(coords) + "Z"


def polygons(geometry):
    if geometry["type"] == "Polygon":
        return [geometry["coordinates"]]
    return geometry["coordinates"]


def build(features):
    xs, ys = [], []
    for f in features:
        for poly in polygons(f["geometry"]):
            for x, y in poly[0]:
                xs.append(x)
                ys.append(y)
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    paths = {}
    for f in features:
        d = "".join(
            ring_to_path(ring, max_y)
            for poly in polygons(f["geometry"])
            for ring in poly
        )
        if d:
            paths[f["properties"]["statcode"]] = d
    view_box = [round(min_x / SCALE, 1), 0, round((max_x - min_x) / SCALE, 1), round((max_y - min_y) / SCALE, 1)]
    return {"jaar": YEAR, "viewBox": view_box, "paden": paths}


def main() -> int:
    with urllib.request.urlopen(URL, timeout=120) as resp:
        features = json.load(resp)["features"]
    if not features:
        print("No municipalities received from PDOK", file=sys.stderr)
        return 1
    kaart = build(features)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(kaart, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(kaart['paden'])} municipalities ({OUT.stat().st_size // 1024} KB) to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
