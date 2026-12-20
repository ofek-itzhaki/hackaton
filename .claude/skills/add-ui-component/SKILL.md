---
name: add-ui-component
description: Use when a Relay screen needs a control that src/components/ui does not have, or when changing how a shared control looks, such as "add a date picker", "we need a slider / combobox / toast", "restyle the buttons", "the lint says use a component from components/ui", or when a file is added to frontend/src/components/ui. Not for building a screen from existing controls (read frontend/AGENTS.md), and not for the composite pieces in components/blocks.
---

# Add or change a shared control

Relay has one set of controls in `frontend/src/components/ui`. Every screen is built from it, so a change here changes every screen. Read first: `DESIGN.md` (the decided look), `frontend/AGENTS.md`, and `frontend/src/app/globals.css` (the only values that exist).

## 1. Check that it is missing

Open `/ui` in the running app, or read `frontend/src/app/ui/page.tsx`. If a control does the job with a different variant or size, use it. If it nearly does, add a variant to it. A second control for the same job is how the look splits.

## 2. Get the behaviour from shadcn

Run from `frontend/`:

```sh
pnpm dlx shadcn@latest add <name> < /dev/null
```

It writes `src/components/ui/<name>.tsx` on Radix, which brings keyboard and screen-reader behaviour. If shadcn has no such component, write it on `radix-ui` in the same folder. Do not install another component library.

## 3. Restyle it to Relay

The generated file uses shadcn's look. Change it before anything uses it:

| Generated | Relay |
|---|---|
| `dark:*` classes | Delete. There is no dark theme. |
| `rounded-md`, `rounded-lg` | `rounded-sm` for a control, `rounded-md` for a card, `rounded-xs` for a small tag |
| `shadow-sm`, `shadow-md`, `shadow-lg` | `shadow-control` on a control, `shadow-float` on a floating layer, none on a surface that does not float |
| `text-[0.8rem]`, `md:text-sm` | `text-sm`, or `text-base` for body text |
| `outline-none`, `focus-visible:ring-*`, `focus-visible:border-ring` | Delete on anything focusable. The focus ring comes from `globals.css`. |
| `h-9` and other heights | 32, 40 or 48: `h-8`, `h-10`, `h-12` |
| `bg-primary` on a choice that is on | Keep. Violet (`atlas`) is never a control. |
| `size="default"`, `variant="outline"` on a `Button` inside it | `size="md"`, `variant="secondary"` |

Colour marks a state: `alert` and `destructive` for a fault, `success`, `warning`, `atlas` for what Atlas does. Everything else is neutral.

## 4. Show it on /ui

Add it to `frontend/src/app/ui/page.tsx` in the section it belongs to, in each variant and state. `src/design.test.ts` fails when a file in `components/ui` is not shown there.

## 5. Check

```sh
make check
```

Then open `/ui` at 1440 px and 390 px. Reach the control with Tab and see the blue focus ring. Use it with the keyboard alone.

## Never

- Never add a CSS file, a colour value or a one-off size such as `w-[13px]`. If the design needs a new value, add it to `globals.css` and to `DESIGN.md` in the same change, and say so in the merge request.
- Never add `eslint-disable` to pass the control rules. The rule says which component to use.
- Never restyle a shared control from a feature with a long `className`. Add a variant here.
