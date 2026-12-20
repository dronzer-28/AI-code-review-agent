"use client";

import { useEffect, useState } from "react";
import { fetchDailyEconomics, fetchAgentEconomics } from "@/lib/api";
import type { DailyEconomics, AgentEconomics } from "@/lib/types";

const AGENTS = ["security", "quality", "tests", "performance"] as const;
type AgentName = (typeof AGENTS)[number];

interface AgentRow {
  agent: AgentName;
  data: AgentEconomics | null;
  error: boolean;
}

export default function EconomicsPage() {
  const [daily, setDaily] = useState<DailyEconomics | null>(null);
  const [agentRows, setAgentRows] = useState<AgentRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const dailyData = await fetchDailyEconomics();
        setDaily(dailyData);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load economics");
      }

      const rows = await Promise.all(
        AGENTS.map(async (agent) => {
          try {
            const data = await fetchAgentEconomics(agent);
            return { agent, data, error: false } as AgentRow;
          } catch {
            return { agent, data: null, error: true } as AgentRow;
          }
        })
      );
      setAgentRows(rows);
      setLoading(false);
    }
    load();
  }, []);

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Cost & Economics</h1>
        <p className="text-sm text-gray-500 mt-1">
          Token usage and spending breakdown
        </p>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* Daily spend card */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6">
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-3">
          Today&apos;s Spend
        </h2>
        {loading ? (
          <div className="text-gray-400 text-sm animate-pulse">Loading...</div>
        ) : daily ? (
          <div className="flex items-end gap-6">
            <div>
              <p className="text-4xl font-bold text-gray-900">
                ${daily.total_cost_usd.toFixed(4)}
              </p>
              <p className="text-sm text-gray-500 mt-1">
                {daily.event_count} LLM events
              </p>
            </div>
          </div>
        ) : (
          <p className="text-sm text-gray-400 italic">No data available.</p>
        )}
      </div>

      {/* Per-agent breakdown table */}
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm">
        <div className="px-5 py-4 border-b border-gray-100">
          <h2 className="font-semibold text-gray-800">Per-Agent Breakdown</h2>
        </div>
        {loading ? (
          <div className="px-5 py-6 text-gray-400 text-sm animate-pulse">
            Loading agents...
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-gray-400 uppercase tracking-wide border-b border-gray-100">
                  <th className="px-5 py-3 font-medium">Agent</th>
                  <th className="px-5 py-3 font-medium">Cost</th>
                  <th className="px-5 py-3 font-medium">Tokens In</th>
                  <th className="px-5 py-3 font-medium">Tokens Out</th>
                  <th className="px-5 py-3 font-medium">Events</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {agentRows.map(({ agent, data, error: rowError }) => (
                  <tr key={agent} className="hover:bg-gray-50 transition-colors">
                    <td className="px-5 py-3">
                      <span className="text-xs font-semibold text-purple-700 bg-purple-50 px-2 py-0.5 rounded capitalize">
                        {agent}
                      </span>
                    </td>
                    {rowError || !data ? (
                      <td
                        colSpan={4}
                        className="px-5 py-3 text-xs text-gray-400 italic"
                      >
                        {rowError ? "Failed to load" : "No data"}
                      </td>
                    ) : (
                      <>
                        <td className="px-5 py-3 text-gray-700 font-medium">
                          ${data.total_cost.toFixed(5)}
                        </td>
                        <td className="px-5 py-3 text-gray-600">
                          {data.total_tokens_in.toLocaleString()}
                        </td>
                        <td className="px-5 py-3 text-gray-600">
                          {data.total_tokens_out.toLocaleString()}
                        </td>
                        <td className="px-5 py-3 text-gray-500">
                          {data.event_count}
                        </td>
                      </>
                    )}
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
