"use client";

import * as React from "react";
import { cn } from "cn";
import { XIcon } from "lucide-react";
import { Badge } from "./badge";

/** A short list of words. Enter or a comma adds one, Backspace removes the last. */
function TagInput({
  value,
  onChange,
  placeholder,
  max = 12,
  className,
  ...props
}: Omit<React.ComponentProps<"input">, "value" | "onChange"> & {
  value: string[];
  onChange: (tags: string[]) => void;
  max?: number;
}) {
  const [draft, setDraft] = React.useState("");
  const add = () => {
    const tag = draft.trim();
    if (tag && !value.includes(tag) && value.length < max)
      onChange([...value, tag]);
    setDraft("");
  };
  return (
    <div
      data-slot="tag-input"
      className={cn(
        "flex min-h-10 w-full flex-wrap items-center gap-1.5 rounded-sm border border-input bg-background px-2 py-1.5 transition-colors hover:border-border-strong has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-offset-2 has-[input:focus-visible]:outline-ring",
        className,
      )}
    >
      {value.map((tag) => (
        <Badge key={tag} shape="tag" size="md" className="gap-1 pr-1">
          {tag}
          <button
            type="button"
            aria-label={"Remove " + tag}
            className="inline-flex size-4 cursor-pointer items-center justify-center rounded-xs p-0 hover:text-foreground"
            onClick={() => onChange(value.filter((t) => t !== tag))}
          >
            <XIcon className="size-3" />
          </button>
        </Badge>
      ))}
      <input
        className="h-6 min-w-20 flex-1 border-0 bg-transparent p-0 text-base text-foreground outline-none placeholder:text-muted-foreground"
        value={draft}
        placeholder={value.length ? "Add more…" : placeholder}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={add}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === ",") {
            e.preventDefault();
            add();
          } else if (e.key === "Backspace" && !draft && value.length)
            onChange(value.slice(0, -1));
        }}
        {...props}
      />
    </div>
  );
}

export { TagInput };
