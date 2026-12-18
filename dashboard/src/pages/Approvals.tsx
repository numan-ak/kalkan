import { useEffect, useState } from "react";
import { ApiError, type Api } from "../api";
import { useT } from "../i18n";
import type { Approval } from "../types";
import { Countdown } from "../components/charts";
import { DecisionChip, Empty, Json, ago, useNow } from "../components/ui";
import * as I from "../components/icons";

export default function Approvals({ api, pending, refresh }: { api: Api; pending: Approval[]; refresh: () => Promise<void> }) {
  const { t } = useT();
  const [tab, setTab] = useState<"pending" | "history">("pending");
  const [history, setHistory] = useState<Approval[]>([]);
  const [done, setDone] = useState<Record<string, string>>({});
  const now = useNow(1000);

  useEffect(() => {
    if (tab !== "history") return;
    api.approvals().then((xs) => setHistory(xs.filter((x) => x.status !== "pending"))).catch(() => undefined);
  }, [api, tab, pending.length]);

  return (
    <>
      <div className="head">
        <div><h1>{t("ap.title")}</h1><p>{t("ap.lead")}</p></div>
      </div>
      <div className="tabs" role="tablist">
        <button className={tab === "pending" ? "on" : ""} onClick={() => setTab("pending")}>{t("ap.pending")}<span className="n">{pending.length}</span></button>
        <button className={tab === "history" ? "on" : ""} onClick={() => setTab("history")}>{t("ap.history")}</button>
      </div>

      {tab === "pending" && (
        <>
          {Object.entries(done).map(([id, msg]) => (
            <div key={id} className="banner" style={{ animation: "rise .3s" }}><I.Check size={16} />{msg}<span className="mono" style={{ marginLeft: "auto" }}>{id}</span></div>
          ))}
          {pending.length === 0 && <div className="card"><Empty icon={<I.Inbox size={36} />} text={t("ap.empty")} /></div>}
          {pending.map((a) => (
            <Request key={a.id} a={a} now={now} api={api} onDone={async (msg) => {
              setDone((d) => ({ [a.id]: msg, ...d }));
              setTimeout(() => setDone((d) => { const n = { ...d }; delete n[a.id]; return n; }), 6000);
              await refresh();
            }} />
          ))}
        </>
      )}

      {tab === "history" && (
        <div className="card" style={{ padding: "14px 6px 6px" }}>
          {history.length === 0 ? <Empty icon={<I.Inbox size={34} />} text={t("common.none")} /> : (
            <div className="scroll-x">
              <table className="table responsive">
                <thead><tr><th>{t("ap.requested")}</th><th>{t("common.agent")}</th><th>{t("common.tool")}</th><th>{t("common.decision")}</th><th>{t("ap.decidedBy")}</th><th>{t("ap.noteCol")}</th></tr></thead>
                <tbody>
                  {history.map((a) => (
                    <tr key={a.id}>
                      <td className="mono muted">{new Date(a.created_at * 1000).toLocaleString()}</td>
                      <td>{a.agent.replace(/^agent:/, "")}<div style={{ color: "var(--dim)", fontSize: 12 }}>{a.on_behalf_of.replace(/^user:/, "")}</div></td>
                      <td><span className="tag">{a.tool}</span></td>
                      <td><DecisionChip d={a.status} /></td>
                      <td className="muted hide-sm">{a.decided_by?.replace(/^admin:/, "") ?? "–"}</td>
                      <td className="muted hide-sm" style={{ fontSize: 13 }}>{a.note ?? "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </>
  );
}

function Request({ a, now, api, onDone }: { a: Approval; now: number; api: Api; onDone: (msg: string) => Promise<void> }) {
  const { t } = useT();
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<"approve" | "reject" | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [leaving, setLeaving] = useState<"approve" | "reject" | null>(null);
  const expired = a.expires_at <= now;

  const decide = async (d: "approve" | "reject") => {
    if (d === "approve" && !confirming) { setConfirming(true); return; }
    setConfirming(false);
    setBusy(d);
    setErr(null);
    try {
      await api.decide(a.id, d, note.trim() || undefined);
      setLeaving(d);
      await new Promise((r) => setTimeout(r, matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 420));
      await onDone(t(d === "approve" ? "ap.done.approved" : "ap.done.rejected"));
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 409 ? t("ap.closed") : t("err.generic"));
      setBusy(null);
    }
  };

  return (
    <article className={`ap ${leaving ? "leave-" + leaving : ""}`} aria-label={a.tool}>
      <Countdown created={a.created_at} expires={a.expires_at} now={now} expiredLabel={t("ap.expired")} unit={t("ap.expires")} />
      <div style={{ minWidth: 0 }}>
        <h3><span className="tag" style={{ fontSize: 13, height: 26 }}>{a.tool}</span><span className="chip pending">{a.operation}</span></h3>
        <div className="meta">
          <span><I.Bot size={14} /> <b>{a.agent.replace(/^agent:/, "")}</b></span>
          <span><I.User size={14} /> <b>{a.on_behalf_of.replace(/^user:/, "")}</b></span>
          <span>{t("ap.role")}: <b>{a.role}</b></span>
          <span><I.Clock size={14} /> {ago(t, now - a.created_at)}</span>
        </div>
        <div className="why"><I.Info size={15} />{t("ap.why")}: {t(`why.${a.reason}`)}</div>
        <Json value={a.params} />
        <div className="actions">
          <div className="field">
            <label htmlFor={`n-${a.id}`}>{t("ap.note")}</label>
            <input id={`n-${a.id}`} className="input" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} disabled={expired || !!busy} />
          </div>
          <button className="btn bad" disabled={expired || !!busy} onClick={() => decide("reject")}>{busy === "reject" ? <I.Refresh className="spin" size={15} /> : <I.X size={15} />}{t("ap.reject")}</button>
          <button className="btn good" disabled={expired || !!busy} onClick={() => decide("approve")}
            onBlur={() => setTimeout(() => setConfirming(false), 200)}
            style={confirming ? { background: "var(--green)", color: "#04140D" } : undefined}>
            {busy === "approve" ? <I.Refresh className="spin" size={15} /> : <I.Check size={15} />}{confirming ? t("ap.sure") : t("ap.approve")}
          </button>
        </div>
        {confirming && <div style={{ color: "var(--amber)", fontSize: 13, marginTop: 8 }}>{t("ap.confirmApprove")}</div>}
        {err && <div className="err" style={{ marginTop: 8 }}>{err}</div>}
      </div>
    </article>
  );
}
