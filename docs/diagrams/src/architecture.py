"""System architecture (block diagram) — MCP Agent Gateway.

Run:  python docs/diagrams/src/architecture.py
"""

from umlkit import Diagram

d = Diagram(1720, 910)

# External actors / systems
agent = d.box(10, 220, 160, 120, "Yapay zekâ ajanı", "Ticari ve açık kaynak\nLLM ajanları", style="external", stereo="MCP istemcisi")
detector = d.box(800, 12, 230, 82, "Saldırı tespit servisi", "Gözcü", style="external", stereo="REST")
salesforce = d.box(1470, 180, 220, 90, "Salesforce", "Developer Edition · REST", style="external")
erp = d.box(1470, 320, 220, 90, "Örnek ERP", "sipariş · stok · fatura", style="external")
admin = d.box(800, 800, 220, 84, "Güvenlik yöneticisi", style="external", stereo="kullanıcı")

# Gateway
d.zone(240, 120, 1180, 620, "MCP Agent Gateway")
d.zone(262, 160, 1136, 196, "İstek hattı — her araç çağrısı bu adımlardan sırayla geçer", dashed=True)

W, Y, H = 160, 215, 104
mcp = d.box(285, Y, W, H, "MCP sunucusu", "araç listesi ·\nçağrı alımı")
authn = d.box(467, Y, W, H, "Kimlik\ndoğrulama", "JWT token")
authz = d.box(649, Y, W, H, "Yetki kontrolü", "RBAC · en az yetki")
screen = d.box(831, Y, W, H, "İçerik\ndenetimi", "serbest metin", style="accent")
approve = d.box(1013, Y, W, H, "İnsan onayı", "kritik işlemler")
router = d.box(1195, Y, W, H, "Bağlayıcı\nyönlendirici", "Salesforce / ERP")

audit = d.box(467, 420, 220, 100, "Denetim kaydı", "yalnızca ekleme\n(append-only)")
anomaly = d.box(760, 420, 240, 100, "Anomali tespiti", "Isolation Forest · LSTM", style="accent")
api = d.box(1110, 420, 230, 100, "Yönetim API’si", "FastAPI · REST")
db = d.cylinder(467, 600, 873, 110, "PostgreSQL",
                "kullanıcı · ajan · rol · politika · denetim kaydı · onay talebi · uyarı")
panel = d.box(1110, 800, 230, 84, "Yönetim paneli", "React · TypeScript")

# Request pipeline
d.flow(agent, mcp, "araç çağrısı\n/ sonuç", both=True, offset=(0, -30))
for a, b in ((mcp, authn), (authn, authz), (authz, screen), (screen, approve), (approve, router)):
    d.flow(a, b)
d.flow(router, salesforce, via=[(1445, 267), (1445, 225)])
d.flow(router, erp, via=[(1445, 267), (1445, 365)])
d.flow(screen, detector, "içerik / etiket", both=True, at=0.62, offset=(62, 0))

# Logging, policies, analytics
d.flow((577, 356), audit, "her karar", offset=(40, 0))
d.flow(audit, (577, 600))
d.flow((716, 600), (716, Y + H), "politikalar", at=0.2, offset=(42, 0))
d.flow((880, 600), anomaly, "kayıtları oku", offset=(52, 0))
d.flow(anomaly, api, "uyarı")
d.flow((1093, Y + H), (1150, 420), "onay kuyruğu", both=True, offset=(52, 0))
d.flow((1290, 520), (1290, 600), both=True)
d.flow(api, panel, via=[(1385, 470), (1385, 842)], both=True, at=0.6)
d.flow(admin, panel)

d.legend(10, 790, [("internal", "Ağ geçidi bileşeni"), ("accent", "Yapay zekâ tabanlı modül"),
                   ("external", "Dış sistem / kullanıcı"), ("db", "Veritabanı")])

d.save("architecture")
