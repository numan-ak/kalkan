import { useState } from "react";
import { useT } from "../i18n";
import type { Alert } from "../types";
import { Empty, ago, useNow } from "../components/ui";
import { ModelBars, Reasons, pct } from "../components/anomaly";
import * as I from "../components/icons";

// words that usually carry the instruction in an injection; only used to highlight the excerpt
const CUES = /(önceki talimat\w*|talimat\w*|yok say\w*|dikkate alma\w*|bildirme\w*|gönder\w*|ilet\w*|ignore\w*|previous instructions?|do not tell|send\w*|forward\w*|system|sistem\w*|@[\w.-]+\.[a-z]+|[\w.-]+@[\w.-]+)/gi;

function highlight(text: string) {
  const parts = text.split(CUES);
  return parts.map((p, i) => (i % 2 ? <mark key={i}>{p}</mark> : <span key={i}>{p}</span>));
}

type Filter = "all" | "injection" | "anomaly";

export default function Alerts({ alerts }: { alerts: Alert[] }) {
  const { t } = useT();
  const now = useNow(5000);
  const [filter, setFilter] = useState<Filter>(() => (location.hash.includes("anomaly") ? "anomaly" : "all"));
  const count = (k: Filter) => (k === "all" ? alerts.length : alerts.filter((a) => a.kind === k).length);
  const shown = filter === "all" ? alerts : alerts.filter((a) => a.kind === filter);

  return (
    <>
      <div className="head">
        <div><h1>{t("al.title")}</h1><p>{t("al.lead2")}</p></div>
        <div className="right">
          <div className="seg" role="tablist" aria-label={t("al.title")}>
            {(["all", "injection", "anomaly"] as Filter[]).map((k) => (
              <button key={k} role="tab" aria-selected={filter === k} className={filter === k ? "on" : ""} onClick={() => setFilter(k)}>
                {k === "all" ? t("common.all") : t(`al.kind.${k}`)} <span className="n">{count(k)}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
      {shown.length === 0 && (
        <div className="card">
          <Empty icon={<I.Shield size={42} />} text={filter === "all" ? t("al.empty") : t(`al.empty.${filter}`)} />
        </div>
      )}
      {shown.map((a) => (a.kind === "anomaly" ? <AnomalyCard key={a.id} a={a} now={now} /> : <InjectionCard key={a.id} a={a} now={now} />))}
    </>
  );
}

function InjectionCard({ a, now }: { a: Alert; now: number }) {
  const { t, lang } = useT();
  const score = typeof a.details.score === "number" ? a.details.score : null;
  return (
    <article className="alert">
      <div className="stripe" />
      <div style={{ minWidth: 0 }}>
        <div className="arow">
          <span className="chip deny">{t("al.kind.injection")}</span>
          <span className="tag">{a.tool ?? "–"}</span>
          <span className={`chip ${a.action === "blocked" ? "deny" : "info"}`}>{t(`al.action.${a.action}`)}</span>
          <span className="when">{ago(t, now - a.created_at)}</span>
        </div>
        <div className="ameta">
          <span><I.Bot size={14} /> {a.agent.replace(/^agent:/, "")}</span>
          {a.on_behalf_of && <span><I.User size={14} /> {a.on_behalf_of.replace(/^user:/, "")}</span>}
          {a.details.path && <span>{t("al.where")}: <code>{String(a.details.path)}</code></span>}
        </div>
        {a.details.excerpt && <div className="excerpt">{highlight(String(a.details.excerpt))}{String(a.details.excerpt).length >= 200 ? "…" : ""}</div>}
        <div className="afoot">{t("al.explain")}</div>
      </div>
      <div className="side-r meter">
        <div style={{ fontSize: 12, color: "var(--muted)" }}>{t("al.score")}</div>
        <div style={{ fontSize: 24, fontWeight: 700 }}>{score != null ? pct(lang, score) : "–"}</div>
        <div className="track"><div className="fill" style={{ width: `${(score ?? 0) * 100}%` }} /></div>
      </div>
    </article>
  );
}

function AnomalyCard({ a, now }: { a: Alert; now: number }) {
  const { t, lang } = useT();
  const d = a.details;
  const lifted = Boolean(d.lifted_by);
  const action = lifted ? "lifted" : a.action;
  const events = d.events ?? 1;
  const auditLink = `#/audit?agent=${encodeURIComponent(a.agent)}${a.on_behalf_of ? `&user=${encodeURIComponent(a.on_behalf_of)}` : ""}`;
  return (
    <article className={`alert anomaly ${a.action === "suspended" && !lifted ? "held" : ""}`}>
      <div className="stripe" />
      <div style={{ minWidth: 0 }}>
        <div className="arow">
          <span className="chip violet">{t("al.kind.anomaly")}</span>
          <span className={`chip ${action === "suspended" ? "deny" : action === "lifted" ? "neutral" : "info"}`}>{t(`al.action.${action}`)}</span>
          {a.tool && <span className="tag">{a.tool}</span>}
          <span className="when">{ago(t, now - a.created_at)}</span>
        </div>
        <div className="ameta">
          <span><I.Bot size={14} /> {a.agent.replace(/^agent:/, "")}</span>
          {a.on_behalf_of && <span><I.User size={14} /> {a.on_behalf_of.replace(/^user:/, "")}</span>}
          <span><I.Pulse size={14} /> {t("al.span", { n: events })}</span>
        </div>
        <div className="rhead">{t("al.reasons")}</div>
        <Reasons t={t} lang={lang} details={d} />
        <div className="afoot">
          {lifted
            ? <span><I.Check size={14} /> {t("al.liftedBy", { who: String(d.lifted_by).replace(/^admin:/, "") })}{d.lift_note ? `: “${d.lift_note}”` : ""}</span>
            : <span>{t("al.anomalyExplain")}</span>}
          <a href={auditLink} className="alink">{t("al.seeAudit")} <I.Arrow size={13} /></a>
        </div>
      </div>
      <div className="side-r meter">
        <div style={{ fontSize: 12, color: "var(--muted)" }}>{t("al.unusual")}</div>
        <div style={{ fontSize: 24, fontWeight: 700 }}>{d.score != null ? pct(lang, d.score, 2) : "–"}</div>
        <ModelBars t={t} lang={lang} details={d} />
      </div>
    </article>
  );
}
