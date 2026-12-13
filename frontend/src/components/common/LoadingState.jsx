export default function LoadingState({ message = "Loading..." }) {
  return (
    <div className="flex items-center justify-center py-12 text-sm text-slate-500">
      {message}
    </div>
  );
}
