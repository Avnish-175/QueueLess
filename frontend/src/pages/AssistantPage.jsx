import { useEffect, useRef, useState } from "react";
import {
  fetchAiApprovals,
  resolveAiApproval,
  sendAiChat,
} from "../api/index.js";
import ApprovalCard from "../components/assistant/ApprovalCard.jsx";
import ChatInput from "../components/assistant/ChatInput.jsx";
import ChatMessage from "../components/assistant/ChatMessage.jsx";

const EXAMPLE_PROMPTS = [
  "How many customers are waiting?",
  "What is my current token status?",
  "Estimate my waiting time.",
  "Call the next customer at my counter.",
];

export default function AssistantPage({ getToken }) {
  const [messages, setMessages] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  const token = typeof getToken === "function" ? getToken() : null;

  useEffect(() => {
    if (!token) return;
    let active = true;
    fetchAiApprovals(token)
      .then((data) => {
        if (active && Array.isArray(data)) {
          setApprovals(data);
        }
      })
      .catch(() => {
        // Non-blocking on initial load; user will see errors on chat/resolve.
      });
    return () => {
      active = false;
    };
  }, [token]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleSend(text) {
    if (!text || loading) return;
    setError("");
    const userMsg = {
      id: `user-${Date.now()}`,
      role: "user",
      content: text,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const res = await sendAiChat(text, token);
      const pending = Array.isArray(res?.pending_approvals)
        ? res.pending_approvals
        : [];
      const assistantMsg = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: res?.reply || "",
        pendingApprovals: pending,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMsg]);

      if (pending.length > 0 && token) {
        fetchAiApprovals(token)
          .then((list) => Array.isArray(list) && setApprovals(list))
          .catch(() => {});
      }
    } catch (err) {
      setError(err.message || "Unable to reach the AI assistant.");
    } finally {
      setLoading(false);
    }
  }

  async function handleResolveApproval(approvalId, approve) {
    const res = await resolveAiApproval(approvalId, approve, token);
    const updated = res?.approval;
    if (updated) {
      setApprovals((prev) =>
        prev.map((item) =>
          (item.id || item.approval_id) === approvalId
            ? { ...updated, execution_result: res.execution_result }
            : item
        )
      );
      setMessages((prev) =>
        prev.map((msg) => {
          if (!Array.isArray(msg.pendingApprovals)) return msg;
          return {
            ...msg,
            pendingApprovals: msg.pendingApprovals.map((a) =>
              (a.id || a.approval_id) === approvalId
                ? { ...updated, execution_result: res.execution_result }
                : a
            ),
          };
        })
      );
    }
    return res;
  }

  function handleClear() {
    setMessages([]);
    setError("");
  }

  return (
    <div className="max-w-5xl mx-auto px-4 py-6 grid grid-cols-1 lg:grid-cols-3 gap-6">
      <section className="lg:col-span-2 flex flex-col h-[75vh] min-h-[480px] rounded-xl border border-slate-200 bg-slate-50 overflow-hidden shadow-sm">
        <header className="flex items-center justify-between px-4 py-3 bg-white border-b border-slate-200">
          <div>
            <h1 className="text-base font-semibold text-slate-900">
              QueueLess AI Assistant
            </h1>
            <p className="text-xs text-slate-500">
              Ask about your queue status, wait times, or propose staff actions.
            </p>
          </div>
          {messages.length > 0 && (
            <button
              type="button"
              onClick={handleClear}
              className="text-xs font-medium text-slate-600 hover:text-slate-900 px-2.5 py-1 rounded border border-slate-200 bg-white"
            >
              Clear Conversation
            </button>
          )}
        </header>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center space-y-4 px-4">
              <div className="space-y-1">
                <p className="text-sm font-medium text-slate-800">
                  How can I help you today?
                </p>
                <p className="text-xs text-slate-500">
                  State-changing staff actions always require your explicit approval.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2 max-w-md">
                {EXAMPLE_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={loading}
                    onClick={() => handleSend(prompt)}
                    className="text-xs px-3 py-1.5 rounded-full border border-slate-200 bg-white text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <ChatMessage
              key={msg.id}
              message={msg}
              onResolveApproval={handleResolveApproval}
            />
          ))}

          {loading && (
            <div className="flex items-start">
              <div className="rounded-2xl rounded-bl-sm bg-white border border-slate-200 px-4 py-2.5 text-xs text-slate-500 shadow-sm">
                Assistant is thinking...
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {error && (
          <div className="px-4 py-2 bg-rose-50 border-t border-rose-200 text-xs text-rose-700">
            {error}
          </div>
        )}

        <ChatInput onSend={handleSend} disabled={loading} />
      </section>

      <aside className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-3 h-fit max-h-[75vh] overflow-y-auto">
        <h2 className="text-sm font-semibold text-slate-900">
          Your Action Approvals
        </h2>
        {approvals.length === 0 ? (
          <p className="text-xs text-slate-500">
            No pending or recent action approvals.
          </p>
        ) : (
          <div className="space-y-3">
            {approvals.map((approval) => (
              <ApprovalCard
                key={approval.id || approval.approval_id}
                approval={approval}
                onResolve={handleResolveApproval}
              />
            ))}
          </div>
        )}
      </aside>
    </div>
  );
}
