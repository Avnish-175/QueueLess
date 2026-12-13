const STATUS_CLASSES = {
  waiting: "bg-amber-100 text-amber-800 border-amber-200",
  called: "bg-blue-100 text-blue-800 border-blue-200",
  serving: "bg-indigo-100 text-indigo-800 border-indigo-200",
  served: "bg-emerald-100 text-emerald-800 border-emerald-200",
  skipped: "bg-slate-100 text-slate-700 border-slate-200",
  cancelled: "bg-rose-100 text-rose-800 border-rose-200",
  open: "bg-emerald-100 text-emerald-800 border-emerald-200",
  paused: "bg-amber-100 text-amber-800 border-amber-200",
  closed: "bg-slate-100 text-slate-700 border-slate-200",
};

export default function StatusBadge({ status }) {
  const cls =
    STATUS_CLASSES[status] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border capitalize ${cls}`}
    >
      {status}
    </span>
  );
}
