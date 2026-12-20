export interface ReviewSummary {
  review_id: string;
  pr_number: number;
  repo: string;
  status: string;
  total_findings: number;
  overall_confidence: number;
  cost_usd: number;
  created_at: string;
}

export interface Finding {
  id: number;
  agent_type: string;
  file_path: string;
  line_start: number;
  line_end: number | null;
  severity: string;
  category: string;
  summary: string;
  suggestion: string | null;
  confidence: number;
  rationale: string | null;
  agreed_by: string[];
}

export interface ReviewDetail extends ReviewSummary {
  commit_sha: string;
  duration_seconds: number;
  updated_at: string;
  findings: Finding[];
}

export interface TraceEvent {
  ts: string;
  review_id: string;
  event_type: string;
  agent_type: string | null;
  duration_ms: number | null;
  cost_usd: number | null;
  payload: Record<string, unknown>;
}

export interface HITLItem {
  id: number;
  review_id: string;
  status: string;
  reason: string | null;
  created_at: string;
}

export interface DailyEconomics {
  total_cost_usd: number;
  event_count: number;
}

export interface AgentEconomics {
  total_cost: number;
  total_tokens_in: number;
  total_tokens_out: number;
  event_count: number;
}
