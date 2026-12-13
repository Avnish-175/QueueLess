import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  cancelToken,
  fetchMyActiveTokens,
  fetchOrganizationServices,
  fetchOrganizations,
  joinQueue,
} from "../api/index.js";
import ConfirmationModal from "../components/common/ConfirmationModal.jsx";
import EmptyState from "../components/common/EmptyState.jsx";
import ErrorState from "../components/common/ErrorState.jsx";
import LoadingState from "../components/common/LoadingState.jsx";
import StatusBadge from "../components/common/StatusBadge.jsx";
import { useAuth } from "../context/index.js";

export default function CustomerDashboardPage() {
  const { accessToken } = useAuth();
  const navigate = useNavigate();

  const [organizations, setOrganizations] = useState([]);
  const [selectedOrgId, setSelectedOrgId] = useState("");
  const [services, setServices] = useState([]);
  const [myTokens, setMyTokens] = useState([]);
  const [loading, setLoading] = useState(true);
  const [joiningServiceId, setJoiningServiceId] = useState(null);
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [orgs, tokensRes] = await Promise.all([
        fetchOrganizations(),
        fetchMyActiveTokens(accessToken),
      ]);
      setOrganizations(orgs || []);
      setMyTokens(tokensRes?.tokens || []);
      if (orgs?.length > 0 && !selectedOrgId) {
        setSelectedOrgId(orgs[0].id);
      }
    } catch (err) {
      setError(err.message || "Failed to load organizations and tokens.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, selectedOrgId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (!selectedOrgId) return;
    fetchOrganizationServices(selectedOrgId)
      .then((data) => setServices(data || []))
      .catch((err) => setError(err.message || "Failed to load services."));
  }, [selectedOrgId]);

  async function handleJoin(serviceId) {
    setJoiningServiceId(serviceId);
    setError("");
    try {
      const token = await joinQueue(selectedOrgId, serviceId, accessToken);
      navigate(`/customer/tokens/${token.id}`);
    } catch (err) {
      setError(err.message || "Unable to join queue.");
    } finally {
      setJoiningServiceId(null);
    }
  }

  async function handleConfirmCancel() {
    if (!cancelTarget) return;
    setCancelling(true);
    setError("");
    try {
      await cancelToken(cancelTarget.id, accessToken);
      setCancelTarget(null);
      const tokensRes = await fetchMyActiveTokens(accessToken);
      setMyTokens(tokensRes?.tokens || []);
    } catch (err) {
      setError(err.message || "Unable to cancel token.");
    } finally {
      setCancelling(false);
    }
  }

  if (loading) {
    return <LoadingState message="Loading customer portal..." />;
  }

  return (
    <div className="space-y-8">
      <div className="space-y-1">
        <h1 className="text-2xl font-bold text-slate-900">Customer Portal</h1>
        <p className="text-sm text-slate-500">
          Join a digital queue or track your active tokens in real time.
        </p>
      </div>

      <ErrorState message={error} onRetry={loadData} />

      <section className="space-y-3">
        <h2 className="text-lg font-semibold text-slate-900">Your Active Tokens</h2>
        {myTokens.length === 0 ? (
          <EmptyState
            title="No active tokens"
            description="Select an organization and service below to join a queue."
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {myTokens.map((t) => (
              <div
                key={t.id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col justify-between gap-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-2xl font-bold text-slate-900">
                      {t.token_code}
                    </div>
                    <div className="text-sm text-slate-600">{t.service_name}</div>
                  </div>
                  <StatusBadge status={t.status} />
                </div>

                <div className="text-xs text-slate-500 space-y-1">
                  {t.position !== null && t.position !== undefined && (
                    <div>Current Position: #{t.position}</div>
                  )}
                  <div>Joined: {new Date(t.joined_at).toLocaleTimeString()}</div>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <Link
                    to={`/customer/tokens/${t.id}`}
                    className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
                  >
                    Live Tracker
                  </Link>
                  {t.status === "waiting" && (
                    <button
                      type="button"
                      onClick={() => setCancelTarget(t)}
                      className="px-3 py-1.5 rounded-lg border border-rose-200 text-rose-700 text-xs font-medium hover:bg-rose-50"
                    >
                      Cancel Token
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <h2 className="text-lg font-semibold text-slate-900">Join a Queue</h2>
          {organizations.length > 0 && (
            <select
              value={selectedOrgId}
              onChange={(e) => setSelectedOrgId(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
            >
              {organizations.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name}
                </option>
              ))}
            </select>
          )}
        </div>

        {services.length === 0 ? (
          <EmptyState
            title="No services available"
            description="This organization has no active services."
          />
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {services.map((svc) => (
              <div
                key={svc.id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold text-slate-900">{svc.name}</h3>
                    <span className="text-xs font-mono bg-slate-100 px-2 py-0.5 rounded text-slate-600">
                      {svc.code_prefix}
                    </span>
                  </div>
                  {svc.description && (
                    <p className="text-xs text-slate-500">{svc.description}</p>
                  )}
                  <p className="text-xs text-slate-500">
                    Est. service time: ~{svc.estimated_service_minutes} min
                  </p>
                </div>

                <button
                  type="button"
                  disabled={joiningServiceId === svc.id}
                  onClick={() => handleJoin(svc.id)}
                  className="w-full rounded-lg bg-slate-900 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {joiningServiceId === svc.id ? "Joining..." : "Join Queue"}
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      <ConfirmationModal
        open={Boolean(cancelTarget)}
        title="Cancel Queue Token"
        message={`Are you sure you want to cancel token ${cancelTarget?.token_code}?`}
        confirmLabel="Cancel Token"
        busy={cancelling}
        onConfirm={handleConfirmCancel}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
}
