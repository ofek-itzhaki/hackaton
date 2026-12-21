import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { cn } from "cn";

/**
 * How many events joined the incident. It pops and turns red when a new one
 * arrives, and turns grey again once the person opens the events.
 */
export function EventCount({
  count,
  seen,
}: {
  count: number | undefined;
  seen: boolean;
}) {
  // The count on arrival does not pop, only what arrives while the screen is open.
  const [initial, setInitial] = useState(count);
  if (
    count !== undefined &&
    initial !== count &&
    (initial === undefined || seen)
  )
    setInitial(count);
  if (!count) return null;
  const fresh = initial !== undefined && count > initial;
  return (
    <Badge
      key={count}
      tone={fresh ? "danger" : "neutral"}
      aria-hidden="true"
      className={cn(
        "min-w-5 px-1.5",
        fresh &&
          "animate-in zoom-in-50 duration-300 ease-out motion-reduce:animate-none",
      )}
    >
      {count}
    </Badge>
  );
}
