export type Decision = "allow" | "deny" | "critical" | "approved" | "rejected" | "expired" | "cancelled" | "approve" | "reject" | string;

export interface AuditRecord {
  id: number;
  ts: string;
  request_id: string | null;
  agent: string;
  on_behalf_of: string | null;
  tool: string | null;
  params: Record<string, unknown>;
  decision: Decision;
  outcome: string;
  error_code: number | null;
  latency_ms: number;
  detector: string | null;
}

export interface Bucket {
  t: number;
  allow: number;
  deny: number;
  critical: number;
  other: number;
}

export interface Overview {
  window: string;
  version: string;
  screening: string;
  connectors: string[];
  tools: number;
  stats: {
    decisions: Record<string, number>;
    outcomes: Record<string, number>;
    agents: Record<string, number>;
    users: Record<string, number>;
    tools: Record<string, number>;
    total: number;
    mean_latency_ms: number | null;
    last_id: number | null;
    screened: number;
    flagged: number;
  };
  pending_approvals: number;
  alerts: number;
  alerts_by_kind?: { injection: number; anomaly: number };
  anomaly?: string;
  suspended?: number;
  timeline: Bucket[];
  bucket_s: number;
}

export type ApprovalStatus = "pending" | "approved" | "rejected" | "expired" | "cancelled";

export interface Approval {
  id: string;
  agent: string;
  on_behalf_of: string;
  role: string;
  tool: string;
  operation: string;
  object_type: string | null;
  params: Record<string, unknown>;
  reason: string;
  created_at: number;
  expires_at: number;
  request_id: string | null;
  status: ApprovalStatus;
  decided_by: string | null;
  decided_at: number | null;
  note: string | null;
}

/** One reason the anomaly module gives for an alert (anomaly/scorer.py, Score.explain). */
export type Explain =
  | { kind: "unseen"; feature: string; value: number; min: number; max: number }
  | { kind: "call"; call: string; p: number; expected: [string, number][] }
  | { kind: "feature"; feature: string; value: number; normal: number; z: number };

export interface AlertDetails {
  // prompt injection
  path?: string;
  excerpt?: string;
  score?: number;
  // anomaly
  actor?: string;
  forest?: number;
  sequence?: number;
  reasons?: string[];
  explain?: Explain[];
  events?: number;
  first_at?: number;
  last_at?: number;
  audit_id?: number;
  model?: string;
  lifted_by?: string;
  lifted_at?: number;
  lift_note?: string | null;
  [k: string]: unknown;
}

export interface Alert {
  id: string;
  kind: "injection" | "anomaly";
  agent: string;
  on_behalf_of: string | null;
  tool: string | null;
  request_id: string | null;
  /** what the gateway did: sanitized, blocked (injection); reported, suspended (anomaly) */
  action: string;
  details: AlertDetails;
  created_at: number;
}

export interface Suspension {
  actor: string;
  agent: string;
  user: string | null;
  since: number;
  alert_id: string;
  reasons: string[];
}

export interface AnomalyStatus {
  enabled: boolean;
  threshold?: number;
  high_risk?: number;
  suspend?: boolean;
  model?: { trained_at?: string; train_period?: string[]; val_period?: string[]; train_events?: number; actors?: number };
  observed?: number;
  mean_ms_per_event?: number | null;
  suspended?: Suspension[];
  actors?: ActorScore[];
}

/** One agent acting for one person, with the anomaly module's latest percentiles (0 to 1). */
export interface ActorScore {
  actor: string;
  agent: string;
  user: string | null;
  at: number;
  forest: number;
  sequence: number;
  combined: number;
  unseen: boolean;
  events: number;
  suspended: boolean;
}

export interface Rule {
  tools: string[];
  operations: string[] | null;
  object_types: string[] | null;
  max_records: number | null;
  critical: boolean;
}

export interface Role {
  name: string;
  description: string;
  kind: "agent" | "human";
  rate_limit: { per_minute: number; burst: number } | null;
  rules: Rule[];
}

export interface Policies {
  defaults: { critical_operations: string[]; rate_limit: { per_minute: number; burst: number } };
  roles: Role[];
  users: Record<string, string[]>;
  version?: PolicyVersion | null;
}

export interface PolicyVersion {
  id: number;
  created_at: number;
  author: string;
  note: string | null;
  sha256: string;
  based_on: number | null;
}

export interface PolicyChange {
  role: string;
  user: string;
  tool: string;
  before: "allow" | "deny" | "critical";
  before_reason: string | null;
  after: "allow" | "deny" | "critical";
  after_reason: string | null;
  direction: "wider" | "narrower" | "reason";
}

export interface PolicyImpact {
  checked: number;
  changed: number;
  wider: number;
  narrower: number;
  changes: PolicyChange[];
  roles: { added: string[]; removed: string[] };
  users: { added: string[]; removed: string[] };
}

export type PolicyPreview =
  | { valid: true; impact: PolicyImpact }
  | { valid: false; error: string; message: string; line: number | null };

export interface Tool {
  name: string;
  description: string;
  operation: string;
  object_type: string;
  connector: string;
}

export interface CheckResult {
  allowed: boolean;
  critical: boolean;
  reason: string | null;
  max_records: number | null;
  operation: string;
  object_type: string;
}

export interface Me {
  username: string;
  name: string;
  kind: "session" | "token";
}

export interface AuditFilters {
  agent?: string;
  user?: string;
  tool?: string;
  decision?: string;
  from?: string;
  to?: string;
  after_id?: number;
  before_id?: number;
  limit?: number;
}
