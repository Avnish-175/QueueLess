import { useCallback, useEffect, useState } from "react";
import {
  createOrganizationCounter,
  createOrganizationService,
  fetchOrganizationCounters,
  fetchOrganizationServices,
  retrainOrgModel,
} from "../api/index.js";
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
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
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
    setError("");
    try {
      const [svcs, cnts] = await Promise.all([
        fetchOrganizationServices(selectedOrgId),
        fetchOrganizationCounters(selectedOrgId, accessToken),
      ]);
      setServices(svcs || []);
      setCounters(cnts || []);
      if (svcs?.length > 0 && !cntForm.primary_service_id) {
        setCntForm((prev) => ({ ...prev, primary_service_id: svcs[0].id }));
      }
    } catch (err) {
      setError(err.message || "Failed to load admin portal.");
    } finally {
      setLoading(false);
    }
  }, [selectedOrgId, accessToken]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData();
  }, [loadData]);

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
    setError("");
    try {
      await createOrganizationCounter(
        selectedOrgId,
        {
          name: cntForm.name,
          primary_service_id: cntForm.primary_service_id || null,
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

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Admin Portal</h1>
          <p className="text-sm text-slate-500">
            Manage organization services, counters, and ML wait-time models.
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
              value={cntForm.primary_service_id}
              onChange={(e) =>
                setCntForm({ ...cntForm, primary_service_id: e.target.value })
              }
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm bg-white"
            >
              {services.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <button
              type="submit"
              className="rounded-lg bg-slate-900 text-white text-xs font-medium py-2 hover:bg-slate-800"
            >
              Add Counter
            </button>
          </form>

          <div className="divide-y divide-slate-100 text-sm">
            {counters.map((c) => (
              <div key={c.id} className="py-2 flex items-center justify-between">
                <span className="font-medium text-slate-900">{c.name}</span>
                <StatusBadge status={c.status} />
              </div>
            ))}
          </div>
        </section>
      </div>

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
    </div>
  );
}
