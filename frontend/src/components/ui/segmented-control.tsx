"use client";

import * as React from "react";
import { cn } from "cn";
import { ToggleGroup as ToggleGroupPrimitive } from "radix-ui";

type Option<T extends string> = {
  value: T;
  label: React.ReactNode;
  /** How many items the view holds. */
  count?: number;
  disabled?: boolean;
};

/** Two to five views of the same thing. One is always chosen. */
function SegmentedControl<T extends string = string>({
  options,
  value,
  onChange,
  size = "md",
  fullWidth = false,
  className,
  ...props
}: {
  options: Option<T>[];
  value: T;
  onChange: (value: T) => void;
  size?: "sm" | "md";
  fullWidth?: boolean;
  className?: string;
  "aria-label": string;
}) {
  return (
    <ToggleGroupPrimitive.Root
      data-slot="segmented-control"
      type="single"
      value={value}
      // Radix clears the value when the chosen item is pressed again.
      onValueChange={(next) => next && onChange(next as T)}
      className={cn(
        "inline-flex items-center gap-0.5 rounded-sm bg-subtle p-0.5",
        fullWidth && "flex w-full",
        className,
      )}
      {...props}
    >
      {options.map((option) => (
        <ToggleGroupPrimitive.Item
          key={option.value}
          value={option.value}
          disabled={option.disabled}
          className={cn(
            "inline-flex items-center justify-center gap-1.5 rounded-[8px] px-3 text-sm font-medium whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground disabled:pointer-events-none disabled:opacity-40 data-[state=on]:bg-background data-[state=on]:text-foreground data-[state=on]:shadow-control",
            size === "sm" ? "h-7" : "h-8",
            fullWidth && "flex-1",
          )}
        >
          {option.label}
          {option.count != null && (
            <span className="text-xs font-normal text-muted-foreground tabular-nums">
              {option.count}
            </span>
          )}
        </ToggleGroupPrimitive.Item>
      ))}
    </ToggleGroupPrimitive.Root>
  );
}

export { SegmentedControl };
