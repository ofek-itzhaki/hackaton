import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Skeleton } from "@/components/ui/skeleton";
import {
  LabDrawing,
  Legend,
  layout,
  planes,
  styles,
  type LabLink,
  type Mark,
  type Plane,
} from "../topology/LabDrawing";
import { topologyQueries } from "../topology/queries";
import { connectionQueries } from "./queries";

function far(link: LabLink, id: string) {
  return link.source === id
    ? { other: link.target, mine: link.source_port, theirs: link.target_port }
    : { other: link.source, mine: link.target_port, theirs: link.source_port };
}

/** The lab as it was designed, one plane at a time: devices, cables and ports. */
export function LabTopology() {
  const design = useQuery(topologyQueries.architecture());
  const components = useQuery(connectionQueries.components());
  const [plane, setPlane] = useState<Plane>("data");
  const [selected, setSelected] = useState<string | null>(null);

  if (design.error)
    return (
      <Card className="items-center gap-2 px-4 text-center">
        <p role="alert" className="text-muted-foreground">
          The topology did not load.
        </p>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => void design.refetch()}
        >
          Retry
        </Button>
      </Card>
    );
  if (!design.data) return <Skeleton className="h-96 w-full" />;

  const { devices, links: all, site } = design.data;
  const marks: Record<string, Mark> = Object.fromEntries(
    (components.data ?? [])
      .filter((c) => c.connection)
      .map((c) => [c.id, { tone: "success", label: "MCP server connected" }]),
  );
  const map = layout(plane, devices, all);
  const current = planes.find((p) => p.value === plane)!;
  const focus = selected && map.placed.has(selected) ? selected : null;
  const device = focus ? map.placed.get(focus) : undefined;

  return (
    <div className="flex flex-col gap-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <p className="max-w-xl text-base text-muted-foreground">
          The cabling of {site} as the lab was designed: racks C01 (side A) and
          C02 (side B). Every incident map draws these devices. Select a device
          to see its ports.
        </p>
        <SegmentedControl
          aria-label="Plane"
          value={plane}
          onChange={setPlane}
          options={planes.map((p) => ({
            value: p.value,
            label: p.label,
            count: layout(p.value, devices, all).placed.size,
          }))}
        />
      </header>

      <Card className="gap-0 overflow-hidden py-0">
        <div className="overflow-x-auto p-4">
          <LabDrawing
            map={map}
            focus={focus}
            onSelect={setSelected}
            marks={marks}
          />
        </div>
        <Legend
          map={map}
          className="border-t border-border bg-subtle px-4 py-2.5"
        />
      </Card>

      <p className="text-sm text-muted-foreground">{current.note}</p>

      {device && (
        <Card className="gap-3 px-4 py-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge shape="tag" size="md" tone="outline">
              {device.id}
            </Badge>
            <span className="font-semibold">{device.name}</span>
            <span className="text-sm text-muted-foreground">
              {[
                device.model,
                device.rack && `${device.rack} ${device.unit}`,
                device.mgmt_ip,
              ]
                .filter(Boolean)
                .join(" · ")}
            </span>
          </div>
          {device.note && (
            <p className="text-sm text-muted-foreground">{device.note}</p>
          )}
          <ul className="divide-y divide-border rounded-sm border border-border">
            {map.links
              .filter((l) => l.source === device.id || l.target === device.id)
              .map((l, i) => {
                const end = far(l, device.id);
                return (
                  <li
                    key={i}
                    className="flex flex-wrap items-center gap-x-3 gap-y-0.5 px-3 py-2 text-sm"
                  >
                    <span className="w-28 shrink-0 font-mono text-xs">
                      {end.mine ?? "—"}
                    </span>
                    <span className="min-w-0 flex-1">
                      {map.placed.get(end.other)?.name ?? end.other}
                      {end.theirs && (
                        <span className="font-mono text-xs text-muted-foreground">
                          {" "}
                          {end.theirs}
                        </span>
                      )}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {l.label ?? styles[l.kind].label}
                    </span>
                  </li>
                );
              })}
          </ul>
        </Card>
      )}
    </div>
  );
}
