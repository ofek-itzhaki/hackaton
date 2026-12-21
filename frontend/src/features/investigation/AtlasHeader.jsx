import { useRef } from "react";
import { Button, Pressable } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EventCount } from "../incidents/EventCount";
import { panels } from "./devices";
import { AtlasFlight } from "./flight";
import { play } from "@/lib/sound";
import { SoundToggle } from "./SoundToggle";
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
  events,
}) {
  const open = (panel) => {
    play("tick");
    inspect(panel);
  };
  return (
    <>
      <div className="agent">
        <AtlasFlight {...flight} chatAction={chatAction} />
        <div>
          <strong>Atlas</strong>
          <Pressable
            className={"status " + runState}
            aria-live="polite"
            onClick={() => inspect("knowledge")}
            title="Show what Atlas checked"
          >
            <i aria-hidden="true">{mark}</i>
            {status}
          </Pressable>
        </div>
        <span className="spacer" />
        <SoundToggle />
        <Options inspect={inspect} hold={hold} again={again} />
      </div>
      <nav ref={tools} className="chat-tools" aria-label="Incident tools">
        <Button
          variant="ghost"
          size="sm"
          aria-label="Incident report"
          aria-expanded={sheet === "report"}
          className="px-2.5"
          onClick={() =>
            sheet === "report" ? closeSheet() : open("report")
          }
        >
          <Icon name="report" />
          Report
        </Button>
        <Button
          variant="ghost"
          size="sm"
          aria-label="Knowledge"
          aria-expanded={sheet === "knowledge"}
          className="px-2.5"
          onClick={() =>
            sheet === "knowledge" ? closeSheet() : open("knowledge")
          }
        >
          <Icon name="link" />
          Knowledge
        </Button>
        <Button
          variant="ghost"
          size="sm"
          aria-label={events ? "Events, " + events : "Events"}
          aria-expanded={sheet === "events"}
          className="px-2.5"
          onClick={() =>
            sheet === "events" ? closeSheet() : open("events")
          }
        >
          <Icon name="list" />
          Events
          <EventCount count={events} seen={sheet === "events"} />
        </Button>
      </nav>
    </>
  );
}

export function Options({ inspect, hold, again }) {
  const selected = useRef(null);
  return (
    <DropdownMenu
      onOpenChange={(open) => {
        if (open) hold();
      }}
    >
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon-sm" aria-label="Investigation menu">
          <svg viewBox="0 0 20 16" fill="currentColor" aria-hidden="true">
            {[4, 10, 16].map((x) => (
              <circle key={x} cx={x} cy="8" r="1.5" />
            ))}
          </svg>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="w-56"
        onCloseAutoFocus={() => {
          // Let the menu return focus first, then transfer it to the panel.
          const panel = selected.current;
          selected.current = null;
          if (panel) requestAnimationFrame(() => inspect(panel));
        }}
      >
        <DropdownMenuLabel>Investigation</DropdownMenuLabel>
        {["alerts", "devices", "snapshot", "sources"].map((id) => (
          <DropdownMenuItem key={id} onSelect={() => (selected.current = id)}>
            {panels[id]}
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => inspect("notes")}>
          {panels.notes}
        </DropdownMenuItem>
        {again && (
          <DropdownMenuItem onSelect={again}>Check again</DropdownMenuItem>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
