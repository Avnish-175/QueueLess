import { useCallback, useEffect, useState } from "react";
import {
  callNextToken,
  completeTokenService,
  createQueueSocket,
  fetchOrganizationCounters,
  fetchOrganizationServices,
  fetchStaffQueueSnapshot,
  recallToken,
  skipToken,
  startTokenService,
  updateCounterStatus,
} from "../api/index.js";
import EmptyState from "../components/common/EmptyState.jsx";
import ErrorState from "../components/common/ErrorState.jsx";
import LoadingState from "../components/common/LoadingState.jsx";
import StatusBadge from "../components/common/StatusBadge.jsx";
import { useAuth } from "../context/index.js";

export default function StaffDashboardPage() {
  const { user, accessToken, getToken, staffMemberships } = useAuth();
  const [selectedOrgId, setSelectedOrgId] = useState(
    () => staffMemberships[0]?.organization_id || ""
  );
  const [counters, setCounters] = useState([]);
  const [servicesById, setServicesById] = useState({});
  const [activeTokensByCounter, setActiveTokensByCounter] = useState({});
  const [waitingQueues, setWaitingQueues] = useState([]);
  const [wsStatus, setWsStatus] = useState("disconnected");
  const [loading, setLoading] = useState(true);
  const [busyCounterId, setBusyCounterId] = useState(null);
  const [error, setError] = useState("");

  const loadOrgData = useCallback(async () => {
    if (!selectedOrgId) {
      setLoading(false);
      return;
    }
    setError("");
    try {
      const [cnts, svcs, snapshot] = await Promise.all([
        fetchOrganizationCounters(selectedOrgId, accessToken),
        fetchOrganizationServices(selectedOrgId),
        fetchStaffQueueSnapshot(selectedOrgId, accessToken),
      ]);
      setCounters(cnts || []);
      const activeByCounter = {};
      (snapshot?.counters || []).forEach((item) => {
        if (item.active_token) {
          activeByCounter[item.counter_id] = item.active_token;
        }
      });
      setActiveTokensByCounter(activeByCounter);
      setWaitingQueues(snapshot?.queues || []);
      const map = {};
      (svcs || []).forEach((s) => {
        map[s.id] = s;
      });
      setServicesById(map);
    } catch (err) {
      setError(err.message || "Failed to load staff console.");
    } finally {
      setLoading(false);
    }
  }, [selectedOrgId, accessToken]);

  useEffect(() => {
    loadOrgData();
  }, [loadOrgData]);

  useEffect(() => {
    if (!selectedOrgId || !accessToken) return;
    const client = createQueueSocket({
      path: `/organizations/${selectedOrgId}`,
      getToken,
      onStatusChange: setWsStatus,
      onEvent: (event) => {
        const counterId = event?.data?.counter_id;
        const tokenId = event?.token_id;
        const eventType = event?.event;

        if (counterId && tokenId) {
          if (["token_called", "token_recalled"].includes(eventType)) {
            setActiveTokensByCounter((prev) => ({
              ...prev,
              [counterId]: {
                ...(prev[counterId] || {}),
                id: tokenId,
                token_code: event.data.token_code,
                counter_id: counterId,
                status: "called",
              },
            }));
          } else if (eventType === "service_started") {
            setActiveTokensByCounter((prev) => ({
              ...prev,
              [counterId]: {
                ...(prev[counterId] || {}),
                id: tokenId,
                token_code: event.data.token_code,
                counter_id: counterId,
                status: "serving",
              },
            }));
          } else if (["service_completed", "token_skipped"].includes(eventType)) {
            setActiveTokensByCounter((prev) => {
              const next = { ...prev };
              delete next[counterId];
              return next;
            });
          }
        }
        loadOrgData();
      },
    });
    client.connect();
    return () => client.disconnect();
  }, [selectedOrgId, accessToken, getToken, loadOrgData]);

  async function handleCounterStatus(counterId, newStatus) {
    setBusyCounterId(counterId);
    setError("");
    try {
      await updateCounterStatus(selectedOrgId, counterId, newStatus, accessToken);
      await loadOrgData();
    } catch (err) {
      setError(err.message || "Failed to update counter status.");
    } finally {
      setBusyCounterId(null);
    }
  }

  async function handleCallNext(counterId) {
    setBusyCounterId(counterId);
    setError("");
    try {
      const token = await callNextToken(selectedOrgId, counterId, accessToken);
      setActiveTokensByCounter((prev) => ({ ...prev, [counterId]: token }));
    } catch (err) {
      setError(err.message || "Unable to call next token.");
    } finally {
      setBusyCounterId(null);
    }
  }

  async function handleTokenAction(counterId, tokenId, actionFn) {
    setBusyCounterId(counterId);
    setError("");
    try {
      const updated = await actionFn(selectedOrgId, tokenId, accessToken);
      if (["served", "skipped"].includes(updated.status)) {
        setActiveTokensByCounter((prev) => {
          const next = { ...prev };
          delete next[counterId];
          return next;
        });
      } else {
        setActiveTokensByCounter((prev) => ({ ...prev, [counterId]: updated }));
      }
    } catch (err) {
      setError(err.message || "Token action failed.");
    } finally {
      setBusyCounterId(null);
    }
  }

  if (loading) {
    return <LoadingState message="Loading staff console..." />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Staff Console</h1>
          <p className="text-sm text-slate-500">
            Manage counter availability and process queue tokens. Live updates:{" "}
            <span className="capitalize font-medium">{wsStatus}</span>
          </p>
        </div>
        {staffMemberships.length > 1 && (
          <select
            value={selectedOrgId}
            onChange={(e) => setSelectedOrgId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {staffMemberships.map((m) => (
              <option key={m.organization_id} value={m.organization_id}>
                Org {m.organization_id.slice(0, 8)} ({m.role})
              </option>
            ))}
          </select>
        )}
      </div>

      <ErrorState message={error} onRetry={loadOrgData} />

      {counters.length === 0 ? (
        <EmptyState
          title="No counters configured"
          description="Ask an organization administrator to create counters."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {counters.map((counter) => {
            const service = servicesById[counter.primary_service_id];
            const activeToken = activeTokensByCounter[counter.id];
            const isAssignedToMe = counter.assigned_staff_id === user?.id;
            const isAdminForOrg = staffMemberships.some(
              (membership) =>
                membership.organization_id === selectedOrgId &&
                membership.role === "admin"
            );
            const canOperate = isAssignedToMe || isAdminForOrg;
            const busy = busyCounterId === counter.id;

            return (
              <div
                key={counter.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="font-semibold text-slate-900">{counter.name}</h2>
                    <p className="text-xs text-slate-500">
                      Service: {service ? service.name : "Unassigned"}
                    </p>
                    <p className="text-xs text-slate-400">
                      {isAssignedToMe
                        ? "Assigned to you"
                        : counter.assigned_staff_id
                        ? "Assigned to another staff member"
                        : "Unassigned"}
                    </p>
                  </div>
                  <StatusBadge status={counter.status} />
                </div>

                {canOperate && (
                  <div className="flex flex-wrap gap-2">
                    {["open", "paused", "closed"].map((st) => (
                      <button
                        key={st}
                        type="button"
                        disabled={busy || counter.status === st}
                        onClick={() => handleCounterStatus(counter.id, st)}
                        className="px-2.5 py-1 rounded border border-slate-200 text-xs font-medium capitalize text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                      >
                        Set {st}
                      </button>
                    ))}
                  </div>
                )}

                <div className="border-t border-slate-100 pt-3 space-y-3">
                  {activeToken ? (
                    <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-lg font-bold text-slate-900">
                          {activeToken.token_code}
                        </span>
                        <StatusBadge status={activeToken.status} />
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {activeToken.status === "called" && (
                          <>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() =>
                                handleTokenAction(
                                  counter.id,
                                  activeToken.id,
                                  startTokenService
                                )
                              }
                              className="px-3 py-1.5 rounded bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700 disabled:opacity-50"
                            >
                              Start Service
                            </button>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() =>
                                handleTokenAction(
                                  counter.id,
                                  activeToken.id,
                                  recallToken
                                )
                              }
                              className="px-3 py-1.5 rounded border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                            >
                              Recall
                            </button>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() =>
                                handleTokenAction(
                                  counter.id,
                                  activeToken.id,
                                  skipToken
                                )
                              }
                              className="px-3 py-1.5 rounded border border-rose-200 text-rose-700 text-xs font-medium hover:bg-rose-50 disabled:opacity-50"
                            >
                              Skip
                            </button>
                          </>
                        )}
                        {activeToken.status === "serving" && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              handleTokenAction(
                                counter.id,
                                activeToken.id,
                                completeTokenService
                              )
                            }
                            className="px-3 py-1.5 rounded bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700 disabled:opacity-50"
                          >
                            Complete Service
                          </button>
                        )}
                      </div>
                    </div>
                  ) : (
                    <button
                      type="button"
                      disabled={!canOperate || busy || counter.status !== "open"}
                      onClick={() => handleCallNext(counter.id)}
                      className="w-full rounded-lg bg-slate-900 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                    >
                      {!canOperate ? "Not assigned to this counter" : busy ? "Calling..." : "Call Next Token"}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Waiting Queues</h2>
            <p className="text-xs text-slate-500">
              Today's waiting customers for services handled by your assigned counters.
            </p>
          </div>
          <span className="text-xs text-slate-500">
            {waitingQueues.reduce((total, queue) => total + queue.waiting_count, 0)} waiting
          </span>
        </div>
        {waitingQueues.length === 0 ? (
          <p className="py-5 text-center text-sm text-slate-500">
            No active service queues for your assigned counters today.
          </p>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {waitingQueues.map((queue) => (
              <div key={queue.queue_id} className="rounded-lg border border-slate-200 p-4 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-slate-900">{queue.service_name}</h3>
                    <p className="text-xs text-slate-500 capitalize">Queue {queue.status}</p>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">
                    {queue.waiting_count} waiting
                  </span>
                </div>
                {queue.waiting_tokens.length === 0 ? (
                  <p className="text-xs text-slate-500">No customers are waiting.</p>
                ) : (
                  <ol className="divide-y divide-slate-100">
                    {queue.waiting_tokens.map((token, index) => (
                      <li key={token.id} className="flex items-center justify-between py-2 text-sm">
                        <span className="text-slate-500">#{index + 1}</span>
                        <span className="font-semibold text-slate-900">{token.token_code}</span>
                        <span className="text-xs text-slate-500">
                          Joined {new Date(token.joined_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      </li>
                    ))}
                  </ol>
                )}
                {queue.waiting_count > queue.waiting_tokens.length && (
                  <p className="text-xs text-slate-500">
                    Showing the first {queue.waiting_tokens.length} of {queue.waiting_count} waiting tokens.
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
