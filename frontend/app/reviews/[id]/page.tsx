"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { fetchReview, fetchTrace } from "@/lib/api";
import type { ReviewDetail, TraceEvent } from "@/lib/types";
import FindingCard from "@/components/FindingCard";
import TraceViewer from "@/components/TraceViewer";

const STATUS_BADGE: Record<string, string> = {
  completed: "bg-green-100 text-green-700",
  pending: "bg-yellow-100 text-yellow-700",
  in_progress: "bg-blue-100 text-blue-700",
  failed: "bg-red-100 text-red-700",
};

function statusBadge(status: string) {
  return STATUS_BADGE[status.toLowerCase()] ?? "bg-gray-100 text-gray-600";
}

export default function ReviewDetailPage() {
  const params = useParams<{ id: string }>();
  const reviewId = params?.id ?? "";

  const [review, setReview] = useState<ReviewDetail | null>(null);
  const [trace, setTrace] = useState<TraceEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!reviewId) return;
    async function load() {
      try {
        const [rev, tr] = await Promise.all([
          fetchReview(reviewId),
          fetchTrace(reviewId),
        ]);
        setReview(rev);
        setTrace(tr);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load review");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [reviewId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-400 text-sm animate-pulse">Loading review...</div>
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

  if (!review) return null;

  const confidencePct = Math.round(review.overall_confidence * 100);

  return (
    <div className="space-y-8 max-w-4xl">
      {/* Review header */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 space-y-4">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <h1 className="text-xl font-bold text-gray-900">
              PR #{review.pr_number}
              <span className="ml-3 text-base font-normal text-gray-500">
                {review.repo}
              </span>
            </h1>
            <p className="text-xs font-mono text-gray-400 mt-1">
              {review.review_id}
            </p>
          </div>
          <span
            className={`text-sm font-medium px-3 py-1 rounded-full ${statusBadge(review.status)}`}
          >
            {review.status}
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
          <div>
            <p className="text-xs text-gray-400 mb-0.5">Confidence</p>
            <div className="flex items-center gap-2">
              <span className="font-semibold text-gray-800">{confidencePct}%</span>
              <div className="flex-1 bg-gray-200 rounded-full h-1.5">
                <div
                  className="h-1.5 rounded-full bg-indigo-500"
                  style={{ width: `${confidencePct}%` }}
                />
              </div>
            </div>
          </div>
          <div>
            <p className="text-xs text-gray-400 mb-0.5">Cost</p>
            <p className="font-semibold text-gray-800">${review.cost_usd.toFixed(5)}</p>
          </div>
          <div>
            <p className="text-xs text-gray-400 mb-0.5">Duration</p>
            <p className="font-semibold text-gray-800">
              {review.duration_seconds.toFixed(1)}s
            </p>
          </div>
          <div>
            <p className="text-xs text-gray-400 mb-0.5">Findings</p>
            <p className="font-semibold text-gray-800">{review.total_findings}</p>
          </div>
        </div>

        <div className="text-xs text-gray-400 font-mono">
          commit: {review.commit_sha}
        </div>
      </div>

      {/* Findings */}
      <div className="space-y-3">
        <h2 className="text-base font-semibold text-gray-800">
          Findings ({review.findings.length})
        </h2>
        {review.findings.length === 0 ? (
          <p className="text-sm text-gray-400 italic">No findings for this review.</p>
        ) : (
          <div className="space-y-3">
            {review.findings.map((finding) => (
              <FindingCard key={finding.id} finding={finding} />
            ))}
          </div>
        )}
      </div>

      {/* Trace timeline */}
      <div className="space-y-3">
        <h2 className="text-base font-semibold text-gray-800">
          Trace Timeline ({trace.length} events)
        </h2>
        <TraceViewer events={trace} />
      </div>
    </div>
  );
}
