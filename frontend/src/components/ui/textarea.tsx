import * as React from "react";
import { cn } from "cn";

/** Several lines of text. It grows with what is typed. */
function Textarea({
  className,
  bare = false,
  ...props
}: React.ComponentProps<"textarea"> & {
  /** No frame of its own, inside a box that draws one, such as the composer. */
  bare?: boolean;
}) {
  if (bare)
    return <textarea data-slot="textarea" className={className} {...props} />;
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "flex field-sizing-content min-h-20 w-full resize-none rounded-sm border border-input bg-background px-3 py-2 text-base text-foreground transition-colors placeholder:text-muted-foreground hover:border-border-strong disabled:pointer-events-none disabled:bg-subtle disabled:opacity-50 aria-invalid:border-alert",
        className,
      )}
      {...props}
    />
  );
}

export { Textarea };
