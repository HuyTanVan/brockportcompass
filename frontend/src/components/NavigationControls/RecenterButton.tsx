import { CrosshairIcon } from "../icons";

interface RecenterButtonProps {
  onRecenter: () => void;
  hasPosition: boolean;
}

export default function RecenterButton({ onRecenter, hasPosition }: RecenterButtonProps) {
  return (
    <button
      type="button"
      onClick={onRecenter}
      className="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-sm font-medium text-slate-800 shadow-lg ring-1 ring-slate-200 transition hover:bg-brand-50 hover:text-brand-800 active:scale-95"
    >
      <CrosshairIcon className="h-4 w-4 text-brand-600" />
      {hasPosition ? "Recenter on me" : "Back to campus"}
    </button>
  );
}
