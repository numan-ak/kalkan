import { useEffect, useRef, useState } from "react";
import type { Api } from "../api";
import { useT } from "../i18n";
import type { AuditRecord } from "../types";
import { DecisionChip, Drawer, Empty, RecordDetail, Who, reasonText } from "../components/ui";
import * as I from "../components/icons";
import Topology from "../components/Topology";

const KEEP = 200;
const FILTERS = ["all", "allow", "deny", "critical"] as const;

export default function Live({ api }: { api: Api }) {
  const { t } = useT();
  const [rows, setRows] = useState<AuditRecord[]>([]);
  const [paused, setPaused] = useState(false);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("all");
  const [open, setOpen] = useState<AuditRecord | null>(null);
  const [fresh, setFresh] = useState<Set<number>>(new Set());
  const last = useRef<number | null>(null);
  const times = useRef<number[]>([]);
  const [, force] = useState(0);

  useEffect(() => {
    let stop = false;
    const tick = async () => {
      if (paused) return;
      try {
        const res = await api.auditLogs(last.current == null ? { limit: 40 } : { after_id: last.current, limit: 200 });
        if (stop || !res.records.length) return;
        const first = last.current == null;
        last.current = res.records[0].id;
        if (!first) {
          const ids = new Set(res.records.map((r) => r.id));
          setFresh(ids);
          const now = Date.now();
          times.current = [...times.current.filter((x) => now - x < 60_000), ...res.records.map(() => now)];
        }
        setRows((rs) => [...res.records, ...rs].slice(0, KEEP));
      } catch { /* keep the last view */ }
    };
    tick();
    const id = setInterval(tick, 1500);
    const id2 = setInterval(() => force((x) => x + 1), 5000);
    return () => { stop = true; clearInterval(id); clearInterval(id2); };
  }, [api, paused]);

  const shown = rows.filter((r) => filter === "all" || r.decision === filter ||
    (filter === "critical" && ["approved", "rejected", "expired", "approve", "reject"].includes(r.decision)));
  const rate = times.current.filter((x) => Date.now() - x < 60_000).length;

  return (
    <>
      <div className="head">
        <div><h1>{t("live.title")}</h1><p>{t("live.lead")}</p></div>
        <div className="right">
          <span className="pill"><span className={`dot ${paused ? "off" : ""}`} />{paused ? t("top.paused") : t("top.live")} · {t("live.rate", { n: rate })}</span>
          <div className="seg">
            {FILTERS.map((f) => <button key={f} className={f === filter ? "on" : ""} onClick={() => setFilter(f)}>{f === "all" ? t("common.all") : t(`dec.${f}`)}</button>)}
          </div>
          <button className="btn" onClick={() => setPaused(!paused)}>{paused ? <><I.Play size={15} />{t("live.resume")}</> : <><I.Pause size={15} />{t("live.pause")}</>}</button>
        </div>
      </div>
      <div className="card topo-card"><Topology rows={rows} fresh={fresh} paused={paused} /></div>
      <div className="card" style={{ padding: "14px 6px 6px" }}>
        {shown.length ? (
          <div className="scroll-x">
            <table className="table responsive">
              <thead><tr><th>{t("common.time")}</th><th>{t("common.agent")}</th><th>{t("common.tool")}</th><th>{t("common.decision")}</th><th>{t("common.outcome")}</th><th style={{ textAlign: "right" }}>{t("common.latency")}</th></tr></thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.id} className={`row ${fresh.has(r.id) ? "fresh" : ""}`} onClick={() => setOpen(r)}>
                    <td className="mono muted">{new Date(r.ts).toLocaleTimeString()}</td>
                    <td><Who agent={r.agent} user={r.on_behalf_of} /></td>
                    <td><span className="tag">{r.tool ?? "–"}</span></td>
                    <td><DecisionChip d={r.decision} /></td>
                    <td className="muted hide-sm" style={{ fontSize: 13 }}>{reasonText(t, r.outcome) ?? r.outcome}{r.detector?.startsWith("flagged") && <span className="chip deny" style={{ marginLeft: 8 }}>injection</span>}</td>
                    <td className="mono muted hide-sm" style={{ textAlign: "right" }}>{r.latency_ms.toFixed(1)} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <Empty icon={<I.Pulse size={34} />} text={t("live.waiting")} />}
      </div>
      {open && <Drawer title={open.tool ?? open.agent} sub={`#${open.id}`} onClose={() => setOpen(null)}><RecordDetail r={open} /></Drawer>}
    </>
  );
}
