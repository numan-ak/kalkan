"""Flowchart — decision path of one tool call through the gateway.

Run:  python docs/diagrams/src/flowchart_request.py
"""

from umlkit import Diagram

d = Diagram(1180, 2010)
X, L, R, BUS = 440, 150, 860, 1090

start = d.terminal(X, 50, "tools/call isteği")
auth = d.step(X, 150, "Ajan token'ını doğrula (JWT)", w=300)
d_auth = d.decision(X, 265, "Kimlik\ngeçerli mi?")
policy = d.step(X, 385, "Rol politikasını yükle\n(rol → araç → işlem)", w=300)
d_rbac = d.decision(X, 505, "Araç ve işlem\nizinli mi?")
d_rate = d.decision(X, 635, "Hız sınırı\naşıldı mı?")
d_crit = d.decision(X, 765, "Kritik\nişlem mi?")
approval = d.step(X, 885, "Onay talebi oluştur,\nyöneticiyi bekle (≤ 15 dk)", w=300)
d_appr = d.decision(X, 1005, "Onaylandı mı?")
call = d.step(X, 1145, "Bağlayıcı ile Salesforce / ERP\nçağrısını yap", w=320, style="accent")
d_text = d.decision(X, 1265, "Çıktıda serbest\nmetin var mı?", w=240, h=116)
detect = d.step(X, 1390, "Metni tespit servisine gönder", w=300)
d_attack = d.decision(X, 1510, "Saldırı tespit\nedildi mi?")
mask = d.step(R, 1510, "İçeriği maskele,\nuyarı oluştur", w=240, style="warn")
error = d.step(R, 1655, "Hata yanıtı hazırla\n(401 / 403 / 429 / ret)", w=270, style="warn")
log = d.step(X, 1655, "Denetim kaydı yaz\n(karar, sonuç, gecikme)", w=300)
anomaly = d.step(X, 1765, "Olayı anomali modülüne ilet", w=300)
reply = d.io(X, 1870, "Yanıtı ajana döndür\n(sonuç veya hata)", w=290)
end = d.terminal(X, 1965, "Bitir")

d.flow(start, auth)
d.flow(auth, d_auth)
d.flow(d_auth, policy, "Evet", offset=(26, 0))
d.flow(policy, d_rbac)
d.flow(d_rbac, d_rate, "Evet", offset=(26, 0))
d.flow(d_rate, d_crit, "Hayır", offset=(28, 0))
d.flow(d_crit, approval, "Evet", offset=(26, 0))
d.flow(approval, d_appr)
d.flow(d_appr, call, "Evet", offset=(26, -6))
d.flow(call, d_text)
d.flow(d_text, detect, "Evet", offset=(26, 0))
d.flow(detect, d_attack)
d.flow(d_attack, log, "Hayır", offset=(28, -40))
d.flow(d_attack, mask, "Evet")

# rejections feed one bus on the right that ends in the error step
for node, y, label in [(d_auth, 265, "Hayır · 401"), (d_rbac, 505, "Hayır · 403"),
                       (d_rate, 635, "Evet · 429"), (d_appr, 1005, "Hayır / zaman aşımı")]:
    d.flow(node, (BUS - 3, y), label, at=0.42)
    d.back.append(f'<circle cx="{BUS}" cy="{y}" r="4.5" fill="#4A63B5"/>')
d.line([(BUS, 265), (BUS, 1005)])
d.flow((BUS, 1005), error, via=[(BUS, 1655)])
d.flow(error, log)

# bypasses on the left
d.flow(d_crit, (X - 3, 1080), "Hayır", via=[(L, 765), (L, 1080)], at=0.1)
d.flow(d_text, (X - 3, 1590), "Hayır", via=[(L, 1265), (L, 1590)], at=0.1)
d.flow(mask, (X + 3, 1590), via=[(R, 1590)])
for y in (1080, 1590):
    d.back.append(f'<circle cx="{X}" cy="{y}" r="4.5" fill="#4A63B5"/>')

d.flow(log, anomaly)
d.flow(anomaly, reply)
d.flow(reply, end)

d.save("flowchart_request")
