import { useState } from "react";

const MAX_LENGTH = 2000;

export default function ChatInput({ onSend, disabled }) {
  const [text, setText] = useState("");

  const trimmed = text.trim();
  const tooLong = text.length > MAX_LENGTH;
  const canSend = !disabled && trimmed.length > 0 && !tooLong;

  function handleSubmit(e) {
    e.preventDefault();
    if (!canSend) return;
    onSend(trimmed);
    setText("");
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (canSend) {
        onSend(trimmed);
        setText("");
      }
    }
  }

  return (
    <form onSubmit={handleSubmit} className="border-t border-slate-200 bg-white p-3">
      <div className="flex items-end gap-2">
        <textarea
          rows={2}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          placeholder="Ask QueueLess Assistant... (Enter to send, Shift+Enter for newline)"
          className="flex-1 resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-slate-500 focus:outline-none disabled:bg-slate-50"
        />
        <button
          type="submit"
          disabled={!canSend}
          className="px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:opacity-50"
        >
          {disabled ? "Sending..." : "Send"}
        </button>
      </div>
      <div className="mt-1 flex justify-between text-xs text-slate-400">
        <span>{tooLong ? "Message exceeds 2,000-character limit." : ""}</span>
        <span className={tooLong ? "text-rose-600 font-medium" : ""}>
          {text.length} / {MAX_LENGTH}
        </span>
      </div>
    </form>
  );
}
