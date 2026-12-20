import * as React from "react";
import { cn } from "cn";
import { ChevronDownIcon } from "lucide-react";

type NativeSelectProps = Omit<React.ComponentProps<"select">, "size"> & {
  size?: "sm" | "md";
};

/** The browser's own menu, which works everywhere. Use it for a short list of choices. */
function NativeSelect({ className, size = "md", ...props }: NativeSelectProps) {
  return (
    <div
      data-slot="native-select-wrapper"
      className={cn(
        "relative w-fit max-w-full has-[select:disabled]:opacity-50",
        className,
      )}
    >
      <select
        data-slot="native-select"
        data-size={size}
        className="h-10 w-full min-w-0 cursor-pointer appearance-none rounded-sm border border-input bg-background pr-8 pl-3 text-base font-medium text-foreground shadow-control transition-colors hover:bg-subtle disabled:pointer-events-none aria-invalid:border-alert data-[size=sm]:h-8 data-[size=sm]:text-sm"
        {...props}
      />
      <ChevronDownIcon
        aria-hidden="true"
        className="pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2 text-muted-foreground"
      />
    </div>
  );
}

export { NativeSelect };
