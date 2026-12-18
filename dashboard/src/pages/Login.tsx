import { useEffect, useRef, useState } from "react";
import { ApiError, session, type Api } from "../api";
import { useT, type Lang } from "../i18n";
import type { Me } from "../types";
import * as I from "../components/icons";

/** Agents on the left send calls toward the wall; most pass its gates to the systems on the right,
 *  some are stopped at the wall (red), a few wait there (amber), and Gözcü's light sweeps the far side. */
function Traffic() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current!;
    const ctx = c.getContext("2d")!;
    let raf = 0, w = 0, h = 0;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const resize = () => { w = c.clientWidth; h = c.clientHeight; c.width = w * dpr; c.height = h * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); };
    resize();
    window.addEventListener("resize", resize);
    type P = { lane: number; x: number; v: number; kind: 0 | 1 | 2; stop: number };
    const ps: P[] = [];
    const lanes = 7;
    let last = performance.now();
    const css = getComputedStyle(document.documentElement);
    const col = (n: string) => css.getPropertyValue(n).trim() || "#5B8CFF";
    const draw = (now: number) => {
      const dt = Math.min(50, now - last) / 1000;
      last = now;
      if (Math.random() < dt * 6) {
        const r = Math.random();
        ps.push({ lane: Math.floor(Math.random() * lanes), x: -10, v: 120 + Math.random() * 80, kind: r < 0.12 ? 1 : r < 0.18 ? 2 : 0, stop: 0 });
      }
      ctx.clearRect(0, 0, w, h);
      const cx = w * 0.56, top = h * 0.12, bottom = h * 0.62;
      const laneY = (i: number) => top + ((bottom - top) * (i + 0.5)) / lanes;
      ctx.lineWidth = 1;
      for (let i = 0; i < lanes; i++) {
        ctx.strokeStyle = col("--line");
        ctx.setLineDash([2, 6]);
        ctx.beginPath(); ctx.moveTo(30, laneY(i)); ctx.lineTo(w - 30, laneY(i)); ctx.stroke();
      }
      ctx.setLineDash([]);
      // the wall: lapis stone, copper merlons, an arched gate on every lane; Gözcü's tower above it
      const wallW = 18, cop = col("--copper"), stone = col("--panel2"), edge = col("--line2");
      ctx.fillStyle = stone; ctx.strokeStyle = edge; ctx.lineWidth = 1;
      ctx.fillRect(cx - wallW / 2, top - 14, wallW, bottom - top + 28); ctx.strokeRect(cx - wallW / 2, top - 14, wallW, bottom - top + 28);
      ctx.fillStyle = cop;
      for (let y = top - 10; y < bottom + 12; y += 12) { ctx.fillRect(cx - wallW / 2 - 5, y, 5, 6); ctx.fillRect(cx + wallW / 2, y + 6, 5, 6); }
      for (let i = 0; i < lanes; i++) { // a pointed arch where each lane crosses the wall
        const y = laneY(i); ctx.fillStyle = col("--bg0");
        ctx.beginPath(); ctx.moveTo(cx - wallW / 2 - 1, y + 6); ctx.lineTo(cx - wallW / 2 - 1, y - 1);
        ctx.quadraticCurveTo(cx - wallW / 2, y - 7, cx, y - 8); ctx.quadraticCurveTo(cx + wallW / 2, y - 7, cx + wallW / 2 + 1, y - 1);
        ctx.lineTo(cx + wallW / 2 + 1, y + 6); ctx.closePath(); ctx.fill();
      }
      const tx = cx + 34, ty = top - 34;
      ctx.fillStyle = stone; ctx.strokeStyle = cop; ctx.lineWidth = 1.5;
      ctx.fillRect(tx - 9, ty, 18, 26); ctx.strokeRect(tx - 9, ty, 18, 26);
      for (let k = -9; k < 9; k += 6) ctx.fillRect(tx + k, ty - 5, 4, 5);
      const sweep = Math.sin(now / 1400) * 0.5 + 0.5, aimY = top + (bottom - top) * sweep, aimX = cx + 40 + 90 * Math.cos(now / 1900);
      const beam = ctx.createLinearGradient(tx, ty, aimX, aimY);
      beam.addColorStop(0, col("--cyan")); beam.addColorStop(1, "rgba(53,201,190,0)");
      ctx.globalAlpha = 0.28; ctx.fillStyle = beam;
      ctx.beginPath(); ctx.moveTo(tx, ty + 4); ctx.lineTo(aimX - 22, aimY); ctx.lineTo(aimX + 22, aimY); ctx.closePath(); ctx.fill(); ctx.globalAlpha = 1;
      ctx.fillStyle = col("--cyan"); ctx.shadowColor = col("--cyan"); ctx.shadowBlur = 16; ctx.beginPath(); ctx.arc(tx, ty + 4, 3.5, 0, 7); ctx.fill(); ctx.shadowBlur = 0;
      for (let i = ps.length - 1; i >= 0; i--) {
        const p = ps[i];
        const y = laneY(p.lane);
        if (p.kind && p.x >= cx - 8) {
          p.x = cx - 8;
          p.stop += dt;
          if (p.stop > (p.kind === 2 ? 2.2 : 0.7)) { ps.splice(i, 1); continue; }
        } else p.x += p.v * dt;
        if (p.x > w + 10) { ps.splice(i, 1); continue; }
        const c2 = p.kind === 1 ? col("--red") : p.kind === 2 ? col("--amber") : p.x > cx ? col("--green") : col("--cyan");
        ctx.fillStyle = c2;
        ctx.shadowColor = c2; ctx.shadowBlur = 12;
        ctx.beginPath(); ctx.arc(p.x, y, p.kind && p.stop ? 4 + Math.sin(p.stop * 12) : 3, 0, Math.PI * 2); ctx.fill();
        ctx.shadowBlur = 0;
        if (!p.kind || p.stop === 0) {
          ctx.strokeStyle = c2; ctx.globalAlpha = 0.25;
          ctx.beginPath(); ctx.moveTo(p.x - 26, y); ctx.lineTo(p.x, y); ctx.stroke();
          ctx.globalAlpha = 1;
        }
      }
      raf = requestAnimationFrame(draw);
    };
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) raf = requestAnimationFrame(draw);
    return () => { cancelAnimationFrame(raf); window.removeEventListener("resize", resize); };
  }, []);
  return <canvas ref={ref} aria-hidden />;
}

export default function Login({ api, onIn, theme, setTheme, lang, setLang }: {
  api: Api; onIn: (m: Me) => void; theme: string; setTheme: (t: string) => void; lang: Lang; setLang: (l: Lang) => void;
}) {
  const { t } = useT();
  const [username, setUsername] = useState(api.demo ? "demo" : "");
  const [password, setPassword] = useState(api.demo ? "kalkan" : "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api.login(username, password);
      session.set(r.token);
      onIn({ username: r.username, name: r.name, kind: "session" });
      if (!location.hash) location.hash = "/overview";
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 429) setError(t("login.throttled", { s: err.retryAfter ?? 60 }));
        else if (err.status === 503) setError(t("login.disabled"));
        else if (err.status === 401) setError(t("login.invalid"));
        else setError(t("login.error"));
      } else setError(t("login.error"));
      setPassword("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login">
      <div className="art">
        <Traffic />
        <div className="copy">
          <h2>{lang === "tr" ? "Ajanlar çalışır. Kalkan karar verir." : "Agents do the work. Kalkan decides."}</h2>
          <p>{t("login.lead")}</p>
        </div>
      </div>
      <div className="form">
        <form onSubmit={submit}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <I.Shield size={40} />
            <div><b style={{ fontSize: 18 }}>Kalkan</b><div style={{ color: "var(--dim)", fontSize: 12.5 }}>{t("app.subtitle")}</div></div>
            <span style={{ flex: 1 }} />
            <button type="button" className="iconbtn" onClick={() => setLang(lang === "tr" ? "en" : "tr")} style={{ width: "auto", padding: "0 10px", fontSize: 12, fontWeight: 700 }}>{lang === "tr" ? "EN" : "TR"}</button>
            <button type="button" className="iconbtn" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>{theme === "dark" ? <I.Sun /> : <I.Moon />}</button>
          </div>
          <h1>{t("login.title")}</h1>
          {api.demo && <div className="banner"><I.Info size={16} />{t("login.demo")}</div>}
          <div className="field">
            <label htmlFor="u">{t("login.username")}</label>
            <input id="u" className="input" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required autoFocus maxLength={64} />
          </div>
          <div className="field">
            <label htmlFor="p">{t("login.password")}</label>
            <input id="p" className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required maxLength={256} />
          </div>
          {error && <div className="err" role="alert">{error}</div>}
          <button className="btn primary" disabled={busy} style={{ height: 42 }}>
            {busy ? <><I.Refresh className="spin" size={16} /> {t("login.busy")}</> : t("login.submit")}
          </button>
          <p style={{ fontSize: 12.5, color: "var(--dim)" }}>{t("login.foot")}</p>
        </form>
      </div>
    </div>
  );
}
