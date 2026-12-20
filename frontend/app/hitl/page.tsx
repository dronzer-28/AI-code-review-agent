"use client";

import { useEffect, useState, useCallback } from "react";
import { fetchHITLQueue, approveHITL, rejectHITL } from "@/lib/api";
import type { HITLItem } from "@/lib/types";

export default function HITLPage() {
  const [items, setItems] = useState<HITLItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionPending, setActionPending] = useState<number | null>(null);

  const loadQueue = useCallback(async () => {
    try {
      const data = await fetchHITLQueue();
      setItems(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load queue");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  async function handleApprove(id: number) {
    setActionPending(id);
    try {
      await approveHITL(id);
      await loadQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approve failed");
    } finally {
      setActionPending(null);
    }
  }

  async function handleReject(id: number) {
    setActionPending(id);
    try {
      await rejectHITL(id);
      await loadQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reject failed");
    } finally {
      setActionPending(null);
    }
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">HITL Review Queue</h1>
        <p className="text-sm text-gray-500 mt-1">
          Human-in-the-loop items requiring manual approval
        </p>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-40">
          <div className="text-gray-400 text-sm animate-pulse">Loading queue...</div>
        </div>
      ) : items.length === 0 ? (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-8 text-center">
          <p className="text-gray-400 text-sm italic">
            No items in the queue. All caught up!
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.id}
              className="bg-white rounded-xl border border-gray-200 shadow-sm p-5 space-y-3"
            >
              <div className="flex items-start justify-between gap-4 flex-wrap">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-gray-400">#{item.id}</span>
                    <span
                      className={`text-xs px-2 py-0.5 rounded font-medium ${
                        item.status === "pending"
                          ? "bg-yellow-100 text-yellow-700"
                          : item.status === "approved"
                          ? "bg-green-100 text-green-700"
                          : "bg-red-100 text-red-700"
                      }`}
                    >
                      {item.status}
                    </span>
                  </div>
                  <p className="text-sm font-medium text-gray-800">
                    Review:{" "}
                    <span className="font-mono text-indigo-600">{item.review_id}</span>
                  </p>
                  {item.reason && (
                    <p className="text-sm text-gray-600">{item.reason}</p>
                  )}
                  <p className="text-xs text-gray-400">
                    {new Date(item.created_at).toLocaleString()}
                  </p>
                </div>

                {item.status === "pending" && (
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      disabled={actionPending === item.id}
                      onClick={() => handleApprove(item.id)}
                      className="px-4 py-2 text-sm font-medium bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                    >
                      {actionPending === item.id ? "..." : "Approve"}
                    </button>
                    <button
                      disabled={actionPending === item.id}
                      onClick={() => handleReject(item.id)}
                      className="px-4 py-2 text-sm font-medium bg-red-600 text-white rounded-lg hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                    >
                      {actionPending === item.id ? "..." : "Reject"}
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
