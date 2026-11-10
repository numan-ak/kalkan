"""Use-case diagram (a) — agent operations — MCP Agent Gateway.

Run:  python docs/diagrams/src/use_case_agent.py
"""

from umlkit import Diagram

d = Diagram(1240, 940)
d.top = 80
d.boundary(220, 110, 960, 660, "MCP Agent Gateway — Ajan işlemleri")

C1, C2 = 520, 960

agent = d.actor(110, 380, "Yapay zekâ ajanı\n(MCP istemcisi)")

list_tools = d.usecase(C1, 235, "Kullanılabilir\naraçları listele", w=230, h=70)
call_tool = d.usecase(C1, 480, "Araç çağır", w=210)

authn = d.usecase(C2, 280, "Kimlik doğrula")
authz = d.usecase(C2, 380, "Yetki kontrol et")
audit = d.usecase(C2, 480, "Denetim kaydı oluştur")

screen = d.usecase(360, 655, "İçeriği saldırıya\nkarşı denetle", w=230, h=70)
approve = d.usecase(770, 655, "Yönetici onayı iste")

crm = d.system(680, 870, "Salesforce / ERP")
detector = d.system(360, 870, "Saldırı tespit servisi")

d.assoc(agent, list_tools)
d.assoc(agent, call_tool)
d.assoc(call_tool, crm, via=[(C1, 870)])
d.assoc(screen, detector)

d.depend(list_tools, authn, "include", at=0.5)
d.depend(list_tools, authz, "include", at=0.3)
d.depend(call_tool, authn, "include", at=0.3)
d.depend(call_tool, authz, "include", at=0.55)
d.depend(call_tool, audit, "include", at=0.5)
d.depend(screen, call_tool, "extend", "serbest metin içeren çıktı", at=0.5, offset=(-45, 0))
d.depend(approve, call_tool, "extend", "kritik işlem", at=0.45, offset=(50, 0))

d.save("use_case_agent")
