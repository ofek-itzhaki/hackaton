"""The registry of model tools. The sample tool lives here, not in the product."""

import pytest
from fakes import answer, scripted_llm, use_tool
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.core.errors import Unavailable
from app.main import create_app
from app.modules.agent.tools import Registry, ToolContext, registry


class Ask(BaseModel):
    component: str = Field(description="A device ID, such as SW-01")


class Told(BaseModel):
    component: str
    incident_id: str


class Conclusion(BaseModel):
    summary: str


def sample() -> Registry:
    tools = Registry()

    @tools.tool(name="describe_component", station=2, input=Ask)
    async def describe_component(context: ToolContext, input: Ask) -> Told:
        """Says which incident a component belongs to. Use it to test the registry only."""
        if input.component == "down":
            raise Unavailable("The source did not answer")
        return Told(component=input.component, incident_id=context.incident.id)

    return tools


async def context(client) -> ToolContext:
    deps = client.app.state.services
    case = deps.incidents.get("INC-0043")
    snapshot = await deps.integrations.snapshot(case)
    return ToolContext(case, snapshot, deps.knowledge, deps.incidents, deps.archive)


@pytest.mark.demo
@pytest.mark.anyio
async def test_the_model_calls_a_registered_tool(cfg):
    turns = [
        use_tool("describe_component", component="SW-01"),
        use_tool("describe_component", component="down"),
        use_tool("describe_component"),
        answer({"summary": "done"}),
    ]
    llm, requests = scripted_llm(cfg, turns)
    seen = []
    with TestClient(create_app(cfg)) as client:
        tools = sample().build(
            await context(client), lambda name, args, result: seen.append(result)
        )
        async for _message in llm.run("system", "question", tools, Conclusion):
            pass
    sent = requests[0]["tools"][0]
    assert sent["name"] == "describe_component"
    assert "which incident" in sent["description"]
    assert sent["input_schema"]["properties"]["component"]["description"]
    results = [request["messages"][-1]["content"][0] for request in requests[1:]]
    assert "INC-0043" in str(results[0]["content"]) and not results[0].get("is_error")
    # An expected failure and a wrong input reach the model, which can try something else.
    assert results[1]["is_error"] and "did not answer" in str(results[1]["content"])
    assert results[2]["is_error"] and "component" in str(results[2]["content"])
    assert [type(result) for result in seen] == [Told, Unavailable]
    await llm.close()


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"name": "Describe"}, "lowercase"),
        ({"name": "describe_component"}, "already registered"),
        ({"station": 5}, "station"),
        ({"doc": "Reads it."}, "docstring"),
        ({"input": Told}, "no description"),
    ],
)
def test_a_tool_the_model_cannot_choose_well_is_refused(change, problem):
    tools = sample()
    settings = {"name": "another_tool", "station": 0, "input": Ask} | change
    doc = settings.pop("doc", "Says which incident a component belongs to. Use it in tests only.")

    async def run(context, input):
        return Told(component="", incident_id="")

    run.__doc__ = doc
    with pytest.raises(ValueError, match=problem):
        tools.tool(**settings)(run)


def test_every_product_tool_is_listed_once_and_limited_by_name():
    assert all(registry.station(name) is not None for name in registry.tools)
    with pytest.raises(ValueError, match="Not registered"):
        sample().build(None, allow={"delete_volume"})
