"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { fetchReviews, fetchHITLQueue, fetchDailyEconomics } from "@/lib/api";
import type { ReviewSummary, HITLItem, DailyEconomics } from "@/lib/types";

const STATUS_BADGE: Record<string, string> = {
  completed: "bg-green-100 text-green-700",
  pending: "bg-yellow-100 text-yellow-700",
  in_progress: "bg-blue-100 text-blue-700",
  failed: "bg-red-100 text-red-700",
};

function statusBadge(status: string) {
  return (
    STATUS_BADGE[status.toLowerCase()] ?? "bg-gray-100 text-gray-600"
  );
}

interface StatCardProps {
  label: string;
  value: string | number;
  sub?: string;
}

function StatCard({ label, value, sub }: StatCardProps) {
  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-5 flex flex-col gap-1">
      <p className="text-sm text-gray-500 font-medium">{label}</p>
      <p className="text-3xl font-bold text-gray-900">{value}</p>
      {sub && <p className="text-xs text-gray-400">{sub}</p>}
    </div>
  );
}

export default function DashboardPage() {
  const [reviews, setReviews] = useState<ReviewSummary[]>([]);
  const [hitlItems, setHitlItems] = useState<HITLItem[]>([]);
  const [economics, setEconomics] = useState<DailyEconomics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const [rev, hitl, econ] = await Promise.all([
          fetchReviews(),
          fetchHITLQueue(),
          fetchDailyEconomics(),
        ]);
        setReviews(rev);
        setHitlItems(hitl);
        setEconomics(econ);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load data");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const pendingHITL = hitlItems.filter((h) => h.status === "pending").length;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-400 text-sm animate-pulse">Loading dashboard...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
        Error: {error}
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-6xl">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-sm text-gray-500 mt-1">AI PR Review Agent — overview</p>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          label="Total Reviews"
          value={reviews.length}
          sub="All time"
        />
        <StatCard
          label="Pending HITL"
          value={pendingHITL}
          sub="Awaiting human review"
        />
        <StatCard
          label="Daily Cost"
          value={economics ? `$${economics.total_cost_usd.toFixed(4)}` : "—"}
          sub={economics ? `${economics.event_count} events today` : undefined}
        />
      </div>

      {/* Recent reviews table */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200">
        <div className="px-5 py-4 border-b border-gray-100">
          <h2 className="font-semibold text-gray-800">Recent Reviews</h2>
        </div>
        {reviews.length === 0 ? (
          <p className="text-sm text-gray-400 px-5 py-6 italic">No reviews yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-gray-400 uppercase tracking-wide border-b border-gray-100">
                  <th className="px-5 py-3 font-medium">PR #</th>
                  <th className="px-5 py-3 font-medium">Repo</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium">Findings</th>
                  <th className="px-5 py-3 font-medium">Confidence</th>
                  <th className="px-5 py-3 font-medium">Cost</th>
                  <th className="px-5 py-3 font-medium">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {reviews.map((r) => (
                  <tr
                    key={r.review_id}
                    className="hover:bg-gray-50 transition-colors"
                  >
                    <td className="px-5 py-3">
                      <Link
                        href={`/reviews/${r.review_id}`}
                        className="font-medium text-indigo-600 hover:text-indigo-800 hover:underline"
                      >
                        #{r.pr_number}
                      </Link>
                    </td>
                    <td className="px-5 py-3 text-gray-600 font-mono text-xs">
                      {r.repo}
                    </td>
                    <td className="px-5 py-3">
                      <span
                        className={`text-xs px-2 py-0.5 rounded font-medium ${statusBadge(r.status)}`}
                      >
                        {r.status}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-gray-700">{r.total_findings}</td>
                    <td className="px-5 py-3 text-gray-700">
                      {Math.round(r.overall_confidence * 100)}%
                    </td>
                    <td className="px-5 py-3 text-gray-700">
                      ${r.cost_usd.toFixed(4)}
                    </td>
                    <td className="px-5 py-3 text-gray-400 text-xs">
                      {new Date(r.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
