import ApprovalCard from "./ApprovalCard.jsx";

export default function ChatMessage({ message, onResolveApproval }) {
  const isUser = message.role === "user";

  return (
    <div className={`flex flex-col ${isUser ? "items-end" : "items-start"} space-y-2`}>
      <div
        className={`max-w-[85%] sm:max-w-[75%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
          isUser
            ? "bg-slate-900 text-white rounded-br-sm"
            : "bg-white border border-slate-200 text-slate-800 rounded-bl-sm shadow-sm"
        }`}
      >
        {message.content}
        {message.timestamp && (
          <div
            className={`mt-1 text-[11px] ${
              isUser ? "text-slate-300" : "text-slate-400"
            }`}
          >
            {new Date(message.timestamp).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}
          </div>
        )}
      </div>

      {!isUser &&
        Array.isArray(message.pendingApprovals) &&
        message.pendingApprovals.length > 0 && (
          <div className="w-full max-w-[85%] sm:max-w-[75%] space-y-2">
            {message.pendingApprovals.map((approval) => (
              <ApprovalCard
                key={approval.id || approval.approval_id}
                approval={approval}
                onResolve={onResolveApproval}
              />
            ))}
          </div>
        )}
    </div>
  );
}
