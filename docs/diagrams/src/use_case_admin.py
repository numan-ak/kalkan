"""Use-case diagram (b) — administration — MCP Agent Gateway.

Run:  python docs/diagrams/src/use_case_admin.py
"""

from umlkit import Diagram

d = Diagram(1240, 800)
d.boundary(220, 60, 960, 700, "MCP Agent Gateway — Yönetim işlemleri")

C1, C2 = 470, 930

admin = d.actor(110, 390, "Güvenlik\nyöneticisi")

register = d.usecase(C1, 150, "Ajan kaydet")
policies = d.usecase(C1, 245, "Rol ve politikaları yönet")
respond = d.usecase(C1, 340, "Onay talebini yanıtla")
review = d.usecase(C1, 435, "Denetim kayıtlarını incele")
alerts = d.usecase(C1, 530, "Uyarıları yönet")
train = d.usecase(C1, 625, "Anomali modelini eğit")

audit = d.usecase(C2, 245, "Denetim kaydı oluştur")
suspend = d.usecase(C2, 530, "Ajanı askıya al")

for uc in (register, policies, respond, review, alerts, train):
    d.assoc(admin, uc)

d.depend(register, audit, "include", at=0.5)
d.depend(policies, audit, "include", at=0.5)
d.depend(respond, audit, "include", at=0.5)
d.depend(suspend, alerts, "extend", "yüksek risk", at=0.5)

d.note(705, 625, 440, "Ön koşul: Tüm yönetim işlemleri, yöneticinin\nkimliğinin doğrulanmasını gerektirir.")

d.save("use_case_admin")
