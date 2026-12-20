# Investigation and answers

Read [the shared rules](../../../../AGENTS.md) first.

`rules.py` explains a snapshot with fixed rules, and `readings.py` puts its measurements into words. It is the offline option and the fallback when the model fails, so keep it working. The model option goes in `investigator.py` and is connected in `service.py`.

**`investigate`**
- Yield each `Step` when it happens. The map and the chat show steps as they arrive.
- `step` is 0 to 4: impact, gateways, network, storage, decision. A check can repeat or be skipped, but its number stays the same.
- End with one `Report`. The router stores it. A complete or partial report has all five findings, and a finding that was not checked says so.
- If a tool or the model fails, return `status="partial"` with what you already have and fill `missing`. Raise only when nothing can be said.

**Using the model**
- `llm.run(...)` drives the tool loop. `telemetry_tools(...)` limits it to the tools you name and to the time of the fault. Choose 10 to 15 of the 53 tools.
- Collect results from `on_result`. If the model reaches its turn limit, `run` raises, and these results are all you have for the partial report.
- The limits are in `core/config.py`. Do not add a retry loop. The client already retries once.
- Write the evidence into each finding from the tool result itself. Do not let the model copy numbers.

**`report` and `chat`**
- `report` runs whenever a screen opens before a result is stored. It never calls a model or a tool.
- `chat` answers from the stored report and snapshot and cites them. It never starts an investigation.

Test with `scripted_llm` and `recorded_telemetry` from `tests/fakes.py`. The network and server faults show the same slow write, and must lead to different conclusions.
