import { useCallback, useEffect, useRef, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  addOrganizationStaff,
  assignCounterStaff,
  createOrganizationCounter,
  createOrganizationService,
  deactivateOrganizationStaff,
  fetchAnalyticsSummary,
  fetchHistoricalAnalytics,
  fetchOrganizationCounters,
  fetchOrganizationServices,
  fetchOrganizationStaff,
  reactivateOrganizationStaff,
  retrainOrgModel,
} from "../api/index.js";
import ConfirmationModal from "../components/common/ConfirmationModal.jsx";
import EmptyState from "../components/common/EmptyState.jsx";
import ErrorState from "../components/common/ErrorState.jsx";
import LoadingState from "../components/common/LoadingState.jsx";
import StatusBadge from "../components/common/StatusBadge.jsx";
import { useAuth } from "../context/index.js";

export default function AdminDashboardPage() {
  const { accessToken, adminMemberships } = useAuth();
  const [selectedOrgId, setSelectedOrgId] = useState(
    () => adminMemberships[0]?.organization_id || ""
  );
  const [services, setServices] = useState([]);
  const [counters, setCounters] = useState([]);
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retrainResult, setRetrainResult] = useState(null);
  const [retraining, setRetraining] = useState(false);
  const [analyticsDays, setAnalyticsDays] = useState(7);
  const [analyticsSummary, setAnalyticsSummary] = useState(null);
  const [historicalData, setHistoricalData] = useState([]);
  const [analyticsError, setAnalyticsError] = useState("");
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const dataRequestId = useRef(0);
  const analyticsRequestId = useRef(0);

  const [svcForm, setSvcForm] = useState({
    name: "",
    code_prefix: "",
    estimated_service_minutes: 10,
  });
  const [cntForm, setCntForm] = useState({
    name: "",
    primary_service_id: "",
  });
  const [staffEmail, setStaffEmail] = useState("");
  const [addingStaff, setAddingStaff] = useState(false);
  const [deactivateTarget, setDeactivateTarget] = useState(null);
  const [staffActionBusy, setStaffActionBusy] = useState(false);

  const loadData = useCallback(async () => {
    if (!selectedOrgId) {
      setLoading(false);
      return;
    }
    const requestId = ++dataRequestId.current;
    setLoading(true);
    setError("");
    try {
      const [svcs, cnts, staffList] = await Promise.all([
        fetchOrganizationServices(selectedOrgId),
        fetchOrganizationCounters(selectedOrgId, accessToken),
        fetchOrganizationStaff(selectedOrgId, accessToken),
      ]);
      if (requestId !== dataRequestId.current) return;
      setServices(svcs || []);
      setCounters(cnts || []);
      setMembers(staffList || []);
      setCntForm((prev) => ({
        ...prev,
        primary_service_id:
          svcs?.some((s) => s.id === prev.primary_service_id)
            ? prev.primary_service_id
            : svcs?.[0]?.id || "",
      }));
    } catch (err) {
      if (requestId === dataRequestId.current) setError(err.message || "Failed to load admin portal.");
    } finally {
      if (requestId === dataRequestId.current) setLoading(false);
    }
  }, [selectedOrgId, accessToken]);

  const loadAnalytics = useCallback(async () => {
    if (!selectedOrgId) {
      setAnalyticsSummary(null);
      setHistoricalData([]);
      return;
    }
    const requestId = ++analyticsRequestId.current;
    const today = new Date();
    const toDate = [today.getFullYear(), String(today.getMonth() + 1).padStart(2, "0"), String(today.getDate()).padStart(2, "0")].join("-");
    const from = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    from.setDate(from.getDate() - (analyticsDays - 1));
    const fromDate = [from.getFullYear(), String(from.getMonth() + 1).padStart(2, "0"), String(from.getDate()).padStart(2, "0")].join("-");
    setAnalyticsLoading(true);
    setAnalyticsError("");
    setAnalyticsSummary(null);
    setHistoricalData([]);
    try {
      const [summary, historical] = await Promise.all([
        fetchAnalyticsSummary(selectedOrgId, accessToken),
        fetchHistoricalAnalytics(selectedOrgId, fromDate, toDate, accessToken),
      ]);
      if (requestId !== analyticsRequestId.current) return;
      setAnalyticsSummary(summary);
      setHistoricalData(Array.isArray(historical?.days) ? historical.days : []);
    } catch (err) {
      if (requestId === analyticsRequestId.current) setAnalyticsError(err.message || "Analytics unavailable.");
    } finally {
      if (requestId === analyticsRequestId.current) setAnalyticsLoading(false);
    }
  }, [selectedOrgId, analyticsDays, accessToken]);

  useEffect(() => {
    loadData();
    return () => { dataRequestId.current += 1; };
  }, [loadData]);

  useEffect(() => {
    loadAnalytics();
    return () => { analyticsRequestId.current += 1; };
  }, [loadAnalytics]);

  async function handleCreateService(e) {
    e.preventDefault();
    setError("");
    try {
      await createOrganizationService(
        selectedOrgId,
        {
          ...svcForm,
          estimated_service_minutes: Number(svcForm.estimated_service_minutes),
        },
        accessToken
      );
      setSvcForm({ name: "", code_prefix: "", estimated_service_minutes: 10 });
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to create service.");
    }
  }

  async function handleCreateCounter(e) {
    e.preventDefault();
    if (!cntForm.primary_service_id) {
      setError("Please create an active service before adding a counter.");
      return;
    }
    setError("");
    try {
      await createOrganizationCounter(
        selectedOrgId,
        {
          name: cntForm.name,
          primary_service_id: cntForm.primary_service_id,
          status: "closed",
        },
        accessToken
      );
      setCntForm((prev) => ({ ...prev, name: "" }));
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to create counter.");
    }
  }

  async function handleAssignCounterStaff(counterId, staffUserId) {
    setError("");
    try {
      await assignCounterStaff(
        selectedOrgId,
        counterId,
        staffUserId || null,
        accessToken
      );
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to assign staff to counter.");
    }
  }

  async function handleAddStaff(e) {
    e.preventDefault();
    if (!staffEmail.trim()) return;
    setAddingStaff(true);
    setError("");
    try {
      await addOrganizationStaff(selectedOrgId, staffEmail.trim(), accessToken);
      setStaffEmail("");
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to add staff member.");
    } finally {
      setAddingStaff(false);
    }
  }

  async function handleConfirmDeactivate() {
    if (!deactivateTarget) return;
    setStaffActionBusy(true);
    setError("");
    try {
      await deactivateOrganizationStaff(
        selectedOrgId,
        deactivateTarget.user_id,
        accessToken
      );
      setDeactivateTarget(null);
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to deactivate staff member.");
    } finally {
      setStaffActionBusy(false);
    }
  }

  async function handleReactivate(userId) {
    setStaffActionBusy(true);
    setError("");
    try {
      await reactivateOrganizationStaff(selectedOrgId, userId, accessToken);
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to reactivate staff member.");
    } finally {
      setStaffActionBusy(false);
    }
  }

  async function handleRetrain() {
    setRetraining(true);
    setError("");
    try {
      const res = await retrainOrgModel(selectedOrgId, accessToken);
      setRetrainResult(res);
    } catch (err) {
      setError(err.message || "Failed to retrain ML model.");
    } finally {
      setRetraining(false);
    }
  }

  const activeMembers = members.filter((m) => m.is_active);

  if (loading) {
    return <LoadingState message="Loading admin portal..." />;
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Admin Portal</h1>
          <p className="text-sm text-slate-500">
            Manage organization services, counters, staff, and ML wait-time models.
          </p>
        </div>
        {adminMemberships.length > 1 && (
          <select
            value={selectedOrgId}
            onChange={(e) => setSelectedOrgId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {adminMemberships.map((m) => (
              <option key={m.organization_id} value={m.organization_id}>
                Org {m.organization_id.slice(0, 8)}
              </option>
            ))}
          </select>
        )}
      </div>

      <ErrorState message={error} onRetry={loadData} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Services</h2>
          <form onSubmit={handleCreateService} className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <input
              type="text"
              required
              placeholder="Service name"
              value={svcForm.name}
              onChange={(e) => setSvcForm({ ...svcForm, name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
            <input
              type="text"
              required
              maxLength={10}
              placeholder="Prefix (e.g. GC)"
              value={svcForm.code_prefix}
              onChange={(e) =>
                setSvcForm({ ...svcForm, code_prefix: e.target.value })
              }
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
            <button
              type="submit"
              className="rounded-lg bg-slate-900 text-white text-xs font-medium py-2 hover:bg-slate-800"
            >
              Add Service
            </button>
          </form>

          <div className="divide-y divide-slate-100 text-sm">
            {services.map((s) => (
              <div key={s.id} className="py-2 flex items-center justify-between">
                <div>
                  <span className="font-medium text-slate-900">{s.name}</span>{" "}
                  <span className="text-xs text-slate-400">({s.code_prefix})</span>
                </div>
                <span className="text-xs text-slate-500">
                  ~{s.estimated_service_minutes} min
                </span>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h2 className="text-base font-semibold text-slate-900">Counters</h2>
          <form onSubmit={handleCreateCounter} className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <input
              type="text"
              required
              placeholder="Counter name"
              value={cntForm.name}
              onChange={(e) => setCntForm({ ...cntForm, name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
            <select
              required
              value={cntForm.primary_service_id}
              onChange={(e) =>
                setCntForm({ ...cntForm, primary_service_id: e.target.value })
              }
              disabled={services.length === 0}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white disabled:bg-slate-100"
            >
              {services.length === 0 ? (
                <option value="">No active services</option>
              ) : (
                services.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))
              )}
            </select>
            <button
              type="submit"
              disabled={services.length === 0 || !cntForm.primary_service_id}
              className="rounded-lg bg-slate-900 text-white text-xs font-medium py-2 hover:bg-slate-800 disabled:opacity-50"
            >
              Add Counter
            </button>
          </form>

          <div className="divide-y divide-slate-100 text-sm">
            {counters.map((c) => (
              <div
                key={c.id}
                className="py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
              >
                <div className="flex items-center gap-2">
                  <span className="font-medium text-slate-900">{c.name}</span>
                  <StatusBadge status={c.status} />
                </div>
                <select
                  value={c.assigned_staff_id || ""}
                  onChange={(e) => handleAssignCounterStaff(c.id, e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700"
                >
                  <option value="">Unassigned</option>
                  {activeMembers.map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.full_name} ({m.role})
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Staff Management
            </h2>
            <p className="text-xs text-slate-500">
              Add existing registered users by email as staff, or deactivate/reactivate access.
            </p>
          </div>
          <form onSubmit={handleAddStaff} className="flex gap-2">
            <input
              type="email"
              required
              placeholder="Registered user email"
              value={staffEmail}
              onChange={(e) => setStaffEmail(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
            <button
              type="submit"
              disabled={addingStaff}
              className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 disabled:opacity-50"
            >
              {addingStaff ? "Adding..." : "Add Staff"}
            </button>
          </form>
        </div>

        {members.length === 0 ? (
          <EmptyState
            title="No organization members"
            description="Add an existing registered user by email above."
          />
        ) : (
          <div className="divide-y divide-slate-100 text-sm">
            {members.map((m) => (
              <div
                key={m.membership_id}
                className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-slate-900">
                      {m.full_name}
                    </span>
                    <span className="text-xs uppercase font-medium px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {m.role}
                    </span>
                    <span
                      className={`text-xs px-2 py-0.5 rounded-full border ${
                        m.is_active
                          ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                          : "bg-slate-100 text-slate-500 border-slate-200"
                      }`}
                    >
                      {m.is_active ? "active" : "inactive"}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500">{m.email}</div>
                  {m.assigned_counters?.length > 0 && (
                    <div className="text-xs text-slate-500">
                      Counters:{" "}
                      {m.assigned_counters.map((c) => c.name).join(", ")}
                    </div>
                  )}
                </div>

                <div>
                  {m.is_active ? (
                    <button
                      type="button"
                      disabled={staffActionBusy}
                      onClick={() => setDeactivateTarget(m)}
                      className="px-3 py-1.5 rounded-lg border border-rose-200 text-rose-700 text-xs font-medium hover:bg-rose-50 disabled:opacity-50"
                    >
                      Deactivate
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={staffActionBusy}
                      onClick={() => handleReactivate(m.user_id)}
                      className="px-3 py-1.5 rounded-lg border border-emerald-200 text-emerald-700 text-xs font-medium hover:bg-emerald-50 disabled:opacity-50"
                    >
                      Reactivate
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Analytics &amp; Performance
            </h2>
            <p className="text-xs text-slate-500">
              Today&apos;s summary and historical queue throughput.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={analyticsDays}
              onChange={(e) => setAnalyticsDays(Number(e.target.value))}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value={7}>Last 7 days</option>
              <option value={14}>Last 14 days</option>
              <option value={30}>Last 30 days</option>
            </select>
            <button
              type="button"
              onClick={loadAnalytics}
              disabled={analyticsLoading}
              className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              {analyticsLoading ? "Refreshing..." : "Refresh"}
            </button>
          </div>
        </div>

        <ErrorState message={analyticsError} onRetry={loadAnalytics} />

        {analyticsSummary && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-xs text-slate-500">Total Tokens Today</div>
              <div className="text-xl font-bold text-slate-900">
                {analyticsSummary.total_tokens ?? 0}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-xs text-slate-500">Served Today</div>
              <div className="text-xl font-bold text-emerald-700">
                {analyticsSummary.served ?? 0}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-xs text-slate-500">Avg Wait (min)</div>
              <div className="text-xl font-bold text-slate-900">
                {analyticsSummary.average_wait_minutes?.toFixed(1) ?? "—"}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-xs text-slate-500">Active Counters</div>
              <div className="text-xl font-bold text-slate-900">
                {analyticsSummary.active_counters ?? 0}
              </div>
            </div>
          </div>
        )}

        {analyticsLoading ? (
          <LoadingState message="Loading analytics..." />
        ) : historicalData.length > 0 ? (
          <div className="h-64 w-full pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={historicalData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="total_tokens" name="Total tokens" fill="#64748b" radius={[4, 4, 0, 0]} />
                <Bar dataKey="served" name="Served" fill="#0f172a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <p className="py-8 text-center text-sm text-slate-500">No historical queue activity in this date range.</p>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              ML Wait-Time Model
            </h2>
            <p className="text-xs text-slate-500">
              Retrain this organization&apos;s scikit-learn model from completed tokens.
            </p>
          </div>
          <button
            type="button"
            disabled={retraining}
            onClick={handleRetrain}
            className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 disabled:opacity-50"
          >
            {retraining ? "Retraining..." : "Retrain Model"}
          </button>
        </div>

        {retrainResult && (
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs text-slate-700">
            {retrainResult.trained ? (
              <div>
                Trained <span className="font-semibold">{retrainResult.selected_model}</span>{" "}
                ({retrainResult.model_version}) on {retrainResult.sample_count} samples.
                Validation MAE: {retrainResult.validation_metrics?.mae?.toFixed(2)} min.
              </div>
            ) : (
              <div>{retrainResult.reason}</div>
            )}
          </div>
        )}
      </section>

      <ConfirmationModal
        open={Boolean(deactivateTarget)}
        title="Deactivate Staff Member"
        message={`Are you sure you want to deactivate ${deactivateTarget?.full_name} (${deactivateTarget?.email})? They will lose access to this organization and be unassigned from counters.`}
        confirmLabel="Deactivate"
        busy={staffActionBusy}
        onConfirm={handleConfirmDeactivate}
        onCancel={() => setDeactivateTarget(null)}
      />
    </div>
  );
}
