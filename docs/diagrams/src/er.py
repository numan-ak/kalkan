"""Entity–relationship diagram (crow's foot) — MCP Agent Gateway.

Run:  python docs/diagrams/src/er.py
"""

from umlkit import Diagram, MUTED

d = Diagram(1520, 1110)
A, B, C, D = 40, 430, 820, 1210
W = 270

roles = d.table(A, 40, "roles", [
    ("id", "uuid", "PK"), ("name", "varchar", ""), ("description", "text", "")])
policies = d.table(B, 40, "policies", [
    ("id", "uuid", "PK"), ("role_id", "uuid", "FK"), ("tool_id", "uuid", "FK"),
    ("allowed_ops", "varchar[]", ""), ("object_types", "varchar[]", ""),
    ("max_records", "int", ""), ("is_critical", "boolean", "")])
tools = d.table(C, 40, "tools", [
    ("id", "uuid", "PK"), ("connector_id", "uuid", "FK"), ("name", "varchar", ""),
    ("operation", "varchar", "")])
connectors = d.table(D, 40, "connectors", [
    ("id", "uuid", "PK"), ("name", "varchar", ""), ("type", "varchar", ""), ("status", "varchar", "")])

users = d.table(A, 380, "users", [
    ("id", "uuid", "PK"), ("name", "varchar", ""), ("email", "varchar", ""),
    ("role_id", "uuid", "FK"), ("created_at", "timestamptz", "")])
agents = d.table(B, 380, "agents", [
    ("id", "uuid", "PK"), ("name", "varchar", ""), ("owner_user_id", "uuid", "FK"),
    ("role_id", "uuid", "FK"), ("status", "varchar", ""), ("created_at", "timestamptz", "")])
audit = d.table(C, 380, "audit_logs", [
    ("id", "bigint", "PK"), ("created_at", "timestamptz", ""), ("agent_id", "uuid", "FK"),
    ("user_id", "uuid", "FK"), ("tool_id", "uuid", "FK"), ("params_masked", "jsonb", ""),
    ("decision", "varchar", ""), ("detector_label", "varchar", ""),
    ("approval_status", "varchar", ""), ("result_status", "varchar", ""), ("latency_ms", "int", "")])

alerts = d.table(B, 800, "alerts", [
    ("id", "uuid", "PK"), ("type", "varchar", ""), ("severity", "varchar", ""),
    ("agent_id", "uuid", "FK"), ("audit_log_id", "bigint", "FK"), ("status", "varchar", ""),
    ("created_at", "timestamptz", "")])
approvals = d.table(C, 800, "approval_requests", [
    ("id", "uuid", "PK"), ("audit_log_id", "bigint", "FK"), ("status", "varchar", ""),
    ("requested_at", "timestamptz", ""), ("decided_by", "uuid", "FK"),
    ("decided_at", "timestamptz", ""), ("expires_at", "timestamptz", "")])

R = W  # right-edge offset
# Row 1
d.relation([(A + R, 100), (B, 100)], "one", "zero_many")
d.relation([(C, 115), (B + R, 115)], "one", "zero_many")
d.relation([(D, 115), (C + R, 115)], "one", "one_many")
# roles → users / agents
d.relation([(175, 164), (175, 380)], "one", "zero_many")
d.relation([(270, 164), (270, 330), (520, 330), (520, 380)], "one", "zero_many")
# users → agents (owner), agents → audit
d.relation([(A + R, 470), (B, 470)], "one", "zero_many", "sahibi", offset=(0, -16))
d.relation([(B + R, 450), (C, 450)], "one", "zero_many")
# users → audit (on behalf of)
d.relation([(A + R, 530), (370, 530), (370, 640), (C, 640)], "one", "zero_many", "adına", at=0.86, offset=(0, -14))
# tools → audit
d.relation([(955, 190), (955, 380)], "one", "zero_many")
# audit → approval (0..1)
d.relation([(955, 712), (955, 800)], "one", "zero_one")
# users → approval (decided_by)
d.relation([(130, 556), (130, 1065), (1000, 1065), (1000, 1028)], "zero_one", "zero_many", "karar veren", at=0.5, offset=(0, -14))
# agents → alerts, audit → alerts
d.relation([(565, 582), (565, 800)], "one", "zero_many")
d.relation([(C, 690), (760, 690), (760, 860), (B + R, 860)], "zero_one", "zero_many")

# Legend
lx, ly = 1210, 420
d.back.append(f'<rect x="{lx}" y="{ly}" width="270" height="250" rx="10" fill="#FAFBFD" stroke="#C9CFE0"/>')
d._text(lx + 18, ly + 26, "Gösterim", size=14, weight=700, anchor="start")
for i, (kind, text) in enumerate([("one", "Tam olarak bir"), ("zero_one", "Sıfır veya bir"),
                                   ("zero_many", "Sıfır veya çok"), ("one_many", "Bir veya çok")]):
    y = ly + 62 + i * 34
    d.relation([(lx + 20, y), (lx + 78, y)], "none", kind)
    d._text(lx + 96, y, text, size=13, weight=400, color=MUTED, anchor="start")
d._text(lx + 18, ly + 212, "PK birincil anahtar · FK yabancı anahtar", size=12, weight=400, color=MUTED, anchor="start")

d.save("er")
