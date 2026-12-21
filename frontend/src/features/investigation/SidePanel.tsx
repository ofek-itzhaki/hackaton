import { Button, Pressable } from "@/components/ui/button";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { direction } from "../knowledge/direction";

/** The report, or what Atlas used, slides in next to the chat. */
export function SidePanel({
  title,
  open,
  focus,
  onClose,
  children,
}: {
  title: string;
  open: boolean;
  /** Only a panel the reader asked for takes the keyboard. */
  focus: boolean;
  onClose: () => void;
  children: ReactNode;
}) {
  const panel = useRef<HTMLElement>(null);
  useEffect(() => {
    if (open && focus) panel.current?.focus({ preventScroll: true });
  }, [open, focus]);
  return (
    <section
      ref={panel}
      className="sheet"
      aria-label={title}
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
          <b>{title}</b>
          <Button
            variant="ghost"
            size="icon-sm"
            className="sheet-close"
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
          </Button>
        </header>
        <div className="sheet-body" key={title}>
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
export function MapNotes({
  notes,
  columns = [14, 50, 86],
}: {
  notes: AtlasNote[];
  /** Left edge of each column of devices, in percent of the map. */
  columns?: number[];
}) {
  // Notes that were there when the map opened stay put. Only new ones land.
  const [before] = useState(() => new Set(notes.map((n) => n.key)));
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
              left:
                anchor === "path"
                  ? (columns[1] + columns[2]) / 2 + "%"
                  : row
                    ? columns[col] + "%"
                    : // Keeps the first note inside a narrow map.
                      `max(${columns[col]}%, 100px)`,
              top: row ? "76.19%" : "20%",
            }}
          >
            <Pressable
              key={note.key}
              className="pin-card"
              data-still={before.has(note.key) || undefined}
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
              <span className="pin-text" dir={direction(note.text)}>
                {note.text}
              </span>
              <span className="pin-sweep" aria-hidden="true" />
            </Pressable>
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
