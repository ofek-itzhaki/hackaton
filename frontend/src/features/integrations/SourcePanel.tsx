import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { integrationQueries } from "./queries";
import { topologyQueries } from "../topology/queries";

export function SourcePanel({ id }: { id: string }) {
  const sources = useQuery(integrationQueries.list());
  const [device, setDevice] = useState("SRV-01");
  const details = useQuery(topologyQueries.device(id, device));
  return (
    <div className="extension">
      {sources.isPending && <p>Loading sources…</p>}
      {(sources.error || details.error) && (
        <p role="alert">Source unavailable.</p>
      )}
      {sources.data?.map((s) => (
        <div className="doc" key={s.name}>
          <b>
            {s.name} · {s.mode}
          </b>
          <div className="row">
            {s.devices.map((key) => (
              <Button
                key={key}
                variant="secondary"
                size="sm"
                aria-pressed={key === device}
                onClick={() => setDevice(key)}
              >
                {key}
              </Button>
            ))}
          </div>
        </div>
      ))}
      {details.data && (
        <>
          <h2>
            {device} · {details.data.status}
          </h2>
          <pre>{JSON.stringify(details.data.facts, null, 2)}</pre>
        </>
      )}
    </div>
  );
}
