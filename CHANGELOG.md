# Changelog

Dates are when the work was committed.

## 0.4.0 · 2026-12-18
- A new identity for the whole project, apart from Gözcü's: lapis and copper, a tiled city gate at night,
  ivory by day. The site is one page of eight full-screen chapters over a 3D city wall with four gates and
  Gözcü's watchtower, whose light reads every answer on its way back to the agent. The dashboard, the
  recorded run and the study follow the same palette and type. Day and night follow the theme switch;
  the wall can be taken down behind the attack replay to show what gets through without it; the
  visitor steers the tower's light to read Gözcü's score; optional synthesised sound; a presentation
  mode (P) with speaker notes; the dashboard's sign-in screen shows the wall and the tower.
- Gözcü's reasons in every injection alert: the segment that decided, its score against the threshold
  and the words behind it. Repeated reads of the same poisoned text fold into one alert with a count
  (D-022).
- Dashboard: a behaviour map on the Behaviour page, every agent and person placed by the two anomaly
  models' latest scores, with the alert and suspension zones.
- Dashboard: live topology on the Live traffic page, each call drawn from its agent through the
  gateway's checks to its system or to the check that refused it.
- The dashboard demo and the landing page run Gözcü's first stage in the browser; on the landing page
  a visitor writes the e-mail the agent will read and sees what the agent receives.
- HTTPS through Caddy in Docker Compose (D-021); `scripts/add_admin.py` for the first dashboard
  account; a secret scan in the tests.
- End-to-end attack experiment with a real model agent (D-019); online usability study (D-020).
- Anomaly module (Isolation Forest and an LSTM) inside the gateway with per actor suspension (D-014,
  D-015); PostgreSQL in Compose and policies edited from the dashboard (D-016); penetration test as
  code (D-017); performance and load test (D-018).
- Administration dashboard served by the gateway, personal log-in (D-013); the agent never sees the
  detector's score (D-012).
- Project site: a 3D model of the gateway on the landing page, the 64 attacks of the end-to-end
  experiment replayed from their results, a clickable architecture diagram and a 90 second video;
  the admin dashboard has page transitions and charts that grow in.
- Project site: one navigation bar across the overview, the panel demo, the recorded run and the
  study, with page transitions; the recorded run was recorded again on this version.

## 0.3.0 · 2026-12-07
- MCP endpoint with signed Ed25519 agent tokens, RBAC for the agent and the person it acts for, per
  agent rate limit (D-005, D-006).
- Approval of critical calls over SSE with an admin API (D-007); tool output screened with Gözcü
  (D-008).
- Salesforce over the REST API (D-009); Docker Compose with the detector (D-010); personal data
  masked in the audit log (D-011).

## 0.2.0 · 2026-11-14
- Requirements, architecture, data flow, sequence and ER diagrams, dashboard wireframes.
- STRIDE threat model mapped to the OWASP LLM risks, cost, risk register and traceability matrix.

## 0.1.0 · 2026-11-04
- Project proposal and repository.
