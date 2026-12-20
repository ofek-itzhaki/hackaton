import { Button } from "@/components/ui/button";
import { DropdownMenu } from "@/components/ui/dropdown-menu";
import { panels } from "./devices";
import { AtlasFlight } from "./flight";
import { Icon } from "./ui";

/** Atlas, what it is doing now, and the tools of the incident. */
export function AtlasHeader({
  flight,
  chatAction,
  runState,
  mark,
  status,
  inspect,
  hold,
  again,
  sheet,
  closeSheet,
  tools,
}) {
  return (
    <>
      <div className="agent">
        <AtlasFlight {...flight} chatAction={chatAction} />
        <div>
          <strong>Atlas</strong>
          <button
            className={"status " + runState}
            aria-live="polite"
            onClick={() => inspect("knowledge")}
            title="Show what Atlas checked"
          >
            <i aria-hidden="true">{mark}</i>
            {status}
          </button>
        </div>
        <span className="spacer" />
        <Options inspect={inspect} hold={hold} again={again} />
      </div>
      <nav ref={tools} className="chat-tools" aria-label="Incident tools">
        <Button
          variant="ghost"
          size="sm"
          aria-label="Incident report"
          aria-expanded={sheet === "report"}
          icon={<Icon name="report" />}
          onClick={() =>
            sheet === "report" ? closeSheet() : inspect("report")
          }
        >
          Report
        </Button>
        <Button
          variant="ghost"
          size="sm"
          aria-label="Knowledge"
          aria-expanded={sheet === "knowledge"}
          icon={<Icon name="link" />}
          onClick={() =>
            sheet === "knowledge" ? closeSheet() : inspect("knowledge")
          }
        >
          Knowledge
        </Button>
      </nav>
    </>
  );
}

export function Options({ inspect, hold, again }) {
  return (
    <DropdownMenu
      align="end"
      width={218}
      title="Investigation"
      onOpenChange={(open) => {
        if (open) hold();
      }}
      trigger={({ triggerProps }) => (
        <button
          className="ctrl"
          aria-label="Investigation menu"
          {...triggerProps}
        >
          <svg width="20" height="16" viewBox="0 0 20 16" fill="currentColor">
            {[4, 10, 16].map((x) => (
              <circle key={x} cx={x} cy="8" r="1.5" />
            ))}
          </svg>
        </button>
      )}
      items={[
        ...["devices", "snapshot", "sources", "notes"].map((id) => ({
          label: panels[id],
          divider: id === "notes",
          onSelect: () => inspect(id),
        })),
        ...(again ? [{ label: "Check again", onSelect: again }] : []),
      ]}
    />
  );
}
