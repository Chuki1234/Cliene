"use client";

import type { Mode } from "@/lib/sessions";

const OPTIONS = [
  { value: "creative" as const, label: "Creative", hint: "từ ý tưởng" },
  { value: "clone" as const, label: "Clone", hint: "từ trang có sẵn" },
];

/** Segmented control with a sliding thumb: the selection moves, the layout never does.
 * `compact`: in the sidebar and the header, names only. */
export function ModeSwitch({ mode, setMode, compact = false, id = "option" }: {
  mode: Mode; setMode: (m: Mode) => void; compact?: boolean; id?: string;
}) {
  return (
    <div className={`relative grid w-full grid-cols-2 border border-line bg-surface p-1 text-sm ${compact ? "rounded-xl" : "mx-auto max-w-sm rounded-full"}`}
      role="radiogroup" aria-label="Chế độ">
      <span className={`seg-thumb absolute inset-y-1 left-1 w-[calc(50%-4px)] bg-elevated shadow-card ${compact ? "rounded-lg" : "rounded-full"}`} aria-hidden
        style={{ transform: mode === "clone" ? "translateX(100%)" : "translateX(0)" }} />
      {OPTIONS.map((o) => (
        <button key={o.value} type="button" role="radio" aria-checked={mode === o.value} onClick={() => setMode(o.value)}
          data-swarm-id={`${id}-${o.value}`} data-swarm-role="button"
          className={`relative z-10 flex items-center justify-center gap-1.5 rounded-full px-3 outline-none transition-colors duration-200 focus-visible:ring-2 focus-visible:ring-accent ${compact ? "h-9" : "h-10"} ${mode === o.value ? "font-medium text-fg" : "text-fg-2 hover:text-fg"}`}>
          {o.label}{!compact && <span className="hidden text-fg-3 sm:inline">· {o.hint}</span>}
        </button>
      ))}
    </div>
  );
}
