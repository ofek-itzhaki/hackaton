import type { ReactNode } from "react";
import { links } from "@/lib/route";

/** Navigation only. Actions on an incident live next to the chat. */
export function AppBar({
  children,
  mode,
}: {
  children?: ReactNode;
  /** Where the measurements on this page came from. */
  mode?: "recorded" | "live";
}) {
  const label =
    mode === "live"
      ? "Live data"
      : mode === "recorded"
        ? "Recorded data"
        : "Lab data";
  return (
    <header className="appbar">
      <a
        className="brand"
        href={links.home}
        aria-label="Relay, all datacenters"
      >
        <svg
          width="26"
          height="24"
          viewBox="0 0 28 26"
          fill="none"
          stroke="currentColor"
          strokeWidth="4"
          aria-hidden="true"
        >
          <path d="M1 19 10 4h6L7 19m6 3L23 5m-2 17 5-9" />
        </svg>
        Relay
      </a>
      {children && (
        <nav className="trail" aria-label="Breadcrumb">
          {children}
        </nav>
      )}
      <span className="spacer" />
      <span className="demo" data-short={label.split(" ")[0]}>
        {label}
      </span>
    </header>
  );
}
