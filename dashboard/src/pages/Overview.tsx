import { useEffect, useState } from "react";
import type { Api } from "../api";
import type { Route } from "../App";
import { useT } from "../i18n";
import type { AuditRecord, Overview as O } from "../types";
import { BarList, Donut, Legend, Spark, TrafficChart, useCountUp } from "../components/charts";
import { DecisionChip, Skeleton, ago, reasonText, useNow } from "../components/ui";
import * as I from "../components/icons";

const WINDOWS = ["15m", "1h", "24h", "7d"] as const;
const SPAN: Record<string, number> = { "15m": 900, "1h": 3600, "24h": 86400, "7d": 604800 };
const DENIALS = ["tool_not_allowed", "operation_not_allowed", "user_not_permitted", "unknown_user", "unknown_role",
  "missing_token", "invalid_signature", "expired_token", "rate_limited", "invalid_params", "unknown_tool", "agent_suspended"];

export default function Overview({ api, go, pending, suspended }: { api: Api; go: (r: Route) => void; pending: number; suspended: number }) {
  const { t, lang } = useT();
  const pct = (n: number) => (lang === "tr" ? `%${n}` : `${n}%`);
  const [win, setWin] = useState<(typeof WINDOWS)[number]>(() => (sessionStorage.getItem("kalkan.win") as "24h") || "24h");
  const [o, setO] = useState<O | null>(null);
  const [recent, setRecent] = useState<AuditRecord[]>([]);
  const [err, setErr] = useState(false);
  const now = useNow(5000);

  useEffect(() => {
    sessionStorage.setItem("kalkan.win", win);
    let stop = false;
    const load = async () => {
      try {
        const [ov, rec] = await Promise.all([api.overview(win), api.auditLogs({ limit: 8 })]);
        if (!stop) { setO(ov); setRecent(rec.records); setErr(false); }
      } catch { if (!stop) setErr(true); }
    };
    load();
    const id = setInterval(load, win === "15m" ? 3000 : 6000);
    return () => { stop = true; clearInterval(id); };
  }, [api, win]);

  const d = o?.stats.decisions ?? {};
  const allowed = (d.allow ?? 0) + (d.approved ?? 0);
  const denied = (d.deny ?? 0) + (d.rejected ?? 0);
  const total = o?.stats.total ?? 0;
  const series = (k: "allow" | "deny" | "critical") => (o?.timeline ?? []).slice(-24).map((b) => b[k]);
  const denyReasons = Object.entries(o?.stats.outcomes ?? {}).filter(([k]) => DENIALS.includes(k))
    .map(([k, v]) => [reasonText(t, k) ?? k, v] as [string, number]).slice(0, 6);

  return (
    <>
      <div className="head">
        <div><h1>{t("ov.title")}</h1><p>{t("ov.lead")}</p></div>
        <div className="right">
          <div className="seg" role="tablist">
            {WINDOWS.map((w) => <button key={w} className={w === win ? "on" : ""} onClick={() => setWin(w)}>{t(`ov.window.${w}`)}</button>)}
          </div>
        </div>
      </div>
      {err && <div className="banner" style={{ borderColor: "var(--red)" }}><I.Info size={16} />{t("login.error")}</div>}

      <div className="grid kpis">
        <Kpi label={t("ov.calls")} value={o ? total.toLocaleString() : null} icon={<I.Bolt size={15} />} spark={<Spark values={(o?.timeline ?? []).slice(-24).map((b) => b.allow + b.deny + b.critical + b.other)} color="var(--blue)" />} />
        <Kpi label={t("ov.allowed")} value={o ? allowed.toLocaleString() : null} unit={total ? pct(Math.round((allowed / total) * 100)) : ""} color="var(--green)" spark={<Spark values={series("allow")} color="var(--green)" />} />
        <Kpi label={t("ov.denied")} value={o ? denied.toLocaleString() : null} unit={total ? pct(Math.round((denied / total) * 100)) : ""} color="var(--red)" spark={<Spark values={series("deny")} color="var(--red)" />} />
        <Kpi label={t("ov.pending")} value={o ? String(pending) : null} color="var(--amber)" onClick={() => go("approvals")} hl={pending > 0} />
        <Kpi label={t("ov.alerts2")} value={o ? String(o.alerts) : null} color="var(--red)" onClick={() => go("alerts")}
          foot={o?.alerts_by_kind ? t("ov.alertsSplit", { i: o.alerts_by_kind.injection, a: o.alerts_by_kind.anomaly }) : undefined} />
        <Kpi label={t("ov.latency")} value={o?.stats.mean_latency_ms != null ? o.stats.mean_latency_ms.toFixed(1) : o ? "–" : null} unit="ms" color="var(--cyan)" />
      </div>

      <div className="grid two" style={{ marginTop: 16 }}>
        <div className="card">
          <div style={{ display: "flex", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
            <div><h3>{t("ov.traffic")}</h3><div className="sub">{t("ov.traffic.lead")}</div></div>
            <span style={{ marginLeft: "auto" }}><Legend /></span>
          </div>
          {o ? <TrafficChart data={o.timeline} bucket={o.bucket_s} span={SPAN[win]} /> : <Skeleton h={230} />}
        </div>
        <div className="card">
          <h3>{t("ov.decisions")}</h3><div className="sub">{t(`ov.window.${win}`)}</div>
          {o ? (
            <Donut label={t("ov.calls")} parts={[
              { label: t("dec.allow"), value: d.allow ?? 0, color: "var(--green)" },
              { label: t("dec.deny"), value: d.deny ?? 0, color: "var(--red)" },
              { label: t("dec.critical"), value: d.critical ?? 0, color: "var(--amber)" },
              { label: t("dec.approved"), value: d.approved ?? 0, color: "var(--cyan)" },
              { label: t("dec.rejected"), value: d.rejected ?? 0, color: "var(--violet)" },
            ]} />
          ) : <Skeleton h={168} />}
        </div>
      </div>

      <div className="grid three" style={{ marginTop: 16 }}>
        <div className="card">
          <h3>{t("ov.topAgents")}</h3><div className="sub">{t(`ov.window.${win}`)}</div>
          <BarList empty={t("common.none")} items={Object.entries(o?.stats.agents ?? {}).map(([k, v]) => [k.replace(/^agent:/, ""), v] as [string, number]).slice(0, 6)} />
        </div>
        <div className="card">
          <h3>{t("ov.topTools")}</h3><div className="sub">{t(`ov.window.${win}`)}</div>
          <BarList empty={t("common.none")} items={Object.entries(o?.stats.tools ?? {}).slice(0, 6)} />
        </div>
        <div className="card">
          <h3>{t("ov.denyReasons")}</h3><div className="sub">{t(`ov.window.${win}`)}</div>
          <BarList red empty={t("common.none")} items={denyReasons} />
        </div>
      </div>

      <div className="grid two" style={{ marginTop: 16 }}>
        <div className="card">
          <div style={{ display: "flex", alignItems: "center" }}>
            <div><h3>{t("ov.recent")}</h3><div className="sub">{t("live.lead")}</div></div>
            <button className="btn ghost sm" style={{ marginLeft: "auto" }} onClick={() => go("live")}>{t("nav.live")} <I.Arrow size={14} /></button>
          </div>
          <div className="feed">
            {recent.map((r) => (
              <div className="it" key={r.id}>
                <span className="t">{ago(t, now - Date.parse(r.ts) / 1000)}</span>
                <div style={{ display: "flex", gap: 10, alignItems: "center", minWidth: 0 }}>
                  <span className="tag">{r.tool ?? String(r.params?.method ?? "–")}</span>
                  <span style={{ color: "var(--muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.agent.replace(/^agent:/, "")}</span>
                </div>
                <DecisionChip d={r.decision} />
              </div>
            ))}
            {!o && [0, 1, 2, 3].map((i) => <div key={i} style={{ padding: "9px 0" }}><Skeleton /></div>)}
          </div>
        </div>
        <div className="card">
          <h3>{t("ov.status")}</h3><div className="sub">/health</div>
          {o ? (
            <dl className="kv" style={{ margin: 0, gridTemplateColumns: "120px 1fr" }}>
              <dt>{t("ov.version")}</dt><dd className="mono">{o.version}</dd>
              <dt>{t("ov.screening")}</dt><dd><span className={`chip ${o.screening === "off" ? "neutral" : "allow"}`}>{o.screening}</span></dd>
              <dt>{t("ov.connectors")}</dt><dd style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>{o.connectors.map((c) => <span key={c} className="tag">{c}</span>)}</dd>
              <dt>{t("ov.tools")}</dt><dd>{o.tools}</dd>
              <dt>{t("common.detector")}</dt><dd>{o.stats.screened} {t("ov.screened")} · <b style={{ color: o.stats.flagged ? "var(--red)" : undefined }}>{o.stats.flagged}</b> {t("ov.flagged")}</dd>
              {o.anomaly != null && <>
                <dt>{t("ov.anomaly")}</dt>
                <dd><span className={`chip ${o.anomaly === "off" ? "neutral" : "allow"}`}>{o.anomaly === "off" ? "off" : t(o.anomaly.includes("suspend") ? "an.mode.suspend" : "an.mode.alert")}</span></dd>
                <dt>{t("ov.suspended")}</dt><dd><b style={{ color: suspended ? "var(--red)" : undefined }}>{suspended}</b></dd>
              </>}
            </dl>
          ) : <Skeleton h={140} />}
          <div style={{ marginTop: 16 }}>
            {suspended > 0 && <button className="btn bad" onClick={() => go("anomaly")} style={{ width: "100%", marginBottom: 8 }}><I.Lock size={16} />{t("ov.goSuspended")} · {suspended}</button>}
            {pending > 0
              ? <button className="btn primary" onClick={() => go("approvals")} style={{ width: "100%" }}><I.Hand size={16} />{t("ov.goApprovals")} · {pending}</button>
              : <div className="pill" style={{ width: "100%", justifyContent: "center" }}><I.Check size={14} />{t("ov.allClear")}</div>}
          </div>
        </div>
      </div>
    </>
  );
}

function Kpi({ label, value, unit, icon, color, spark, onClick, hl, foot }: {
  label: string; value: string | null; unit?: string; icon?: React.ReactNode; color?: string; spark?: React.ReactNode; onClick?: () => void; hl?: boolean; foot?: string;
}) {
  return (
    <div className={`card kpi ${onClick ? "click" : ""} ${hl ? "hl" : ""}`} onClick={onClick} role={onClick ? "button" : undefined} tabIndex={onClick ? 0 : undefined}
      onKeyDown={(e) => onClick && e.key === "Enter" && onClick()}>
      {spark}
      <div className="label">{icon ?? <i className="swatch" style={{ background: color }} />}{label}</div>
      <div className="value">{value == null ? <Skeleton h={30} w={80} /> : <Counted text={value} />}{value && unit ? <small>{unit}</small> : null}</div>
      {foot && <div className="kfoot">{foot}</div>}
    </div>
  );
}

/** A KPI's number counts up; anything that is not a plain number is shown as it is. */
function Counted({ text }: { text: string }) {
  const plain = /^\d[\d.,\s]*$/.test(text);
  const tail = text.match(/[.,](\d+)$/);
  const decimals = tail && tail[1].length < 3 ? tail[1].length : 0;
  const v = useCountUp(plain ? Number(text.replace(/\D/g, "")) : 0);
  if (!plain) return <>{text}</>;
  return <>{decimals ? (v / 10 ** decimals).toFixed(decimals) : v.toLocaleString()}</>;
}
