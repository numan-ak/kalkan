import { useCallback, useEffect, useMemo, useState } from "react";
import type { Api, Saved } from "../api";
import { useT } from "../i18n";
import type { CheckResult, Policies as P, Role, Tool } from "../types";
import { Skeleton, ago, useNow } from "../components/ui";
import { PolicyEditor, PolicyHistory, type Draft } from "./PolicyEdit";
import * as I from "../components/icons";

type Tab = "view" | "edit" | "history";

export default function Policies({ api }: { api: Api }) {
  const { t } = useT();
  const now = useNow(30000);
  const [p, setP] = useState<P | null>(null);
  const [tools, setTools] = useState<Tool[]>([]);
  const [tab, setTab] = useState<Tab>("view");
  const [draft, setDraft] = useState<Draft | null>(null); // kept here so switching tabs keeps an edit
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(() => api.policies().then(setP).catch(() => undefined), [api]);
  useEffect(() => {
    load();
    api.tools().then(setTools).catch(() => undefined);
  }, [api, load]);

  const done = (s: Saved, key: string) => {
    setMsg(t(key, { n: s.version.id, c: s.impact.changed }));
    setTimeout(() => setMsg(null), 7000);
    setDraft(null);
    load();
  };

  const agents = p?.roles.filter((r) => r.kind === "agent") ?? [];
  const humans = p?.roles.filter((r) => r.kind === "human") ?? [];
  const v = p?.version;
  const editable = v != null;
  const unsaved = draft != null && draft.text !== draft.original;

  return (
    <>
      <div className="head">
        <div><h1>{t("po.title")}</h1><p>{t("po.lead")}</p></div>
        {v && (
          <div className="right">
            <span className="vpill" title={v.sha256}>
              <I.Key size={14} /><span>{t("pe.current", { n: v.id, who: v.author.replace(/^(admin|file):/, ""), when: ago(t, now - v.created_at) })}</span>
            </span>
          </div>
        )}
      </div>
      {msg && <div className="banner ok" role="status"><I.Check size={16} />{msg}</div>}
      {p && !editable && <div className="banner"><I.Info size={16} />{t("pe.notEditable")}</div>}

      {editable && (
        <div className="tabs" role="tablist">
          {(["view", "edit", "history"] as Tab[]).map((k) => (
            <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>
              {t(`pe.tab.${k}`)}{k === "edit" && unsaved && <span className="dotmark" aria-label={t("pe.unsaved")} />}
            </button>
          ))}
        </div>
      )}

      {tab === "edit" && editable && <PolicyEditor api={api} draft={draft} setDraft={setDraft} onSaved={(s) => done(s, "pe.saved")} />}
      {tab === "history" && editable && <PolicyHistory api={api} onRestored={(s) => done(s, "pe.restored")} />}

      {(tab === "view" || !editable) && (
        <>
          {p ? <Simulator p={p} tools={tools} api={api} /> : <Skeleton h={160} />}

          <h3 style={{ margin: "26px 0 12px", display: "flex", alignItems: "center", gap: 8 }}><I.Bot size={17} />{t("po.agentRoles")}</h3>
          <div className="roles">{agents.map((r) => <RoleCard key={r.name} r={r} />)}</div>

          <h3 style={{ margin: "26px 0 12px", display: "flex", alignItems: "center", gap: 8 }}><I.User size={17} />{t("po.humanRoles")}</h3>
          <div className="roles">{humans.map((r) => <RoleCard key={r.name} r={r} users={Object.entries(p?.users ?? {}).filter(([, rs]) => rs.includes(r.name)).map(([u]) => u)} />)}</div>

          {p && (
            <div className="card" style={{ marginTop: 26 }}>
              <h3>{t("po.defaults")}</h3>
              <dl className="kv" style={{ marginBottom: 0 }}>
                <dt>{t("po.critical")}</dt><dd style={{ display: "flex", gap: 6 }}>{p.defaults.critical_operations.map((o) => <span key={o} className="chip pending">{o}</span>)}</dd>
                <dt>{t("po.rate")}</dt><dd>{t("po.perMin", { n: p.defaults.rate_limit.per_minute, b: p.defaults.rate_limit.burst })}</dd>
              </dl>
            </div>
          )}
        </>
      )}
    </>
  );
}

function RoleCard({ r, users }: { r: Role; users?: string[] }) {
  const { t } = useT();
  return (
    <div className="card role">
      <h4>{r.kind === "agent" ? <I.Bot size={16} /> : <I.User size={16} />}<span className="mono" style={{ fontSize: 14 }}>{r.name}</span>
        {r.rate_limit && <span className="chip neutral plain" style={{ marginLeft: "auto" }}>{t("po.perMin", { n: r.rate_limit.per_minute, b: r.rate_limit.burst })}</span>}</h4>
      <p>{r.description}</p>
      {r.rules.map((rule, i) => (
        <div className="rule" key={i}>
          {rule.tools.map((x) => <span key={x} className="tag">{x}</span>)}
          <span style={{ color: "var(--dim)", fontSize: 12 }}>→</span>
          {rule.operations ? rule.operations.map((o) => <span key={o} className="chip info plain">{o}</span>) : <span className="chip neutral plain">{t("po.allOps")}</span>}
          {rule.max_records != null && <span className="chip neutral plain">{t("po.maxRecords", { n: rule.max_records })}</span>}
          {rule.critical && <span className="chip pending">{t("po.criticalRule")}</span>}
        </div>
      ))}
      {users && users.length > 0 && (
        <div className="rule"><I.User size={14} style={{ color: "var(--dim)" }} />{users.map((u) => <span key={u} className="chip violet plain">{u.replace(/^user:/, "")}</span>)}</div>
      )}
    </div>
  );
}

function Simulator({ p, tools, api }: { p: P; tools: Tool[]; api: Api }) {
  const { t } = useT();
  const agentRoles = p.roles.filter((r) => r.kind === "agent").map((r) => r.name);
  const users = Object.keys(p.users);
  const [role, setRole] = useState(agentRoles[0] ?? "");
  const [user, setUser] = useState(users[0] ?? "");
  const [tool, setTool] = useState("erp.cancel_order");
  const [limit, setLimit] = useState("");
  const [res, setRes] = useState<CheckResult | null>(null);
  const [userRes, setUserRes] = useState<{ agentOk: boolean; userOk: boolean } | null>(null);
  const grouped = useMemo(() => {
    const g: Record<string, Tool[]> = {};
    for (const x of tools) (g[x.connector] ??= []).push(x);
    return g;
  }, [tools]);

  const run = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const args = limit ? { limit: Number(limit) } : {};
    const r = await api.check({ role, user, tool, arguments: args });
    setRes(r);
    // explain the intersection: would the agent's role alone, and the user's roles alone, allow it?
    const agentOk = !["tool_not_allowed", "operation_not_allowed", "unknown_role"].includes(r.reason ?? "");
    const userOk = r.allowed || !["user_not_permitted", "unknown_user"].includes(r.reason ?? "");
    setUserRes({ agentOk, userOk: agentOk ? userOk : true });
  };

  const verdict = res ? (res.allowed ? (res.critical ? "critical" : "allow") : "deny") : null;

  return (
    <div className="card hl">
      <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}><I.Bolt size={16} />{t("po.sim.title")}</h3>
      <div className="sub">{t("po.sim.lead")}</div>
      <form className="sim" onSubmit={run}>
        <div className="field"><label>{t("po.sim.role")}</label>
          <select className="input" value={role} onChange={(e) => setRole(e.target.value)}>{agentRoles.map((r) => <option key={r}>{r}</option>)}</select></div>
        <div className="field"><label>{t("po.sim.user")}</label>
          <select className="input" value={user} onChange={(e) => setUser(e.target.value)}>{users.map((u) => <option key={u} value={u}>{u.replace(/^user:/, "")} ({p.users[u].join(", ")})</option>)}</select></div>
        <div className="field"><label>{t("po.sim.tool")}</label>
          <select className="input" value={tool} onChange={(e) => setTool(e.target.value)}>
            {Object.entries(grouped).map(([c, xs]) => <optgroup key={c} label={c}>{xs.map((x) => <option key={x.name} value={x.name}>{x.name} · {x.operation}</option>)}</optgroup>)}
          </select></div>
        <div className="field"><label>{t("po.sim.limit")}</label><input className="input" type="number" min={1} max={1000} value={limit} onChange={(e) => setLimit(e.target.value)} placeholder="–" /></div>
        <button className="btn primary" type="submit">{t("po.sim.run")}</button>
      </form>
      {res && verdict && userRes && (
        <div className={`verdict ${verdict}`} key={`${role}${user}${tool}${limit}${verdict}`}>
          <div style={{ width: 44, height: 44, borderRadius: 12, display: "grid", placeItems: "center",
            background: `color-mix(in srgb, var(--${verdict === "allow" ? "green" : verdict === "critical" ? "amber" : "red"}) 18%, transparent)`,
            color: `var(--${verdict === "allow" ? "green" : verdict === "critical" ? "amber" : "red"})` }}>
            {verdict === "allow" ? <I.Check /> : verdict === "critical" ? <I.Hand /> : <I.X />}
          </div>
          <div>
            <b>{t(`po.sim.${verdict}`)}</b>
            <div style={{ color: "var(--muted)", fontSize: 13 }}>
              {res.reason ? t(`why.${res.reason}`) : "✓"}{res.max_records != null && ` · ${t("po.maxRecords", { n: res.max_records })}`}
            </div>
            <div className="lanes">
              <div className={`lane ${userRes.agentOk ? "ok" : "no"}`}><b>{role}</b>{userRes.agentOk ? "✓" : "✗"} {t("po.sim.role")}</div>
              <div className="op">∩</div>
              <div className={`lane ${userRes.userOk ? "ok" : "no"}`}><b>{user.replace(/^user:/, "")}</b>{userRes.userOk ? "✓" : "✗"} {p.users[user]?.join(", ")}</div>
              <div className="op">=</div>
              <div className={`lane ${verdict === "deny" ? "no" : "ok"}`}><b>{tool}</b>{res.operation} · {res.object_type}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
