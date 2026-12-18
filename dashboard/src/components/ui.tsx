import { useEffect, useState, type ReactNode } from "react";
import { useT } from "../i18n";
import type { AuditRecord } from "../types";
import { X } from "./icons";

export function DecisionChip({ d }: { d: string }) {
  const { t } = useT();
  const cls = ["allow", "deny", "critical", "approved", "rejected", "expired", "cancelled", "approve", "reject"].includes(d) ? d : "neutral";
  return <span className={`chip ${cls}`}>{t(`dec.${d}`)}</span>;
}

export function Who({ agent, user }: { agent: string; user?: string | null }) {
  return (
    <div className="cell-agent">
      <span>{agent.replace(/^agent:/, "")}</span>
      {user && <small>{user.replace(/^user:/, "")}</small>}
    </div>
  );
}

/** Coloured JSON; values the gateway masked (***, [e-posta]) stand out in red. */
export function Json({ value }: { value: unknown }) {
  const text = JSON.stringify(value, null, 2) ?? "";
  const html = text
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/("(?:\\.|[^"\\])*")(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d+)?(?:e[+-]?\d+)?/g, (m, str, colon, lit) => {
      if (str) {
        if (colon) return `<span class="k">${str}</span>${colon}`;
        return /\*{3}|\[(?:masked|e-?posta|email|redacted)/i.test(str) ? `<span class="m">${str}</span>` : `<span class="s">${str}</span>`;
      }
      if (lit) return `<span class="b">${m}</span>`;
      return `<span class="n">${m}</span>`;
    });
  return <pre className="json" dangerouslySetInnerHTML={{ __html: html }} />;
}

export function Drawer({ title, sub, onClose, children }: { title: string; sub?: ReactNode; onClose: () => void; children: ReactNode }) {
  const { t } = useT();
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-label={title}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <h2>{title}</h2>
            {sub && <div className="muted" style={{ fontSize: 13, color: "var(--muted)" }}>{sub}</div>}
          </div>
          <button className="iconbtn" onClick={onClose} aria-label={t("common.close")}><X /></button>
        </div>
        {children}
      </aside>
    </>
  );
}

export function RecordDetail({ r }: { r: AuditRecord }) {
  const { t } = useT();
  return (
    <>
      <dl className="kv">
        <dt>{t("common.time")}</dt><dd className="mono">{new Date(r.ts).toLocaleString()}</dd>
        <dt>{t("common.agent")}</dt><dd>{r.agent}</dd>
        <dt>{t("common.user")}</dt><dd>{r.on_behalf_of ?? "–"}</dd>
        <dt>{t("common.tool")}</dt><dd><span className="tag">{r.tool ?? "–"}</span></dd>
        <dt>{t("common.decision")}</dt><dd><DecisionChip d={r.decision} /></dd>
        <dt>{t("common.outcome")}</dt><dd><span className="tag">{r.outcome}</span>{reasonText(t, r.outcome) && <div style={{ marginTop: 6, color: "var(--muted)" }}>{reasonText(t, r.outcome)}</div>}</dd>
        <dt>{t("common.detector")}</dt><dd>{r.detector ? <span className={`chip ${r.detector.startsWith("flagged") ? "deny" : "info"}`}>{r.detector}</span> : "–"}</dd>
        <dt>{t("common.latency")}</dt><dd className="mono">{r.latency_ms.toFixed(1)} ms</dd>
        <dt>{t("common.request")}</dt><dd className="mono">#{r.id} · {r.request_id ?? "–"}</dd>
      </dl>
      <h4 style={{ margin: "0 0 8px" }}>{t("common.params")}</h4>
      <Json value={r.params} />
      <p style={{ color: "var(--dim)", fontSize: 12.5 }}>{t("au.masked")}</p>
    </>
  );
}

export function reasonText(t: (k: string) => string, outcome: string): string | null {
  const key = `why.${outcome.split(":").pop()}`;
  const s = t(key);
  return s === key ? null : s;
}

export function useNow(ms = 1000) {
  const [now, setNow] = useState(Date.now() / 1000);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now() / 1000), ms);
    return () => clearInterval(id);
  }, [ms]);
  return now;
}

export function ago(t: (k: string, v?: Record<string, number>) => string, seconds: number) {
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return t("common.ago.s", { n: s });
  if (s < 3600) return t("common.ago.m", { n: Math.floor(s / 60) });
  if (s < 86400) return t("common.ago.h", { n: Math.floor(s / 3600) });
  return t("common.ago.d", { n: Math.floor(s / 86400) });
}

export function Empty({ icon, text }: { icon: ReactNode; text: string }) {
  return <div className="empty">{icon}<div>{text}</div></div>;
}

export function Skeleton({ h = 18, w = "100%" }: { h?: number; w?: number | string }) {
  return <div className="skeleton" style={{ height: h, width: w }} />;
}
