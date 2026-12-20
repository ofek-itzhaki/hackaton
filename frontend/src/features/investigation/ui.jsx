import { Pressable } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";

/** The five stations of an investigation, in the order the map visits them. */
export const labels = ["Impact", "Gateways", "Switches", "Storage", "Decision"];

export const glyphs = {
  report: "M5 3h10l4 4v14H5z M14 3v6h5 M9 13h6 M9 17h5",
  arrow: "M12 19V5m-6 6 6-6 6 6",
  right: "M9 6l6 6-6 6",
  down: "M6 9l6 6 6-6",
  fit: "M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5",
  minus: "M5 12h14",
  plus: "M5 12h14M12 5v14",
  pause: "M8 5v14M16 5v14",
  play: "M7 4l12 8-12 8Z",
  replay: "M3 5v6h6M3.2 11a9 9 0 1 1 2.5 7.4",
  cross: "M6 6l12 12M18 6 6 18",
  check: "M5 13l4 4L19 7",
  target:
    "M12 2v4m0 12v4M2 12h4m12 0h4M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  link: "M6 7h3a3 3 0 0 1 3 3v4a3 3 0 0 0 3 3h3M2 5h4v4H2zM18 15h4v4h-4z",
  reply: "M6 17 18 5M7 5h11v11",
  list: "M8 6h12M8 12h12M8 18h12M3 6h.5M3 12h.5M3 18h.5",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
};
export function Icon({ name, size = 16 }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      viewBox="0 0 24 24"
    >
      <path d={glyphs[name]} />
    </svg>
  );
}
export function Control({ name, label, action, disabled, children }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Pressable
          className="ctrl"
          aria-label={label}
          disabled={disabled}
          onClick={action}
        >
          {children || <Icon name={name} size={17} />}
        </Pressable>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}
