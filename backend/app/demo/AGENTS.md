# The offline demo

Read [the shared rules](../../../AGENTS.md) first.

- Everything that exists only with `DEMO=true` lives here: the fixed rules, the recorded measurements, the example incidents and documents, and the simulated optical reading.
- `wiring.py` builds the live services and puts the demo's parts in their place. Only `main.py` and `seed.py` choose it. No other file outside this folder may import `app.demo`, and `tests/test_architecture.py` checks it.
- `rules.py` explains a snapshot with fixed rules, and `readings.py` puts its measurements into words. They are not a fallback of the live agent.
- `recorded.py` replays the runs in `data/`. Its snapshot has the same shape as a live one.
- With `AGENT_ENGINE=llm` the demo runs the live agent on the recorded measurements.
- Say in every invented reading or document that it is simulated.
