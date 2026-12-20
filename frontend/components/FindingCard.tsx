"use client";

import type { Finding } from "@/lib/types";

const SEVERITY_STYLES: Record<string, string> = {
  critical: "bg-red-100 text-red-800 border-red-300",
  error: "bg-red-100 text-red-800 border-red-300",
  warning: "bg-yellow-100 text-yellow-800 border-yellow-300",
  suggestion: "bg-blue-100 text-blue-800 border-blue-300",
  info: "bg-blue-100 text-blue-800 border-blue-300",
};

const SEVERITY_BORDER: Record<string, string> = {
  critical: "border-l-red-500",
  error: "border-l-red-500",
  warning: "border-l-yellow-400",
  suggestion: "border-l-blue-400",
  info: "border-l-blue-400",
};

function severityStyle(severity: string) {
  const key = severity.toLowerCase();
  return SEVERITY_STYLES[key] ?? "bg-gray-100 text-gray-700 border-gray-300";
}

function borderStyle(severity: string) {
  const key = severity.toLowerCase();
  return SEVERITY_BORDER[key] ?? "border-l-gray-400";
}

interface Props {
  finding: Finding;
}

export default function FindingCard({ finding }: Props) {
  const lineLabel =
    finding.line_end && finding.line_end !== finding.line_start
      ? `${finding.line_start}–${finding.line_end}`
      : `${finding.line_start}`;

  const confidencePct = Math.round(finding.confidence * 100);

  return (
    <div
      className={`border-l-4 ${borderStyle(finding.severity)} bg-white rounded-r-lg shadow-sm p-4 space-y-3`}
    >
      {/* Header row */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-2 flex-wrap">
          <span
            className={`text-xs font-semibold px-2 py-0.5 rounded border ${severityStyle(finding.severity)} uppercase tracking-wide`}
          >
            {finding.severity}
          </span>
          <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">
            {finding.category}
          </span>
          <span className="text-xs bg-purple-50 text-purple-700 px-2 py-0.5 rounded">
            {finding.agent_type}
          </span>
        </div>
        <span className="text-xs text-gray-500 whitespace-nowrap font-mono">
          {finding.file_path}:{lineLabel}
        </span>
      </div>

      {/* Summary */}
      <p className="text-sm font-medium text-gray-800">{finding.summary}</p>

      {/* Suggestion */}
      {finding.suggestion && (
        <div className="bg-gray-50 rounded p-3 text-sm text-gray-700 border border-gray-200">
          <span className="font-semibold text-gray-500 block mb-1 text-xs uppercase tracking-wide">
            Suggestion
          </span>
          {finding.suggestion}
        </div>
      )}

      {/* Rationale */}
      {finding.rationale && (
        <p className="text-xs text-gray-500 italic">{finding.rationale}</p>
      )}

      {/* Footer: confidence + agreed_by */}
      <div className="flex items-center gap-4 flex-wrap">
        <div className="flex items-center gap-2 flex-1 min-w-[160px]">
          <span className="text-xs text-gray-500 whitespace-nowrap">
            Confidence {confidencePct}%
          </span>
          <div className="flex-1 bg-gray-200 rounded-full h-1.5">
            <div
              className="h-1.5 rounded-full bg-indigo-500"
              style={{ width: `${confidencePct}%` }}
            />
          </div>
        </div>

        {finding.agreed_by.length > 0 && (
          <div className="flex items-center gap-1 flex-wrap">
            <span className="text-xs text-gray-400">Agreed by:</span>
            {finding.agreed_by.map((agent) => (
              <span
                key={agent}
                className="text-xs bg-green-50 text-green-700 border border-green-200 px-1.5 py-0.5 rounded"
              >
                {agent}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
