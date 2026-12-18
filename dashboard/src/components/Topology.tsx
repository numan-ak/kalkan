import { useEffect, useRef } from "react";
import type { AuditRecord } from "../types";
import { useT } from "../i18n";

/* Live topology: every new audit row becomes a packet that leaves its agent, crosses the gateway's checks
   and either reaches the enterprise system or stops at the check that refused it. Drawn on a canvas so a
   burst of a hundred calls stays smooth; the table below stays the accessible record of the same rows. */

type Stop = "auth" | "policy" | "approval" | null;
interface Packet { agent: string; system: string; stop: Stop; held: boolean; flagged: boolean; born: number }

const STATIONS = ["auth", "policy", "approval", "screen"] as const;
const SYSTEMS: Record<string, string> = { erp: "ERP", sf: "Salesforce", mail: "Mail", crm: "CRM", fs: "Files", db: "DB" };
const TRAVEL = 2600; // ms from agent to system

function stopOf(r: AuditRecord): Stop {
  const d = r.decision, o = r.outcome || "";
  if (["critical", "rejected", "reject", "expired", "cancelled"].includes(d)) return "approval";
  if (d !== "deny") return null;
  if (/token|signature|audience|issuer|auth/.test(o)) return "auth";
  return "policy";
}
const systemOf = (r: AuditRecord) => SYSTEMS[(r.tool || "").split(".")[0]] ?? (r.tool ? r.tool.split(".")[0] : "MCP");
const short = (a: string) => a.replace(/^agent:/, "");

function ease(t: number) { return t < .5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2; }
function bez(a: [number, number], b: [number, number], t: number): [number, number] {
  const mx = (a[0] + b[0]) / 2; // horizontal tangents at both ends
  const u = 1 - t;
  return [u ** 3 * a[0] + 3 * u * u * t * mx + 3 * u * t * t * mx + t ** 3 * b[0], u ** 3 * a[1] + 3 * u * u * t * a[1] + 3 * u * t * t * b[1] + t ** 3 * b[1]];
}

export default function Topology({ rows, fresh, paused }: { rows: AuditRecord[]; fresh: Set<number>; paused: boolean }) {
  const { t, lang } = useT();
  const ref = useRef<HTMLCanvasElement>(null);
  const packets = useRef<Packet[]>([]);
  const stopped = useRef<Record<string, number>>({ auth: 0, policy: 0, approval: 0, screen: 0 });
  const seen = useRef<Set<number>>(new Set());
  const labels = useRef({ gw: "", st: {} as Record<string, string>, agents: "", systems: "" });

  labels.current = {
    gw: "Kalkan", agents: t("topo.agents"), systems: t("topo.systems"),
    st: Object.fromEntries(STATIONS.map((s) => [s, t(`topo.${s}`)])),
  };

  // new rows become packets, staggered over a second so a batch reads as traffic, not a flash
  useEffect(() => {
    const now = performance.now();
    // on opening the page, the latest calls are drawn once, slowly, so the picture starts with real traffic
    const opening = seen.current.size === 0;
    const add = (opening ? rows.slice(0, 12) : rows.filter((r) => fresh.has(r.id) && !seen.current.has(r.id))).reverse();
    if (opening) rows.forEach((r) => seen.current.add(r.id));
    const spread = opening ? 650 * add.length : 1100;
    add.forEach((r, i) => {
      seen.current.add(r.id);
      const stop = stopOf(r), flagged = !!r.detector?.startsWith("flagged");
      packets.current.push({ agent: short(r.agent), system: systemOf(r), stop, held: r.decision === "critical", flagged,
        born: now + (i * spread) / Math.max(1, add.length) });
      if (stop) stopped.current[stop] += 1;
      if (flagged) stopped.current.screen += 1;
    });
    if (seen.current.size > 4000) seen.current = new Set([...seen.current].slice(-1000));
  }, [rows, fresh]);

  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const ctx = cv.getContext("2d")!;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0, W = 0, H = 0;
    const css = (n: string) => getComputedStyle(cv).getPropertyValue(n).trim();
    const fit = () => {
      const r = cv.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1);
      W = r.width; H = r.height; cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    fit();
    const ro = new ResizeObserver(fit); ro.observe(cv);

    const draw = (now: number) => {
      const C = { text: css("--text"), muted: css("--muted"), dim: css("--dim"), line: css("--line"), line2: css("--line2"), panel: css("--panel2"),
        blue: css("--blue"), cyan: css("--cyan"), green: css("--green"), red: css("--red"), amber: css("--amber") };
      const sans = getComputedStyle(cv).fontFamily;
      ctx.clearRect(0, 0, W, H);
      const narrow = W < 640;
      const agents = [...new Set(rows.map((r) => short(r.agent)))].slice(0, 6);
      const systems = [...new Set(rows.map(systemOf))].slice(0, 6);
      const top = 34, bottom = H - 18, mid = (top + bottom) / 2;
      const ax = narrow ? 18 : 120, sx = narrow ? W - 18 : W - 110;
      const g0 = W * (narrow ? .3 : .34), g1 = W * (narrow ? .7 : .66);
      const yOf = (i: number, n: number) => n <= 1 ? mid : top + 10 + ((bottom - top - 20) * i) / (n - 1);
      const aPos = (a: string): [number, number] => [ax, yOf(Math.max(0, agents.indexOf(a)), agents.length)];
      const sPos = (s: string): [number, number] => [sx, yOf(Math.max(0, systems.indexOf(s)), systems.length)];
      const stX = (i: number) => g0 + ((g1 - g0) * (i + .5)) / STATIONS.length;

      // column captions
      ctx.font = `500 11.5px ${sans}`; ctx.fillStyle = C.dim; ctx.textBaseline = "alphabetic";
      ctx.textAlign = "left"; if (!narrow) ctx.fillText(labels.current.agents, 8, 16);
      ctx.textAlign = "right"; if (!narrow) ctx.fillText(labels.current.systems, W - 8, 16);
      ctx.textAlign = "center"; ctx.fillStyle = C.muted; ctx.font = `600 12.5px ${sans}`; ctx.fillText(labels.current.gw, (g0 + g1) / 2, 16);

      // wires
      ctx.lineWidth = 1; ctx.strokeStyle = C.line;
      agents.forEach((a) => { const p = aPos(a); ctx.beginPath(); for (let k = 0; k <= 24; k++) { const q = bez(p, [g0, mid], k / 24); k ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]); } ctx.stroke(); });
      systems.forEach((s) => { const p = sPos(s); ctx.beginPath(); for (let k = 0; k <= 24; k++) { const q = bez([g1, mid], p, k / 24); k ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]); } ctx.stroke(); });
      // the gateway body and its checks
      ctx.fillStyle = C.panel; ctx.strokeStyle = C.line2;
      ctx.beginPath(); ctx.roundRect(g0, top, g1 - g0, bottom - top, 14); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = C.line; ctx.beginPath(); ctx.moveTo(g0, mid); ctx.lineTo(g1, mid); ctx.stroke();
      STATIONS.forEach((s, i) => {
        const x = stX(i);
        ctx.strokeStyle = C.line2; ctx.setLineDash([3, 4]); ctx.beginPath(); ctx.moveTo(x, top + 26); ctx.lineTo(x, bottom - 26); ctx.stroke(); ctx.setLineDash([]);
        ctx.fillStyle = C.text; ctx.font = `600 ${narrow ? 10.5 : 12}px ${sans}`; ctx.textAlign = "center";
        ctx.fillText(labels.current.st[s], x, top + 18);
        const n = stopped.current[s];
        if (n) { ctx.fillStyle = s === "screen" ? C.cyan : s === "approval" ? C.amber : C.red; ctx.font = `500 11px ${sans}`; ctx.fillText(String(n), x, bottom - 10); }
      });
      // end points
      ctx.font = `500 12px ${sans}`;
      agents.forEach((a) => { const [x, y] = aPos(a); ctx.fillStyle = C.blue; ctx.beginPath(); ctx.arc(x, y, 4.5, 0, 7); ctx.fill();
        if (!narrow) { ctx.fillStyle = C.muted; ctx.textAlign = "right"; ctx.fillText(a.length > 15 ? a.slice(0, 14) + "…" : a, x - 10, y + 4); } });
      systems.forEach((s) => { const [x, y] = sPos(s); ctx.fillStyle = C.green; ctx.beginPath(); ctx.roundRect(x - 4, y - 4, 8, 8, 2); ctx.fill();
        if (!narrow) { ctx.fillStyle = C.muted; ctx.textAlign = "left"; ctx.fillText(s, x + 10, y + 4); } });

      // packets
      const live: Packet[] = [];
      for (const p of packets.current) {
        const age = now - p.born;
        if (age < 0) { live.push(p); continue; }
        const a = aPos(p.agent), s = sPos(p.system);
        const stopIdx = p.stop ? STATIONS.indexOf(p.stop) : -1;
        // three legs: agent -> gateway, across the checks, gateway -> system
        const L1 = .3, L2 = .4;
        const endT = stopIdx >= 0 ? L1 + (L2 * (stopIdx + .5)) / STATIONS.length : 1;
        const t0 = Math.min(1, age / TRAVEL);
        const tt = still ? endT : Math.min(endT, ease(t0));
        let pos: [number, number];
        if (tt < L1) pos = bez(a, [g0, mid], tt / L1);
        else if (tt < L1 + L2) pos = [g0 + (g1 - g0) * ((tt - L1) / L2), mid];
        else pos = bez([g1, mid], s, (tt - L1 - L2) / (1 - L1 - L2));
        const past = tt >= L1 + L2 * (3.5 / 4);
        const arrived = tt >= endT - 1e-3;
        let col = p.stop === "approval" && p.held ? C.amber : p.stop ? C.red : p.flagged && past ? C.cyan : C.green;
        if (p.stop ? !arrived : !past) col = C.blue; // colour only once the gateway has decided
        const linger = arrived ? now - (p.born + TRAVEL * (endT >= 1 ? 1 : .62)) : 0;
        const life = p.stop ? 1400 : 500;
        if (arrived && linger > life) continue;
        const fade = arrived ? Math.max(0, 1 - linger / life) : 1;
        ctx.globalAlpha = fade;
        if (arrived && p.stop) { // a refused call: a ring that opens where it was stopped
          ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(pos[0], pos[1], 6 + 16 * (1 - fade), 0, 7); ctx.stroke(); ctx.lineWidth = 1;
        }
        ctx.fillStyle = col; ctx.beginPath(); ctx.arc(pos[0], pos[1], 4, 0, 7); ctx.fill();
        ctx.globalAlpha = 1;
        live.push(p);
      }
      packets.current = live.slice(-400);
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); };
  }, [rows, lang]);

  return (
    <div className="topo">
      <canvas ref={ref} role="img" aria-label={t("topo.aria")} />
      <div className="topo-legend">
        <span><i style={{ background: "var(--green)" }} />{t("topo.l.pass")}</span>
        <span><i style={{ background: "var(--red)" }} />{t("topo.l.stop")}</span>
        <span><i style={{ background: "var(--amber)" }} />{t("topo.l.hold")}</span>
        <span><i style={{ background: "var(--cyan)" }} />{t("topo.l.clean")}</span>
        <span className="muted">{t("topo.count")}</span>
        {paused && <span className="muted">{t("top.paused")}</span>}
      </div>
    </div>
  );
}
