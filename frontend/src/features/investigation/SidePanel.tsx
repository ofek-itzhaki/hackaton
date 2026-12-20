import { useEffect, useRef, type ReactNode } from "react";

export type SheetTab = "runs" | "report";

const tabs: [SheetTab, string][] = [
  ["runs", "Runs"],
  ["report", "Report"],
];

/** The panel that slides in between the map and the chat. */
export function SidePanel({
  open,
  tab,
  onTab,
  onClose,
  children,
}: {
  open: boolean;
  tab: SheetTab | null;
  onTab: (tab: SheetTab) => void;
  onClose: () => void;
  children: ReactNode;
}) {
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    if (open) panel.current?.focus({ preventScroll: true });
  }, [open]);
  return (
    <section
      ref={panel}
      className="sheet"
      aria-label="Runs and report"
      data-open={open ? "" : undefined}
      inert={!open}
      tabIndex={-1}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          e.stopPropagation();
          onClose();
        }
      }}
    >
      <div className="sheet-inner">
        <header className="sheet-head">
          <div className="sheet-tabs" role="tablist" aria-label="Panel">
            {tabs.map(([key, label]) => (
              <button
                key={key}
                role="tab"
                id={"sheet-tab-" + key}
                aria-selected={tab === key}
                aria-controls="sheet-body"
                tabIndex={tab === key ? 0 : -1}
                onClick={() => onTab(key)}
                onKeyDown={(e) => {
                  if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
                    const next = key === "runs" ? "report" : "runs";
                    onTab(next);
                    document.getElementById("sheet-tab-" + next)?.focus();
                  }
                }}
              >
                {label}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="ctrl sheet-close"
            aria-label="Close panel"
            onClick={onClose}
          >
            <svg
              aria-hidden="true"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
            >
              <path d="M6 6l12 12M18 6 6 18" />
            </svg>
          </button>
        </header>
        <div
          className="sheet-body"
          id="sheet-body"
          role="tabpanel"
          aria-labelledby={tab ? "sheet-tab-" + tab : undefined}
          key={tab}
        >
          {children}
        </div>
      </div>
    </section>
  );
}

export type AtlasNote = {
  key: string;
  /** Where the note sits: a device index (0–5), or "path" for the storage path. */
  anchor: number | "path";
  bad: boolean;
  /** The check could not be made, so this is neither good nor bad. */
  open?: boolean;
  text: string;
  origin: string;
  pick: () => void;
};

/**
 * Conclusions Atlas has reached, pinned on the map next to the device they are
 * about. Each anchor shows its latest note; older ones are counted.
 */
export function MapNotes({ notes }: { notes: AtlasNote[] }) {
  const groups = new Map<number | "path", AtlasNote[]>();
  for (const note of notes)
    groups.set(note.anchor, [...(groups.get(note.anchor) ?? []), note]);
  return (
    <ol className="pins" aria-label="Atlas notes">
      {[...groups].map(([anchor, list]) => {
        const note = list[list.length - 1];
        const older = list.slice(0, -1);
        const row = anchor === "path" ? 0 : anchor % 2;
        const col = anchor === "path" ? 0 : Math.floor(anchor / 2);
        return (
          <li
            key={String(anchor)}
            className="pin"
            data-slot={anchor === "path" ? "path" : row ? "side" : "below"}
            style={{
              left: anchor === "path" ? "68%" : 14 + col * 36 + "%",
              top: row ? "76.19%" : "20%",
            }}
          >
            <button
              type="button"
              key={note.key}
              className="pin-card"
              data-tone={note.open ? "open" : note.bad ? "issue" : "normal"}
              aria-label={"Atlas note · " + note.origin + " · " + note.text}
              title={[...older.map((o) => o.text), note.origin].join("\n")}
              onClick={note.pick}
            >
              <span className="pin-head">
                <i aria-hidden="true">
                  {note.open ? "?" : note.bad ? "!" : "✓"}
                </i>
                <b>{note.origin}</b>
              </span>
              <span className="pin-text" dir="auto">
                {note.text}
              </span>
              <span className="pin-sweep" aria-hidden="true" />
            </button>
            {older.length > 0 && (
              <span className="pin-more" aria-hidden="true">
                +{older.length}
              </span>
            )}
          </li>
        );
      })}
    </ol>
  );
}
