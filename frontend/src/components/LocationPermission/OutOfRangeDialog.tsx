import { useEffect } from "react";

interface OutOfRangeDialogProps {
  onPickOnMap: () => void;
  onClose: () => void;
}

/** Shown when the device location is outside the area the app covers. */
export default function OutOfRangeDialog({ onPickOnMap, onClose }: OutOfRangeDialogProps) {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4"
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="out-of-range-title"
      aria-describedby="out-of-range-text"
      onClick={onClose}
    >
      <section className="w-full max-w-sm rounded-2xl bg-white p-5 shadow-2xl" onClick={(event) => event.stopPropagation()}>
        <h2 id="out-of-range-title" className="text-lg font-bold text-brand-900">
          You are outside the campus area
        </h2>
        <p id="out-of-range-text" className="mt-2 text-sm text-slate-600">
          BrockportAI only supports locations on or near the SUNY Brockport campus. You can pick a spot on the campus map
          instead.
        </p>
        <div className="mt-4 flex justify-end gap-2 text-sm font-medium">
          <button type="button" onClick={onClose} className="rounded-full px-4 py-2 text-slate-600 hover:bg-slate-100">
            Close
          </button>
          <button
            type="button"
            autoFocus
            onClick={onPickOnMap}
            className="rounded-full bg-brand-700 px-4 py-2 text-white hover:bg-brand-800"
          >
            Pick on map
          </button>
        </div>
      </section>
    </div>
  );
}
