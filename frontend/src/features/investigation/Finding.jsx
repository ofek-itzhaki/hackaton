import { Button } from "@/components/ui/button";
import { labels } from "./ui";
import { vendors } from "./devices";
import { direction } from "../knowledge/direction";
import { Mixed } from "../knowledge/Mixed";

/**
 * What Atlas concluded about the station or device that is selected. Until the
 * run has reached it, it says so instead of guessing.
 */
export function Finding({
  known,
  follow,
  stage,
  device,
  finding,
  explanation,
  first,
  server,
  devices,
  inspect,
  select,
}) {
  const context = device?.id || labels[stage];
  if (!known)
    return (
      !follow &&
      stage > 0 && (
        <section className="guide" key={context}>
          <h2>{device ? device.id + " · " + device.status : labels[stage]}</h2>
          <p>Not checked yet.</p>
        </section>
      )
    );
  return (
    <section className="guide" key={context}>
      {(device || stage > 0) && (
        <div className="eyebrow">
          {device ? vendors[device.col] : labels[stage]}
        </div>
      )}
      <h2 dir={device ? undefined : direction(finding[0] ?? "")}>
        {device ? (
          device.id + " · " + device.status
        ) : (
          <Mixed text={finding[0] ?? ""} />
        )}
      </h2>
      <p className="finding-text" dir={direction(explanation ?? "")}>
        <Mixed text={explanation ?? ""} />
      </p>
      {stage === 0 && first && (
        <p>
          Check{" "}
          <Button
            variant="link"
            className="mention"
            onClick={() =>
              server
                ? inspect("sources")
                : select(
                    first.startsWith("CP") ? 1 : 2,
                    devices.find((d) => d.id === first).i,
                  )
            }
          >
            {first}
          </Button>{" "}
          first.
        </p>
      )}
      <p className="chat-links">
        <Button
          variant="link"
          className="mention"
          onClick={() => inspect("knowledge")}
        >
          Evidence
        </Button>
        {stage === 0 && (
          <Button
            variant="link"
            className="mention"
            onClick={() => inspect("snapshot")}
          >
            Samples
          </Button>
        )}
      </p>
    </section>
  );
}
