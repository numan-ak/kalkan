"""Data flow diagrams (Gane–Sarson) — MCP Agent Gateway.

Level 0 (context) and level 1. Run:  python docs/diagrams/src/dfd.py
"""

from umlkit import Diagram

# ======================= Level 0 — context diagram =======================
d = Diagram(1640, 880)
d.process(820, 440, "0", "MCP Agent\nGateway", w=320, h=220)

d.entity(230, 440, "Yapay zekâ\najanı")
d.entity(820, 100, "Güvenlik\nyöneticisi")
d.entity(1410, 340, "Salesforce")
d.entity(1410, 540, "Örnek ERP")
d.entity(820, 780, "Saldırı tespit\nservisi", w=200)

L, R, T, B = 660, 980, 330, 550
d.flow((320, 425), (L, 425), "araç çağrısı + token", offset=(0, -14))
d.flow((L, 455), (320, 455), "araç sonucu", offset=(0, 14))
d.flow((805, 139), (805, T), "politikalar,\nonay kararları", offset=(-62, 0))
d.flow((835, T), (835, 139), "kayıtlar, uyarılar,\nonay talepleri", offset=(80, 0))
d.flow((R, 325 + 0), (1320, 325), "API isteği", offset=(0, -14))
d.flow((1320, 355), (R, 355), "kayıt verisi", offset=(0, 14))
d.flow((R, 525), (1320, 525), "API isteği", offset=(0, -14))
d.flow((1320, 555), (R, 555), "kayıt verisi", offset=(0, 14))
d.flow((805, B), (805, 741), "araç çıktısı\n(metin)", offset=(-56, 0))
d.flow((835, 741), (835, B), "etiket + skor", offset=(58, 0))
d.save("dfd_context")

# ======================= Level 1 =======================
d = Diagram(1920, 1060)
W = 210

agent = d.entity(110, 220, "Yapay zekâ\najanı")
crm = d.entity(1770, 220, "Salesforce /\nÖrnek ERP")
detector = d.entity(1770, 470, "Saldırı tespit\nservisi", w=190)
admin = d.entity(1770, 680, "Güvenlik\nyöneticisi")

p1 = d.process(430, 220, "1.0", "İsteği al ve\nkimlik doğrula", w=W)
p2 = d.process(770, 220, "2.0", "Yetkilendir", w=W)
p3 = d.process(1110, 220, "3.0", "Onay yönetimi", w=W)
p4 = d.process(1450, 220, "4.0", "İsteği yönlendir", w=W)
p5 = d.process(1450, 470, "5.0", "İçeriği denetle", w=W)
p6 = d.process(770, 680, "6.0", "Kayıt tut", w=W)
p7 = d.process(1110, 880, "7.0", "Anomali tespit et", w=W)
p8 = d.process(1450, 680, "8.0", "Yönetim\nişlemleri", w=W)

s1 = d.store(430, 70, "D1", "Ajanlar ve kullanıcılar")
s2 = d.store(770, 70, "D2", "Roller ve politikalar")
s4 = d.store(1110, 70, "D4", "Onay talepleri")
s3 = d.store(770, 880, "D3", "Denetim kayıtları")
s5 = d.store(1450, 880, "D5", "Uyarılar")
s1b = d.store(1770, 860, "D1", "Ajanlar ve kullanıcılar", duplicate=True)
s2b = d.store(1770, 930, "D2", "Roller ve politikalar", duplicate=True)
s4b = d.store(1770, 1000, "D4", "Onay talepleri", duplicate=True)

# request path
d.flow((200, 205), (325, 205), "araç çağrısı\n+ token", offset=(0, -24))
d.flow((325, 235), (200, 235), "araç sonucu", offset=(0, 14))
d.flow((535, 220), (665, 220), "doğrulanmış\nistek", offset=(0, -24))
d.flow((875, 220), (1005, 220), "izinli istek", offset=(0, -14))
d.flow((1215, 220), (1345, 220), "onaylı istek", offset=(0, -14))
d.flow((1555, 205), (1680, 205), "API isteği", offset=(0, -14))
d.flow((1680, 235), (1555, 235), "kayıt verisi", offset=(0, 14))
d.flow((1450, 272), (1450, 418), "araç çıktısı", offset=(52, 0))
d.flow((1555, 455), (1675, 455), "metin", offset=(0, -14))
d.flow((1675, 485), (1555, 485), "etiket + skor", offset=(0, 14))
d.flow((1345, 470), (470, 272), "denetlenmiş sonuç", via=[(470, 470)], at=0.4, offset=(0, -14))

# reads from stores
d.flow((430, 92), (430, 168), "kimlik bilgisi", offset=(56, 0))
d.flow((770, 92), (770, 168), "politikalar", offset=(50, 0))
d.flow((1095, 168), (1095, 92), "talep", offset=(-34, 0))
d.flow((1125, 92), (1125, 168), "karar", offset=(34, 0))

# decision events → logging
for x in (390, 730, 1070, 1410):
    d.line([(x, 272), (x, 330)])
d.line([(390, 330), (1410, 330)])
d.flow((730, 330), (730, 628), "karar olayları", at=0.72, offset=(-60, 0))

d.flow((770, 732), (770, 858), "kayıt", offset=(36, 0))
d.flow((895, 880), (1005, 880), "kayıt dizileri", offset=(0, -14))
d.flow((1215, 880), (1325, 880), "uyarı", offset=(0, -14))
d.flow((1450, 858), (1450, 732), "uyarılar", offset=(44, 0))
s3b = d.store(1110, 680, "D3", "Denetim kayıtları", duplicate=True)
d.flow((1235, 680), (1345, 680), "kayıt\nsorguları", offset=(0, -24))

# administration
d.flow((1680, 665), (1555, 665), "yönetim\nkomutları", offset=(0, -24))
d.flow((1555, 695), (1680, 695), "kayıtlar, uyarılar", offset=(0, 14))
d.line([(1555, 725), (1600, 725), (1600, 1000)])
for y in (860, 930, 1000):
    d.flow((1600, y), (1645, y))

d.save("dfd_level1")
