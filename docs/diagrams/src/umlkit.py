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


def _rounded(pts, r=10.0) -> str:
    """SVG path through pts with softly rounded corners at every bend."""
    pts = [(float(x), float(y)) for x, y in pts]
    if len(pts) < 3:
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    d = [f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for prev, cur, nxt in zip(pts, pts[1:], pts[2:]):
        l1, l2 = math.dist(prev, cur), math.dist(cur, nxt)
        k = min(r, l1 / 2, l2 / 2)
        if k < 0.5:
            d.append(f"L{cur[0]:.1f},{cur[1]:.1f}")
            continue
        ax = cur[0] + (prev[0] - cur[0]) * k / l1
        ay = cur[1] + (prev[1] - cur[1]) * k / l1
        bx = cur[0] + (nxt[0] - cur[0]) * k / l2
        by = cur[1] + (nxt[1] - cur[1]) * k / l2
        d.append(f"L{ax:.1f},{ay:.1f} Q{cur[0]:.1f},{cur[1]:.1f} {bx:.1f},{by:.1f}")
    d.append(f"L{pts[-1][0]:.1f},{pts[-1][1]:.1f}")
    return " ".join(d)


# 24×24 line icons (stroke only), drawn inside small badges on boxes
ICONS = {
    "bot": "M6,9 h12 a2,2 0 0 1 2,2 v7 a2,2 0 0 1 -2,2 h-12 a2,2 0 0 1 -2,-2 v-7 a2,2 0 0 1 2,-2 Z "
           "M12,9 V5 M12,4 m-1.3,0 a1.3,1.3 0 1 0 2.6,0 a1.3,1.3 0 1 0 -2.6,0 M9,14 v1 M15,14 v1 M2,13 v3 M22,13 v3",
    "server": "M4,4 h16 v6 h-16 Z M4,14 h16 v6 h-16 Z M7.5,7 h.5 M7.5,17 h.5 M11,7 h6 M11,17 h6",
    "key": "M8,15 m-4,0 a4,4 0 1 0 8,0 a4,4 0 1 0 -8,0 M11,12 L20,3 M16,7 l3,3 M14,9 l2,2",
    "shield": "M12,3 L20,6 V11 C20,16 16.5,19.5 12,21 C7.5,19.5 4,16 4,11 V6 Z M8.5,12 l2.5,2.5 l4.5,-5",
    "scan": "M4,8 V5 a1,1 0 0 1 1,-1 h3 M16,4 h3 a1,1 0 0 1 1,1 v3 M20,16 v3 a1,1 0 0 1 -1,1 h-3 "
            "M8,20 H5 a1,1 0 0 1 -1,-1 v-3 M8,10 h8 M8,14 h5",
    "approve": "M9,8 m-3.5,0 a3.5,3.5 0 1 0 7,0 a3.5,3.5 0 1 0 -7,0 M3,20 c0,-4 2.7,-6 6,-6 c1.6,0 3,.4 4,1.3 "
               "M15,17.5 l2,2 l4,-4.5",
    "route": "M4,12 h6 M10,12 C13,12 13,6 16,6 h4 M10,12 C13,12 13,18 16,18 h4 M17,3 l3,3 l-3,3 M17,15 l3,3 l-3,3",
    "log": "M6,3 h9 l4,4 v14 h-13 Z M15,3 v4 h4 M9,11 h7 M9,14.5 h7 M9,18 h4",
    "pulse": "M3,12 h4 l2.5,-6 l4,12 l2.5,-6 h5",
    "api": "M8.5,7 L3.5,12 L8.5,17 M15.5,7 L20.5,12 L15.5,17 M13.5,5 L10.5,19",
    "db": "M12,6 m-7,0 a7,2.6 0 1 0 14,0 a7,2.6 0 1 0 -14,0 M5,6 v12 c0,1.4 3.1,2.6 7,2.6 s7,-1.2 7,-2.6 V6 "
          "M5,12 c0,1.4 3.1,2.6 7,2.6 s7,-1.2 7,-2.6",
    "user": "M12,8 m-4,0 a4,4 0 1 0 8,0 a4,4 0 1 0 -8,0 M4,21 c0,-4.4 3.6,-7 8,-7 s8,2.6 8,7",
    "cloud": "M7,19 a4.5,4.5 0 0 1 -.5,-9 a6,6 0 0 1 11.5,1.5 a3.8,3.8 0 0 1 -.5,7.5 Z",
    "box": "M12,3 L20,7.5 V16.5 L12,21 L4,16.5 V7.5 Z M4,7.5 L12,12 L20,7.5 M12,12 V21",
    "window": "M3,5 h18 v14 h-18 Z M3,9 h18 M6,7 h.5 M8.5,7 h.5",
    "brain": "M9,4 a3,3 0 0 0 -3,3 a3,3 0 0 0 -2,5 a3,3 0 0 0 2,5 a3,3 0 0 0 6,1 V5 a2,2 0 0 0 -3,-1 Z "
             "M15,4 a3,3 0 0 1 3,3 a3,3 0 0 1 2,5 a3,3 0 0 1 -2,5 a3,3 0 0 1 -6,1",
    "flask": "M9,3 h6 M10,3 v6 L4.5,18.5 A1.6,1.6 0 0 0 6,21 h12 a1.6,1.6 0 0 0 1.5,-2.5 L14,9 V3 M7,15 h10",
    "dataset": "M4,5 h16 v14 h-16 Z M4,10 h16 M4,14.5 h16 M10,5 v14",
    "attack": "M12,3 L22,20 H2 Z M12,9.5 v5 M12,17 v.5",
    "chart": "M4,20 V4 M4,20 H20 M8,16 v-4 M12,16 v-8 M16,16 v-6",
}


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
        if self.kind == "diamond":
            t = 1 / (abs(dx) / (self.w / 2) + abs(dy) / (self.h / 2))
            return self.cx + dx * t, self.cy + dy * t
        hw, hh = self.w / 2, self.h / 2
        t = min(hw / abs(dx) if dx else math.inf, hh / abs(dy) if dy else math.inf)
        return self.cx + dx * t, self.cy + dy * t


class Diagram:
    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self.top = 0  # set > 0 to trim empty space above the drawing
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

    # ---------- style helpers ----------
    def _shadow(self, x, y, w, h, rx=10, target=None, ellipse=False):
        """Soft two-step drop shadow under a shape."""
        t = self.front if target is None else target
        for dy, op in ((5, 0.05), (2.5, 0.07)):
            if ellipse:
                t.append(f'<ellipse cx="{x + w / 2:.1f}" cy="{y + h / 2 + dy:.1f}" rx="{w / 2:.1f}" '
                         f'ry="{h / 2:.1f}" fill="{NAVY}" fill-opacity="{op}"/>')
            else:
                t.append(f'<rect x="{x:.1f}" y="{y + dy:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
                         f'fill="{NAVY}" fill-opacity="{op}"/>')

    def icon(self, cx, cy, name, size=18, color=NAVY, target=None):
        """Draw a line icon from ICONS centred on (cx, cy)."""
        k = size / 24
        (self.front if target is None else target).append(
            f'<g transform="translate({cx - size / 2:.1f},{cy - size / 2:.1f}) scale({k:.3f})">'
            f'<path d="{ICONS[name]}" fill="none" stroke="{color}" stroke-width="{1.7 / k * k:.2f}" '
            f'stroke-linecap="round" stroke-linejoin="round"/></g>')

    def icon_badge(self, cx, cy, name, r=15, dark=False):
        fill, stroke, col = (NAVY, NAVY, "#FFFFFF") if dark else ("#FFFFFF", NAVY, NAVY)
        self.front.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>')
        self.icon(cx, cy, name, size=r * 1.15, color=col)

    def step_badge(self, cx, cy, n, r=13, color="#C2621B"):
        """Numbered circle marking the order of steps in a pipeline."""
        self.front.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" stroke="#FFFFFF" stroke-width="2"/>')
        self._text(cx, cy + 0.5, str(n), size=12.5, weight=700, color="#FFFFFF")

    # ---------- shapes ----------
    def boundary(self, x, y, w, h, title):
        band = 46
        self.back.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{PANEL}" '
            f'stroke="{NAVY}" stroke-width="1.6"/>'
            f'<path d="M{x},{y + band} V{y + 14} Q{x},{y} {x + 14},{y} H{x + w - 14} Q{x + w},{y} {x + w},{y + 14} '
            f'V{y + band} Z" fill="#E3E9F6" stroke="{NAVY}" stroke-width="1.6"/>'
            f'<rect x="{x + 18}" y="{y + 15}" width="4" height="17" rx="2" fill="{BLUE}"/>'
        )
        self._text(x + 32, y + band / 2, title, size=17, weight=700, anchor="start", target=self.back)

    def usecase(self, cx, cy, label, w=None, h=64) -> Node:
        w = w or max(200, _text_width(label, 15) + 56)
        self._shadow(cx - w / 2, cy - h / 2, w, h, ellipse=True)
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
        self._shadow(x, y, w, h, rx=8)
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
        d = _rounded(pts)
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        marker = ' marker-end="url(#open)"' if arrow else ""
        self.lines.append(f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="1.5"{dash}{marker}/>')

    def line(self, pts):
        """Plain connector segment (e.g. a bus joining several flows)."""
        self._path(pts, dashed=False, arrow=False)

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

    # ---------- architecture / block diagrams ----------
    STYLES = {
        "internal": (FILL, NAVY, TEXT, MUTED),
        "accent": (NAVY, NAVY, "#F4F5F9", "#C9D2EA"),
        "external": ("#FFFFFF", NAVY, TEXT, MUTED),
        "warn": ("#FBEDE2", "#C2621B", "#8A3F0C", "#9A5A2E"),
    }

    def zone(self, x, y, w, h, title, dashed=False):
        """A labelled area grouping related blocks (a layer or subsystem)."""
        if dashed:
            self.back.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#F3F6FC" '
                f'stroke="{BLUE}" stroke-width="1.2" stroke-dasharray="7 5"/>'
                f'<rect x="{x + 16}" y="{y + 16}" width="4" height="16" rx="2" fill="#C2621B"/>'
            )
            self._text(x + 28, y + 24, title, size=14, weight=600, color=NAVY, anchor="start",
                       target=self.back)
            return
        band = 40
        self.back.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{PANEL}" '
            f'stroke="{NAVY}" stroke-width="1.4"/>'
            f'<path d="M{x},{y + band} V{y + 14} Q{x},{y} {x + 14},{y} H{x + w - 14} Q{x + w},{y} {x + w},{y + 14} '
            f'V{y + band} Z" fill="{NAVY}"/>'
        )
        self._text(x + 20, y + band / 2, title, size=15, weight=700, color="#FFFFFF", anchor="start",
                   target=self.back)

    def box(self, x, y, w, h, title, sub=None, style="internal", stereo=None, icon=None,
            step=None) -> Node:
        fill, stroke, tcol, scol = self.STYLES[style]
        dash = ' stroke-dasharray="6 4"' if style == "external" else ""
        if style == "accent":
            fill = "url(#accentGrad)"
        if style != "external":
            self._shadow(x, y, w, h)
        self.front.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.4"{dash}/>'
        )
        cx, cy = x + w / 2, y + h / 2
        lines = []
        if stereo:
            lines.append((f"«{stereo}»", 12, 500, scol, True))
        lines.append((title, 15, 700, tcol, False))
        if sub:
            lines.append((sub, 12.5, 400, scol, False))
        total = sum(s * 1.3 * (t.count("\n") + 1) for t, s, *_ in lines)
        ic = 26 if icon else 0
        yy = cy - (total + ic) / 2
        if icon:
            self.icon(cx, yy + 10, icon, size=22, color="#FFFFFF" if style == "accent" else BLUE)
            yy += ic
        for t, s, wgt, col, it in lines:
            hh = s * 1.3 * (t.count("\n") + 1)
            self._text(cx, yy + hh / 2, t, size=s, weight=wgt, color=col, italic=it)
            yy += hh
        if step is not None:
            self.step_badge(x + 4, y + 4, step)
        return Node("rect", cx, cy, w, h)

    def cylinder(self, x, y, w, h, title, sub=None) -> Node:
        ry = 12
        self._shadow(x, y + ry, w, h - ry, rx=w / 2 if w < 2 * ry else 14)
        self.front.append(
            f'<path d="M{x},{y + ry} V{y + h - ry} A{w / 2},{ry} 0 0 0 {x + w},{y + h - ry} V{y + ry}" '
            f'fill="{FILL}" stroke="{NAVY}" stroke-width="1.4"/>'
            f'<ellipse cx="{x + w / 2}" cy="{y + ry}" rx="{w / 2}" ry="{ry}" fill="#DCE3F4" '
            f'stroke="{NAVY}" stroke-width="1.4"/>'
        )
        cx, cy = x + w / 2, y + h / 2 + ry / 2
        if sub:
            self._text(cx, cy - 9, title, size=15, weight=700)
            self._text(cx, cy + 12, sub, size=12.5, weight=400, color=MUTED)
        else:
            self._text(cx, cy, title, size=15, weight=700)
        return Node("rect", x + w / 2, y + h / 2, w, h)

    def flow(self, a, b, label=None, via=None, dashed=False, both=False, at=0.5,
             offset=(0, 0), color=None, dark_label=False):
        """Solid data/control flow arrow. a and b may be Nodes or (x, y) points."""
        def pt(n, toward):
            return n if isinstance(n, tuple) else n.anchor(*toward)
        first = via[0] if via else (b if isinstance(b, tuple) else (b.cx, b.cy))
        last = via[-1] if via else (a if isinstance(a, tuple) else (a.cx, a.cy))
        pts = [pt(a, first), *(via or []), pt(b, last)]
        col = color or BLUE
        d = _rounded(pts)
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        mid = "solid" if col == BLUE else "solidw"
        start = f' marker-start="url(#{mid})"' if both else ""
        self.lines.append(
            f'<path d="{d}" fill="none" stroke="{col}" stroke-width="1.6"{dash} '
            f'marker-end="url(#{mid})"{start}/>'
        )
        if label:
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
            w = _text_width(label, 12.5) + 12
            h = (label.count("\n") + 1) * 12.5 * 1.3 + 6
            bg, fg = (NAVY, "#DCE3F4") if dark_label else ("#FFFFFF", MUTED)
            self.labels.append(
                f'<rect x="{lx - w / 2:.1f}" y="{ly - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
                f'rx="4" fill="{bg}" fill-opacity="0.92"/>'
            )
            self._text(lx, ly, label, size=12.5, weight=500, color=fg, italic=True,
                       target=self.labels, line_height=1.3)

    # ---------- flowchart shapes (ISO 5807 style) ----------
    def terminal(self, cx, cy, text, w=200, h=50) -> Node:
        """Start / end: rounded pill, dark fill."""
        x, y = cx - w / 2, cy - h / 2
        self._shadow(x, y, w, h, rx=h / 2)
        self.front.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{NAVY}"/>')
        self._text(cx, cy, text, size=14.5, weight=700, color="#FFFFFF")
        return Node("rect", cx, cy, w, h)

    def step(self, cx, cy, text, w=260, h=58, style="internal") -> Node:
        """Process step: rectangle."""
        fill, stroke, tcol, _ = self.STYLES[style]
        if style == "accent":
            fill = "url(#accentGrad)"
        x, y = cx - w / 2, cy - h / 2
        self._shadow(x, y, w, h, rx=8)
        self.front.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" '
                          f'stroke="{stroke}" stroke-width="1.5"/>')
        self._text(cx, cy, text, size=14, weight=600, color=tcol)
        return Node("rect", cx, cy, w, h)

    def decision(self, cx, cy, text, w=230, h=110) -> Node:
        """Decision: diamond; label the outgoing arrows Evet / Hayır."""
        pts = f"{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}"
        sh = f"{cx},{cy - h / 2 + 3} {cx + w / 2},{cy + 3} {cx},{cy + h / 2 + 3} {cx - w / 2},{cy + 3}"
        self.front.append(f'<polygon points="{sh}" fill="{NAVY}" fill-opacity="0.08"/>')
        self.front.append(f'<polygon points="{pts}" fill="#FFF6EE" stroke="#C2621B" stroke-width="1.6" '
                          f'stroke-linejoin="round"/>')
        self._text(cx, cy, text, size=13.5, weight=600)
        return Node("diamond", cx, cy, w, h)

    def io(self, cx, cy, text, w=260, h=58) -> Node:
        """Input / output: parallelogram."""
        k = 18
        x, y = cx - w / 2, cy - h / 2
        pts = f"{x + k},{y} {x + w},{y} {x + w - k},{y + h} {x},{y + h}"
        sh = f"{x + k},{y + 3} {x + w},{y + 3} {x + w - k},{y + h + 3} {x},{y + h + 3}"
        self.front.append(f'<polygon points="{sh}" fill="{NAVY}" fill-opacity="0.08"/>')
        self.front.append(f'<polygon points="{pts}" fill="#EEF7F2" stroke="#2E7D5B" stroke-width="1.5" '
                          f'stroke-linejoin="round"/>')
        self._text(cx, cy, text, size=14, weight=600)
        return Node("rect", cx, cy, w, h)

    def legend(self, x, y, items, horizontal=False):
        """items: list of (style, text) with style in internal/accent/external/warn/db."""
        x0 = x
        for i, (style, text) in enumerate(items):
            if horizontal:
                yy = y
                x = x0
                x0 += 26 + 10 + _text_width(text, 13) + 36
            else:
                yy = y + i * 28
            if style == "db":
                self.front.append(f'<rect x="{x}" y="{yy}" width="26" height="18" rx="4" fill="#DCE3F4" stroke="{NAVY}"/>')
            else:
                fill, stroke, *_ = self.STYLES[style]
                dash = ' stroke-dasharray="4 3"' if style == "external" else ""
                self.front.append(
                    f'<rect x="{x}" y="{yy}" width="26" height="18" rx="4" fill="{fill}" stroke="{stroke}"{dash}/>'
                )
            self._text(x + 36, yy + 9, text, size=13, weight=400, color=MUTED, anchor="start")

    # ---------- data flow diagrams (Gane–Sarson notation) ----------
    def process(self, cx, cy, number, name, w=220, h=104) -> Node:
        """DFD process: rounded box, number band on top."""
        x, y = cx - w / 2, cy - h / 2
        band = 28
        self._shadow(x, y, w, h, rx=12)
        self.front.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{FILL}" stroke="{NAVY}" stroke-width="1.5"/>'
            f'<path d="M{x},{y + band} V{y + 12} Q{x},{y} {x + 12},{y} H{x + w - 12} Q{x + w},{y} {x + w},{y + 12} '
            f'V{y + band} Z" fill="{NAVY}" stroke="{NAVY}" stroke-width="1.5"/>'
        )
        self._text(cx, y + band / 2, number, size=13, weight=700, color="#FFFFFF")
        self._text(cx, y + band + (h - band) / 2, name, size=15, weight=600)
        return Node("rect", cx, cy, w, h)

    def store(self, cx, cy, ident, name, w=250, h=44, duplicate=False) -> Node:
        """DFD data store: open-ended box with an ID cell (a repeat gets an extra bar)."""
        x, y = cx - w / 2, cy - h / 2
        idw = 46
        if duplicate:
            self.front.append(f'<line x1="{x + 8}" y1="{y}" x2="{x + 8}" y2="{y + h}" stroke="{NAVY}" stroke-width="1.2"/>')
        self.front.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#DCE3F4" stroke="none"/>'
            f'<path d="M{x + w},{y} H{x} V{y + h} H{x + w}" fill="none" stroke="{NAVY}" stroke-width="1.5"/>'
            f'<line x1="{x + idw}" y1="{y}" x2="{x + idw}" y2="{y + h}" stroke="{NAVY}" stroke-width="1.2"/>'
        )
        self._text(x + idw / 2, cy, ident, size=13, weight=700, color=BLUE)
        self._text(x + idw + (w - idw) / 2, cy, name, size=14.5, weight=600)
        return Node("rect", cx, cy, w, h)

    def entity(self, cx, cy, name, w=180, h=78, duplicate=False) -> Node:
        """DFD external entity: square box with an offset shadow edge."""
        x, y = cx - w / 2, cy - h / 2
        self.front.append(
            f'<rect x="{x + 5}" y="{y + 5}" width="{w}" height="{h}" fill="{NAVY}"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#FFFFFF" stroke="{NAVY}" stroke-width="1.5"/>'
        )
        if duplicate:  # a repeated entity is marked with a diagonal stroke in its corner
            self.front.append(f'<line x1="{x}" y1="{y + 16}" x2="{x + 16}" y2="{y}" stroke="{NAVY}" stroke-width="1.5"/>')
        self._text(cx, cy, name, size=15, weight=700)
        return Node("rect", cx, cy, w, h)

    # ---------- entity–relationship diagrams (crow's foot notation) ----------
    def table(self, x, y, name, columns, w=270) -> Node:
        """columns: list of (name, type, key) with key in '', 'PK', 'FK', 'PK,FK'."""
        head, row = 38, 26
        h = head + row * len(columns) + 8
        self._shadow(x, y, w, h, rx=8)
        self.front.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#FFFFFF" stroke="{NAVY}" stroke-width="1.5"/>'
            f'<path d="M{x},{y + head} V{y + 8} Q{x},{y} {x + 8},{y} H{x + w - 8} Q{x + w},{y} {x + w},{y + 8} '
            f'V{y + head} Z" fill="{NAVY}"/>'
        )
        self._text(x + w / 2, y + head / 2, name, size=15, weight=700, color="#F4F5F9")
        for i, (col, typ, key) in enumerate(columns):
            cy = y + head + 4 + row * i + row / 2
            if i % 2:
                self.front.append(f'<rect x="{x + 1}" y="{cy - row / 2}" width="{w - 2}" height="{row}" fill="#F3F5FA"/>')
            if key:
                color = "#C2621B" if "PK" in key else BLUE
                self._text(x + 26, cy, key, size=11, weight=700, color=color)
            self._text(x + 52, cy, col, size=13.5, weight=600 if "PK" in key else 400,
                       color=TEXT, anchor="start")
            self._text(x + w - 14, cy, typ, size=12, weight=400, color=MUTED, anchor="end")
        return Node("rect", x + w / 2, y + h / 2, w, h)

    def _card_marker(self, p, q, kind):
        """Crow's-foot marker at point p (on the table edge); q is the previous point on the line."""
        dx, dy = p[0] - q[0], p[1] - q[1]
        L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L          # unit vector pointing into the table
        nx, ny = -uy, ux                  # perpendicular
        s = []
        def at(dist):
            return p[0] - ux * dist, p[1] - uy * dist
        def bar(dist):
            cx, cy = at(dist)
            s.append(f'<line x1="{cx + nx * 9:.1f}" y1="{cy + ny * 9:.1f}" x2="{cx - nx * 9:.1f}" '
                     f'y2="{cy - ny * 9:.1f}" stroke="{NAVY}" stroke-width="1.6"/>')
        def circle(dist):
            cx, cy = at(dist)
            s.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="#FFFFFF" stroke="{NAVY}" stroke-width="1.6"/>')
        def crow():
            bx, by = at(16)
            for k in (-1, 0, 1):
                ex, ey = p[0] + nx * 10 * k, p[1] + ny * 10 * k
                s.append(f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{NAVY}" stroke-width="1.6"/>')
        if kind == "one":
            bar(10); bar(18)
        elif kind == "zero_one":
            bar(10); circle(23)
        elif kind == "many":
            crow()
        elif kind == "one_many":
            crow(); bar(22)
        elif kind == "zero_many":
            crow(); circle(26)
        self.front.extend(s)

    def relation(self, points, start, end, label=None, at=0.5, offset=(0, 0)):
        """Orthogonal relationship line through explicit points, with cardinality markers.
        start/end: one | zero_one | many | one_many | zero_many."""
        d = _rounded(points)
        self.lines.append(f'<path d="{d}" fill="none" stroke="{NAVY}" stroke-width="1.5"/>')
        self._card_marker(points[0], points[1], start)
        self._card_marker(points[-1], points[-2], end)
        if label:
            segs = list(zip(points, points[1:]))
            lengths = [math.dist(p, q) for p, q in segs]
            target = sum(lengths) * at
            for (p, q), L in zip(segs, lengths):
                if target <= L:
                    k = target / L if L else 0
                    lx, ly = p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k
                    break
                target -= L
            lx, ly = lx + offset[0], ly + offset[1]
            w = _text_width(label, 12.5) + 12
            self.labels.append(f'<rect x="{lx - w / 2:.1f}" y="{ly - 11:.1f}" width="{w:.1f}" height="22" rx="4" fill="#FFFFFF"/>')
            self._text(lx, ly, label, size=12.5, weight=500, color=MUTED, italic=True, target=self.labels)

    # ---------- sequence diagrams ----------
    def lifeline(self, x, name, top=40, bottom=1000, kind="internal", w=170, h=60):
        """Participant header box with a dashed lifeline below it. Returns its x."""
        fill, stroke, tcol, _ = self.STYLES[kind]
        dash = ' stroke-dasharray="6 4"' if kind == "external" else ""
        self.back.append(
            f'<line x1="{x}" y1="{top + h}" x2="{x}" y2="{bottom}" stroke="#9AA6C4" '
            f'stroke-width="1.3" stroke-dasharray="6 6"/>'
        )
        if kind != "external":
            self._shadow(x - w / 2, top, w, h, rx=8)
        self.front.append(
            f'<rect x="{x - w / 2}" y="{top}" width="{w}" height="{h}" rx="8" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.4"{dash}/>'
        )
        self._text(x, top + h / 2, name, size=14, weight=700, color=tcol)
        return x

    def activation(self, x, y1, y2):
        self.front.append(
            f'<rect x="{x - 6}" y="{y1}" width="12" height="{y2 - y1}" fill="#DCE3F4" stroke="{NAVY}" stroke-width="1.2"/>'
        )

    def message(self, x1, x2, y, label, num=None, reply=False, self_call=False):
        """Synchronous call (solid, filled head) or reply (dashed, open head)."""
        dash = ' stroke-dasharray="6 4"' if reply else ""
        marker = "open" if reply else "solid"
        if self_call:
            d = f"M{x1 + 6},{y} H{x1 + 46} V{y + 26} H{x1 + 8}"
            lx, anchor = x1 + 54, "start"
            ly = y + 13
        else:
            off = 6 if x2 > x1 else -6
            d = f"M{x1 + off},{y} H{x2 - off}"
            lx, anchor, ly = (x1 + x2) / 2, "middle", y - 12
        self.lines.append(f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="1.5"{dash} marker-end="url(#{marker})"/>')
        text = f"{num}. {label}" if num is not None else label
        color = MUTED if reply else TEXT
        tw = _text_width(text, 13) + 10
        bx = lx - tw / 2 if anchor == "middle" else lx - 5
        self.labels.append(f'<rect x="{bx:.1f}" y="{ly - 10:.1f}" width="{tw:.1f}" height="20" rx="3" fill="#FFFFFF"/>')
        self._text(lx, ly, text, size=13, weight=400 if reply else 500, color=color, anchor=anchor,
                   italic=reply, target=self.labels)

    def fragment(self, x1, y1, x2, y2, op, guard, else_y=None, else_guard=None):
        """Combined fragment (alt / opt / loop) with optional else section."""
        self.back.append(
            f'<rect x="{x1}" y="{y1}" width="{x2 - x1}" height="{y2 - y1}" fill="none" '
            f'stroke="{NAVY}" stroke-width="1.2" rx="4"/>'
            f'<path d="M{x1},{y1 + 24} H{x1 + 44} L{x1 + 54},{y1 + 14} V{y1}" fill="#E4E9F5" stroke="{NAVY}" stroke-width="1.2"/>'
        )
        self._text(x1 + 24, y1 + 12, op, size=12.5, weight=700, target=self.back)
        self._text(x1 + 64, y1 + 13, f"[{guard}]", size=12.5, weight=500, color=BLUE, anchor="start",
                   italic=True, target=self.back)
        if else_y:
            self.back.append(f'<line x1="{x1}" y1="{else_y}" x2="{x2}" y2="{else_y}" stroke="{NAVY}" '
                             f'stroke-width="1.1" stroke-dasharray="6 4"/>')
            self._text(x1 + 12, else_y + 14, f"[{else_guard}]", size=12.5, weight=500, color=BLUE,
                       anchor="start", italic=True, target=self.back)

    # ---------- output ----------
    def svg(self) -> str:
        defs = (
            '<defs><marker id="open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" '
            'markerHeight="12" orient="auto-start-reverse"><path d="M1,1 L11,6 L1,11" fill="none" '
            f'stroke="{BLUE}" stroke-width="1.5" stroke-dasharray="none"/></marker>'
            '<marker id="solid" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" '
            f'markerHeight="9" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 Z" fill="{BLUE}"/></marker>'
            '<marker id="solidw" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" '
            'markerHeight="9" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 Z" fill="#C2621B"/></marker>'
            '<linearGradient id="accentGrad" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="#2A3C8A"/><stop offset="1" stop-color="{NAVY}"/></linearGradient>'
            '</defs>'
        )
        body = "\n".join(self.back + self.lines + self.front + self.labels)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height - self.top}" '
            f'viewBox="0 {self.top} {self.width} {self.height - self.top}">{defs}'
            f'<rect y="{self.top}" width="100%" height="100%" fill="#FFFFFF"/>\n{body}\n</svg>'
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
