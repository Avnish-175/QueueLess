import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  cancelToken,
  createQueueSocket,
  fetchTokenDetails,
  fetchTokenPrediction,
} from "../api/index.js";
import ConfirmationModal from "../components/common/ConfirmationModal.jsx";
import ErrorState from "../components/common/ErrorState.jsx";
import LoadingState from "../components/common/LoadingState.jsx";
import StatusBadge from "../components/common/StatusBadge.jsx";
import { useAuth } from "../context/index.js";

export default function TokenDetailPage() {
  const { tokenId } = useParams();
  const { accessToken, getToken } = useAuth();

  const [token, setToken] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [wsStatus, setWsStatus] = useState("disconnected");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  const loadTokenAndPrediction = useCallback(async () => {
    setError("");
    try {
      const details = await fetchTokenDetails(tokenId, accessToken);
      setToken(details);
      if (["waiting", "called", "serving"].includes(details.status)) {
        fetchTokenPrediction(tokenId, accessToken)
          .then((pred) => setPrediction(pred))
          .catch(() => setPrediction(null));
      } else {
        setPrediction(null);
      }
    } catch (err) {
      setError(err.message || "Failed to load token details.");
    } finally {
      setLoading(false);
    }
  }, [tokenId, accessToken]);

  useEffect(() => {
    loadTokenAndPrediction();
  }, [loadTokenAndPrediction]);

  useEffect(() => {
    if (!tokenId || !accessToken) return;
    const client = createQueueSocket({
      path: `/tokens/${tokenId}`,
      getToken,
      onStatusChange: setWsStatus,
      onEvent: () => {
        loadTokenAndPrediction();
      },
    });
    client.connect();
    return () => client.disconnect();
  }, [tokenId, accessToken, getToken, loadTokenAndPrediction]);

  async function handleCancel() {
    setCancelling(true);
    setError("");
    try {
      await cancelToken(tokenId, accessToken);
      setConfirmOpen(false);
      await loadTokenAndPrediction();
    } catch (err) {
      setError(err.message || "Unable to cancel token.");
    } finally {
      setCancelling(false);
    }
  }

  if (loading) {
    return <LoadingState message="Loading live token tracker..." />;
  }

  if (!token) {
    return (
      <div className="space-y-4">
        <ErrorState message={error || "Token not found."} />
        <Link to="/customer" className="text-sm text-slate-700 underline">
          Back to Customer Portal
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <Link to="/customer" className="text-sm text-slate-600 hover:text-slate-900">
          &larr; Back to Portal
        </Link>
        <span className="text-xs text-slate-500 capitalize">
          Live updates: {wsStatus}
        </span>
      </div>

      <ErrorState message={error} onRetry={loadTokenAndPrediction} />

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-slate-500">
              {token.service_name}
            </p>
            <h1 className="text-4xl font-bold text-slate-900 mt-1">
              {token.token_code}
            </h1>
          </div>
          <StatusBadge status={token.status} />
        </div>

        <div className="grid grid-cols-2 gap-4 pt-2 border-t border-slate-100 text-sm">
          <div>
            <p className="text-xs text-slate-500">Queue Position</p>
            <p className="font-semibold text-slate-900">
              {token.position !== null && token.position !== undefined
                ? `#${token.position}`
                : "—"}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Estimated Wait</p>
            <p className="font-semibold text-slate-900">
              {prediction
                ? `${prediction.estimated_wait_minutes} min`
                : "—"}
            </p>
          </div>
        </div>

        {prediction && (
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs text-slate-600 space-y-1">
            <div>
              Expected service start:{" "}
              {new Date(prediction.expected_service_start_at).toLocaleTimeString()}
            </div>
            <div>
              Range: {prediction.uncertainty_range_minutes?.[0]}–
              {prediction.uncertainty_range_minutes?.[1]} min ({prediction.source})
            </div>
            {prediction.uncertainty_note && (
              <div className="text-slate-500">{prediction.uncertainty_note}</div>
            )}
          </div>
        )}

        {token.status === "waiting" && (
          <button
            type="button"
            onClick={() => setConfirmOpen(true)}
            className="w-full rounded-lg border border-rose-200 bg-rose-50 py-2.5 text-sm font-medium text-rose-700 hover:bg-rose-100"
          >
            Cancel Token
          </button>
        )}
      </div>

      <ConfirmationModal
        open={confirmOpen}
        title="Cancel Queue Token"
        message={`Are you sure you want to cancel token ${token.token_code}?`}
        confirmLabel="Cancel Token"
        busy={cancelling}
        onConfirm={handleCancel}
        onCancel={() => setConfirmOpen(false)}
      />
    </div>
  );
}
