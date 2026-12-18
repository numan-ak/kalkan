// Shared pieces for the anomaly module's alerts and suspensions (D-014): the reasons the models give,
// put into words in the dashboard's language and in the units a person reads.

import type { Lang } from "../i18n";
import type { AlertDetails, Explain } from "../types";

type T = (k: string, v?: Record<string, string | number>) => string;

// features that are shares of the window's calls; shown as percentages
const SHARES = new Set([
  "tool_variety", "denied_ratio", "error_ratio", "limited_ratio", "flagged_ratio", "critical_ratio", "write_ratio",
  "sensitive_ratio", "id_distinct_ratio", "id_run", "novel_tool_ratio", "off_hours_ratio", "after_flag_actions",
]);

export function pct(lang: Lang, x: number, digits = 0): string {
  const n = (x * 100).toLocaleString(lang === "tr" ? "tr-TR" : "en-GB", { maximumFractionDigits: digits });
  return lang === "tr" ? `%${n}` : `${n}%`;
}

function num(lang: Lang, x: number, digits = 1): string {
  return x.toLocaleString(lang === "tr" ? "tr-TR" : "en-GB", { maximumFractionDigits: digits });
}

/** A feature value as a person reads it. */
export function featureValue(lang: Lang, feature: string, value: number): string {
  if (SHARES.has(feature)) return pct(lang, Math.max(0, value));
  if (feature === "limit_ratio") return num(lang, value * 50, 0); // the feature is the mean limit / 50
  if (feature === "tool_entropy") return num(lang, value, 2);
  return num(lang, Math.max(0, value), value < 10 ? 1 : 0);
}

/** "erp.get_order:denied" → "erp.get_order (refused)" */
export function callText(t: T, key: string): string {
  const i = key.lastIndexOf(":");
  if (i < 0) return key;
  const tool = key.slice(0, i);
  const status = key.slice(i + 1);
  const s = t(`st.${status}`);
  return `${tool === "-" ? "?" : tool} (${s.startsWith("st.") ? status : s})`;
}

export function explainLine(t: T, lang: Lang, d: Explain): { text: string; sub?: string } {
  if (d.kind === "call") {
    const list = d.expected.map(([k, p]) => `${callText(t, k)} ${pct(lang, p)}`).join(", ");
    return {
      text: t("ex.call", { call: callText(t, d.call), p: pct(lang, d.p, d.p < 0.01 ? 2 : 0) }),
      sub: list ? t("ex.expected", { list }) : undefined,
    };
  }
  const f = t(`ft.${d.feature}`);
  const label = f.startsWith("ft.") ? d.feature : f;
  if (d.kind === "unseen") {
    return { text: t("ex.unseen", { f: label, v: featureValue(lang, d.feature, d.value),
      lo: featureValue(lang, d.feature, d.min), hi: featureValue(lang, d.feature, d.max) }) };
  }
  return { text: t("ex.feature", { f: label, v: featureValue(lang, d.feature, d.value), n: featureValue(lang, d.feature, d.normal) }) };
}

/** The reasons of an anomaly alert, newest format first; older alerts only carry English lines. */
export function Reasons({ t, lang, details, max = 5 }: { t: T; lang: Lang; details: AlertDetails; max?: number }) {
  const items = details.explain?.length
    ? details.explain.slice(0, max).map((d) => explainLine(t, lang, d))
    : (details.reasons ?? []).slice(0, max).map((r) => ({ text: r, sub: undefined }));
  if (!items.length) return null;
  return (
    <ul className="reasons">
      {items.map((x, i) => (
        <li key={i}>
          <span>{x.text}</span>
          {x.sub && <small>{x.sub}</small>}
        </li>
      ))}
    </ul>
  );
}

/** Two thin bars for the two models and the combined percentile. */
export function ModelBars({ t, lang, details }: { t: T; lang: Lang; details: AlertDetails }) {
  const rows: [string, number | undefined][] = [
    [t("al.forest"), details.forest],
    [t("al.sequence"), details.sequence],
  ];
  return (
    <div className="mbars">
      {rows.map(([label, v]) => (
        <div key={label}>
          <div className="lbl"><span>{label}</span><b>{v != null ? pct(lang, v, 2) : "–"}</b></div>
          <div className="track"><div className="fill" style={{ width: `${Math.max(0, Math.min(1, v ?? 0)) * 100}%` }} /></div>
        </div>
      ))}
    </div>
  );
}

export const who = (agent: string, user: string | null | undefined) =>
  `${agent.replace(/^agent:/, "")}${user ? ` · ${user.replace(/^user:/, "")}` : ""}`;
