import { useCallback, useEffect, useState } from "react";
import type { Api } from "../api";
import { useT } from "../i18n";
import type { AuditFilters, AuditRecord } from "../types";
import { DecisionChip, Drawer, Empty, RecordDetail, Skeleton, Who } from "../components/ui";
import * as I from "../components/icons";

const DECISIONS = ["allow", "deny", "critical", "approved", "rejected", "expired", "cancelled", "approve", "reject"];
const PAGE = 100;

function csv(rows: AuditRecord[]): string {
  const cols: (keyof AuditRecord)[] = ["id", "ts", "agent", "on_behalf_of", "tool", "decision", "outcome", "error_code", "latency_ms", "detector", "request_id", "params"];
  const esc = (v: unknown) => {
    const s = v == null ? "" : typeof v === "object" ? JSON.stringify(v) : String(v);
    // a leading = + - @ would make a spreadsheet run it as a formula (CSV injection)
    const safe = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
    return /[",\n;]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe;
  };
  return [cols.join(","), ...rows.map((r) => cols.map((c) => esc(r[c])).join(","))].join("\n");
}

const toIso = (local: string) => (local ? new Date(local).toISOString() : undefined);

export default function Audit({ api }: { api: Api }) {
  const { t } = useT();
  // a link from another page may carry filters: #/audit?agent=agent:x&user=user:y
  const [initial] = useState(() => {
    const q = new URLSearchParams(location.hash.split("?")[1] ?? "");
    return { agent: q.get("agent") ?? "", user: q.get("user") ?? "" };
  });
  const [draft, setDraft] = useState({ agent: initial.agent, user: initial.user, tool: "", decision: "", from: "", to: "" });
  const [filters, setFilters] = useState<AuditFilters>({ agent: initial.agent || undefined, user: initial.user || undefined });
  const [rows, setRows] = useState<AuditRecord[] | null>(null);
  const [more, setMore] = useState(false);
  const [open, setOpen] = useState<AuditRecord | null>(null);
  const [known, setKnown] = useState<{ agents: string[]; users: string[] }>({ agents: [], users: [] });

  const load = useCallback(async (f: AuditFilters, append = false, before?: number) => {
    const res = await api.auditLogs({ ...f, limit: PAGE, before_id: before });
    setRows((rs) => (append && rs ? [...rs, ...res.records] : res.records));
    setMore(res.records.length === PAGE);
  }, [api]);

  useEffect(() => { load(filters).catch(() => setRows([])); }, [filters, load]);
  useEffect(() => {
    api.overview("7d").then((o) => setKnown({
      agents: Object.keys(o.stats.agents), users: Object.keys(o.stats.users),
    })).catch(() => undefined);
  }, [api]);

  const apply = (e?: React.FormEvent) => {
    e?.preventDefault();
    setRows(null);
    setFilters({ agent: draft.agent || undefined, user: draft.user || undefined, tool: draft.tool || undefined,
      decision: draft.decision || undefined, from: toIso(draft.from), to: toIso(draft.to) });
  };
  const clear = () => { setDraft({ agent: "", user: "", tool: "", decision: "", from: "", to: "" }); setRows(null); setFilters({}); };

  const download = () => {
    if (!rows?.length) return;
    const blob = new Blob(["﻿" + csv(rows)], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `kalkan-audit-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const set = (k: keyof typeof draft) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setDraft({ ...draft, [k]: e.target.value });

  return (
    <>
      <div className="head">
        <div><h1>{t("au.title")}</h1><p>{t("au.lead")}</p></div>
        <div className="right"><button className="btn" onClick={download} disabled={!rows?.length}><I.Download size={15} />{t("au.export")}</button></div>
      </div>
      <form className="card" onSubmit={apply} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 12, alignItems: "end", marginBottom: 16 }}>
        <div className="field"><label>{t("au.filter.agent")}</label>
          <input className="input" list="agents" value={draft.agent} onChange={set("agent")} placeholder="agent:…" />
          <datalist id="agents">{known.agents.map((a) => <option key={a} value={a} />)}</datalist></div>
        <div className="field"><label>{t("au.filter.user")}</label>
          <input className="input" list="users" value={draft.user} onChange={set("user")} placeholder="user:…" />
          <datalist id="users">{known.users.map((a) => <option key={a} value={a} />)}</datalist></div>
        <div className="field"><label>{t("au.filter.tool")}</label><input className="input" value={draft.tool} onChange={set("tool")} placeholder="erp." /></div>
        <div className="field"><label>{t("au.filter.decision")}</label>
          <select className="input" value={draft.decision} onChange={set("decision")}>
            <option value="">{t("common.all")}</option>
            {DECISIONS.map((d) => <option key={d} value={d}>{t(`dec.${d}`)}</option>)}
          </select></div>
        <div className="field"><label>{t("au.filter.from")}</label><input className="input" type="datetime-local" value={draft.from} onChange={set("from")} /></div>
        <div className="field"><label>{t("au.filter.to")}</label><input className="input" type="datetime-local" value={draft.to} onChange={set("to")} /></div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn primary" type="submit" style={{ flex: 1 }}>{t("au.apply")}</button>
          <button className="btn ghost" type="button" onClick={clear}>{t("au.clear")}</button>
        </div>
      </form>
      <div className="card" style={{ padding: "14px 6px 6px" }}>
        {rows == null ? <div style={{ padding: 12, display: "grid", gap: 12 }}>{[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} />)}</div> :
          rows.length === 0 ? <Empty icon={<I.Scroll size={34} />} text={t("common.none")} /> : (
            <>
              <div style={{ padding: "0 12px 10px", color: "var(--dim)", fontSize: 12.5 }}>{t("au.count", { n: rows.length })}</div>
              <div className="scroll-x">
                <table className="table responsive">
                  <thead><tr><th>#</th><th>{t("common.time")}</th><th>{t("common.agent")}</th><th>{t("common.tool")}</th><th>{t("common.decision")}</th><th>{t("common.outcome")}</th><th>{t("common.detector")}</th><th style={{ textAlign: "right" }}>{t("common.latency")}</th></tr></thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.id} className="row" onClick={() => setOpen(r)}>
                        <td className="mono muted hide-sm">{r.id}</td>
                        <td className="mono muted">{new Date(r.ts).toLocaleString()}</td>
                        <td><Who agent={r.agent} user={r.on_behalf_of} /></td>
                        <td><span className="tag">{r.tool ?? "–"}</span></td>
                        <td><DecisionChip d={r.decision} /></td>
                        <td className="hide-sm"><span className="mono muted">{r.outcome}</span></td>
                        <td className="hide-sm">{r.detector ? <span className={`chip ${r.detector.startsWith("flagged") ? "deny" : "info"}`}>{r.detector}</span> : <span className="muted">–</span>}</td>
                        <td className="mono muted hide-sm" style={{ textAlign: "right" }}>{r.latency_ms.toFixed(1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {more && <div style={{ textAlign: "center", padding: 14 }}><button className="btn" onClick={() => load(filters, true, rows[rows.length - 1].id)}>{t("au.more")}</button></div>}
            </>
          )}
      </div>
      {open && <Drawer title={t("au.detail")} sub={`#${open.id}`} onClose={() => setOpen(null)}><RecordDetail r={open} /></Drawer>}
    </>
  );
}
