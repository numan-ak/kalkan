import { useEffect, useMemo, useRef, useState } from "react";

/** Counts up to a number the first time it is shown, then follows it. */
export function useCountUp(target: number, ms = 900) {
  const [v, setV] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) { setV(target); return; }
    const a = from.current, t0 = performance.now();
    let raf = 0;
    const step = (now: number) => {
      const k = Math.min(1, (now - t0) / ms), e = 1 - (1 - k) ** 3;
      setV(Math.round(a + (target - a) * e));
      if (k < 1) raf = requestAnimationFrame(step); else from.current = target;
    };
    raf = requestAnimationFrame(step);
    return () => { cancelAnimationFrame(raf); from.current = target; };
  }, [target, ms]);
  return v;
}
import type { Bucket } from "../types";
import { useT } from "../i18n";

const SERIES = [
  { key: "allow", color: "var(--green)" },
  { key: "critical", color: "var(--amber)" },
  { key: "deny", color: "var(--red)" },
  { key: "other", color: "var(--violet)" },
] as const;

/** Stacked columns per time slot; empty slots are filled so gaps read as quiet time. */
export function TrafficChart({ data, bucket, span, height = 230 }: { data: Bucket[]; bucket: number; span: number; height?: number }) {
  const { t, lang } = useT();
  const ref = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const slots = useMemo(() => {
    const now = Date.now() / 1000;
    const start = Math.floor((now - span) / bucket) * bucket + bucket;
    const by = new Map(data.map((b) => [b.t, b]));
    const out: Bucket[] = [];
    for (let s = start; s <= now; s += bucket) out.push(by.get(s) ?? { t: s, allow: 0, deny: 0, critical: 0, other: 0 });
    return out;
  }, [data, bucket, span]);
  const max = Math.max(4, ...slots.map((b) => b.allow + b.deny + b.critical + b.other));
  const W = 1000, H = height, pad = 26;
  const bw = W / slots.length;
  const y = (v: number) => H - pad - (v / max) * (H - pad - 10);
  const ticks = [0, Math.round(max / 2), max];
  const fmt = (s: number) => new Date(s * 1000).toLocaleTimeString(lang === "tr" ? "tr-TR" : "en-GB",
    bucket >= 6 * 3600 ? { weekday: "short", hour: "2-digit" } : { hour: "2-digit", minute: "2-digit" });
  const h = hover != null ? slots[hover] : null;
  return (
    <div ref={ref} style={{ position: "relative" }} onMouseLeave={() => setHover(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} preserveAspectRatio="none" role="img" aria-label={t("ov.traffic")}
        onMouseMove={(e) => {
          const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
          setHover(Math.min(slots.length - 1, Math.max(0, Math.floor(((e.clientX - r.left) / r.width) * slots.length))));
        }}>
        {ticks.map((v) => (
          <g key={v}>
            <line x1={0} x2={W} y1={y(v)} y2={y(v)} stroke="var(--line)" strokeDasharray={v ? "3 5" : undefined} vectorEffect="non-scaling-stroke" />
          </g>
        ))}
        {slots.map((b, i) => {
          let acc = 0;
          return (
            <g key={b.t} opacity={hover == null || hover === i ? 1 : 0.45}>
              {SERIES.map((s) => {
                const v = b[s.key];
                if (!v) return null;
                const y0 = y(acc), y1 = y(acc + v);
                acc += v;
                return <rect key={s.key} className="grow" style={{ animationDelay: `${i * 9}ms` }} x={i * bw + bw * 0.18} width={bw * 0.64} y={y1} height={Math.max(1, y0 - y1)} rx={Math.min(3, bw * 0.2)} fill={s.color} />;
              })}
            </g>
          );
        })}
      </svg>
      <div style={{ position: "absolute", left: 0, top: 0, display: "flex", flexDirection: "column", justifyContent: "space-between", height: H - pad, pointerEvents: "none" }}>
        {ticks.slice().reverse().map((v) => <span key={v} style={{ fontSize: 11, color: "var(--dim)", background: "var(--panel)", paddingRight: 4 }}>{v}</span>)}
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--dim)", marginTop: -18 }}>
        {[0, Math.floor(slots.length / 2), slots.length - 1].map((i) => slots[i] && <span key={i}>{fmt(slots[i].t)}</span>)}
      </div>
      {h && hover != null && (
        <div className="chart-tip" style={{ left: `${((hover + 0.5) / slots.length) * 100}%`, top: y(h.allow + h.deny + h.critical + h.other) - 6 }}>
          <div style={{ color: "var(--dim)", marginBottom: 4 }}>{fmt(h.t)}</div>
          {SERIES.filter((s) => h[s.key]).map((s) => (
            <div key={s.key} style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <span className="swatch" style={{ background: s.color }} /> {t(`dec.${s.key}`)} <b style={{ marginLeft: "auto" }}>{h[s.key]}</b>
            </div>
          ))}
          {!SERIES.some((s) => h[s.key]) && <span className="muted">0</span>}
        </div>
      )}
    </div>
  );
}

export function Legend() {
  const { t } = useT();
  return (
    <div className="legend">
      {SERIES.map((s) => <span key={s.key}><i className="swatch" style={{ background: s.color }} />{t(`dec.${s.key}`)}</span>)}
    </div>
  );
}

/** Donut of decision counts with the total in the middle. */
export function Donut({ parts, size = 168, label }: { parts: { label: string; value: number; color: string }[]; size?: number; label: string }) {
  const total = parts.reduce((s, p) => s + p.value, 0);
  const r = 62, c = 2 * Math.PI * r;
  let off = 0;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 20, flexWrap: "wrap" }}>
      <svg width={size} height={size} viewBox="0 0 160 160" role="img" aria-label={label}>
        <defs><mask id="donut-sweep"><circle className="sweep" cx="80" cy="80" r={r} fill="none" stroke="#fff" strokeWidth="20" pathLength={1} strokeDasharray="1 1" transform="rotate(-90 80 80)" /></mask></defs>
        <circle cx="80" cy="80" r={r} fill="none" stroke="var(--panel2)" strokeWidth="18" />
        <g mask="url(#donut-sweep)">
        {total > 0 && parts.filter((p) => p.value).map((p) => {
          const len = (p.value / total) * c;
          const el = (
            <circle key={p.label} cx="80" cy="80" r={r} fill="none" stroke={p.color} strokeWidth="18" strokeDasharray={`${Math.max(0, len - 2)} ${c}`}
              strokeDashoffset={-off} transform="rotate(-90 80 80)" style={{ transition: "stroke-dasharray .6s" }} />
          );
          off += len;
          return el;
        })}
        </g>
        <text x="80" y="78" textAnchor="middle" fontSize="28" fontWeight="700" fill="var(--text)"><CountUp n={total} /></text>
        <text x="80" y="100" textAnchor="middle" fontSize="11.5" fill="var(--dim)">{label}</text>
      </svg>
      <div style={{ display: "flex", flexDirection: "column", gap: 8, minWidth: 140, flex: 1 }}>
        {parts.map((p) => (
          <div key={p.label} style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
            <i className="swatch" style={{ background: p.color }} /> {p.label}
            <b style={{ marginLeft: "auto" }}>{p.value}</b>
            <span style={{ color: "var(--dim)", width: 44, textAlign: "right" }}>{total ? Math.round((p.value / total) * 100) : 0}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function CountUp({ n }: { n: number }) { return <>{useCountUp(n).toLocaleString()}</>; }

export function BarList({ items, red, empty }: { items: [string, number][]; red?: boolean; empty: string }) {
  const max = Math.max(1, ...items.map(([, v]) => v));
  if (!items.length) return <div className="muted" style={{ fontSize: 13 }}>{empty}</div>;
  return (
    <div className="bars">
      {items.map(([k, v]) => (
        <div className="bar" key={k}>
          <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{k}</span>
          <span className="n">{v}</span>
          <div className="track"><div className={`fill ${red ? "red" : ""}`} style={{ width: `${(v / max) * 100}%` }} /></div>
        </div>
      ))}
    </div>
  );
}

export function Spark({ values, color }: { values: number[]; color: string }) {
  if (values.length < 2) return null;
  const max = Math.max(1, ...values);
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 100},${34 - (v / max) * 30}`).join(" ");
  return (
    <svg className="spark" viewBox="0 0 100 34" preserveAspectRatio="none">
      <polygon points={`0,34 ${pts} 100,34`} fill={color} opacity=".18" />
      <polyline className="draw" points={pts} fill="none" stroke={color} strokeWidth="1.4" vectorEffect="non-scaling-stroke" pathLength={1} />
    </svg>
  );
}

/** Ring that empties as an approval request runs out of time. */
export function Countdown({ created, expires, now, expiredLabel, unit }: { created: number; expires: number; now: number; expiredLabel: string; unit: string }) {
  const left = Math.max(0, expires - now);
  const frac = Math.max(0, Math.min(1, left / Math.max(1, expires - created)));
  const r = 32, c = 2 * Math.PI * r;
  const color = frac > 0.5 ? "var(--amber)" : frac > 0.2 ? "#F59E0B" : "var(--red)";
  const mm = Math.floor(left / 60), ss = Math.floor(left % 60);
  return (
    <div className="ring">
      <svg width="76" height="76" viewBox="0 0 76 76">
        <circle cx="38" cy="38" r={r} fill="none" stroke="var(--panel2)" strokeWidth="6" />
        <circle cx="38" cy="38" r={r} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
          strokeDasharray={`${frac * c} ${c}`} style={{ transition: "stroke-dasharray 1s linear" }} />
      </svg>
      <div className="lbl">{left > 0 ? <span>{mm}:{String(ss).padStart(2, "0")}<small>{unit}</small></span> : <small>{expiredLabel}</small>}</div>
    </div>
  );
}
