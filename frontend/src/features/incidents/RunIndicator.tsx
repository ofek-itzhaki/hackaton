import { useQuery } from "@tanstack/react-query";
import { useState, useEffect } from "react";
import { incidentQueries } from "./queries";

// Observe the same list as the drawer. Opening the drawer acknowledges the latest run.
export function RunIndicator({ id, open }: { id: string; open: boolean }) {
  const latest = useQuery({
    ...incidentQueries.runs(id),
    select: (rows) => rows[0] ?? null,
    refetchInterval: open ? false : 4000,
  });
  const [seen, setSeen] = useState<string | null | undefined>();
  const current = latest.data?.id ?? null;
  useEffect(() => {
    if (latest.isSuccess && (seen === undefined || open)) setSeen(current);
  }, [open, current, seen, latest.isSuccess]);
  if (!latest.data || open) return null;
  const active = latest.data.status === "running";
  if (!active && (seen === undefined || seen === current)) return null;
  const label = active ? "Investigation running" : "New investigation";
  return (
    <span
      className="run-indicator"
      role="status"
      title={label}
      aria-label={label}
    />
  );
}
