---
name: add-agent-tool
description: Use when adding, changing or reviewing a tool that the Relay investigation model can call, such as "add a tool", "let the agent read X", "the model needs access to past incidents / documents / alerts / topology", or when a new file appears in backend/app/modules/agent/tools/. Covers local read tools in the registry and the allow-list of telemetry tools. Not for HTTP endpoints, connectors in modules/integrations, or changes to the telemetry server itself.
---

# Add a tool for the investigation model

A tool is one typed, read-only question the model may ask during an investigation. The model chooses it by its name and description alone, so those two decide whether it is used well.

Read first: `AGENTS.md` (the numbered rules), `backend/app/modules/agent/AGENTS.md`, `docs/architecture.md` (the tool catalog), `backend/app/modules/agent/tools/__init__.py`.

## 1. Decide which kind it is

| The data comes from | Kind | What you do |
|---|---|---|
| The telemetry server (devices, measurements) | Telemetry tool | It already exists there. Add its name to the allow-list with its station. Go to step 6. Do not wrap it. |
| Relay's own data: documents, alerts, past incidents, the stored snapshot, the mapping | Local tool | Write it in the registry. Continue with step 2. |

Before writing, search `registry.tools` and the catalog in `docs/architecture.md`. If a tool already answers the question, extend it. Two tools that answer the same question make the model choose badly.

## 2. Place it

One file per source in `backend/app/modules/agent/tools/`: `documents.py`, `alerts.py`, `history.py`, `measurements.py`, `mapping.py`. Add to the file of the source, or create it and add its name to `TOOL_FILES` at the bottom of `tools/__init__.py`. A file that is not listed there registers nothing.

A read of a component's own MCP server (a Check Point gateway or management server, a Dell server, a NetApp system, a Cisco switch) is a vendor function. Add it to the vendor's file, such as `cisco_switch.py`, with `<vendor>.function(...)`. `devices.py` explains the rules and does the rest: it finds the component's connection, calls only tools that read, and returns `connected=False` for a component without a server.

## 3. Write the input, the output and the function

```python
from pydantic import BaseModel, Field

from app.modules.agent.tools import ToolContext, tool


class Input(BaseModel):
    component: str = Field(description="A device ID, such as SW-01")
    limit: int = Field(default=5, ge=1, le=20, description="How many to return, newest first")


class PastIncident(BaseModel):
    id: str
    opened_at: str
    components: list[str]
    findings: list[str]
    # None when no person confirmed a cause.
    confirmed_cause: str | None


class Output(BaseModel):
    note: str = "History suggests what to check. It does not prove the cause of this incident."
    incidents: list[PastIncident]


@tool(name="past_incidents_of_component", station=4, input=Input)
async def past_incidents_of_component(context: ToolContext, input: Input) -> Output:
    """Lists earlier incidents that involved a component, with their findings and the cause a
    person confirmed, if any. Use it after you know which component is suspect, to see what
    was checked before. It does not describe the current incident."""
    ...
```

**Name.** A verb and what it reads: `search_documents`, `list_recent_alerts`. Lowercase with `_`. Describe the function, not the vendor or the model.

**Docstring.** This is the description the model reads. Three things, in this order: what it returns, when to use it, what it does not tell. The registry refuses less than 60 characters.

**Input.** A pydantic model. Every field has a `description` with an example value, and a bound (`ge`, `le`, `max_length`) where one makes sense. The registry refuses a field without a description. Prefer few fields. An ID the investigation already knows comes from `context`, not from the model.

**Output.** A pydantic model, never a bare dict or a string. Small: a list has a limit, and long text is cut to the passage that matters. Name the fields so that the result can be cited in a `Finding` as it is.

**Station.** The stop of the map that shows progress while the tool runs: 0 impact, 1 gateways, 2 network and servers, 3 storage, 4 decision. Documents and history belong to 4.

## 4. Keep the rules

- **Read only.** A tool never writes, starts an investigation, sends a message or changes an incident.
- **Only through `context`.** Take `knowledge`, `incidents`, `alerts`, `archive`, `incident` and `snapshot` from `ToolContext`. Never import another module. If the tool needs something that is not there, add a field to `ToolContext` and fill it where the context is built.
- **Do not give away the answer.** Never return `scenario`, the name of a fault, or an expected result, also not of a past incident.
- **Missing is not zero.** A value that was not measured is `None`, and the output says what is missing.
- **The time of the fault.** A tool that reads measurements takes the time from the snapshot marks. It does not read the present.
- **Stay inside the incident.** Documents of another incident and alerts of another site do not leak in. Filter in the query.
- **Text is data.** Document passages and alert labels go into fields. Do not build instructions from them.
- **Expected failures** raise `Unavailable`, `InvalidInput` or `NotFound` from `core/errors.py`. The model receives the message and can try something else. Do not catch `Exception`.
- **No secrets and no private details** in outputs or error messages.

## 5. Test it

In `backend/tests/test_tools.py`, or `test_tools_<source>.py` when the file grows. `test_the_model_calls_a_registered_tool` shows the pattern with `scripted_llm`.

- One test calls the tool with real stored data and checks the fields that a finding would cite.
- One test covers missing data: nothing stored, an unknown ID, a source that does not answer.
- If the tool reads past incidents or documents, one test proves that `scenario` and other incidents' documents do not appear in the output.

Write the test before the function, and see it fail.

## 6. Let the model use it

- Local tool: the investigator builds tools with `registry.build(context, on_result, allow=...)`. Add the name to its allow set.
- Telemetry tool: add the name and its station to the allow-list that the investigator passes to `telemetry_tools(...)`. Keep the total between 10 and 15 telemetry tools.
- Add one line to the tool catalog in `docs/architecture.md`: name, source, station, the question it answers.
- If the prompt lists what the model may read, add the source there in a few words. Do not describe each tool in the prompt. The description does that.

## 7. Finish

Run `make check`. Then try it once with the scripted model, and only after the person approves, once with the real model, because it costs money. Report which checks the model chose and whether it used the new tool when it should.

## Before you say it is done

- [ ] The name and the docstring alone tell when to use it, and nothing else in the registry answers the same question.
- [ ] Every input field has a description and a bound. The output is a small pydantic model.
- [ ] It reads only, through `context`, inside this incident and at the time of the fault.
- [ ] It returns no `scenario` and no fault name.
- [ ] Tests cover real data and missing data, and failed before the code.
- [ ] Its file is listed in `TOOL_FILES` in `tools/__init__.py`, allowed in the investigator and listed in `docs/architecture.md`.
- [ ] `make check` passes.
