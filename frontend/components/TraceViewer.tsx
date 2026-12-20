"use client";

import type { TraceEvent } from "@/lib/types";

function formatTs(ts: string): string {
  try {
    return new Date(ts).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch {
    return ts;
  }
}

const EVENT_DOT: Record<string, string> = {
  llm_call: "bg-indigo-500",
  tool_call: "bg-purple-500",
  agent_start: "bg-green-500",
  agent_end: "bg-green-700",
  error: "bg-red-500",
};

function dotColor(eventType: string): string {
  return EVENT_DOT[eventType] ?? "bg-gray-400";
}

interface Props {
  events: TraceEvent[];
}

export default function TraceViewer({ events }: Props) {
  if (events.length === 0) {
    return (
      <p className="text-sm text-gray-500 italic">No trace events available.</p>
    );
  }

  return (
    <ol className="relative border-l border-gray-200 space-y-6 ml-3">
      {events.map((evt, idx) => (
        <li key={idx} className="ml-6">
          {/* Timeline dot */}
          <span
            className={`absolute -left-2 flex h-4 w-4 items-center justify-center rounded-full ring-4 ring-white ${dotColor(evt.event_type)}`}
          />

          <div className="bg-white rounded-lg shadow-sm border border-gray-100 p-3 space-y-1">
            {/* Top row */}
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-2">
                <span className="text-xs font-mono text-gray-400">
                  {formatTs(evt.ts)}
                </span>
                <span className="text-xs font-semibold text-gray-700 bg-gray-100 px-2 py-0.5 rounded">
                  {evt.event_type}
                </span>
                {evt.agent_type && (
                  <span className="text-xs text-purple-600 bg-purple-50 px-2 py-0.5 rounded">
                    {evt.agent_type}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3 text-xs text-gray-400">
                {evt.duration_ms !== null && (
                  <span>{evt.duration_ms.toFixed(0)} ms</span>
                )}
                {evt.cost_usd !== null && (
                  <span className="text-green-600">
                    ${evt.cost_usd.toFixed(5)}
                  </span>
                )}
              </div>
            </div>

            {/* Payload preview */}
            {Object.keys(evt.payload).length > 0 && (
              <details className="group">
                <summary className="cursor-pointer text-xs text-gray-400 group-open:text-gray-600 select-none">
                  payload
                </summary>
                <pre className="mt-1 text-xs bg-gray-50 rounded p-2 overflow-x-auto text-gray-600 max-h-40">
                  {JSON.stringify(evt.payload, null, 2)}
                </pre>
              </details>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}
