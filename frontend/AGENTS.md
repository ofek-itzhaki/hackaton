# Web app

Read [the shared rules](../AGENTS.md) first. Look and wording are in [DESIGN.md](../DESIGN.md). The interface is in English.

**Server data**
- Types come from `src/generated/api.ts`. Requests go in `features/<domain>/api.ts`, keys and `queryOptions` in `queries.ts`, writes in `mutations.ts`.
- Every request variable is part of the query key. Pass `signal`. Do not copy server data into `useState`.
- After a write, refresh only the keys it changed. Search is a query even though it uses POST.
- `features/incidents/stream.ts` opens the only event stream of a run and writes it to the query cache. Read it from there. Do not open a second `EventSource`.

**The investigation screen**
- `features/investigation/` was imported from a prototype. `tour.jsx` draws the map and expects five findings in a fixed order: impact, gateways, network, storage, decision.
- Assume that any finding, sample or measurement can be absent. Show "Not measured", never a number from an example.
- `measured.ts` is the only place that reads the snapshot: which sample, which device stands out, and what is missing. Use it instead of reading `samples` yourself. Never take a conclusion from `incident.scenario`.
- Show clearly whether the person sees a replay, a running check or a stored result.
- Changing incident clears the previous answer and draft.

**Before you finish**
- New files are TypeScript. Do not convert the imported `.jsx` files along the way.
- Check 390 px and 1440 px, the keyboard, and reduced motion.
- `make e2e` needs `make demo` running in another terminal.
