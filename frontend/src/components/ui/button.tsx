import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "cn";
import { Slot } from "radix-ui";
import { Spinner } from "./spinner";

/*
 * DESIGN.md, "היררכיית פעולות". At most one primary button on a screen.
 * Heights are 32, 40 and 48. The label never changes size while a request runs.
 */
const buttonVariants = cva(
  "relative inline-flex shrink-0 items-center justify-center border border-transparent font-medium whitespace-nowrap select-none transition-[background-color,border-color,color,opacity,transform] duration-150 active:scale-[0.97] disabled:pointer-events-none disabled:opacity-40 aria-busy:opacity-100 [&_svg]:pointer-events-none [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        /** The one main action of the screen. */
        primary: "bg-primary text-primary-foreground hover:bg-primary-hover",
        /** Any other action that needs to be seen. */
        secondary:
          "border-border bg-background text-foreground shadow-control hover:bg-subtle aria-expanded:bg-subtle aria-pressed:border-primary aria-pressed:bg-subtle",
        /** Navigation and tools: a label until hovered. */
        ghost:
          "text-muted-foreground hover:bg-subtle hover:text-foreground aria-expanded:bg-subtle aria-expanded:text-foreground aria-pressed:bg-subtle aria-pressed:text-foreground",
        /** Deleting, and nothing else. */
        destructive:
          "bg-destructive-soft text-destructive hover:bg-[color-mix(in_srgb,var(--danger-soft)_88%,var(--danger))]",
        /** Speaking to Atlas: the send button of a composer. */
        atlas:
          "rounded-full bg-atlas text-white hover:bg-atlas-foreground disabled:bg-subtle disabled:text-muted-foreground disabled:opacity-100",
        /** A word inside a sentence that opens something. */
        link: "h-auto rounded-xs border-0 p-0 font-semibold text-foreground underline decoration-border-strong decoration-dotted underline-offset-4 hover:decoration-solid active:scale-100",
      },
      size: {
        sm: "h-8 gap-1.5 rounded-sm px-3 text-sm [&_svg:not([class*='size-'])]:size-4",
        md: "h-10 gap-2 rounded-sm px-4 text-base [&_svg:not([class*='size-'])]:size-[18px]",
        lg: "h-12 gap-2.5 rounded-sm px-5 text-base [&_svg:not([class*='size-'])]:size-5",
        /** Icon only. Give it an aria-label. */
        "icon-sm": "size-8 rounded-sm [&_svg:not([class*='size-'])]:size-4",
        icon: "size-10 rounded-sm [&_svg:not([class*='size-'])]:size-[18px]",
      },
    },
    compoundVariants: [
      { variant: "atlas", className: "rounded-full" },
      {
        variant: "link",
        className: "h-auto rounded-xs px-0 text-[length:inherit]",
      },
    ],
    defaultVariants: { variant: "primary", size: "md" },
  },
);

type ButtonProps = React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    /** Renders the child instead of a button, for a link that looks like one. */
    asChild?: boolean;
    /** Shows progress, keeps the width and blocks a second click. */
    loading?: boolean;
  };

function Button({
  className,
  variant = "primary",
  size = "md",
  asChild = false,
  loading = false,
  disabled,
  type = "button",
  children,
  ...props
}: ButtonProps) {
  const Comp = asChild ? Slot.Root : "button";
  return (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      type={asChild ? undefined : type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    >
      {loading ? (
        <>
          <Spinner className="absolute" />
          <span className="invisible inline-flex items-center gap-[inherit]">
            {children}
          </span>
        </>
      ) : (
        children
      )}
    </Comp>
  );
}

/**
 * A clickable area that draws itself: a device on the map, a row, a card.
 * It only adds what every control shares. For an action, use Button.
 */
function Pressable({
  className,
  type = "button",
  ...props
}: React.ComponentProps<"button">) {
  return (
    <button
      data-slot="pressable"
      type={type}
      className={cn("cursor-pointer disabled:cursor-default", className)}
      {...props}
    />
  );
}

export { Button, Pressable, buttonVariants };
