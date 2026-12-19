import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { session, whenUnauthorised, type Api } from "./api";
import { LangContext, translate, type Lang } from "./i18n";
import type { Alert, Approval, Me, Suspension } from "./types";
import { who } from "./components/anomaly";
import * as I from "./components/icons";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Live from "./pages/Live";
import Approvals from "./pages/Approvals";
import Alerts from "./pages/Alerts";
import Anomaly from "./pages/Anomaly";
import Audit from "./pages/Audit";
import Policies from "./pages/Policies";

export type Route = "overview" | "live" | "approvals" | "alerts" | "anomaly" | "audit" | "policies";
const ROUTES: Route[] = ["overview", "live", "approvals", "alerts", "anomaly", "audit", "policies"];

const read = (k: string, d: string) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } };
const write = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* ignore */ } };

function useRoute(): [Route, (r: Route) => void] {
  const parse = () => {
    const h = location.hash.replace(/^#\/?/, "").split("?")[0] as Route;
    return ROUTES.includes(h) ? h : "overview";
  };
  const [route, setRoute] = useState<Route>(parse);
  useEffect(() => {
    // a page change slides the content while the sidebar and the top bar stay put (view transitions where the
    // browser has them, a plain swap elsewhere)
    const f = () => {
      const next = parse();
      const d = document as Document & { startViewTransition?: (cb: () => void) => unknown };
      if (d.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches) d.startViewTransition(() => flushSync(() => setRoute(next)));
      else setRoute(next);
    };
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  return [route, (r) => { location.hash = `/${r}`; }];
}

type Toast = { id: string; kind: "amber" | "red" | "violet"; text: string; go: Route };

export default function App({ api }: { api: Api }) {
  const [lang, setLang] = useState<Lang>(() => (read("kalkan.lang", import.meta.env.MODE === "demo" || navigator.language.startsWith("tr") ? "tr" : "en") as Lang));
  const [theme, setTheme] = useState(() => read("kalkan.theme", import.meta.env.MODE !== "demo" && matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"));
  const [me, setMe] = useState<Me | null>(null);
  const [checked, setChecked] = useState(false);
  const [route, go] = useRoute();
  const [menu, setMenu] = useState(false);
  // the drawer closes when the page changes (also by the browser's back button) or on Escape
  useEffect(() => { setMenu(false); }, [route]);
  useEffect(() => {
    if (!menu) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setMenu(false); };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  }, [menu]);
  const [pending, setPending] = useState<Approval[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [suspended, setSuspended] = useState<Suspension[]>([]);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const seen = useRef<{ ap: Set<string>; al: Set<string>; su: Set<string>; first: boolean }>({ ap: new Set(), al: new Set(), su: new Set(), first: true });

  const t = useCallback((k: string, v?: Record<string, string | number>) => translate(lang, k, v), [lang]);
  const ctx = useMemo(() => ({ lang, t }), [lang, t]);

  useEffect(() => { document.documentElement.dataset.theme = theme; write("kalkan.theme", theme); }, [theme]);
  useEffect(() => { document.documentElement.lang = lang; write("kalkan.lang", lang); }, [lang]);

  const signOut = useCallback(async () => {
    await api.logout();
    session.set(null);
    setMe(null);
    seen.current = { ap: new Set(), al: new Set(), su: new Set(), first: true };
  }, [api]);

  useEffect(() => {
    whenUnauthorised(() => { session.set(null); setMe(null); });
    if (!session.token) { setChecked(true); return; }
    api.me().then(setMe).catch(() => session.set(null)).finally(() => setChecked(true));
  }, [api]);

  // badges and notifications: what waits for the administrator, polled every few seconds
  useEffect(() => {
    if (!me) return;
    let stop = false;
    const tick = async () => {
      try {
        const [p, a, an] = await Promise.all([
          api.approvals("pending"), api.alerts(), api.anomaly().catch(() => ({ enabled: false, suspended: [] as Suspension[] })),
        ]);
        if (stop) return;
        setPending(p);
        setAlerts(a);
        const su = an.suspended ?? [];
        setSuspended(su);
        const s = seen.current;
        const fresh: Toast[] = [];
        for (const x of p) if (!s.ap.has(x.id)) { s.ap.add(x.id); if (!s.first) fresh.push({ id: x.id, kind: "amber", text: translate(lang, "toast.approval", { tool: x.tool }), go: "approvals" }); }
        for (const x of a) {
          if (s.al.has(x.id)) continue;
          s.al.add(x.id);
          if (s.first) continue;
          fresh.push(x.kind === "anomaly"
            ? { id: x.id, kind: "violet", text: translate(lang, "toast.anomaly", { who: who(x.agent, x.on_behalf_of) }), go: "alerts" }
            : { id: x.id, kind: "red", text: translate(lang, "toast.alert", { tool: x.tool ?? "?" }), go: "alerts" });
        }
        for (const x of su) {
          const key = `${x.actor}@${x.since}`;
          if (s.su.has(key)) continue;
          s.su.add(key);
          if (!s.first) fresh.push({ id: key, kind: "red", text: translate(lang, "toast.suspended", { who: who(x.agent, x.user) }), go: "anomaly" });
        }
        s.first = false;
        if (fresh.length) {
          setToasts((ts) => [...ts, ...fresh].slice(-4));
          for (const f of fresh) setTimeout(() => setToasts((ts) => ts.filter((x) => x.id !== f.id)), 6500);
        }
      } catch { /* shown on the pages themselves */ }
    };
    tick();
    const id = setInterval(tick, 3000);
    return () => { stop = true; clearInterval(id); };
  }, [api, me, lang]);

  const recentAlerts = alerts.filter((a) => Date.now() / 1000 - a.created_at < 24 * 3600).length;

  if (!checked) return null;
  if (!me) {
    return (
      <LangContext.Provider value={ctx}>
        <Login api={api} onIn={(m) => { setMe(m); }} theme={theme} setTheme={setTheme} lang={lang} setLang={setLang} />
      </LangContext.Provider>
    );
  }

  const nav = (r: Route, icon: React.ReactNode, count?: number, hot?: "hot" | "red") => (
    <a className={`nav ${route === r ? "on" : ""}`} href={`#/${r}`} onClick={() => setMenu(false)} aria-current={route === r ? "page" : undefined}>
      {icon}<span>{t(`nav.${r}`)}</span>
      {count ? <span className={`count ${hot ?? ""}`}>{count}</span> : null}
    </a>
  );

  const page = {
    overview: <Overview api={api} go={go} pending={pending.length} suspended={suspended.length} />,
    live: <Live api={api} />,
    approvals: <Approvals api={api} pending={pending} refresh={async () => setPending(await api.approvals("pending"))} />,
    alerts: <Alerts alerts={alerts} />,
    anomaly: <Anomaly api={api} alerts={alerts} onChange={async () => {
      const an = await api.anomaly().catch(() => null);
      if (an) setSuspended(an.suspended ?? []);
      setAlerts(await api.alerts().catch(() => alerts));
    }} />,
    audit: <Audit api={api} />,
    policies: <Policies api={api} />,
  }[route];

  return (
    <LangContext.Provider value={ctx}>
      <div className="shell">
        <nav className={`side ${menu ? "open" : ""}`} aria-label="Kalkan">
          <div className="brand"><I.Shield /><div><b>{t("app.name")}</b><small>{t("app.subtitle")}</small></div></div>
          <div className="navsec">{t("nav.section.watch")}</div>
          {nav("overview", <I.Grid />)}
          {nav("live", <I.Pulse />)}
          <div className="navsec">{t("nav.section.act")}</div>
          {nav("approvals", <I.Hand />, pending.length, "hot")}
          {nav("alerts", <I.Siren />, recentAlerts, "red")}
          {nav("anomaly", <I.Radar />, suspended.length, "red")}
          <div className="navsec">{t("nav.section.govern")}</div>
          {nav("audit", <I.Scroll />)}
          {nav("policies", <I.Key />)}
          <div className="foot">
            {api.demo ? <span className="chip violet plain">{t("top.demo")}</span> : <span>{me.name}</span>}
            <div style={{ marginTop: 6 }}>Zero trust · MCP 2025-11-25</div>
          </div>
        </nav>
        {menu && <div className="scrim" style={{ zIndex: 45 }} onClick={() => setMenu(false)} />}
        <div className="main">
          <header className="top">
            <button className="iconbtn burger" onClick={() => setMenu(true)} aria-label="Menu"><I.Menu /></button>
            <span className="crumbs">{t(`nav.${route}`)}</span>
            <span className="spacer" />
            {api.demo && <span className="pill hide-sm"><I.Info size={14} />{t("top.demo")}</span>}
            <button className="iconbtn" title={t("top.lang")} onClick={() => setLang(lang === "tr" ? "en" : "tr")} style={{ width: "auto", padding: "0 10px", fontSize: 12, fontWeight: 700 }}>
              {lang === "tr" ? "EN" : "TR"}
            </button>
            <button className="iconbtn" title={t("top.theme")} onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
              {theme === "dark" ? <I.Sun /> : <I.Moon />}
            </button>
            <div className="who">
              <div className="avatar" aria-hidden>{(me.name || me.username).slice(0, 1).toUpperCase()}</div>
              <span className="hide-sm" style={{ fontSize: 13 }}>{me.name}</span>
            </div>
            <button className="iconbtn" title={t("top.logout")} onClick={signOut}><I.Logout /></button>
          </header>
          <main className="page" key={route}>{page}</main>
        </div>
        <div className="toasts" aria-live="polite">
          {toasts.map((x) => (
            <div key={x.id} className={`toast ${x.kind}`} onClick={() => { go(x.go); setToasts((ts) => ts.filter((y) => y.id !== x.id)); }}>
              <div className="ic">{x.kind === "amber" ? <I.Hand /> : x.kind === "violet" ? <I.Radar /> : x.go === "anomaly" ? <I.Lock /> : <I.Siren />}</div>
              <div style={{ fontSize: 13 }}>{x.text}</div>
            </div>
          ))}
        </div>
      </div>
    </LangContext.Provider>
  );
}
