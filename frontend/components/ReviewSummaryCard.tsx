"use client";

import Link from "next/link";
import type { ReviewSummary } from "@/lib/types";

const STATUS_STYLES: Record<string, string> = {
  completed: "bg-green-100 text-green-700",
  pending: "bg-yellow-100 text-yellow-700",
  in_progress: "bg-blue-100 text-blue-700",
  failed: "bg-red-100 text-red-700",
};

function statusStyle(status: string) {
  return STATUS_STYLES[status.toLowerCase()] ?? "bg-gray-100 text-gray-600";
}

interface Props {
  review: ReviewSummary;
}

export default function ReviewSummaryCard({ review }: Props) {
  const confidencePct = Math.round(review.overall_confidence * 100);

  return (
    <Link href={`/reviews/${review.review_id}`}>
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-4 hover:shadow-md hover:border-indigo-300 transition-all cursor-pointer space-y-3">
        {/* Top: PR# and repo */}
        <div className="flex items-center justify-between">
          <div>
            <span className="text-sm font-bold text-gray-800">
              PR #{review.pr_number}
            </span>
            <span className="ml-2 text-xs text-gray-400">{review.repo}</span>
          </div>
          <span
            className={`text-xs font-medium px-2 py-0.5 rounded ${statusStyle(review.status)}`}
          >
            {review.status}
          </span>
        </div>

        {/* Stats row */}
        <div className="grid grid-cols-3 gap-2 text-center">
          <div>
            <p className="text-lg font-bold text-gray-800">
              {review.total_findings}
            </p>
            <p className="text-xs text-gray-400">Findings</p>
          </div>
          <div>
            <p className="text-lg font-bold text-gray-800">{confidencePct}%</p>
            <p className="text-xs text-gray-400">Confidence</p>
          </div>
          <div>
            <p className="text-lg font-bold text-gray-800">
              ${review.cost_usd.toFixed(4)}
            </p>
            <p className="text-xs text-gray-400">Cost</p>
          </div>
        </div>

        {/* Date */}
        <p className="text-xs text-gray-400 text-right">
          {new Date(review.created_at).toLocaleString()}
        </p>
      </div>
    </Link>
  );
}
