import type {
  Alert, AnomalyStatus, Approval, AuditFilters, AuditRecord, CheckResult, Me, Overview, Policies, PolicyImpact,
  PolicyPreview, PolicyVersion, Suspension, Tool,
} from "./types";

export type Saved = { version: PolicyVersion; impact: PolicyImpact };

export class ApiError extends Error {
  constructor(public status: number, public code: string, public retryAfter?: number,
    public detail: Record<string, unknown> = {}) {
    super(code);
  }
}

export interface Api {
  demo: boolean;
  login(username: string, password: string): Promise<{ token: string; username: string; name: string }>;
  logout(): Promise<void>;
  me(): Promise<Me>;
  overview(window: string): Promise<Overview>;
  auditLogs(f: AuditFilters): Promise<{ records: AuditRecord[]; last_id: number | null }>;
  auditRecord(id: number): Promise<AuditRecord>;
  approvals(status?: string): Promise<Approval[]>;
  decide(id: string, decision: "approve" | "reject", note?: string): Promise<Approval>;
  alerts(): Promise<Alert[]>;
  policies(): Promise<Policies>;
  check(body: { role: string; user: string; tool: string; arguments?: Record<string, unknown> }): Promise<CheckResult>;
  tools(): Promise<Tool[]>;
  anomaly(): Promise<AnomalyStatus>;
  lift(actor: string, note?: string): Promise<{ lifted: Suspension; by: string }>;
  reloadModel(): Promise<AnomalyStatus>;
  policySource(): Promise<{ version: PolicyVersion; source: string }>;
  previewPolicy(source: string): Promise<PolicyPreview>;
  savePolicy(source: string, note: string | undefined, base: number): Promise<Saved>;
  policyVersions(): Promise<{ current: number; versions: PolicyVersion[] }>;
  policyVersion(id: number): Promise<{ version: PolicyVersion; source: string }>;
  restorePolicy(id: number, note: string | undefined, base: number): Promise<Saved>;
}

const KEY = "kalkan.session";

export const session = {
  get token(): string | null {
    try { return sessionStorage.getItem(KEY); } catch { return null; }
  },
  set(token: string | null) {
    try {
      if (token) sessionStorage.setItem(KEY, token);
      else sessionStorage.removeItem(KEY);
    } catch { /* private mode: the session lives in memory only */ }
  },
};

let onUnauthorised: () => void = () => {};
export function whenUnauthorised(fn: () => void) { onUnauthorised = fn; }

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (init.body) headers["Content-Type"] = "application/json";
  const token = session.token;
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(path, { ...init, headers: { ...headers, ...(init.headers as object) }, cache: "no-store" });
  if (!res.ok) {
    let code = `http_${res.status}`;
    let detail: Record<string, unknown> = {};
    try {
      const body = await res.json();
      code = body?.detail?.error ?? body?.error ?? code;
      if (body?.detail && typeof body.detail === "object" && !Array.isArray(body.detail)) detail = body.detail;
    } catch { /* not JSON */ }
    const retry = Number(res.headers.get("Retry-After")) || undefined;
    if (res.status === 401 && !path.endsWith("/auth/login")) onUnauthorised();
    throw new ApiError(res.status, code, retry, detail);
  }
  return res.json() as Promise<T>;
}

function qs(f: object): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}

export const httpApi: Api = {
  demo: false,
  login: (username, password) =>
    request("/api/v1/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  logout: async () => { await request("/api/v1/auth/logout", { method: "POST" }).catch(() => undefined); },
  me: () => request("/api/v1/me"),
  overview: (window) => request(`/api/v1/overview${qs({ window })}`),
  auditLogs: (f) => request(`/api/v1/audit-logs${qs(f)}`),
  auditRecord: (id) => request(`/api/v1/audit-logs/${id}`),
  approvals: async (status) => (await request<{ approvals: Approval[] }>(`/api/v1/approvals${qs({ status })}`)).approvals,
  decide: (id, decision, note) =>
    request(`/api/v1/approvals/${encodeURIComponent(id)}/decision`, {
      method: "POST", body: JSON.stringify({ decision, note: note || null }),
    }),
  alerts: async () => (await request<{ alerts: Alert[] }>("/api/v1/alerts")).alerts,
  policies: () => request("/api/v1/policies"),
  check: (body) => request("/api/v1/policies/check", { method: "POST", body: JSON.stringify({ arguments: {}, ...body }) }),
  tools: async () => (await request<{ tools: Tool[] }>("/api/v1/tools")).tools,
  anomaly: () => request("/api/v1/anomaly"),
  lift: (actor, note) =>
    request("/api/v1/anomaly/suspensions/lift", { method: "POST", body: JSON.stringify({ actor, note: note || null }) }),
  reloadModel: () => request("/api/v1/anomaly/reload", { method: "POST" }),
  policySource: () => request("/api/v1/policies/source"),
  previewPolicy: (source) => request("/api/v1/policies/preview", { method: "POST", body: JSON.stringify({ source }) }),
  savePolicy: (source, note, base) =>
    request("/api/v1/policies", { method: "POST", body: JSON.stringify({ source, note: note || null, base_version: base }) }),
  policyVersions: () => request("/api/v1/policies/versions"),
  policyVersion: (id) => request(`/api/v1/policies/versions/${id}`),
  restorePolicy: (id, note, base) =>
    request(`/api/v1/policies/versions/${id}/restore`, { method: "POST", body: JSON.stringify({ note: note || null, base_version: base }) }),
};
