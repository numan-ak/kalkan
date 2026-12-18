// Changing the policy (FR-27 write side, D-016): an editor that checks the text as it is typed and
// shows which decisions the change changes before anything is saved, and the history of versions
// with a way back.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, type Api, type Saved } from "../api";
import { useT } from "../i18n";
import type { PolicyChange, PolicyImpact, PolicyPreview, PolicyVersion } from "../types";
import { Drawer, Empty, Skeleton, ago, useNow } from "../components/ui";
import { counts, diffLines, hunks } from "../components/diff";
import * as I from "../components/icons";

type T = (k: string, v?: Record<string, string | number>) => string;

export type Draft = { base: PolicyVersion; original: string; text: string };

// ---------------------------------------------------------------------------------------- editor

export function PolicyEditor({ api, draft, setDraft, onSaved }: {
  api: Api; draft: Draft | null; setDraft: (d: Draft | null) => void; onSaved: (s: Saved) => void;
}) {
  const { t } = useT();
  const [preview, setPreview] = useState<PolicyPreview | null>(null);
  const [checking, setChecking] = useState(false);
  const [note, setNote] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<{ text: string; current?: number } | null>(null);
  const [showDiff, setShowDiff] = useState(false);
  const [jump, setJump] = useState<{ line: number; n: number } | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    const { version, source } = await api.policySource();
    setDraft({ base: version, original: source, text: source });
  }, [api, setDraft]);

  useEffect(() => { if (!draft) load().catch(() => setErr({ text: t("err.generic") })); }, [draft, load, t]);

  const changed = draft != null && draft.text !== draft.original;

  // check the text a moment after typing stops
  useEffect(() => {
    if (!draft || !changed) { setPreview(null); return; }
    let stop = false;
    setChecking(true);
    const id = setTimeout(async () => {
      try { const p = await api.previewPolicy(draft.text); if (!stop) setPreview(p); }
      catch { if (!stop) setPreview(null); }
      finally { if (!stop) setChecking(false); }
    }, 500);
    return () => { stop = true; clearTimeout(id); };
  }, [api, draft, changed]);

  const save = async () => {
    if (!draft || !preview?.valid) return;
    if (!confirming) { setConfirming(true); return; }
    setConfirming(false);
    setBusy(true);
    setErr(null);
    try {
      const saved = await api.savePolicy(draft.text, note.trim() || undefined, draft.base.id);
      setNote("");
      setDraft({ base: saved.version, original: draft.text, text: draft.text });
      onSaved(saved);
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) setErr({ text: t("pe.conflict", { n: Number(e.detail.current) }), current: Number(e.detail.current) });
      else if (e instanceof ApiError && e.status === 422) setErr({ text: String(e.detail.message ?? t("pe.invalid")) });
      else setErr({ text: t("err.generic") });
    }
    setBusy(false);
  };

  if (!draft) return err ? <div className="err">{err.text}</div> : <Skeleton h={320} />;
  const errorLine = preview && !preview.valid ? preview.line : null;

  return (
    <div className="pe">
      <div className="pe-main">
        <div className="pe-bar">
          <span className="chip neutral plain">{t("pe.base", { n: draft.base.id })}</span>
          {changed ? <span className="chip pending">{t("pe.unsaved")}</span> : <span className="chip allow">{t("pe.inForce")}</span>}
          <span className="spacer" />
          <button className="btn ghost sm" disabled={!changed} onClick={() => setShowDiff((x) => !x)}>
            <I.Scroll size={14} />{showDiff ? t("pe.hideDiff") : t("pe.showDiff")}
          </button>
          <button className="btn ghost sm" disabled={!changed || busy}
            onClick={() => { setDraft({ ...draft, text: draft.original }); setConfirming(false); }}>
            <I.Refresh size={14} />{t("pe.revert")}
          </button>
        </div>
        {showDiff && changed
          ? <DiffView before={draft.original} after={draft.text} t={t} />
          : <CodeEditor value={draft.text} errorLine={errorLine} label={t("pe.editor")} jump={jump}
              onChange={(text) => { setDraft({ ...draft, text }); setConfirming(false); }} />}
        <p className="pe-hint">{t("pe.hint")}</p>
      </div>

      <aside className="pe-side">
        <div className="card">
          <h3>{t("pe.check")}</h3>
          {!changed && <div className="sub">{t("pe.noChange")}</div>}
          {changed && checking && !preview && <Skeleton h={60} />}
          {changed && preview && !preview.valid && (
            <div className="pe-error" role="alert">
              <b>{preview.line ? t("pe.lineError", { n: preview.line }) : t("pe.invalid")}</b>
              <code>{preview.message}</code>
              {preview.line && (
                <button className="btn ghost sm" style={{ justifySelf: "start" }}
                  onClick={() => { setShowDiff(false); setJump({ line: preview.line!, n: Date.now() }); }}>
                  {t("pe.goLine")} <I.Arrow size={13} />
                </button>
              )}
            </div>
          )}
          {changed && preview?.valid && <ImpactView impact={preview.impact} t={t} />}
        </div>

        <div className="card">
          <div className="field">
            <label htmlFor="pe-note">{t("pe.note")}</label>
            <input id="pe-note" className="input" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} disabled={busy} />
          </div>
          <button className="btn primary" style={{ width: "100%", marginTop: 12 }}
            disabled={!changed || !preview?.valid || busy || checking}
            onClick={save} onBlur={() => setTimeout(() => setConfirming(false), 200)}>
            {busy ? <I.Refresh className="spin" size={15} /> : <I.Check size={15} />}
            {confirming ? t("pe.sure") : t("pe.save")}
          </button>
          {confirming && <div className="pe-warn">{t("pe.confirm")}</div>}
          {err && (
            <div className="err" style={{ marginTop: 10 }}>
              {err.text}
              {err.current != null && (
                <div style={{ marginTop: 8 }}>
                  <button className="btn ghost sm" onClick={() => { navigator.clipboard?.writeText(draft.text).catch(() => undefined); load(); }}>
                    {t("pe.reload")}
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}

/** A plain textarea with line numbers; Tab indents. Kept dependency-free on purpose (D-013). */
function CodeEditor({ value, onChange, errorLine, label, jump }: {
  value: string; onChange: (v: string) => void; errorLine: number | null; label: string; jump: { line: number; n: number } | null;
}) {
  const gutter = useRef<HTMLDivElement>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = area.current;
    if (!jump || !el) return;
    const lines = el.value.split("\n");
    const start = lines.slice(0, jump.line - 1).reduce((n, l) => n + l.length + 1, 0);
    el.focus();
    el.setSelectionRange(start, start + (lines[jump.line - 1]?.length ?? 0));
    el.scrollTop = Math.max(0, (jump.line - 4) * 20);
  }, [jump]);
  const lines = value.split("\n").length;
  const onKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key !== "Tab" || e.shiftKey || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    const el = e.currentTarget;
    const { selectionStart: s, selectionEnd: end } = el;
    onChange(value.slice(0, s) + "  " + value.slice(end));
    requestAnimationFrame(() => { el.selectionStart = el.selectionEnd = s + 2; });
  };
  return (
    <div className="code">
      <div className="gutter" ref={gutter} aria-hidden>
        {Array.from({ length: lines }, (_, i) => <div key={i} className={errorLine === i + 1 ? "bad" : ""}>{i + 1}</div>)}
      </div>
      <textarea ref={area} value={value} spellCheck={false} aria-label={label} wrap="off"
        onChange={(e) => onChange(e.target.value)} onKeyDown={onKey}
        onScroll={(e) => { if (gutter.current) gutter.current.scrollTop = e.currentTarget.scrollTop; }} />
    </div>
  );
}

export function DiffView({ before, after, t }: { before: string; after: string; t: T }) {
  const lines = useMemo(() => diffLines(before, after), [before, after]);
  const shown = useMemo(() => hunks(lines), [lines]);
  const c = counts(lines);
  if (!c.added && !c.removed) return <div className="diff empty-diff">{t("pe.same")}</div>;
  return (
    <div className="diff" role="region" aria-label={t("pe.showDiff")}>
      <div className="diff-head"><span className="plus">+{c.added}</span><span className="minus">−{c.removed}</span></div>
      {shown.map((l, i) => l === null
        ? <div key={i} className="gap">⋯</div>
        : <div key={i} className={`ln ${l.kind}`}><span className="no">{l.a ?? ""}</span><span className="no">{l.b ?? ""}</span><span className="sg">{l.kind === "add" ? "+" : l.kind === "del" ? "−" : " "}</span><span className="tx">{l.text || " "}</span></div>)}
    </div>
  );
}

const who = (s: string) => s.replace(/^(agent|user):/, "");

function ImpactView({ impact, t }: { impact: PolicyImpact; t: T }) {
  const groups: [PolicyChange["direction"], string][] = [["narrower", "pe.narrower"], ["wider", "pe.wider"], ["reason", "pe.reason"]];
  const listed = [...impact.roles.added.map((x) => ["roleAdded", x]), ...impact.roles.removed.map((x) => ["roleRemoved", x]),
    ...impact.users.added.map((x) => ["userAdded", x]), ...impact.users.removed.map((x) => ["userRemoved", x])];
  return (
    <div className="impact">
      <div className="sub" style={{ marginBottom: 10 }}>{t("pe.checked", { n: impact.checked })}</div>
      <div className="impact-sum">
        <div className="n narrower"><b>{impact.narrower}</b><span>{t("pe.narrower")}</span></div>
        <div className="n wider"><b>{impact.wider}</b><span>{t("pe.wider")}</span></div>
        <div className="n reason"><b>{impact.changed - impact.wider - impact.narrower}</b><span>{t("pe.reason")}</span></div>
      </div>
      {listed.length > 0 && (
        <div className="impact-list" style={{ marginTop: 10 }}>
          {listed.map(([k, x]) => <span key={k + x} className={`chip ${k.endsWith("Removed") ? "deny" : "allow"} plain`}>{t(`pe.${k}`, { x: who(x) })}</span>)}
        </div>
      )}
      {impact.changed === 0 && <div className="pe-ok"><I.Check size={14} />{t("pe.noDecision")}</div>}
      {groups.map(([dir, label]) => {
        const rows = impact.changes.filter((c) => c.direction === dir);
        if (!rows.length) return null;
        const body = (
          <table className="table impact-table">
            <tbody>
              {rows.map((c) => (
                <tr key={`${c.role}|${c.user}|${c.tool}`}>
                  <td><span className="tag">{c.tool}</span><div className="muted small">{c.role} · {who(c.user)}</div></td>
                  <td className="nowrap"><span className={`chip ${c.before} plain`}>{t(`dec.${c.before}`)}</span> → <span className={`chip ${c.after} plain`}>{t(`dec.${c.after}`)}</span>
                    {c.after_reason && <div className="muted small">{t(`why.${c.after_reason}`)}</div>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        );
        return dir === "reason"
          ? <details key={dir} className="impact-group"><summary>{t(label)} ({rows.length})</summary>{body}</details>
          : <div key={dir} className="impact-group"><h4>{t(label)} ({rows.length})</h4>{body}</div>;
      })}
      {impact.changes.length < impact.changed && <div className="sub">{t("pe.more", { n: impact.changed - impact.changes.length })}</div>}
    </div>
  );
}

// ---------------------------------------------------------------------------------------- history

export function PolicyHistory({ api, onRestored }: { api: Api; onRestored: (s: Saved) => void }) {
  const { t, lang } = useT();
  const now = useNow(30000);
  const [list, setList] = useState<{ current: number; versions: PolicyVersion[] } | null>(null);
  const [current, setCurrent] = useState<string | null>(null);
  const [open, setOpen] = useState<{ v: PolicyVersion; source: string } | null>(null);
  const [err, setErr] = useState(false);

  const load = useCallback(() => Promise.all([api.policyVersions(), api.policySource()])
    .then(([l, c]) => { setList(l); setCurrent(c.source); }).catch(() => setErr(true)), [api]);
  useEffect(() => { load(); }, [load]);

  const when = (ts: number) => new Date(ts * 1000).toLocaleString(lang === "tr" ? "tr-TR" : "en-GB", { dateStyle: "medium", timeStyle: "short" });

  if (err) return <div className="err">{t("err.generic")}</div>;
  if (!list) return <Skeleton h={200} />;
  if (!list.versions.length) return <Empty icon={<I.Scroll size={36} />} text={t("common.none")} />;
  return (
    <>
      <div className="card" style={{ padding: 0 }}>
        <table className="table responsive versions">
          <thead><tr><th>{t("pe.version")}</th><th>{t("pe.when")}</th><th>{t("pe.author")}</th><th>{t("pe.noteCol")}</th><th /></tr></thead>
          <tbody>
            {list.versions.map((v) => (
              <tr key={v.id} className="row" onClick={() => api.policyVersion(v.id).then((r) => setOpen({ v: r.version, source: r.source })).catch(() => setErr(true))}>
                <td><b className="mono">#{v.id}</b>{v.id === list.current && <span className="chip allow" style={{ marginLeft: 8 }}>{t("pe.inForce")}</span>}</td>
                <td title={when(v.created_at)}>{ago(t, now - v.created_at)}</td>
                <td>{v.author.replace(/^admin:/, "")}</td>
                <td className="muted hide-sm">{v.note ?? "–"}</td>
                <td className="mono muted hide-sm" title={v.sha256}>{v.sha256.slice(0, 10)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {open && (
        <Drawer onClose={() => setOpen(null)} title={`${t("pe.version")} #${open.v.id}`}
          sub={`${when(open.v.created_at)} · ${open.v.author.replace(/^admin:/, "")}`}>
          <VersionDetail api={api} v={open.v} source={open.source} current={current} currentId={list.current}
            onRestored={(s) => { setOpen(null); load(); onRestored(s); }} />
        </Drawer>
      )}
    </>
  );
}

function VersionDetail({ api, v, source, current, currentId, onRestored }: {
  api: Api; v: PolicyVersion; source: string; current: string | null; currentId: number; onRestored: (s: Saved) => void;
}) {
  const { t } = useT();
  const [note, setNote] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const restore = async () => {
    if (!confirming) { setConfirming(true); return; }
    setConfirming(false);
    setBusy(true);
    setErr(null);
    try { onRestored(await api.restorePolicy(v.id, note.trim() || undefined, currentId)); }
    catch (e) { setErr(e instanceof ApiError && e.status === 409 ? t("pe.conflict", { n: Number(e.detail.current) }) : t("err.generic")); }
    setBusy(false);
  };
  return (
    <>
      {v.note && <p style={{ color: "var(--muted)" }}>{v.note}</p>}
      {v.id === currentId
        ? <div className="banner ok" style={{ marginTop: 14 }}><I.Check size={16} />{t("pe.thisInForce")}</div>
        : (
          <>
            <h4 style={{ margin: "18px 0 8px" }}>{t("pe.diffToCurrent")}</h4>
            {current != null ? <DiffView before={current} after={source} t={t} /> : <Skeleton h={120} />}
            <div className="field" style={{ marginTop: 16 }}>
              <label htmlFor="rs-note">{t("pe.note")}</label>
              <input id="rs-note" className="input" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} disabled={busy} />
            </div>
            <button className="btn primary" style={{ marginTop: 12 }} disabled={busy} onClick={restore}
              onBlur={() => setTimeout(() => setConfirming(false), 200)}>
              {busy ? <I.Refresh className="spin" size={15} /> : <I.Refresh size={15} />}{confirming ? t("pe.restoreSure") : t("pe.restore")}
            </button>
            {confirming && <div className="pe-warn">{t("pe.restoreConfirm")}</div>}
            {err && <div className="err" style={{ marginTop: 8 }}>{err}</div>}
          </>
        )}
      <h4 style={{ margin: "20px 0 8px" }}>{t("pe.text")}</h4>
      <pre className="json">{source}</pre>
    </>
  );
}
