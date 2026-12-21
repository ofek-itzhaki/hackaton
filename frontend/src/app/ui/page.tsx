"use client";

import { useState, type ReactNode } from "react";
import { DownloadIcon, PlusIcon, SearchIcon, Trash2Icon } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, Pressable } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  ContextMenu,
  ContextMenuContent,
  ContextMenuItem,
  ContextMenuTrigger,
} from "@/components/ui/context-menu";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { EmptyState } from "@/components/ui/empty";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import {
  HoverCard,
  HoverCardContent,
  HoverCardTrigger,
} from "@/components/ui/hover-card";
import { Input } from "@/components/ui/input";
import { Kbd, KbdGroup } from "@/components/ui/kbd";
import { NativeSelect } from "@/components/ui/native-select";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Progress } from "@/components/ui/progress";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { TagInput } from "@/components/ui/tag-input";
import { Textarea } from "@/components/ui/textarea";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";

function Section({
  title,
  note,
  children,
}: {
  title: string;
  note?: string;
  children: ReactNode;
}) {
  return (
    <section className="grid gap-3 border-t border-border py-6 sm:grid-cols-4">
      <div>
        <h2 className="text-base font-semibold">{title}</h2>
        {note && <p className="text-xs text-muted-foreground">{note}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-3 sm:col-span-3">
        {children}
      </div>
    </section>
  );
}

const swatches = [
  ["bg-foreground", "ink"],
  ["bg-muted-foreground", "muted"],
  ["bg-border-strong", "line-strong"],
  ["bg-border", "line"],
  ["bg-subtle", "subtle"],
  ["bg-canvas", "canvas"],
  ["bg-atlas", "atlas"],
  ["bg-atlas-soft", "atlas-soft"],
  ["bg-alert", "alert"],
  ["bg-destructive-soft", "destructive-soft"],
  ["bg-success", "success"],
  ["bg-success-soft", "success-soft"],
  ["bg-warning-mark", "warning-mark"],
  ["bg-warning-soft", "warning-soft"],
  ["bg-brand", "brand"],
];

/** Every shared control in one place. Open /ui before you build a screen. */
export default function Gallery() {
  const [view, setView] = useState("map");
  const [tags, setTags] = useState(["SW-01"]);
  const [on, setOn] = useState(true);
  return (
    <main className="h-dvh overflow-auto bg-background">
      <div className="mx-auto max-w-4xl px-6 py-10">
        <h1 className="font-display text-xl font-semibold">Relay controls</h1>
        <p className="mt-1 max-w-xl text-base text-muted-foreground">
          Everything a screen is built from. If what you need is not here, add
          it to <code className="font-mono text-sm">components/ui</code> and to
          this page, not to a feature.
        </p>

        <div className="mt-8">
          <Section title="Colour" note="Neutral first. Colour marks a state.">
            {swatches.map(([bg, name]) => (
              <div
                key={name}
                className="grid gap-1 text-2xs text-muted-foreground"
              >
                <span
                  className={"size-12 rounded-sm border border-border " + bg}
                />
                {name}
              </div>
            ))}
          </Section>

          <Section title="Text" note="Six sizes, nothing below 11px.">
            <div className="grid gap-1">
              <span className="font-display text-xl font-semibold">
                Library · text-xl
              </span>
              <span className="text-lg font-semibold">
                Writes slowed on one path · text-lg
              </span>
              <span className="text-base">Body text · text-base</span>
              <span className="text-sm font-medium">Label · text-sm</span>
              <span className="text-xs text-muted-foreground">
                Details and times · text-xs
              </span>
              <span className="text-2xs text-muted-foreground">
                Footnotes · text-2xs
              </span>
              <span className="font-mono text-sm">
                SW-01 · Eth1/7 · font-mono
              </span>
            </div>
          </Section>

          <Section title="Button" note="One primary per screen.">
            <Button>Run checks</Button>
            <Button variant="secondary">
              <DownloadIcon /> Download report
            </Button>
            <Button variant="ghost">Edit handoff</Button>
            <Button variant="destructive">
              <Trash2Icon /> Delete
            </Button>
            <Button loading>Run checks</Button>
            <Button disabled>Disabled</Button>
            <Button variant="link">SW-01</Button>
          </Section>
          <Section title="Button sizes" note="32, 40 and 48 pixels.">
            <Button size="sm">Small</Button>
            <Button size="md">Medium</Button>
            <Button size="lg">Large</Button>
            <Button size="icon-sm" variant="secondary" aria-label="Add">
              <PlusIcon />
            </Button>
            <Button size="icon" variant="ghost" aria-label="Search">
              <SearchIcon />
            </Button>
            <Button size="icon-sm" variant="atlas" aria-label="Send">
              <PlusIcon />
            </Button>
            <Pressable className="rounded-md border border-border px-3 py-2 text-sm">
              Pressable: a row or a tile
            </Pressable>
          </Section>

          <Section title="Badge" note="A state in a word or two.">
            <Badge>Neutral</Badge>
            <Badge tone="success" dot>
              Healthy
            </Badge>
            <Badge tone="warning">Paused</Badge>
            <Badge tone="danger" dot>
              Fault
            </Badge>
            <Badge tone="atlas" live>
              Live
            </Badge>
            <Badge tone="outline">Shared</Badge>
            <Badge size="md" tone="danger">
              2 open
            </Badge>
            <Badge shape="tag">SW-01</Badge>
          </Section>

          <Section title="Fields" note="A label above, a hint below.">
            <div className="grid w-full max-w-sm gap-4">
              <Field>
                <FieldLabel htmlFor="g-owner">Next owner</FieldLabel>
                <Input id="g-owner" placeholder="Team or on-call lead" />
              </Field>
              <Field>
                <FieldLabel htmlFor="g-tags">Tags</FieldLabel>
                <TagInput
                  id="g-tags"
                  value={tags}
                  onChange={setTags}
                  placeholder="Add tag"
                />
                <FieldDescription>Press Enter to add a tag.</FieldDescription>
              </Field>
              <Field>
                <FieldLabel htmlFor="g-note">Handoff note</FieldLabel>
                <Textarea
                  id="g-note"
                  placeholder="What still needs checking?"
                />
              </Field>
              <NativeSelect
                aria-label="Scope"
                size="sm"
                defaultValue="incident"
              >
                <option value="incident">INC-0043 only</option>
                <option value="shared">Shared</option>
              </NativeSelect>
            </div>
          </Section>

          <Section title="Choices">
            <label className="flex items-center gap-2 text-base">
              <Checkbox defaultChecked /> Review both gateway states
            </label>
            <label className="flex items-center gap-2 text-base">
              <Switch checked={on} onCheckedChange={setOn} /> Device previews
            </label>
            <SegmentedControl
              aria-label="Map view"
              value={view}
              onChange={setView}
              options={[
                { value: "map", label: "Topology" },
                { value: "routes", label: "Agent routes" },
              ]}
            />
          </Section>

          <Section title="Floating" note="Shadow only on layers that float.">
            <Tooltip>
              <TooltipTrigger asChild>
                <Button variant="secondary" size="sm">
                  Tooltip
                </Button>
              </TooltipTrigger>
              <TooltipContent>Fit view</TooltipContent>
            </Tooltip>
            <Popover>
              <PopoverTrigger asChild>
                <Button variant="secondary" size="sm">
                  Popover
                </Button>
              </PopoverTrigger>
              <PopoverContent align="start">
                <label className="flex items-center justify-between gap-2 text-sm">
                  Standby links <Switch defaultChecked />
                </label>
                <Separator />
                <span className="flex items-center justify-between text-xs text-muted-foreground">
                  Find a device
                  <KbdGroup>
                    <Kbd>⌘</Kbd>
                    <Kbd>K</Kbd>
                  </KbdGroup>
                </span>
              </PopoverContent>
            </Popover>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="secondary" size="sm">
                  Menu
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start">
                <DropdownMenuLabel>Investigation</DropdownMenuLabel>
                <DropdownMenuItem>Device explorer</DropdownMenuItem>
                <DropdownMenuItem>Compare samples</DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem>Check again</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
            <HoverCard>
              <HoverCardTrigger asChild>
                <Button variant="link">Hover card</Button>
              </HoverCardTrigger>
              <HoverCardContent>
                <b className="text-base">SW-01</b>
                <p className="text-xs text-muted-foreground">
                  Cisco Nexus · Eth1/7
                </p>
              </HoverCardContent>
            </HoverCard>
            <ContextMenu>
              <ContextMenuTrigger className="rounded-sm border border-dashed border-border px-3 py-1.5 text-sm text-muted-foreground">
                Right-click here
              </ContextMenuTrigger>
              <ContextMenuContent>
                <ContextMenuItem>Ask about SW-01</ContextMenuItem>
                <ContextMenuItem>Compare samples</ContextMenuItem>
              </ContextMenuContent>
            </ContextMenu>
            <Dialog>
              <DialogTrigger asChild>
                <Button variant="secondary" size="sm">
                  Dialog
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Delete runbook.md?</DialogTitle>
                  <DialogDescription>
                    Atlas will stop using this document.
                  </DialogDescription>
                </DialogHeader>
                <DialogFooter>
                  <Button variant="destructive">Delete</Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>
          </Section>

          <Section title="Surfaces">
            <Card className="w-72">
              <CardHeader>
                <CardTitle>Review checklist</CardTitle>
                <CardDescription>1 of 3 done</CardDescription>
              </CardHeader>
              <CardContent>
                <Progress value={33} />
              </CardContent>
            </Card>
            <Alert className="w-72">
              <AlertTitle>Telemetry is unavailable</AlertTitle>
              <AlertDescription>
                Showing the last stored result.
              </AlertDescription>
            </Alert>
            <Tabs defaultValue="report" className="w-72">
              <TabsList>
                <TabsTrigger value="report">Report</TabsTrigger>
                <TabsTrigger value="runs">Runs</TabsTrigger>
              </TabsList>
              <TabsContent
                value="report"
                className="text-sm text-muted-foreground"
              >
                The stored report.
              </TabsContent>
              <TabsContent
                value="runs"
                className="text-sm text-muted-foreground"
              >
                Earlier runs.
              </TabsContent>
            </Tabs>
            <Collapsible className="w-72">
              <CollapsibleTrigger asChild>
                <Button variant="ghost" size="sm">
                  Resolved · 3
                </Button>
              </CollapsibleTrigger>
              <CollapsibleContent className="text-sm text-muted-foreground">
                <p className="px-2.5 py-2">Folded rows slide open.</p>
              </CollapsibleContent>
            </Collapsible>
          </Section>

          <Section title="Waiting and empty">
            <Spinner />
            <div className="grid w-48 gap-2">
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-2/3" />
            </div>
            <EmptyState
              className="max-w-xs"
              title="No matching devices"
              text="Try a vendor name or a shorter device ID."
              action={
                <Button size="sm" variant="secondary">
                  Clear search
                </Button>
              }
            />
          </Section>
        </div>
      </div>
    </main>
  );
}
