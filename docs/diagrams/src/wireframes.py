"""Low-fidelity wireframes of the gateway admin panel.

Four screens: overview, audit log, approval queue, policy management.
Run:  python docs/diagrams/src/wireframes.py
"""

from umlkit import BLUE, FILL, MUTED, NAVY, Diagram

W, H = 1280, 800
LINE = "#C9D1E3"
GREY = "#E6EAF2"
WARN, WARN_BG = "#C2621B", "#FBEFE6"
OK, OK_BG = "#2E7D5B", "#E5F3EC"
BAD, BAD_BG = "#B23A3A", "#F8E6E6"

MENU = ["Genel bakış", "Denetim kayıtları", "Onay kuyruğu", "Politikalar",
        "Ajanlar", "Araçlar", "Uyarılar", "Ayarlar"]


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

    def shell(self, active, title, subtitle):
        self.rect(0, 0, W, H, fill="#F5F7FB", stroke="#F5F7FB", rx=0)
        # sidebar
        self.rect(0, 0, 220, H, fill=NAVY, stroke=NAVY, rx=0)
        self.t(24, 34, "MCP Gateway", size=17, weight=700, color="#FFFFFF")
        self.t(24, 56, "Yönetim paneli", size=11.5, color="#AEB8D8")
        for i, m in enumerate(MENU):
            y = 104 + i * 44
            if m == active:
                self.rect(12, y - 17, 196, 34, fill="#2E3F86", stroke="#2E3F86", rx=6)
                self.rect(12, y - 17, 4, 34, fill="#8FA5F0", stroke="#8FA5F0", rx=2)
            self.rect(30, y - 6, 12, 12, fill="none", stroke="#AEB8D8", rx=3)
            self.t(54, y, m, size=13.5, weight=600 if m == active else 400,
                   color="#FFFFFF" if m == active else "#C9D1EC")
        self.t(24, H - 50, "admin@kurum", size=12, color="#C9D1EC")
        self.t(24, H - 30, "Rol: Güvenlik yöneticisi", size=11, color="#8E99BF")
        # top bar
        self.rect(220, 0, W - 220, 64, fill="#FFFFFF", stroke=LINE, rx=0)
        self.t(252, 25, title, size=19, weight=700)
        self.t(252, 46, subtitle, size=12, color=MUTED)
        self.field(W - 360, 15, 220, "Ara…", "search")
        self.rect(W - 124, 15, 34, 34, rx=17)
        self.t(W - 107, 32, "3", size=11, weight=700, color=WARN, anchor="middle")
        self.rect(W - 78, 15, 34, 34, fill=FILL, stroke=FILL, rx=17)
        self.t(W - 61, 32, "NA", size=11, weight=700, anchor="middle")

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


def overview():
    s = Screen(W, H)
    s.shell("Genel bakış", "Genel bakış", "Son 24 saat · tüm ajanlar")
    cards = [("Araç çağrısı", "1 284", "son 24 saat", "info"),
             ("Engellenen istek", "37", "%2,9", "bad"),
             ("Bekleyen onay", "3", "en eski 12 dk", "warn"),
             ("Ort. ek gecikme", "38 ms", "hedef < 100 ms", "ok")]
    for i, (k, v, sub, kind) in enumerate(cards):
        x = 252 + i * 252
        s.rect(x, 88, 236, 104)
        s.t(x + 20, 112, k, size=12.5, color=MUTED)
        s.t(x + 20, 146, v, size=28, weight=700)
        s.chip(x + 20, 174, sub, kind)
    # chart
    s.rect(252, 212, 640, 300)
    s.t(272, 238, "Araç çağrıları ve engellemeler (saatlik)", size=14, weight=700)
    s.chip(756, 238, "izinli", "info"); s.chip(812, 238, "engel", "bad")
    base = 480
    for i in range(24):
        h1 = 40 + (i * 37 % 150)
        h2 = 6 + (i * 13 % 30)
        x = 280 + i * 25
        s.rect(x, base - h1, 14, h1, fill="#C7D2F0", stroke="#C7D2F0", rx=2)
        s.rect(x, base - h2, 14, h2, fill="#E9B4B4", stroke="#E9B4B4", rx=2)
    s.back.append(f'<line x1="272" y1="{base}" x2="872" y2="{base}" stroke="{LINE}"/>')
    # alerts
    s.rect(912, 212, 336, 300)
    s.t(932, 238, "Son uyarılar", size=14, weight=700)
    alerts = [("Prompt injection şüphesi", "bad"), ("Anormal çağrı sıklığı", "warn"),
              ("Yetkisiz araç denemesi", "bad"), ("Gece saatinde toplu okuma", "warn")]
    for i, (a, kind) in enumerate(alerts):
        y = 278 + i * 56
        s.rect(932, y - 18, 296, 46, fill="#FAFBFD", stroke=GREY)
        s.rect(932, y - 18, 4, 46, fill=BAD if kind == "bad" else WARN,
               stroke=BAD if kind == "bad" else WARN, rx=2)
        s.t(948, y - 2, a, size=12.5, weight=600)
        s.bar(948, y + 10, 160, 6)
    # top agents table
    s.t(252, 542, "En aktif ajanlar", size=14, weight=700)
    s.table(252, 556, 996, [("Ajan", 250), ("Kullanıcı", 220), ("Çağrı", 140),
                            ("Engel", 140), ("Anomali skoru", 246)],
            [["satis-asistani", "~", "512", "3", ("chip", "0,12 · normal", "ok")],
             ["destek-ajani", "~", "408", "21", ("chip", "0,81 · yüksek", "bad")],
             ["rapor-ajani", "~", "364", "13", ("chip", "0,47 · izle", "warn")]])
    s.save("wireframe_overview")


def audit():
    s = Screen(W, H)
    s.shell("Denetim kayıtları", "Denetim kayıtları", "Değiştirilemez kayıt · yalnızca okuma")
    s.field(252, 88, 300, "Ajan, araç veya kullanıcı ara")
    s.field(564, 88, 170, "Tarih aralığı", "▾")
    s.field(746, 88, 150, "Karar: tümü", "▾")
    s.field(908, 88, 150, "Araç: tümü", "▾")
    s.button(1110, 89, "CSV dışa aktar", primary=False, w=138)
    rows = [["14:32:08", "destek-ajani", "sf.update_case", ("chip", "engellendi", "bad"), "injection 0,94", "41 ms"],
            ["14:31:55", "satis-asistani", "sf.query", ("chip", "izinli", "ok"), "—", "33 ms"],
            ["14:30:12", "rapor-ajani", "erp.export", ("chip", "onay bekliyor", "warn"), "kritik işlem", "—"],
            ["14:29:47", "destek-ajani", "sf.delete_record", ("chip", "reddedildi", "bad"), "RBAC: izin yok", "6 ms"],
            ["14:28:03", "satis-asistani", "sf.create_lead", ("chip", "izinli", "ok"), "—", "52 ms"],
            ["14:27:41", "rapor-ajani", "sf.query", ("chip", "izinli", "ok"), "—", "29 ms"],
            ["14:26:19", "destek-ajani", "mail.send", ("chip", "izinli", "ok"), "—", "47 ms"]]
    s.table(252, 140, 996, [("Zaman", 120), ("Ajan", 170), ("Araç", 180), ("Karar", 170),
                            ("Gerekçe", 220), ("Gecikme", 136)], rows)
    # detail drawer for the selected row
    s.rect(252, 520, 996, 252, fill="#FFFFFF", stroke=BLUE)
    s.t(272, 546, "Kayıt ayrıntısı · #48213", size=14, weight=700)
    s.chip(468, 546, "seçili satır", "info")
    for i, (k, v) in enumerate([("İstek kimliği", "req-7f3a…"), ("Kullanıcı", "~"),
                                ("Politika", "destek-ajani / sf.update_case"),
                                ("Tespit skoru", "0,94 (eşik 0,80)")]):
        s.t(272, 584 + i * 30, k, size=12.5, color=MUTED)
        if v == "~":
            s.bar(420, 580 + i * 30, 140)
        else:
            s.t(420, 584 + i * 30, v, size=12.5)
    s.rect(700, 568, 528, 186, fill="#F7F8FB", stroke=GREY)
    s.t(716, 588, "Parametreler (JSON)", size=12, weight=700, color=MUTED)
    for i, w in enumerate([300, 420, 360, 250, 390, 200]):
        s.bar(716 + (16 if 0 < i < 5 else 0), 606 + i * 22, w)
    s.save("wireframe_audit")


def approvals():
    s = Screen(W, H)
    s.shell("Onay kuyruğu", "Onay kuyruğu", "Kritik işlemler insan onayı bekler")
    s.chip(252, 104, "3 bekleyen", "warn")
    s.chip(352, 104, "Zaman aşımı: 15 dk", "info")
    reqs = [("rapor-ajani", "erp.export", "Tüm müşteri listesini dışa aktar", "12 dk"),
            ("satis-asistani", "sf.update_opportunity", "Fırsat tutarını değiştir", "6 dk"),
            ("destek-ajani", "sf.close_case", "42 vakayı toplu kapat", "3 dk")]
    for i, (ag, tool, desc, age) in enumerate(reqs):
        x = 252 + i * 336
        sel = i == 0
        s.rect(x, 132, 320, 168, stroke=BLUE if sel else LINE)
        s.t(x + 20, 158, tool, size=14, weight=700)
        s.chip(x + 256, 158, age, "warn")
        s.t(x + 20, 184, f"Ajan: {ag}", size=12.5, color=MUTED)
        s.t(x + 20, 214, desc, size=12.5)
        s.bar(x + 20, 236, 220)
        bw = s.button(x + 20, 254, "Onayla")
        s.button(x + 20 + bw + 8, 254, "Reddet", primary=False)
    # selected request detail
    s.rect(252, 324, 996, 448, stroke=BLUE)
    s.t(272, 352, "Talep ayrıntısı · erp.export", size=15, weight=700)
    s.chip(500, 352, "risk: yüksek", "bad")
    info = [("Talep eden ajan", "rapor-ajani"), ("Adına çalıştığı kullanıcı", "~"),
            ("Politika kuralı", "erp.export → kritik (onay gerekir)"),
            ("Tespit servisi", "temiz · 0,08"), ("Anomali skoru", "0,63 · olağandışı saat")]
    for i, (k, v) in enumerate(info):
        s.t(272, 392 + i * 32, k, size=12.5, color=MUTED)
        if v == "~":
            s.bar(470, 388 + i * 32, 160)
        else:
            s.t(470, 392 + i * 32, v, size=12.5)
    s.rect(740, 376, 488, 176, fill="#F7F8FB", stroke=GREY)
    s.t(756, 396, "Ajanın gerekçesi / istem bağlamı", size=12, weight=700, color=MUTED)
    for i, w in enumerate([440, 400, 430, 300, 380]):
        s.bar(756, 414 + i * 24, w)
    s.t(272, 580, "Karar notu", size=12.5, weight=700)
    s.rect(272, 594, 956, 90)
    s.t(288, 614, "Onay veya ret gerekçesini yazın (denetim kaydına eklenir)…",
        size=12.5, color=MUTED, italic=True)
    bw = s.button(272, 712, "Onayla ve çalıştır", w=170)
    s.button(272 + bw + 10, 712, "Reddet", primary=False, w=110)
    s.t(1228, 728, "Karar, zaman ve yönetici kimliği denetim kaydına yazılır",
        size=11.5, color=MUTED, anchor="end", italic=True)
    s.save("wireframe_approvals")


def policies():
    s = Screen(W, H)
    s.shell("Politikalar", "Politika yönetimi", "Rol → araç → işlem yetkileri (RBAC)")
    # role list
    s.rect(252, 88, 260, 684)
    s.t(272, 114, "Roller", size=14, weight=700)
    s.button(420, 98, "+ Yeni", w=72)
    roles = [("satis-asistani", 6), ("destek-ajani", 4), ("rapor-ajani", 3), ("ik-asistani", 2)]
    for i, (r, n) in enumerate(roles):
        y = 160 + i * 52
        if i == 1:
            s.rect(264, y - 21, 236, 42, fill=FILL, stroke=FILL)
        s.t(282, y - 5, r, size=13, weight=600 if i == 1 else 400)
        s.t(282, y + 12, f"{n} araç yetkisi", size=11, color=MUTED)
    # permission matrix
    s.rect(528, 88, 720, 474)
    s.t(548, 114, "destek-ajani · araç yetkileri", size=14, weight=700)
    s.button(1110, 98, "Kaydet", w=118)
    cols = ["Araç", "Okuma", "Yazma", "Silme", "Onay gerekir", "Hız sınırı"]
    xs = [548, 760, 850, 940, 1030, 1150]
    s.rect(540, 140, 696, 40, fill=FILL, stroke=FILL)
    for c, x in zip(cols, xs):
        s.t(x, 160, c, size=12, weight=700, anchor="start" if c == "Araç" else "middle")
    tools = [("sf.query", "✓", "–", "–", "", "60/dk"),
             ("sf.update_case", "✓", "✓", "–", "", "20/dk"),
             ("sf.close_case", "✓", "✓", "–", "on", "10/dk"),
             ("sf.delete_record", "–", "–", "–", "on", "—"),
             ("mail.send", "–", "✓", "–", "", "5/dk"),
             ("erp.export", "–", "–", "–", "on", "—")]
    for i, row in enumerate(tools):
        y = 206 + i * 54
        if i:
            s.back.append(f'<line x1="540" y1="{y - 27}" x2="1236" y2="{y - 27}" stroke="{GREY}"/>')
        s.t(548, y, row[0], size=12.5, weight=600)
        for v, x in zip(row[1:4], xs[1:4]):
            on = v == "✓"
            s.rect(x - 10, y - 10, 20, 20, fill=NAVY if on else "#FFFFFF",
                   stroke=NAVY if on else LINE, rx=4, layer=s.front)
            if on:
                s.t(x, y + 1, "✓", size=12, weight=700, color="#FFFFFF", anchor="middle")
        on = row[4] == "on"
        s.rect(xs[4] - 20, y - 11, 40, 22, fill=WARN if on else GREY,
               stroke=WARN if on else GREY, rx=11, layer=s.front)
        s.rect(xs[4] + (2 if on else -18), y - 9, 18, 18, fill="#FFFFFF", stroke="#FFFFFF",
               rx=9, layer=s.front)
        s.t(xs[4] + 82, y, row[5], size=12.5, anchor="middle")
    # policy as code preview
    s.rect(528, 578, 720, 194, fill="#FFFFFF")
    s.t(548, 602, "Önizleme · policy.yaml", size=13, weight=700)
    s.chip(1150, 602, "sürüm 7", "info")
    s.rect(548, 618, 680, 138, fill="#1F2640", stroke="#1F2640")
    code = ["role: destek-ajani", "tools:", "  sf.update_case: { actions: [read, write], rate: 20/min }",
            "  sf.close_case:  { actions: [read, write], approval: required }",
            "  sf.delete_record: deny"]
    for i, ln in enumerate(code):
        s.front.append(f'<text x="564" y="{640 + i * 24}" xml:space="preserve" font-family="Consolas, \'DejaVu Sans Mono\', monospace" '
                       f'font-size="12.5" fill="#D9E0F7" dominant-baseline="central">{ln}</text>')
    s.save("wireframe_policies")


if __name__ == "__main__":
    overview()
    audit()
    approvals()
    policies()
