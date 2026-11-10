"""Use-case diagram (b) — administration — MCP Agent Gateway.

Run:  python docs/diagrams/src/use_case_admin.py
"""

from umlkit import Diagram

d = Diagram(1240, 800)
d.boundary(220, 30, 960, 740, "MCP Agent Gateway — Yönetim işlemleri")

C1, C2 = 470, 930
W = 290  # use cases sit on an arc so actor lines never cross a neighbour

admin = d.actor(110, 390, "Güvenlik\nyöneticisi")

register = d.usecase(450, 140, "Ajan kaydet", w=W)
policies = d.usecase(520, 240, "Rol ve politikaları yönet", w=W)
respond = d.usecase(570, 340, "Onay talebini yanıtla", w=W)
review = d.usecase(570, 440, "Denetim kayıtlarını incele", w=W)
alerts = d.usecase(520, 540, "Uyarıları yönet", w=W)
train = d.usecase(450, 640, "Anomali modelini eğit", w=W)

audit = d.usecase(C2, 240, "Denetim kaydı oluştur")
suspend = d.usecase(C2, 540, "Ajanı askıya al")

for uc in (register, policies, respond, review, alerts, train):
    d.assoc(admin, uc)

d.depend(register, audit, "include", at=0.5)
d.depend(policies, audit, "include", at=0.5)
d.depend(respond, audit, "include", at=0.5)
d.depend(suspend, alerts, "extend", "yüksek risk", at=0.5)

d.note(705, 650, 440, "Ön koşul: Tüm yönetim işlemleri, yöneticinin\nkimliğinin doğrulanmasını gerektirir.")

d.save("use_case_admin")
