import { useEffect, useRef, useState } from "react";
import type { ActorScore } from "../types";
import { useT } from "../i18n";

/* Where every agent, acting for one person, stands for the two anomaly models. The axes are the models'
   percentiles on a log scale of how rare the behaviour is (90%, 99%, 99.9%, 99.99%), because everything that
   matters happens in the last tenth of a percent. The shaded band is where an alert is raised (the mean of the
   two at or over the threshold); the red corner is where both are sure enough to suspend. Points glide to
   their new place when the scores change and ripple when the actor makes a new call. */

const MAXS = 4;
const s = (p: number) => Math.max(0, Math.min(MAXS, -Math.log10(Math.max(1e-9, 1 - p))));

interface Dot { k: string; x: number; y: number; tx: number; ty: number; born: number; ripple: number; a: ActorScore }

export default function BehaviourMap({ actors, threshold, highRisk }: { actors: ActorScore[]; threshold: number; highRisk: number }) {
  const { t } = useT();
  const ref = useRef<HTMLCanvasElement>(null);
  const dots = useRef<Map<string, Dot>>(new Map());
  const [hover, setHover] = useState<{ a: ActorScore; x: number; y: number } | null>(null);
  const geo = useRef({ W: 0, H: 0, L: 66, B: 34, T: 12, R: 14 });

  useEffect(() => {
    const now = performance.now(), m = dots.current, keep = new Set<string>();
    for (const a of actors) {
      keep.add(a.actor);
      const tx = s(a.forest), ty = s(a.sequence), d = m.get(a.actor);
      if (!d) m.set(a.actor, { k: a.actor, x: tx, y: ty, tx, ty, born: now, ripple: 0, a });
      else { if (a.at > d.a.at) d.ripple = now; d.tx = tx; d.ty = ty; d.a = a; }
    }
    for (const k of [...m.keys()]) if (!keep.has(k)) m.delete(k);
  }, [actors]);

  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const ctx = cv.getContext("2d")!;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const fit = () => { const r = cv.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1);
      geo.current.W = r.width; geo.current.H = r.height; cv.width = r.width * d; cv.height = r.height * d; ctx.setTransform(d, 0, 0, d, 0, 0); };
    fit(); const ro = new ResizeObserver(fit); ro.observe(cv);
    let raf = 0;
    const draw = (now: number) => {
      const { W, H, L, B, T, R } = geo.current, cs = getComputedStyle(cv);
      const C = (n: string) => cs.getPropertyValue(n).trim();
      const px = (v: number) => L + (v / MAXS) * (W - L - R), py = (v: number) => H - B - (v / MAXS) * (H - B - T);
      ctx.clearRect(0, 0, W, H);
      // the alert band: where the mean of the two percentiles reaches the threshold
      // boundary: mean of the two percentiles = threshold, i.e. 10^-y = 2(1 - threshold) - 10^-x
      const room = 2 * (1 - threshold);
      ctx.beginPath(); let started = false;
      for (let i = 0; i <= 160; i++) {
        const vx = (i / 160) * MAXS, rest = room - 10 ** -vx;
        if (rest <= 0) continue;
        const vy = Math.min(MAXS, -Math.log10(rest));
        if (!started) { ctx.moveTo(px(vx), py(MAXS)); started = true; }
        ctx.lineTo(px(vx), py(vy));
      }
      if (started) {
        ctx.lineTo(px(MAXS), py(MAXS)); ctx.closePath();
        ctx.fillStyle = C("--amber"); ctx.globalAlpha = 0.12; ctx.fill();
        ctx.globalAlpha = 0.6; ctx.strokeStyle = C("--amber"); ctx.lineWidth = 1.2; ctx.stroke();
      }
      ctx.globalAlpha = 0.16; ctx.fillStyle = C("--red");
      ctx.fillRect(px(s(highRisk)), py(MAXS), px(MAXS) - px(s(highRisk)), py(s(highRisk)) - py(MAXS));
      ctx.globalAlpha = 1;
      // axes
      ctx.strokeStyle = C("--line"); ctx.lineWidth = 1; ctx.font = `11px ${cs.fontFamily}`; ctx.fillStyle = C("--dim");
      [1, 2, 3, 4].forEach((v) => {
        const lab = v === 4 ? "99.99%" : `${(100 - 10 ** (2 - v)).toFixed(Math.max(0, v - 2))}%`;
        ctx.setLineDash([3, 5]); ctx.beginPath(); ctx.moveTo(px(v), T); ctx.lineTo(px(v), H - B); ctx.moveTo(L, py(v)); ctx.lineTo(W - R, py(v)); ctx.stroke(); ctx.setLineDash([]);
        ctx.textAlign = "center"; ctx.fillText(lab, px(v), H - B + 15); ctx.textAlign = "right"; ctx.fillText(lab, L - 6, py(v) + 4);
      });
      ctx.textAlign = "center"; ctx.fillStyle = C("--muted"); ctx.fillText(t("an.map.x"), L + (W - L - R) / 2, H - 4);
      ctx.save(); ctx.translate(12, T + (H - B - T) / 2); ctx.rotate(-Math.PI / 2); ctx.fillText(t("an.map.y"), 0, 0); ctx.restore();
      // the actors
      for (const d of dots.current.values()) {
        const k = still ? 1 : 0.08; d.x += (d.tx - d.x) * k; d.y += (d.ty - d.y) * k;
        const x = px(d.x), y = py(d.y), a = d.a;
        const col = a.suspended ? C("--red") : a.combined >= threshold ? C("--amber") : C("--blue");
        const grow = still ? 1 : Math.max(0, Math.min(1, (now - d.born) / 500));
        const rip = Math.max(0, (now - d.ripple) / 1200);
        if (!still && d.ripple && rip < 1) { ctx.strokeStyle = col; ctx.globalAlpha = 1 - rip; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, 6 + rip * 18, 0, 7); ctx.stroke(); }
        ctx.globalAlpha = 1; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, 5.5 * grow, 0, 7); ctx.fill();
        if (a.suspended) { ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, 10 + Math.sin(now / 300) * 1.5, 0, 7); ctx.stroke(); }
      }
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); };
  }, [threshold, highRisk, t]);

  const onMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const r = e.currentTarget.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    const { W, H, L, B, T, R } = geo.current;
    let best: { a: ActorScore; x: number; y: number } | null = null, bd = 14;
    for (const d of dots.current.values()) {
      const x = L + (d.x / MAXS) * (W - L - R), y = H - B - (d.y / MAXS) * (H - B - T), dd = Math.hypot(x - mx, y - my);
      if (dd < bd) { bd = dd; best = { a: d.a, x, y }; }
    }
    setHover(best);
  };
  const pc = (p: number) => `${(p * 100).toFixed(p > 0.999 ? 3 : p > 0.99 ? 2 : 1)}%`;

  return (
    <div className="bmap">
      <canvas ref={ref} onMouseMove={onMove} onMouseLeave={() => setHover(null)} role="img"
        aria-label={t("an.map.aria", { n: actors.length, s: actors.filter((a) => a.suspended).length })} />
      {hover && (
        <div className="chart-tip" style={{ left: hover.x, top: hover.y - 10 }}>
          <b>{hover.a.agent.replace(/^agent:/, "")}</b> <span className="muted">{hover.a.user?.replace(/^user:/, "") ?? ""}</span>
          <div>{t("an.map.x")}: <b>{pc(hover.a.forest)}</b></div>
          <div>{t("an.map.y")}: <b>{pc(hover.a.sequence)}</b></div>
          <div className="muted">{t("an.map.events", { n: hover.a.events })}{hover.a.suspended ? ` · ${t("an.map.susp")}` : ""}</div>
        </div>
      )}
      <div className="topo-legend">
        <span><i style={{ background: "var(--blue)" }} />{t("an.map.ok")}</span>
        <span><i style={{ background: "var(--amber)" }} />{t("an.map.zone")}</span>
        <span><i style={{ background: "var(--red)" }} />{t("an.map.high")}</span>
      </div>
      {!actors.length && <div className="muted" style={{ fontSize: 13 }}>{t("an.map.empty")}</div>}
    </div>
  );
}
