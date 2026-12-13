import { useCallback, useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  createOrganizationCounter,
  createOrganizationService,
  fetchAnalyticsSummary,
  fetchHistoricalAnalytics,
  fetchOrganizationCounters,
  fetchOrganizationServices,
  retrainOrgModel,
} from "../api/index.js";
import ErrorState from "../components/common/ErrorState.jsx";
import LoadingState from "../components/common/LoadingState.jsx";
import StatusBadge from "../components/common/StatusBadge.jsx";
import { useAuth } from "../context/index.js";

function toDateInput(date) {
  const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return localDate.toISOString().slice(0, 10);
}

function MetricCard({ label, value, detail }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-bold text-slate-900">{value ?? "—"}</p>
      {detail && <p className="mt-1 text-xs text-slate-500">{detail}</p>}
    </div>
  );
}

export default function AdminDashboardPage() {
  const { accessToken, adminMemberships } = useAuth();
  const [selectedOrgId, setSelectedOrgId] = useState(
    () => adminMemberships[0]?.organization_id || ""
  );
  const [services, setServices] = useState([]);
  const [counters, setCounters] = useState([]);
  const [summary, setSummary] = useState(null);
  const [historical, setHistorical] = useState([]);
  const [dateRange, setDateRange] = useState(() => {
    const today = new Date();
    const from = new Date();
    from.setDate(from.getDate() - 29);
    return { from: toDateInput(from), to: toDateInput(today) };
  });
  const [loading, setLoading] = useState(true);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [error, setError] = useState("");
  const [analyticsError, setAnalyticsError] = useState("");
  const [retrainResult, setRetrainResult] = useState(null);
  const [retraining, setRetraining] = useState(false);

  const [svcForm, setSvcForm] = useState({
    name: "",
    code_prefix: "",
    estimated_service_minutes: 10,
  });
  const [cntForm, setCntForm] = useState({
    name: "",
    primary_service_id: "",
  });

  const loadData = useCallback(async () => {
    if (!selectedOrgId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [svcs, cnts] = await Promise.all([
        fetchOrganizationServices(selectedOrgId),
        fetchOrganizationCounters(selectedOrgId, accessToken),
      ]);
      setServices(svcs || []);
      setCounters(cnts || []);
      setCntForm((prev) => ({
        ...prev,
        primary_service_id:
          (svcs || []).some((service) => service.id === prev.primary_service_id)
            ? prev.primary_service_id
            : svcs?.[0]?.id || "",
      }));
    } catch (err) {
      setError(err.message || "Failed to load admin portal.");
    } finally {
      setLoading(false);
    }
  }, [selectedOrgId, accessToken]);

  const loadAnalytics = useCallback(async () => {
    if (!selectedOrgId) return;
    setAnalyticsLoading(true);
    setAnalyticsError("");
    try {
      const [todaySummary, history] = await Promise.all([
        fetchAnalyticsSummary(selectedOrgId, accessToken),
        fetchHistoricalAnalytics(
          selectedOrgId,
          dateRange.from,
          dateRange.to,
          accessToken
        ),
      ]);
      setSummary(todaySummary);
      setHistorical(history?.days || []);
    } catch (err) {
      setAnalyticsError(err.message || "Unable to load organization analytics.");
      setSummary(null);
      setHistorical([]);
    } finally {
      setAnalyticsLoading(false);
    }
  }, [selectedOrgId, accessToken, dateRange.from, dateRange.to]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    loadAnalytics();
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
      setError("Create an active service before adding a counter.");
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

  if (loading) {
    return <LoadingState message="Loading admin portal..." />;
  }

  const chartData = historical.map((point) => ({
    ...point,
    day: new Date(`${point.date}T00:00:00`).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
    }),
  }));

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Admin Portal</h1>
          <p className="text-sm text-slate-500">
            Manage services, counters, analytics, and ML wait-time models.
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

      <section className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Today's Analytics</h2>
            <p className="text-xs text-slate-500">
              Organization-local daily queue and counter metrics.
            </p>
          </div>
          <button
            type="button"
            onClick={loadAnalytics}
            disabled={analyticsLoading}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {analyticsLoading ? "Refreshing..." : "Refresh Analytics"}
          </button>
        </div>
        <ErrorState message={analyticsError} onRetry={loadAnalytics} />
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <MetricCard label="Total Tokens" value={summary?.total_tokens} />
          <MetricCard label="Waiting" value={summary?.waiting} />
          <MetricCard label="Currently Serving" value={summary?.serving} />
          <MetricCard label="Served" value={summary?.served} />
          <MetricCard label="Average Wait" value={summary?.average_wait_minutes == null ? "—" : `${summary.average_wait_minutes} min`} />
          <MetricCard label="Average Service" value={summary?.average_service_minutes == null ? "—" : `${summary.average_service_minutes} min`} />
          <MetricCard label="Open Counters" value={summary ? `${summary.active_counters}/${summary.total_counters}` : "—"} />
          <MetricCard label="Cancelled / Skipped" value={summary ? `${summary.cancelled} / ${summary.skipped}` : "—"} />
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Historical Performance</h2>
            <p className="text-xs text-slate-500">
              Daily token volume and completed service outcomes (maximum 90 days).
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <label className="text-xs text-slate-600">
              From
              <input
                type="date"
                value={dateRange.from}
                max={dateRange.to}
                onChange={(e) => setDateRange((prev) => ({ ...prev, from: e.target.value }))}
                className="mt-1 block rounded-lg border border-slate-300 px-2 py-1.5"
              />
            </label>
            <label className="text-xs text-slate-600">
              To
              <input
                type="date"
                value={dateRange.to}
                min={dateRange.from}
                max={toDateInput(new Date())}
                onChange={(e) => setDateRange((prev) => ({ ...prev, to: e.target.value }))}
                className="mt-1 block rounded-lg border border-slate-300 px-2 py-1.5"
              />
            </label>
          </div>
        </div>
        {analyticsLoading ? (
          <LoadingState message="Loading historical analytics..." />
        ) : chartData.length === 0 ? (
          <p className="py-10 text-center text-sm text-slate-500">No historical data for this date range.</p>
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="day" minTickGap={24} />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="total_tokens" name="Total Tokens" stroke="#334155" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="served" name="Served" stroke="#059669" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="skipped" name="Skipped" stroke="#d97706" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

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
              onChange={(e) => setSvcForm({ ...svcForm, code_prefix: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
            <button type="submit" className="rounded-lg bg-slate-900 text-white text-xs font-medium py-2 hover:bg-slate-800">
              Add Service
            </button>
          </form>
          <div className="divide-y divide-slate-100 text-sm">
            {services.map((service) => (
              <div key={service.id} className="py-2 flex items-center justify-between">
                <div>
                  <span className="font-medium text-slate-900">{service.name}</span>{" "}
                  <span className="text-xs text-slate-400">({service.code_prefix})</span>
                </div>
                <span className="text-xs text-slate-500">~{service.estimated_service_minutes} min</span>
              </div>
            ))}
            {services.length === 0 && <p className="py-3 text-xs text-slate-500">No active services yet.</p>}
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
              onChange={(e) => setCntForm({ ...cntForm, primary_service_id: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
            >
              <option value="" disabled>Select service</option>
              {services.map((service) => (
                <option key={service.id} value={service.id}>{service.name}</option>
              ))}
            </select>
            <button
              type="submit"
              disabled={services.length === 0}
              className="rounded-lg bg-slate-900 text-white text-xs font-medium py-2 hover:bg-slate-800 disabled:opacity-50"
            >
              Add Counter
            </button>
          </form>
          <div className="divide-y divide-slate-100 text-sm">
            {counters.map((counter) => (
              <div key={counter.id} className="py-2 flex items-center justify-between">
                <span className="font-medium text-slate-900">{counter.name}</span>
                <StatusBadge status={counter.status} />
              </div>
            ))}
            {counters.length === 0 && <p className="py-3 text-xs text-slate-500">No counters configured.</p>}
          </div>
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">ML Wait-Time Model</h2>
            <p className="text-xs text-slate-500">
              Retrain this organization's scikit-learn model from completed tokens.
            </p>
          </div>
          <button
            type="button"
            disabled={retraining || !selectedOrgId}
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
    </div>
  );
}
