import { useCallback, useEffect, useState } from "react";
import { ApiError, type Api } from "../api";
import { useT } from "../i18n";
import type { Alert, AnomalyStatus, Suspension } from "../types";
import { Empty, Skeleton, ago, useNow } from "../components/ui";
import { Reasons, pct } from "../components/anomaly";
import * as I from "../components/icons";
import BehaviourMap from "../components/BehaviourMap";

/** Behaviour analysis (FR-14 to FR-16, D-014): who is suspended, the model in use, how it decides. */
export default function Anomaly({ api, alerts, onChange }: { api: Api; alerts: Alert[]; onChange: () => void }) {
  const { t, lang } = useT();
  const now = useNow(5000);
  const [s, setS] = useState<AnomalyStatus | null>(null);
  const [err, setErr] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    try { setS(await api.anomaly()); setErr(false); } catch { setErr(true); }
  }, [api]);

  useEffect(() => {
    load();
    const id = setInterval(load, 4000);
    return () => clearInterval(id);
  }, [load]);

  const done = async (text: string) => { setMsg(text); await load(); onChange(); setTimeout(() => setMsg(null), 6000); };
  const suspended = s?.suspended ?? [];
  const date = (iso?: string) => (iso ? new Date(iso).toLocaleString(lang === "tr" ? "tr-TR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }) : "–");
  const day = (iso?: string) => (iso ? new Date(iso).toLocaleDateString(lang === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "short" }) : "?");

  return (
    <>
      <div className="head">
        <div><h1>{t("an.title")}</h1><p>{t("an.lead")}</p></div>
      </div>
      {err && <div className="banner" style={{ borderColor: "var(--red)" }}><I.Info size={16} />{t("login.error")}</div>}
      {msg && <div className="banner ok" role="status"><I.Check size={16} />{msg}</div>}
      {s && !s.enabled && <div className="card"><Empty icon={<I.Radar size={42} />} text={t("an.off")} /></div>}

      {(!s || s.enabled) && (
        <>
          <section className="card">
            <div style={{ display: "flex", alignItems: "baseline", gap: 10, flexWrap: "wrap" }}>
              <h3>{t("an.suspended")}</h3>
              {suspended.length > 0 && <span className="chip deny">{suspended.length}</span>}
            </div>
            <div className="sub">{t("an.suspended.lead")}</div>
            {!s && <Skeleton h={90} />}
            {s && suspended.length === 0 && <Empty icon={<I.Lock size={36} />} text={t("an.suspended.empty")} />}
            <div className="susp-list">
              {suspended.map((x) => (
                <Held key={x.actor} x={x} alert={alerts.find((a) => a.id === x.alert_id)} now={now} api={api} onDone={done} />
              ))}
            </div>
          </section>

          <section className="card" style={{ marginTop: 16 }}>
            <h3>{t("an.map.title")}</h3><div className="sub">{t("an.map.lead")}</div>
            {s ? <BehaviourMap actors={s.actors ?? []} threshold={s.threshold ?? 0.998} highRisk={s.high_risk ?? 0.9995} /> : <Skeleton h={300} />}
          </section>

          <div className="grid two" style={{ marginTop: 16 }}>
            <section className="card">
              <h3>{t("an.model")}</h3><div className="sub">{t("an.model.lead")}</div>
              {s ? (
                <dl className="kv wide">
                  <dt>{t("an.mode")}</dt>
                  <dd><span className={`chip ${s.suspend ? "deny" : "info"}`}>{t(s.suspend ? "an.mode.suspend" : "an.mode.alert")}</span></dd>
                  <dt>{t("an.threshold")}</dt><dd className="mono">{s.threshold != null ? pct(lang, s.threshold, 2) : "–"}</dd>
                  <dt>{t("an.highRisk")}</dt><dd className="mono">{s.high_risk != null ? pct(lang, s.high_risk, 2) : "–"}</dd>
                  <dt>{t("an.trained")}</dt><dd>{date(s.model?.trained_at)}</dd>
                  <dt>{t("an.trainPeriod")}</dt>
                  <dd>{day(s.model?.train_period?.[0])} → {day(s.model?.train_period?.[1])} · {t("an.events", { n: (s.model?.train_events ?? 0).toLocaleString() })}</dd>
                  <dt>{t("an.valPeriod")}</dt><dd>{day(s.model?.val_period?.[0])} → {day(s.model?.val_period?.[1])}</dd>
                  <dt>{t("an.actors")}</dt><dd>{s.model?.actors ?? "–"}</dd>
                  <dt>{t("an.observed")}</dt><dd>{t("an.events", { n: (s.observed ?? 0).toLocaleString() })}</dd>
                  <dt>{t("an.speed")}</dt><dd className="mono">{s.mean_ms_per_event != null ? `${s.mean_ms_per_event.toFixed(2)} ms` : "–"}</dd>
                </dl>
              ) : <Skeleton h={220} />}
              {s && <Reload api={api} onDone={(st) => done(t("an.reloaded", { at: date(st.model?.trained_at) }))} />}
            </section>

            <section className="card how">
              <h3>{t("an.how")}</h3>
              <div className="step"><span className="dot f" /><p>{t("an.how.forest")}</p></div>
              <div className="step"><span className="dot q" /><p>{t("an.how.sequence")}</p></div>
              <div className="step"><span className="dot d" />
                <p>{t("an.how.decide", {
                  a: ((s?.threshold ?? 0.998) * 100).toLocaleString(lang === "tr" ? "tr-TR" : "en-GB", { maximumFractionDigits: 2 }),
                  s: ((s?.high_risk ?? 0.9995) * 100).toLocaleString(lang === "tr" ? "tr-TR" : "en-GB", { maximumFractionDigits: 2 }),
                })}</p>
              </div>
              <a className="btn ghost sm" href="#/alerts?kind=anomaly" style={{ marginTop: 8 }}>{t("nav.alerts")} <I.Arrow size={14} /></a>
            </section>
          </div>
        </>
      )}
    </>
  );
}

function Held({ x, alert, now, api, onDone }: {
  x: Suspension; alert: Alert | undefined; now: number; api: Api; onDone: (msg: string) => Promise<void>;
}) {
  const { t, lang } = useT();
  const [note, setNote] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const lift = async () => {
    if (!confirming) { setConfirming(true); return; }
    setConfirming(false);
    setBusy(true);
    setErr(null);
    try {
      await api.lift(x.actor, note.trim() || undefined);
      await onDone(t("an.lifted"));
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 404 ? t("an.notSuspended") : t("err.generic"));
      setBusy(false);
    }
  };

  return (
    <article className="susp" aria-label={x.actor}>
      <div className="lockmark" aria-hidden><I.Lock size={22} /></div>
      <div style={{ minWidth: 0 }}>
        <div className="ameta" style={{ marginTop: 0 }}>
          <span><I.Bot size={14} /> <b>{x.agent.replace(/^agent:/, "")}</b></span>
          {x.user && <span><I.User size={14} /> <b>{x.user.replace(/^user:/, "")}</b></span>}
          <span><I.Clock size={14} /> {t("an.since")}: {ago(t, now - x.since)}</span>
        </div>
        <div className="rhead">{t("an.why")}</div>
        <Reasons t={t} lang={lang} details={alert?.details ?? { reasons: x.reasons }} max={4} />
        <div className="actions">
          <div className="field">
            <label htmlFor={`ln-${x.actor}`}>{t("an.note")}</label>
            <input id={`ln-${x.actor}`} className="input" value={note} maxLength={500} disabled={busy} onChange={(e) => setNote(e.target.value)} />
          </div>
          {alert && <a className="btn ghost" href="#/alerts?kind=anomaly">{t("an.goAlert")}</a>}
          <button className="btn good" disabled={busy} onClick={lift} onBlur={() => setTimeout(() => setConfirming(false), 200)}
            style={confirming ? { background: "var(--green)", color: "#04140D" } : undefined}>
            {busy ? <I.Refresh className="spin" size={15} /> : <I.Unlock size={15} />}{confirming ? t("an.liftSure") : t("an.lift")}
          </button>
        </div>
        {confirming && <div style={{ color: "var(--amber)", fontSize: 13, marginTop: 8 }}>{t("an.liftConfirm")}</div>}
        {err && <div className="err" style={{ marginTop: 8 }}>{err}</div>}
      </div>
    </article>
  );
}

function Reload({ api, onDone }: { api: Api; onDone: (s: AnomalyStatus) => Promise<void> }) {
  const { t } = useT();
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const go = async () => {
    if (!confirming) { setConfirming(true); return; }
    setConfirming(false);
    setBusy(true);
    setErr(null);
    try { await onDone(await api.reloadModel()); } catch { setErr(t("an.reloadFailed")); }
    setBusy(false);
  };
  return (
    <div style={{ marginTop: 4 }}>
      <button className="btn ghost" disabled={busy} onClick={go} onBlur={() => setTimeout(() => setConfirming(false), 200)}>
        {busy ? <I.Refresh className="spin" size={15} /> : <I.Refresh size={15} />}{confirming ? t("an.reloadSure") : t("an.reload")}
      </button>
      {confirming && <div style={{ color: "var(--amber)", fontSize: 13, marginTop: 8 }}>{t("an.reloadConfirm")}</div>}
      {err && <div className="err" style={{ marginTop: 8 }}>{err}</div>}
    </div>
  );
}
