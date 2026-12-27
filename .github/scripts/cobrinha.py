#!/usr/bin/env python3
"""Gera a cobrinha das contribuições: ela cresce a cada commit comido
e o quadradinho some quando ela passa. Saída: SVG animado claro e escuro."""
import json, os, re, sys, urllib.request

USER = os.environ.get("GITHUB_USER", "ravenastar-js")
PITCH, CELL = 16, 12
START_LEN = 4          # tamanho inicial da cobrinha, em quadradinhos
MAX_LEN = 32           # tamanho máximo: cresce aos poucos até aqui
STEP_MS = 90           # tempo por passo
TEXT_MS = 6000         # tempo da escrita XRAV M13 no fim, antes de recomeçar

# letras 5x7 da escrita final
FONT = {
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
}
WORD = "XRAV M13"

THEMES = {
    "github-contribution-grid-snake.svg": {
        "snake": "#2fbf71",
        "dots": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
        "eye": "#0c1a13",
    },
    "github-contribution-grid-snake-dark.svg": {
        "snake": "#6effa8",
        "dots": ["#0c1a13", "#123524", "#1d5c3a", "#2fbf71", "#6effa8"],
        "eye": "#0c1a13",
    },
}

def fetch_grid():
    """Grade semanas x 7 dias com nível 0-4, via GraphQL (token) ou HTML público."""
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        query = """query($login:String!){user(login:$login){contributionsCollection{
          contributionCalendar{weeks{contributionDays{contributionLevel weekday}}}}}}"""
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": query, "variables": {"login": USER}}).encode(),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        data = json.load(urllib.request.urlopen(req, timeout=30))
        weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        levels = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
                  "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
        grid = {}
        for x, week in enumerate(weeks):
            for day in week["contributionDays"]:
                grid[(x, day["weekday"])] = levels[day["contributionLevel"]]
        return grid, len(weeks)
    req = urllib.request.Request(f"https://github.com/users/{USER}/contributions",
                                 headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode()
    cells = re.findall(r'data-date="([\d-]+)"[^>]*data-level="(\d)"', html)
    if not cells:
        cells = [(d, l) for l, d in re.findall(r'data-level="(\d)"[^>]*data-date="([\d-]+)"', html)]
    import datetime
    dates = sorted((datetime.date.fromisoformat(d), int(l)) for d, l in cells)
    first = dates[0][0] - datetime.timedelta(days=(dates[0][0].weekday() + 1) % 7)
    grid, cols = {}, 0
    for date, level in dates:
        x = (date - first).days // 7
        y = (date.weekday() + 1) % 7
        grid[(x, y)] = level
        cols = max(cols, x + 1)
    return grid, cols

def route(cols):
    """Caminho horizontal, linha a linha, com entrada e saída."""
    pts = [(-START_LEN + i, 0) for i in range(START_LEN)]  # entra pela esquerda
    for y in range(7):
        cols_range = range(cols) if y % 2 == 0 else range(cols - 1, -1, -1)
        pts += [(x, y) for x in cols_range]
    last = pts[-1]
    pts += [(last[0] + i, last[1]) for i in range(1, MAX_LEN + 3)]  # sai inteira pela direita
    return pts

def word_cells(cols):
    """Quadradinhos que formam a palavra final, centrados na grade."""
    width = sum(3 if ch == " " else 5 for ch in WORD) + len(WORD) - 1
    x0 = max(0, (cols - width) // 2)
    cells, x = set(), x0
    for ch in WORD:
        if ch == " ":
            x += 4
            continue
        for y, row in enumerate(FONT[ch]):
            for dx, px in enumerate(row):
                if px == "#":
                    cells.add((x + dx, y))
        x += 6
    return cells

def center(p):
    return (p[0] * PITCH + PITCH // 2, p[1] * PITCH + PITCH // 2)

def build_svg(grid, cols, theme):
    pts = route(cols)
    n = len(pts)
    total_ms = n * STEP_MS + TEXT_MS
    frac = lambda i: f"{i * STEP_MS / total_ms:.5f}"
    total_food = sum(1 for v in grid.values() if v > 0)
    eaten, lengths = 0, []
    for p in pts:
        if grid.get(p, 0) > 0:
            eaten += 1
        grown = START_LEN + (MAX_LEN - START_LEN) * eaten / max(total_food, 1)
        lengths.append(round(grown) * PITCH)
    path_d = "M" + " L".join(f"{center(p)[0]} {center(p)[1]}" for p in pts)
    total_len = (n - 1) * PITCH
    dash = ";".join(f"{lengths[i]} {total_len}" for i in range(n))
    offset = ";".join(str(lengths[i] - i * PITCH) for i in range(n))
    times = ";".join(frac(i) for i in range(n))
    eat_step = {}
    for i, p in enumerate(pts):
        if grid.get(p, 0) > 0:
            eat_step[p] = i
    word = word_cells(cols)
    text_start = n * STEP_MS
    cells = []
    for x in range(cols):
        for y in range(7):
            level = grid.get((x, y), 0)
            color = theme["dots"][level]
            rect = (f'<rect x="{x*PITCH+2}" y="{y*PITCH+2}" width="{CELL}" height="{CELL}" '
                    f'rx="2" fill="{color}">')
            phases = [(0, color)]
            if level > 0:
                phases.append((eat_step[(x, y)] * STEP_MS, theme["dots"][0]))
            if (x, y) in word:
                reveal = text_start + x * 45  # a escrita acende da esquerda para a direita
                phases.append((reveal, theme["snake"]))
            if len(phases) > 1:
                values = ";".join(c for _, c in phases)
                key_times = ";".join(f"{t / total_ms:.5f}" for t, _ in phases)
                rect += (f'<animate attributeName="fill" calcMode="discrete" '
                         f'values="{values}" keyTimes="{key_times}" '
                         f'dur="{total_ms}ms" repeatCount="indefinite"/>')
            cells.append(rect + "</rect>")
    key_points = ";".join(f"{i/(n-1):.5f}" for i in range(n))
    w, h = cols * PITCH, 7 * PITCH
    return f'''<svg viewBox="-16 -16 {w+32} {h+32}" width="{w+32}" height="{h+32}" xmlns="http://www.w3.org/2000/svg">
<desc>Cobrinha das contribuições de {USER}: cresce a cada commit comido</desc>
{''.join(cells)}
<path d="{path_d}" fill="none" stroke="{theme["snake"]}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{lengths[0]} {total_len}" stroke-dashoffset="{lengths[0]}">
<animate attributeName="stroke-dasharray" values="{dash};{lengths[-1]} {total_len}" keyTimes="{times};1" dur="{total_ms}ms" repeatCount="indefinite"/>
<animate attributeName="stroke-dashoffset" values="{offset};{lengths[-1]-(n-1)*PITCH}" keyTimes="{times};1" dur="{total_ms}ms" repeatCount="indefinite"/>
</path>
<g>
<rect x="-7.5" y="-7.5" width="15" height="15" rx="5" fill="{theme["snake"]}"/>
<circle cx="-3" cy="-2" r="1.7" fill="{theme["eye"]}"/>
<circle cx="3" cy="-2" r="1.7" fill="{theme["eye"]}"/>
<animateMotion path="{path_d}" keyPoints="{key_points};1" keyTimes="{times};1" calcMode="linear" dur="{total_ms}ms" repeatCount="indefinite"/>
</g>
</svg>
'''

def main():
    if "--grid-json" in sys.argv:
        raw = json.load(open(sys.argv[sys.argv.index("--grid-json") + 1]))
        grid = {tuple(map(int, k.split(","))): v for k, v in raw.items()}
        cols = max(x for x, _ in grid) + 1
    else:
        grid, cols = fetch_grid()
    os.makedirs("dist", exist_ok=True)
    for name, theme in THEMES.items():
        svg = build_svg(grid, cols, theme)
        with open(os.path.join("dist", name), "w") as f:
            f.write(svg)
        print(name, len(svg), "bytes")

if __name__ == "__main__":
    main()
