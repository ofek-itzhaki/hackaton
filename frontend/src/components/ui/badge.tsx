import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "cn";

/*
 * A state in one or two words. The tone is never the only signal:
 * the text says what it is. Violet belongs to Atlas, red to a fault.
 */
const badgeVariants = cva(
  "inline-flex w-fit shrink-0 items-center justify-center rounded-full font-medium whitespace-nowrap tabular-nums [&>svg]:pointer-events-none [&>svg]:size-3",
  {
    variants: {
      tone: {
        neutral: "bg-subtle text-muted-foreground",
        success: "bg-success-soft text-success",
        warning: "bg-warning-soft text-warning",
        danger: "bg-destructive-soft text-destructive",
        atlas: "bg-atlas-soft text-atlas-foreground",
        outline: "border border-border bg-background text-foreground",
      },
      size: {
        sm: "h-5 gap-1 px-2 text-2xs",
        md: "h-[22px] gap-[5px] px-2.5 text-xs",
      },
      /** `tag` is for an identifier such as SW-01 or a file extension. */
      shape: { pill: "", tag: "rounded-xs font-mono" },
    },
    defaultVariants: { tone: "neutral", size: "sm", shape: "pill" },
  },
);

type BadgeProps = React.ComponentProps<"span"> &
  VariantProps<typeof badgeVariants> & {
    /** A dot in the tone's colour before the text. */
    dot?: boolean;
    /** The dot pulses: this is happening now. */
    live?: boolean;
  };

function Badge({
  className,
  tone = "neutral",
  size = "sm",
  shape = "pill",
  dot = false,
  live = false,
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      data-slot="badge"
      data-tone={tone}
      className={cn(badgeVariants({ tone, size, shape }), className)}
      {...props}
    >
      {(dot || live) && (
        <span
          aria-hidden="true"
          className={cn(
            "size-1.5 rounded-full bg-current",
            live && "animate-pulse",
          )}
        />
      )}
      {children}
    </span>
  );
}

export { Badge, badgeVariants };
