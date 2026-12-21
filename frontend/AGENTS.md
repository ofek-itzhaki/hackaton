# Web app

Read [the shared rules](../AGENTS.md) first. Look and wording are in [DESIGN.md](../DESIGN.md). The interface is in English.

**Look**
- Build screens from `src/components/ui`. Open `/ui` to see every control. Never write a bare `<button>`, `<input>`, `<select>` or `<textarea>` in a feature.
- Style with Tailwind classes. Only the theme in `src/app/globals.css` exists: `text-sm`, `bg-subtle`, `rounded-sm`, `shadow-float`. No one-off values such as `w-[13px]`, no colour values, no new CSS file.
- An icon is a child of `Button`, before the label. An icon-only button has an `aria-label`.
- A control that is missing goes into `src/components/ui` and onto `/ui`, following [the add-ui-component skill](../.claude/skills/add-ui-component/SKILL.md). Do not install another component library.
- `src/app/legacy/*.css` is the old styling of the investigation screen. Delete from it when you rebuild a part, and lower the budget in `src/design.test.ts`. Never add to it.
- `src/components/blocks` holds finished composite pieces with their own styles. Use them, do not add to them.

**Server data**
- Types come from `src/generated/api.ts`. Requests go in `features/<domain>/api.ts`, keys and `queryOptions` in `queries.ts`, writes in `mutations.ts`.
- Every request variable is part of the query key. Pass `signal`. Do not copy server data into `useState`.
- After a write, refresh only the keys it changed. Search is a query even though it uses POST.
- `features/incidents/stream.ts` opens the only event stream of a run, and the only alert stream of an incident, and writes them to the query cache. Read them from there. Do not open another `EventSource`.

**The investigation screen**
- `features/investigation/` was imported from a prototype. `tour.jsx` draws the map and expects five findings in a fixed order: impact, gateways, network, storage, decision.
- Assume that any finding, sample or measurement can be absent. Show "Not measured", never a number from an example.
- `measured.ts` is the only place that reads the snapshot: which sample, which device stands out, and what is missing. Use it instead of reading `samples` yourself. Never take a conclusion from `incident.scenario`.
- Show clearly whether the person sees a replay, a running check or a stored result.
- Changing incident clears the previous answer and draft.

**Before you finish**
- New files are TypeScript. Do not convert the imported `.jsx` files along the way.
- Check 390 px and 1440 px, the keyboard, and reduced motion.
- `make e2e` needs the offline app running in another terminal: `MEASUREMENTS=recorded AGENT_ENGINE=rules GRAFANA_POLLING=false make dev`.
