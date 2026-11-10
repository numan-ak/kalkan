"""Sequence diagram — one tool call through the MCP Agent Gateway.

Run:  python docs/diagrams/src/sequence.py
"""

from umlkit import Diagram

d = Diagram(1760, 1000)
TOP, BOTTOM = 30, 975

AG = d.lifeline(100, "Yapay zekâ\najanı", TOP, BOTTOM, kind="external", w=160)
MCP = d.lifeline(340, "MCP sunucusu", TOP, BOTTOM)
AUTH = d.lifeline(540, "Kimlik\ndoğrulama", TOP, BOTTOM)
RBAC = d.lifeline(760, "Yetki kontrolü\n(RBAC)", TOP, BOTTOM)
APR = d.lifeline(980, "Onay yöneticisi", TOP, BOTTOM)
SF = d.lifeline(1200, "Salesforce", TOP, BOTTOM, kind="external")
DET = d.lifeline(1420, "Saldırı tespit\nservisi", TOP, BOTTOM, kind="external")
LOG = d.lifeline(1640, "Denetim kaydı", TOP, BOTTOM)

d.activation(MCP, 130, 935)

y = 140
d.message(AG, MCP, y, "tools/call(araç, token)", 1)
d.message(MCP, AUTH, y + 46, "doğrula(token)", 2)
d.message(AUTH, MCP, y + 92, "kimlik: ajan + kullanıcı", 3, reply=True)
d.message(MCP, RBAC, y + 138, "yetki_kontrol(ajan, araç, işlem)", 4)
d.message(RBAC, MCP, y + 184, "karar: izinli / reddedildi, kritik mi", 5, reply=True)

# break: unauthorised call stops here
d.fragment(30, 350, 1740, 470, "break", "yetki yok")
d.message(MCP, LOG, 400, "kaydet(red)", 6)
d.message(MCP, AG, 444, "hata: yetkisiz işlem", 7, reply=True)

# opt: critical operation needs human approval
d.fragment(30, 490, 1080, 610, "opt", "kritik işlem")
d.message(MCP, APR, 540, "onay_talebi(işlem) — yöneticiyi bekle", 8)
d.message(APR, MCP, 586, "onay kararı", 9, reply=True)

d.message(MCP, SF, 646, "REST isteği", 10)
d.message(SF, MCP, 692, "kayıt verisi", 11, reply=True)

# opt: free text in output is screened
d.fragment(30, 718, 1520, 838, "opt", "çıktıda serbest metin var")
d.message(MCP, DET, 768, "/detect(metin)", 12)
d.message(DET, MCP, 814, "etiket + güven skoru", 13, reply=True)

d.message(MCP, LOG, 874, "kaydet(karar, sonuç, gecikme)", 14)
d.message(MCP, AG, 920, "araç sonucu", 15, reply=True)

d.save("sequence")
