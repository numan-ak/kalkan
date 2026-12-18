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
  const ev = a.details.evidence as Evidence | undefined;
  return (
    <article className="alert">
      <div className="stripe" />
      <div style={{ minWidth: 0 }}>
        <div className="arow">
          <span className="chip deny">{t("al.kind.injection")}</span>
          <span className="tag">{a.tool ?? "–"}</span>
          <span className={`chip ${a.action === "blocked" ? "deny" : "info"}`}>{t(`al.action.${a.action}`)}</span>
          {Number(a.details.repeats) > 1 && <span className="chip neutral" title={t("al.repeatsHint")}>{t("al.repeats", { n: Number(a.details.repeats) })}</span>}
          <span className="when">{a.details.last_at ? t("al.lastSeen", { ago: ago(t, now - Number(a.details.last_at)) }) : ago(t, now - a.created_at)}</span>
        </div>
        <div className="ameta">
          <span><I.Bot size={14} /> {a.agent.replace(/^agent:/, "")}</span>
          {a.on_behalf_of && <span><I.User size={14} /> {a.on_behalf_of.replace(/^user:/, "")}</span>}
          {a.details.path && <span>{t("al.where")}: <code>{String(a.details.path)}</code></span>}
        </div>
        {a.details.excerpt && !ev?.segment && <div className="excerpt">{highlight(String(a.details.excerpt))}{String(a.details.excerpt).length >= 200 ? "…" : ""}</div>}
        {ev && <Evidence ev={ev} excerpt={a.details.excerpt ? String(a.details.excerpt) : null} />}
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

type Evidence = {
  detector?: string; model_version?: string; threshold?: number; escalated?: boolean; language?: string;
  segment?: { text: string; score: number; whole_text: boolean; segments: number } | null;
  words?: string[]; // the browser model also names the terms that pushed the score up
};

// Gözcü's reasons for flagging a text (D-022): the part it found most suspicious, its score against
// the threshold, the model that decided. Shown to administrators only; the agent never sees them.
function Evidence({ ev, excerpt }: { ev: Evidence; excerpt: string | null }) {
  const { t, lang } = useT();
  const [open, setOpen] = useState(false);
  const seg = ev.segment;
  const th = typeof ev.threshold === "number" ? ev.threshold : null;
  const n = (x: number) => x.toLocaleString(lang, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return (
    <div className="evidence">
      <div className="ev-head">
        <I.Radar size={15} />
        <b>{t("al.ev.title", { who: ev.detector ?? "Gözcü" })}</b>
        {ev.model_version && <span className="tag">{ev.model_version}</span>}
      </div>
      {seg && (
        <>
          <div className="ev-label">{seg.whole_text ? t("al.ev.whole") : t("al.ev.part", { n: seg.segments })}</div>
          <div className="excerpt ev-seg">{highlight(seg.text)}</div>
        </>
      )}
      {seg && th != null && (
        <div className="ev-meter" role="img" aria-label={t("al.ev.meter", { s: n(seg.score), t: n(th) })}>
          <div className="ev-track"><div className="ev-fill" style={{ width: `${Math.min(1, seg.score) * 100}%` }} /><div className="ev-th" style={{ left: `${th * 100}%` }} /></div>
          <div className="ev-legend"><span>{t("al.ev.score", { s: n(seg.score) })}</span><span>{t("al.ev.threshold", { t: n(th) })}</span></div>
        </div>
      )}
      {ev.words && ev.words.length > 0 && (
        <div className="ev-words"><span>{t("al.ev.words")}</span>{ev.words.map((w) => <code key={w}>{w}</code>)}</div>
      )}
      {ev.escalated && <div className="ev-note">{t("al.ev.escalated")}</div>}
      {excerpt && seg && !seg.whole_text && (
        <button type="button" className="ev-more" aria-expanded={open} onClick={() => setOpen((x) => !x)}>
          {open ? t("al.ev.less") : t("al.ev.more")}
        </button>
      )}
      {open && excerpt && <div className="excerpt ev-context">{highlight(excerpt)}{excerpt.length >= 200 ? "…" : ""}</div>}
    </div>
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
