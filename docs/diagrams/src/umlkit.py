"""umlkit — a tiny SVG toolkit for clean, hand-laid-out UML diagrams.

Every element is placed explicitly, so diagrams stay aligned and readable.
Usage: build a Diagram, add elements, then call save("name") to write
name.svg and name.png next to the src/ folder.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

NAVY = "#1B2A6B"
BLUE = "#4A63B5"
FILL = "#EEF2FB"
PANEL = "#FAFBFD"
TEXT = "#1B2A6B"
MUTED = "#5A6478"
FONT = "Inter, 'Segoe UI', Arial, sans-serif"


def _text_width(text: str, size: float) -> float:
    return max(len(line) for line in text.split("\n")) * size * 0.56


@dataclass
class Node:
    kind: str
    cx: float
    cy: float
    w: float
    h: float

    def anchor(self, tx: float, ty: float) -> tuple[float, float]:
        """Point on this node's outline facing (tx, ty)."""
        dx, dy = tx - self.cx, ty - self.cy
        if dx == 0 and dy == 0:
            return self.cx, self.cy
        if self.kind == "ellipse":
            a, b = self.w / 2, self.h / 2
            t = 1 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
            return self.cx + dx * t, self.cy + dy * t
        hw, hh = self.w / 2, self.h / 2
        t = min(hw / abs(dx) if dx else math.inf, hh / abs(dy) if dy else math.inf)
        return self.cx + dx * t, self.cy + dy * t


class Diagram:
    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self.back: list[str] = []
        self.lines: list[str] = []
        self.front: list[str] = []
        self.labels: list[str] = []

    # ---------- text ----------
    def _text(self, x, y, text, size=15, weight=500, color=TEXT, anchor="middle",
              italic=False, target=None, line_height=1.25):
        target = self.front if target is None else target
        rows = text.split("\n")
        y0 = y - (len(rows) - 1) * size * line_height / 2
        style = "italic" if italic else "normal"
        for i, row in enumerate(rows):
            target.append(
                f'<text x="{x:.1f}" y="{y0 + i * size * line_height:.1f}" font-family="{FONT}" '
                f'font-size="{size}" font-weight="{weight}" font-style="{style}" fill="{color}" '
                f'text-anchor="{anchor}" dominant-baseline="central">{escape(row)}</text>'
            )

    # ---------- shapes ----------
    def boundary(self, x, y, w, h, title):
        self.back.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{PANEL}" '
            f'stroke="{NAVY}" stroke-width="1.6"/>'
        )
        self._text(x + 24, y + 28, title, size=17, weight=700, anchor="start", target=self.back)

    def usecase(self, cx, cy, label, w=None, h=64) -> Node:
        w = w or max(200, _text_width(label, 15) + 56)
        self.front.append(
            f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2:.1f}" ry="{h / 2}" fill="{FILL}" '
            f'stroke="{NAVY}" stroke-width="1.4"/>'
        )
        self._text(cx, cy, label, size=15)
        return Node("ellipse", cx, cy, w, h)

    def actor(self, cx, cy, label) -> Node:
        """Stick figure centred on (cx, cy); label below."""
        s = NAVY
        self.front += [
            f'<circle cx="{cx}" cy="{cy - 34}" r="11" fill="{FILL}" stroke="{s}" stroke-width="1.6"/>',
            f'<line x1="{cx}" y1="{cy - 23}" x2="{cx}" y2="{cy + 8}" stroke="{s}" stroke-width="1.6"/>',
            f'<line x1="{cx - 18}" y1="{cy - 12}" x2="{cx + 18}" y2="{cy - 12}" stroke="{s}" stroke-width="1.6"/>',
            f'<line x1="{cx}" y1="{cy + 8}" x2="{cx - 14}" y2="{cy + 32}" stroke="{s}" stroke-width="1.6"/>',
            f'<line x1="{cx}" y1="{cy + 8}" x2="{cx + 14}" y2="{cy + 32}" stroke="{s}" stroke-width="1.6"/>',
        ]
        rows = label.count("\n") + 1
        self._text(cx, cy + 52 + (rows - 1) * 9, label, size=15, weight=600, color="#222B3A")
        return Node("rect", cx, cy, 44, 70)

    def system(self, cx, cy, label, w=None, h=72) -> Node:
        """External system shown as a box with the «sistem» stereotype."""
        w = w or max(180, _text_width(label, 15) + 48)
        x, y = cx - w / 2, cy - h / 2
        self.front.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="8" fill="#FFFFFF" '
            f'stroke="{NAVY}" stroke-width="1.4"/>'
        )
        self._text(cx, y + 18, "«sistem»", size=12, weight=500, color=MUTED, italic=True)
        self._text(cx, cy + 9, label, size=15, weight=600)
        return Node("rect", cx, cy, w, h)

    def note(self, x, y, w, text, size=13.5):
        rows = text.split("\n")
        h = len(rows) * size * 1.35 + 24
        f = 14
        self.front.append(
            f'<path d="M{x},{y} H{x + w - f} L{x + w},{y + f} V{y + h} H{x} Z" fill="#FFF8E7" '
            f'stroke="#C9A24A" stroke-width="1.2"/>'
            f'<path d="M{x + w - f},{y} V{y + f} H{x + w}" fill="none" stroke="#C9A24A" stroke-width="1.2"/>'
        )
        self._text(x + 14, y + h / 2, text, size=size, weight=400, color="#5B4A1E", anchor="start",
                   line_height=1.35)

    # ---------- connectors ----------
    def _endpoints(self, a: Node, b: Node, via=None):
        first = via[0] if via else (b.cx, b.cy)
        last = via[-1] if via else (a.cx, a.cy)
        p1 = a.anchor(*first)
        p2 = b.anchor(*last)
        return [p1, *(via or []), p2]

    def _path(self, pts, dashed, arrow):
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        marker = ' marker-end="url(#open)"' if arrow else ""
        self.lines.append(f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="1.5"{dash}{marker}/>')

    def assoc(self, a: Node, b: Node, via=None):
        """Actor–use case association (plain line)."""
        self._path(self._endpoints(a, b, via), dashed=False, arrow=False)

    def depend(self, a: Node, b: Node, stereotype: str, condition: str | None = None,
               at: float = 0.5, via=None, offset=(0, 0)):
        """«include» / «extend» dependency from a to b, labelled at fraction `at`."""
        pts = self._endpoints(a, b, via)
        self._path(pts, dashed=True, arrow=True)
        # label position along the polyline
        segs = list(zip(pts, pts[1:]))
        lengths = [math.dist(p, q) for p, q in segs]
        target = sum(lengths) * at
        for (p, q), L in zip(segs, lengths):
            if target <= L:
                k = target / L if L else 0
                lx, ly = p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k
                break
            target -= L
        lx, ly = lx + offset[0], ly + offset[1]
        label = f"«{stereotype}»" + (f"\n[{condition}]" if condition else "")
        w = _text_width(label, 13) + 12
        rows = label.count("\n") + 1
        h = rows * 13 * 1.3 + 6
        self.labels.append(
            f'<rect x="{lx - w / 2:.1f}" y="{ly - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'rx="4" fill="{PANEL}"/>'
        )
        self._text(lx, ly, label, size=13, weight=500, color=BLUE, target=self.labels, line_height=1.3)

    # ---------- output ----------
    def svg(self) -> str:
        defs = (
            '<defs><marker id="open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" '
            'markerHeight="12" orient="auto-start-reverse"><path d="M1,1 L11,6 L1,11" fill="none" '
            f'stroke="{BLUE}" stroke-width="1.5"/></marker></defs>'
        )
        body = "\n".join(self.back + self.lines + self.front + self.labels)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}">{defs}'
            f'<rect width="100%" height="100%" fill="#FFFFFF"/>\n{body}\n</svg>'
        )

    def save(self, name: str, scale: float = 2.0):
        out = Path(__file__).resolve().parent.parent
        svg = self.svg()
        (out / f"{name}.svg").write_text(svg, encoding="utf-8")
        try:
            import cairosvg

            cairosvg.svg2png(bytestring=svg.encode("utf-8"), write_to=str(out / f"{name}.png"), scale=scale)
        except Exception as exc:  # cairosvg or the Cairo library missing (common on Windows)
            print(f"PNG skipped ({exc.__class__.__name__}): wrote SVG only")
        print(f"wrote {name}.svg / {name}.png")
