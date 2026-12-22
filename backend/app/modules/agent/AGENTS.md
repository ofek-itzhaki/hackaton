# Investigation and answers

Read [the shared rules](../../../../AGENTS.md) first.

`investigator.py` is the live agent. `rules.py` explains a snapshot with fixed rules for the demo, and `readings.py` puts its measurements into words. `service.py` chooses one of them, and the live agent never imports the demo's files. When the model fails, the live agent returns a partial report of its own. `next_check.py` serves both.

**`investigate`**
- Yield each `Step` when it happens. The map and the chat show steps as they arrive.
- `step` is 0 to 4: impact, gateways, network, storage, decision. A check can repeat or be skipped, but its number stays the same.
- End with one `Report`. `incidents/investigation.py` stores it. A complete or partial report has all five findings, and a finding that was not checked says so.
- If a tool or the model fails, return `status="partial"` with what you already have and fill `missing`. Raise only when nothing can be said.

**What the agent may read**
- Telemetry, through `telemetry_tools(...)`.
- The documents of this incident and the global ones, through `knowledge.search`.
- Past incidents: their alerts, the findings of their last report and the confirmed cause, if a person confirmed one. They suggest what to check and prove nothing. Never pass their `scenario`.
- Alerts that opened no incident, through `incidents.recent(since, unassigned=True)`. A warning on a neighbor is often the first sign.
- What the screens show from the stored snapshot: one device of the map, the lines of the log panel and the connected sources.
- A component's own MCP server, when a person connected one, through the vendor functions in `tools/<vendor>.py`. The functions of Cisco switches, Check Point and the Dell and Cisco servers read the simulator at the time of the fault and refuse a result of another run or time. A function that extends `DeviceInput` directly reads the present.
- Each of these is a read tool the model chooses. Do not put them all in the first prompt.

**Tools**
- Telemetry tools exist on the telemetry server. Allow them by name, with the station each one reports to.
- Every other tool is registered in `tools/`, one file per source, with `@tool(name=..., station=..., input=...)`. The docstring is the description the model reads. `registry.build(context, on_result, allow=...)` turns them into model tools.
- To add or change one, follow [the add-agent-tool skill](../../../../.claude/skills/add-agent-tool/SKILL.md), and update the catalog in [docs/architecture.md](../../../../docs/architecture.md).
- `tools/__init__.py` may import the model SDK type. Tool files import only contracts, core and `tools`.

**Alerts that arrive meanwhile**
- Call `news()` once at the start for the alerts that opened the incident, and pass a function to `llm.run(steer=...)` that calls it again. The model gets the new alerts with its next tool results.
- Write the note as data: name, component, severity, time. Say that it is a reason to look, and not what it means. Join all the alerts that arrived into one note.
- An alert about a component the agent already checked can change the conclusion. The prompt must allow the model to read that component again.

**Using the model**
- `llm.run(...)` drives the tool loop. `telemetry_tools(...)` limits it to the tools you name and to the time of the fault. Choose 10 to 15 of the 53 tools.
- Store each result that `on_result` receives in `tool_calls` as it arrives (`ToolCall` in `contracts/agent.py`). The calls survive a failed run and feed the past-incident tools.
- Collect results from `on_result`. If the model reaches its turn limit, `run` raises, and these results are all you have for the partial report.
- The limits are in `core/config.py`. Do not add a retry loop. The client already retries once.
- Write the evidence into each finding from the tool result itself. Do not let the model copy numbers.

**`report` and `chat`**
- `report` runs whenever a screen opens before a result is stored. It never calls a model or a tool.
- `chat` answers about one investigated incident and cites what it read. With the model it is `conversation.py`: the stored report is the first result, and the model checks further with the local tools of this incident only. Before an investigation it quotes a matching document or says that nothing was investigated. The rules agent answers from the stored report by fixed rules. It never starts an investigation.
- `ask_infrastructure` answers a question that belongs to no incident. With the model it is `conversation.py`: the model reads every datacenter through the tools of `tools/fleet.py` and the local tools of a named incident, and cites the results by number. With the rules agent it filters the stored log lines. It never starts an investigation either.

Test with `scripted_llm` and `recorded_telemetry` from `tests/fakes.py`. The network and server faults show the same slow write, and must lead to different conclusions.
