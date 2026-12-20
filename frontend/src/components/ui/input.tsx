import * as React from "react";
import { cn } from "cn";

/** One line of text. Put it in a Field to give it a label. */
function Input({
  className,
  type,
  bare = false,
  ...props
}: React.ComponentProps<"input"> & {
  /** No frame of its own, inside a box that draws one, such as a search pill. */
  bare?: boolean;
}) {
  if (bare)
    return (
      <input type={type} data-slot="input" className={className} {...props} />
    );
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "h-10 w-full min-w-0 rounded-sm border border-input bg-background px-3 text-base text-foreground transition-colors placeholder:text-muted-foreground hover:border-border-strong disabled:pointer-events-none disabled:bg-subtle disabled:opacity-50 aria-invalid:border-alert",
        "file:mr-3 file:h-full file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-foreground",
        className,
      )}
      {...props}
    />
  );
}

export { Input };
