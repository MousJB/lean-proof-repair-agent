"""Success-vs-attempts curve (markdown table and a plain SVG, no plotting library needed)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd"]


def curve(rows: list[dict], max_attempts: int) -> list[float]:
    """Share of problems solved within k attempts, for k = 1..max_attempts."""
    total = len(rows)
    return [sum(1 for r in rows if r["solved_at"] is not None and r["solved_at"] <= k) / total for k in range(1, max_attempts + 1)]


def svg(curves: dict[str, list[float]], title: str) -> str:
    w, h, ml, mb, mt, mr = 560, 340, 56, 48, 40, 150
    pw, ph = w - ml - mr, h - mt - mb
    kmax = max(len(c) for c in curves.values())
    ymax = max(0.1, max(max(c) for c in curves.values()))
    ymax = min(1.0, (int(ymax * 10) + 1) / 10)

    def X(k):
        return ml + (k - 1) / max(1, kmax - 1) * pw

    def Y(v):
        return mt + ph - v / ymax * ph

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="12">']
    out.append(f'<rect width="{w}" height="{h}" fill="white"/>')
    out.append(f'<text x="{ml}" y="22" font-size="14" font-weight="bold">{title}</text>')
    for i in range(0, 6):
        v = ymax * i / 5
        out.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e5e5e5"/>')
        out.append(f'<text x="{ml - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{100 * v:.0f}%</text>')
    for k in range(1, kmax + 1):
        out.append(f'<text x="{X(k):.1f}" y="{mt + ph + 18}" text-anchor="middle">{k}</text>')
    out.append(f'<text x="{ml + pw / 2}" y="{h - 8}" text-anchor="middle">attempts allowed</text>')
    for idx, (name, c) in enumerate(curves.items()):
        col = COLORS[idx % len(COLORS)]
        pts = " ".join(f"{X(k):.1f},{Y(v):.1f}" for k, v in enumerate(c, 1))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.5"/>')
        for k, v in enumerate(c, 1):
            out.append(f'<circle cx="{X(k):.1f}" cy="{Y(v):.1f}" r="3.5" fill="{col}"/>')
        ly = mt + 20 + 20 * idx
        out.append(f'<line x1="{ml + pw + 16}" x2="{ml + pw + 36}" y1="{ly}" y2="{ly}" stroke="{col}" stroke-width="2.5"/>')
        out.append(f'<text x="{ml + pw + 42}" y="{ly + 4}">{name}</text>')
    out.append("</svg>")
    return "\n".join(out)


def main() -> None:
    curves, table = {}, []
    kmax = 1
    for path in sorted((ROOT / "results").glob("*.jsonl")):
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if not rows:
            continue
        kmax = max(kmax, max(len(r["attempts"]) for r in rows))
        curves[path.stem] = rows
    if not curves:
        raise SystemExit("No results yet: run repairagent.run first.")
    curves = {k: curve(v, kmax) for k, v in curves.items()}
    table = ["| Run | " + " | ".join(f"≤{k}" for k in range(1, kmax + 1)) + " |", "|---|" + "---|" * kmax]
    for name, c in curves.items():
        table.append(f"| {name} | " + " | ".join(f"{100 * v:.0f}%" for v in c) + " |")
    text = "# Results\n\nShare of problems solved within k attempts.\n\n" + "\n".join(table) + "\n"
    (ROOT / "results" / "summary.md").write_text(text, encoding="utf-8")
    (ROOT / "results" / "curve.svg").write_text(svg(curves, "miniF2F subset: success vs attempts"), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
