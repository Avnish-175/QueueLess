import { useState } from "react";

const ACTION_LABELS = {
  call_next_token: "Call Next Token",
  start_token_service: "Start Token Service",
  complete_token_service: "Complete Token Service",
  skip_token: "Skip Token",
  recall_token: "Recall Token",
};

const STATUS_STYLES = {
  pending: "bg-amber-100 text-amber-800 border-amber-200",
  approved: "bg-blue-100 text-blue-800 border-blue-200",
  executed: "bg-emerald-100 text-emerald-800 border-emerald-200",
  rejected: "bg-slate-100 text-slate-700 border-slate-200",
  expired: "bg-rose-100 text-rose-800 border-rose-200",
  failed: "bg-rose-100 text-rose-800 border-rose-200",
};

export default function ApprovalCard({ approval, onResolve }) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [executionResult, setExecutionResult] = useState(
    approval.execution_result || null
  );

  const approvalId = approval.id || approval.approval_id;
  const label = ACTION_LABELS[approval.tool_name] || approval.tool_name;
  const isExpired =
    approval.expires_at && new Date(approval.expires_at).getTime() <= Date.now();
  const canResolve = approval.status === "pending" && !isExpired;
  const statusStyle =
    STATUS_STYLES[approval.status] || "bg-slate-100 text-slate-700 border-slate-200";

  async function handleAction(approve) {
    if (!canResolve || submitting) return;
    setSubmitting(true);
    setError("");
    try {
      const res = await onResolve(approvalId, approve);
      if (res?.execution_result) {
        setExecutionResult(res.execution_result);
      }
    } catch (err) {
      setError(err.message || "Failed to resolve approval.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3.5 shadow-sm space-y-2.5 text-sm">
      <div className="flex items-center justify-between gap-2">
        <span className="font-semibold text-slate-900">{label}</span>
        <span
          className={`px-2 py-0.5 text-xs font-medium rounded-full border capitalize ${statusStyle}`}
        >
          {isExpired && approval.status === "pending" ? "expired" : approval.status}
        </span>
      </div>

      {approval.arguments && Object.keys(approval.arguments).length > 0 && (
        <div className="text-xs text-slate-600 bg-slate-50 rounded p-2 space-y-1">
          {approval.arguments.counter_id && (
            <div>Counter ID: {approval.arguments.counter_id}</div>
          )}
          {approval.arguments.token_id && (
            <div>Token ID: {approval.arguments.token_id}</div>
          )}
          {approval.arguments.organization_id && (
            <div>Organization ID: {approval.arguments.organization_id}</div>
          )}
        </div>
      )}

      {approval.expires_at && (
        <div className="text-xs text-slate-500">
          Expires: {new Date(approval.expires_at).toLocaleTimeString()}
        </div>
      )}

      {executionResult && (
        <div className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded p-2">
          Executed: Token {executionResult.token_code} is now{" "}
          <span className="font-medium">{executionResult.status}</span>.
        </div>
      )}

      {error && (
        <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded p-2">
          {error}
        </div>
      )}

      {canResolve && (
        <div className="flex items-center gap-2 pt-1">
          <button
            type="button"
            disabled={submitting}
            onClick={() => handleAction(true)}
            className="px-3 py-1.5 rounded-md bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700 disabled:opacity-50"
          >
            {submitting ? "Processing..." : "Approve"}
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={() => handleAction(false)}
            className="px-3 py-1.5 rounded-md bg-slate-200 text-slate-800 text-xs font-medium hover:bg-slate-300 disabled:opacity-50"
          >
            Reject
          </button>
        </div>
      )}
    </div>
  );
}
