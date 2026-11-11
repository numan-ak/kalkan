"""Wireframe toolkit: a Screen with app shell, fields, chips, buttons and tables (built on umlkit)."""

from umlkit import BLUE, FILL, MUTED, NAVY, Diagram

W, H = 1280, 800
LINE = "#C9D1E3"
GREY = "#E6EAF2"
WARN, WARN_BG = "#C2621B", "#FBEFE6"
OK, OK_BG = "#2E7D5B", "#E5F3EC"
BAD, BAD_BG = "#B23A3A", "#F8E6E6"



class Screen(Diagram):
    def rect(self, x, y, w, h, fill="#FFFFFF", stroke=LINE, rx=6, dashed=False, layer=None):
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        (self.back if layer is None else layer).append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.2"{dash}/>')

    def t(self, x, y, s, size=13, weight=400, color=NAVY, anchor="start", italic=False):
        self._text(x, y, s, size=size, weight=weight, color=color, anchor=anchor, italic=italic)

    def bar(self, x, y, w, h=8):
        """Grey placeholder line standing in for text."""
        self.rect(x, y, w, h, fill=GREY, stroke=GREY, rx=4)

    def chip(self, x, y, s, kind="info"):
        fg, bg = {"ok": (OK, OK_BG), "bad": (BAD, BAD_BG), "warn": (WARN, WARN_BG),
                  "info": (BLUE, FILL)}[kind]
        w = len(s) * 7.2 + 18
        self.rect(x, y - 11, w, 22, fill=bg, stroke=bg, rx=11, layer=self.front)
        self.t(x + w / 2, y, s, size=11.5, weight=600, color=fg, anchor="middle")
        return w

    def button(self, x, y, s, primary=True, w=None):
        w = w or len(s) * 7.6 + 28
        fill, col = (NAVY, "#FFFFFF") if primary else ("#FFFFFF", NAVY)
        self.rect(x, y, w, 32, fill=fill, stroke=NAVY, rx=6, layer=self.front)
        self.t(x + w / 2, y + 16, s, size=12.5, weight=600, color=col, anchor="middle")
        return w

    def field(self, x, y, w, placeholder, icon=None):
        self.rect(x, y, w, 34, rx=6)
        self.t(x + 12, y + 17, placeholder, size=12.5, color=MUTED, italic=True)
        if icon == "search":
            self.front.append(f'<circle cx="{x + w - 22}" cy="{y + 15}" r="6" fill="none" stroke="{MUTED}" stroke-width="1.6"/>'
                              f'<line x1="{x + w - 17.5}" y1="{y + 19.5}" x2="{x + w - 12}" y2="{y + 25}" stroke="{MUTED}" stroke-width="1.8" stroke-linecap="round"/>')
        elif icon == "▾":
            cx, cy = x + w - 18, y + 17
            self.front.append(f'<path d="M{cx - 5},{cy - 3} L{cx},{cy + 3} L{cx + 5},{cy - 3}" fill="none" '
                              f'stroke="{MUTED}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
        elif icon:
            self.t(x + w - 14, y + 17, icon, size=11, color=MUTED, anchor="end")

    def shell(self, active, title, subtitle, brand="MCP Gateway", tagline="Yönetim paneli",
              menu=(), user="admin@kurum", role="Rol: Güvenlik yöneticisi", badge="3", initials="NA"):
        self.rect(0, 0, W, H, fill="#F5F7FB", stroke="#F5F7FB", rx=0)
        # sidebar
        self.rect(0, 0, 220, H, fill=NAVY, stroke=NAVY, rx=0)
        self.t(24, 34, brand, size=17, weight=700, color="#FFFFFF")
        self.t(24, 56, tagline, size=11.5, color="#AEB8D8")
        for i, m in enumerate(menu):
            y = 104 + i * 44
            if m == active:
                self.rect(12, y - 17, 196, 34, fill="#2E3F86", stroke="#2E3F86", rx=6)
                self.rect(12, y - 17, 4, 34, fill="#8FA5F0", stroke="#8FA5F0", rx=2)
            self.rect(30, y - 6, 12, 12, fill="none", stroke="#AEB8D8", rx=3)
            self.t(54, y, m, size=13.5, weight=600 if m == active else 400,
                   color="#FFFFFF" if m == active else "#C9D1EC")
        self.t(24, H - 50, user, size=12, color="#C9D1EC")
        self.t(24, H - 30, role, size=11, color="#8E99BF")
        # top bar
        self.rect(220, 0, W - 220, 64, fill="#FFFFFF", stroke=LINE, rx=0)
        self.t(252, 25, title, size=19, weight=700)
        self.t(252, 46, subtitle, size=12, color=MUTED)
        self.field(W - 360, 15, 220, "Ara…", "search")
        if badge:
            self.rect(W - 124, 15, 34, 34, rx=17)
            self.t(W - 107, 32, badge, size=11, weight=700, color=WARN, anchor="middle")
        self.rect(W - 78, 15, 34, 34, fill=FILL, stroke=FILL, rx=17)
        self.t(W - 61, 32, initials, size=11, weight=700, anchor="middle")

    def table(self, x, y, w, cols, rows, row_h=44):
        """cols: [(header, width)], rows: list of cells; a cell is str, ('chip', s, kind) or ('btn', a, b)."""
        self.rect(x, y, w, 40 + row_h * len(rows))
        self.rect(x, y, w, 40, fill=FILL, stroke=LINE, rx=6)
        cx = x + 16
        for head, cw in cols:
            self.t(cx, y + 20, head, size=12, weight=700)
            cx += cw
        for r, row in enumerate(rows):
            ry = y + 40 + r * row_h
            if r:
                self.back.append(f'<line x1="{x}" y1="{ry}" x2="{x + w}" y2="{ry}" stroke="{GREY}"/>')
            cx = x + 16
            for (head, cw), cell in zip(cols, row):
                cy = ry + row_h / 2
                if isinstance(cell, tuple) and cell[0] == "chip":
                    self.chip(cx, cy, cell[1], cell[2])
                elif isinstance(cell, tuple) and cell[0] == "btn":
                    bw = self.button(cx, cy - 16, cell[1])
                    self.button(cx + bw + 8, cy - 16, cell[2], primary=False)
                elif cell == "~":
                    self.bar(cx, cy - 4, cw - 40)
                else:
                    self.t(cx, cy, cell, size=12.5)
                cx += cw


