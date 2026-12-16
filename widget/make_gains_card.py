"""Build gains-card.svg: baseline -> latest score per skill, from type=test evidence in skills.json.
Usage: python make_gains_card.py [skills.json] [out.svg] [--all]"""
import json, html, sys, pathlib
here = pathlib.Path(__file__).parent
pos = [x for x in sys.argv[1:] if not x.startswith("--")]  # so --all is not read as a path
src = pathlib.Path(pos[0]) if len(pos) > 0 else here.parent / "skills.json"
out = pathlib.Path(pos[1]) if len(pos) > 1 else here / "gains-card.svg"
d = json.loads(src.read_text())
rows = []
pub = set(d.get("visibility", {}).get("public", ["technical"]))
for s in d["skills"]:
    if "--all" not in sys.argv and not (s.get("category") in pub or s.get("public")): continue
    by = {}
    for e in s["evidence"]:
        if e["type"] == "test" and not e.get("ai_allowed", True):
            by.setdefault(e["test_name"], []).append(e)
    for name, es in by.items():
        es.sort(key=lambda e: e["date"])
        a, b = es[0], es[-1]
        hib = a.get("higher_is_better", next((t.get("higher_is_better", True) for t in s.get("tests", []) if t.get("test_name") == name), True))
        better = (b["score"] - a["score"]) * (1 if hib else -1)
        rows.append((s["skill"], name, a, b, better))
W, ROW, TOP = 480, 34, 56
H = TOP + ROW * max(len(rows), 1) + 24
o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI,Helvetica,Arial,sans-serif">',
     '<style>.t{fill:#1f2328}.m{fill:#59636e}@media (prefers-color-scheme:dark){.bg{fill:#0d1117;stroke:#30363d}.t{fill:#e6edf3}.m{fill:#9198a1}}</style>',
     f'<rect class="bg" x=".5" y=".5" width="{W-1}" height="{H-1}" rx="8" fill="#fff" stroke="#d1d9e0"/>',
     '<text class="t" x="16" y="28" font-size="16" font-weight="600">Skill gains (tested, no AI)</text>',
     '<text class="m" x="16" y="44" font-size="11">First score → latest score on the same test</text>']
if not rows:
    o.append(f'<text class="m" x="16" y="{TOP+16}" font-size="12">No tests logged yet.</text>')
for i, (sk, tn, a, b, better) in enumerate(rows):
    y = TOP + i * ROW
    col = "#1a7f37" if better > 0 else ("#cf222e" if better < 0 else "#59636e")
    mx = f'/{a["max_score"]:g}' if a.get("max_score") else ""
    o += [f'<text class="t" x="16" y="{y+13}" font-size="12" font-weight="600">{html.escape(sk)}</text>',
          f'<text class="m" x="16" y="{y+27}" font-size="11">{html.escape(tn if len(tn)<=28 else tn[:27]+"…")} · {a["date"][:7]} → {b["date"][:7]}</text>',
          f'<text class="m" x="330" y="{y+20}" font-size="13" text-anchor="end">{a["score"]:g}{mx}</text>',
          f'<text x="350" y="{y+20}" font-size="13" fill="{col}" text-anchor="middle">→</text>',
          f'<text x="{W-16}" y="{y+20}" font-size="15" font-weight="600" fill="{col}" text-anchor="end">{b["score"]:g}{mx}</text>']
o.append(f'<text class="m" x="16" y="{H-10}" font-size="10">Updated {d["updated"]} · greiye.github.io/skills-cv</text></svg>')
out.write_text("\n".join(o)); print(len(rows), "rows")
