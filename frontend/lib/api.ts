import type {
  ReviewSummary,
  ReviewDetail,
  TraceEvent,
  HITLItem,
  DailyEconomics,
  AgentEconomics,
} from "./types";

const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    throw new Error(`API error ${res.status}: ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchReviews(repo?: string): Promise<ReviewSummary[]> {
  const params = repo ? `?repo=${encodeURIComponent(repo)}` : "";
  return apiFetch<ReviewSummary[]>(`/reviews${params}`);
}

export async function fetchReview(reviewId: string): Promise<ReviewDetail> {
  return apiFetch<ReviewDetail>(`/reviews/${reviewId}`);
}

export async function fetchTrace(reviewId: string): Promise<TraceEvent[]> {
  return apiFetch<TraceEvent[]>(`/reviews/${reviewId}/trace`);
}

export async function fetchHITLQueue(): Promise<HITLItem[]> {
  return apiFetch<HITLItem[]>("/hitl/queue");
}

export async function approveHITL(id: number): Promise<void> {
  await apiFetch<unknown>(`/hitl/queue/${id}/approve`, { method: "POST" });
}

export async function rejectHITL(id: number): Promise<void> {
  await apiFetch<unknown>(`/hitl/queue/${id}/reject`, { method: "POST" });
}

export async function fetchDailyEconomics(): Promise<DailyEconomics> {
  return apiFetch<DailyEconomics>("/economics/daily");
}

export async function fetchAgentEconomics(
  agent: string
): Promise<AgentEconomics> {
  return apiFetch<AgentEconomics>(`/economics/agent/${agent}`);
}
