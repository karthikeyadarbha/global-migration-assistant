"""Draw the page background: flight paths from India to each destination.

Run with: python scripts/background.py
Built from the map on the Ask page, whose outlines are Natural Earth's and in
the public domain. The drawing is this project's own.
"""

import math
import random
import re
from pathlib import Path

WEB = Path(__file__).parents[1] / "app" / "web"
WIDTH, HEIGHT, TOP = 1000, 625, 150  # 16:10; the map sits below the header
PLANE = "M7 0L1.5-1.2-2-7-3.6-7-2-1.3-5-1-6.4-3-7.4-3-6.6 0-7.4 3-6.4 3-5 1-2 1.3-3.6 7-2 7 1.5 1.2Z"


# The page at dusk, and the introduction's map in daylight, so that one does
# not melt into the other.
PALETTES = {
    "flight-routes.svg": dict(
        sky=("#150819", "#3d1440", "#5a1c2e"), stars="#fff", land="#6e2c55",
        shore="#d98aa6", route="#ffc857", glow="#ffc857", pin="#ffe3a3",
        plane="#fff", home="#5fe0b0"),
    "flight-routes-intro.svg": dict(
        sky=("#8fd3d0", "#5fb8b9", "#3b9aa3"), stars="none", land="#f4e4bc",
        shore="#a8895a", route="#c2410c", glow="#e8590c", pin="#9a2c0c",
        plane="#4a1a45", home="#12664f"),
}


def draw(tone: dict) -> str:
    source = (WEB / "templates" / "_world_map.svg").read_text(encoding="utf-8")
    land = re.search(r'<path class="land" d="([^"]+)"', source)[1]
    home = tuple(map(float, re.search(
        r'class="home" cx="([\d.]+)" cy="([\d.]+)"', source).groups()))
    places = [(float(x), float(y)) for x, y in re.findall(
        r'class="pin" cx="([\d.]+)" cy="([\d.]+)"', source)]

    chance = random.Random(31)  # the same sky on every run
    stars = "".join(
        f'<circle cx="{chance.uniform(0, WIDTH):.0f}" cy="{chance.uniform(0, HEIGHT):.0f}" '
        f'r="{chance.choice((0.5, 0.7, 1.0))}" opacity="{chance.uniform(.2, .7):.2f}"/>'
        for _ in range(140))

    paths, planes, flying = [], [], []
    for x, y in places:
        # The farther the place, the higher the arc.
        away = math.dist(home, (x, y))
        cx, cy = (home[0] + x) / 2, min(home[1], y) - away * .28
        paths.append(f'<path d="M{home[0]} {home[1]}Q{cx:.0f} {cy:.0f} {x} {y}"/>')
        t = .62
        px, py = ((1 - t) ** 2 * a + 2 * (1 - t) * t * c + t * t * b
                  for a, c, b in ((home[0], cx, x), (home[1], cy, y)))
        # One plane serves routes that run together.
        if any(math.dist((px, py), other) < 60 for other in flying):
            continue
        flying.append((px, py))
        dx, dy = (2 * (1 - t) * (c - a) + 2 * t * (b - c)
                  for a, c, b in ((home[0], cx, x), (home[1], cy, y)))
        turn = math.degrees(math.atan2(dy, dx))
        planes.append(
            f'<path transform="translate({px:.0f} {py:.0f}) rotate({turn:.0f}) '
            f'scale(.95)" d="{PLANE}"/>')
    pins = "".join(
        f'<circle cx="{x}" cy="{y}" r="7" fill="{tone["glow"]}" opacity=".25"/>'
        f'<circle cx="{x}" cy="{y}" r="2.4" fill="{tone["pin"]}"/>' for x, y in places)

    top, middle, bottom = tone["sky"]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        'preserveAspectRatio="xMidYMid slice">'
        '<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{top}"/><stop offset=".55" stop-color="{middle}"/>'
        f'<stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#sky)"/>'
        f'<g fill="{tone["stars"]}">{stars}</g>'
        f'<g transform="translate(0 {TOP})">'
        f'<path d="{land}" fill="{tone["land"]}" stroke="{tone["shore"]}" stroke-width=".6"/>'
        f'<g fill="none" stroke="{tone["route"]}" stroke-width="1" stroke-dasharray="5 4" '
        f'opacity=".85">{"".join(paths)}</g>'
        f'{pins}<g fill="{tone["plane"]}">{"".join(planes)}</g>'
        f'<circle cx="{home[0]}" cy="{home[1]}" r="11" fill="{tone["home"]}" opacity=".3"/>'
        f'<circle cx="{home[0]}" cy="{home[1]}" r="4.5" fill="{tone["home"]}"/>'
        '</g></svg>\n')


if __name__ == "__main__":
    for name, tone in PALETTES.items():
        (WEB / "static" / name).write_text(draw(tone), encoding="utf-8")
