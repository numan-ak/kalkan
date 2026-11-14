"""System architecture (block diagram) — MCP Agent Gateway.

Run:  python docs/diagrams/src/architecture.py
"""

from umlkit import Diagram

d = Diagram(1720, 910)

# External actors / systems
agent = d.box(10, 220, 160, 120, "Yapay zekâ ajanı", "Ticari ve açık kaynak\nLLM ajanları", style="external", stereo="MCP istemcisi", icon="bot")
detector = d.box(1160, 4, 230, 100, "Saldırı tespit servisi", "Gözcü", style="external", stereo="REST", icon="scan")
salesforce = d.box(1470, 180, 220, 90, "Salesforce", "Developer Edition · REST", style="external", icon="cloud")
erp = d.box(1470, 320, 220, 90, "Örnek ERP", "sipariş · stok · fatura", style="external", icon="box")
admin = d.box(800, 800, 220, 84, "Güvenlik yöneticisi", style="external", stereo="kullanıcı", icon="user")

# Gateway
d.zone(240, 120, 1180, 620, "MCP Agent Gateway")
d.zone(262, 160, 1136, 196, "İstek hattı — her araç çağrısı bu adımlardan sırayla geçer", dashed=True)

W, Y, H = 160, 215, 104
mcp = d.box(285, Y, W, H, "MCP sunucusu", "araç listesi ·\nçağrı alımı", icon="server", step=1)
authn = d.box(467, Y, W, H, "Kimlik\ndoğrulama", "JWT token", icon="key", step=2)
authz = d.box(649, Y, W, H, "Yetki kontrolü", "RBAC · en az yetki", icon="shield", step=3)
approve = d.box(831, Y, W, H, "İnsan onayı", "kritik işlemler", icon="approve", step=4)
router = d.box(1013, Y, W, H, "Bağlayıcı\nyönlendirici", "Salesforce / ERP", icon="route", step=5)
screen = d.box(1195, Y, W, H, "İçerik\ndenetimi", "dönen serbest metin", style="accent", icon="scan", step=6)

audit = d.box(467, 420, 220, 100, "Denetim kaydı", "yalnızca ekleme\n(append-only)", icon="log")
anomaly = d.box(760, 420, 240, 100, "Anomali tespiti", "Isolation Forest · LSTM", style="accent", icon="pulse")
api = d.box(1110, 420, 230, 100, "Yönetim API’si", "FastAPI · REST", icon="api")
db = d.cylinder(467, 600, 873, 110, "PostgreSQL",
                "kullanıcı · ajan · rol · politika · denetim kaydı · onay talebi · uyarı")
panel = d.box(1110, 800, 230, 84, "Yönetim paneli", "React · TypeScript", icon="window")

# Request pipeline
d.flow(agent, mcp, "araç çağrısı\n/ sonuç", both=True, offset=(0, -30))
for a, b in ((mcp, authn), (authn, authz), (authz, approve), (approve, router)):
    d.flow(a, b)
# the router calls the enterprise systems; their answer comes back through content screening
d.flow((1093, Y + H), salesforce, via=[(1093, 338), (1445, 338), (1445, 225)])
d.flow((1445, 338), erp, via=[(1445, 365)])
d.flow((1445, 282), (screen.cx + screen.w / 2 + 2, 282), "yanıt", offset=(0, -14))
d.flow(screen, detector, "içerik / etiket", both=True, at=0.62, offset=(62, 0), dark_label=True)

# Logging, policies, analytics
d.flow((577, 356), audit, "her karar", offset=(40, 0))
d.flow(audit, (577, 600))
d.flow((716, 600), (716, Y + H), "politikalar", at=0.2, offset=(42, 0))
d.flow((880, 600), anomaly, "kayıtları oku", offset=(52, 0))
d.flow(anomaly, api, "uyarı")
d.flow((945, Y + H), (1170, 420), "onay kuyruğu", via=[(945, 385), (1170, 385)], both=True, at=0.5, offset=(0, -14))
d.flow((1290, 520), (1290, 600), both=True)
d.flow(api, panel, via=[(1385, 470), (1385, 842)], both=True, at=0.6)
d.flow(admin, panel)

d.legend(10, 790, [("internal", "Ağ geçidi bileşeni"), ("accent", "Yapay zekâ tabanlı modül"),
                   ("external", "Dış sistem / kullanıcı"), ("db", "Veritabanı")])

d.save("architecture")
