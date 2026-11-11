interface RecenterButtonProps {
  onRecenter: () => void;
  hasPosition: boolean;
}

export default function RecenterButton({ onRecenter, hasPosition }: RecenterButtonProps) {
  return (
    <button
      type="button"
      onClick={onRecenter}
      className="rounded-full bg-white px-4 py-2 text-sm font-medium text-slate-800 shadow-md ring-1 ring-slate-200 hover:bg-slate-50"
    >
      {hasPosition ? "Recenter on me" : "Back to campus"}
    </button>
  );
}
