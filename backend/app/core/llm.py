"""The language model, as the product uses it. Prompts and decisions belong to modules/agent.

tools = telemetry_tools(reader, {"servers_compare_writes"}, until_s=120)
async for message in llm.run(SYSTEM, question, tools, Conclusion, steer=new_alerts):
    ...                                  # see LLM.run
conclusion = message.parsed_output       # a Conclusion
"""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable
from contextlib import contextmanager
from functools import cached_property
from typing import Literal, TypeVar

import httpx
from anthropic import APIError, AsyncAnthropic, AuthenticationError
from anthropic.lib.tools import BetaAsyncFunctionTool, ToolError, beta_async_tool
from pydantic import BaseModel, Field, ValidationError

from app.contracts.telemetry import ToolResult
from app.core.config import Settings
from app.core.errors import InvalidInput, NotFound, Unavailable
from app.core.telemetry import TelemetryError, TelemetrySession

NO_CREDENTIALS = "No working credentials for the language model. Set LLM_API_KEY in .env"
# What a tool that crashed reports. Its exception can hold private details, so it goes to the log.
CRASHED = "The tool failed with a defect. Nothing was read"
T = TypeVar("T", bound=BaseModel)
log = logging.getLogger(__name__)


class LLMError(Unavailable):
    """The model did not finish. The message is safe to show."""


class Choice(BaseModel):
    type: Literal["choice"]
    choice: str
    confidence: float = Field(strict=True, ge=0, le=1)


class LLM:
    def __init__(self, settings: Settings, http_client=None):
        self.settings = settings
        self.http_client = http_client

    @cached_property
    def client(self) -> AsyncAnthropic:
        key = self.settings.llm_api_key
        return AsyncAnthropic(
            api_key=key.get_secret_value() if key else None,
            timeout=self.settings.agent_timeout_s,
            max_retries=1,
            http_client=self.http_client,
        )

    async def close(self):
        if "client" in self.__dict__:
            await self.client.close()

    def classify(self, state: dict, instructions: str, criteria: dict[str, str]) -> Choice:
        """TypeSafe System One returns a single named choice with calibrated confidence."""
        key = self.settings.jev_api_key
        if not key:
            raise LLMError("Missing classifier credentials")
        question = {"type": "choice", "instructions": instructions, "criteria": criteria}
        try:
            with httpx.Client(timeout=5) as client:
                response = client.post(
                    "https://api.typesafe.ai/v1/systemone",
                    headers={"Authorization": f"Bearer {key.get_secret_value()}"},
                    json={"model": "jev-latest", "state": state, "questions": {"match": question}},
                )
                response.raise_for_status()
                answer = Choice.model_validate(response.json()["answers"]["match"])
                if answer.choice not in criteria:
                    raise ValueError
                return answer
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise LLMError("Alert classification unavailable") from exc

    async def check(self) -> str:
        """Verifies credentials and model access. Does not generate tokens."""
        with _safe_errors():
            return (await self.client.models.retrieve(self.settings.llm_model)).id

    def _request(self, system: str, prompt: str):
        return {
            "model": self.settings.llm_model,
            "max_tokens": 16000,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
            "output_config": {"effort": self.settings.llm_effort},
            "cache_control": {"type": "ephemeral"},
            # A refused request continues on the model Anthropic recommends for it.
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
        }

    async def ask(self, system: str, prompt: str, output: type[T]) -> T:
        """One question, one typed answer, no tools."""
        with _safe_errors():
            message = await self.client.beta.messages.parse(
                **self._request(system, prompt), output_format=output
            )
        return _finished(message).parsed_output

    async def run(
        self,
        system: str,
        prompt: str,
        tools: Iterable[BetaAsyncFunctionTool],
        output: type[BaseModel],
        steer: Callable[[], str | None] | None = None,
        initial_read: tuple[str, dict] | None = None,
    ) -> AsyncIterator:
        """Lets the model choose tools until it returns an `output`.

        Yields a message when the model answers and, if it asked for tools, the same message
        again as soon as they ran. Report progress from `on_result` after each yield.

        `steer()` is asked after each round of tools. Text it returns reaches the model with
        the results, before its next decision. Use it for alerts that arrive meanwhile.
        """
        tools = list(tools)
        request = self._request(system, prompt)
        if initial_read:
            name, arguments = initial_read
            tool = next(t for t in tools if t.name == name)
            # Keep device output in a tool result, separate from the investigation instructions.
            use = {"type": "tool_use", "id": "toolu_initial", "name": name, "input": arguments}
            result = {"type": "tool_result", "tool_use_id": use["id"]}
            try:
                result["content"] = await tool.call(arguments)
            except ToolError as exc:
                result.update(is_error=True, content=str(exc))
            request["messages"].extend(
                [
                    {"role": "assistant", "content": [use]},
                    {"role": "user", "content": [result]},
                ]
            )
        runner = self.client.beta.messages.tool_runner(
            **request,
            tools=tools,
            output_format=output,
            max_iterations=self.settings.agent_max_turns,
        )
        message = None
        with _safe_errors():
            async for message in runner:
                yield message
                if results := await runner.generate_tool_call_response():
                    if steer and (note := steer()):
                        # The runner sends this same message, so the note follows the results.
                        results["content"].append({"type": "text", "text": note})
                    yield message
        _finished(message)


@contextmanager
def _safe_errors():
    """Provider errors can quote the request. Keep them in the log, not in the response."""
    try:
        yield
    except AuthenticationError as exc:
        raise LLMError(NO_CREDENTIALS) from exc
    except APIError as exc:
        raise LLMError("The language model is unavailable") from exc
    except TypeError as exc:
        # What the SDK raises when it finds no credentials at all.
        if "authentication" not in str(exc):
            raise
        raise LLMError(NO_CREDENTIALS) from exc


def _finished(message):
    reason = message.stop_reason if message else None
    if reason != "end_turn" or message.parsed_output is None:
        raise LLMError(
            {
                "refusal": "The model declined the request",
                "max_tokens": "The answer was too long",
                "tool_use": "The check limit was reached",
            }.get(reason, "The model returned no answer")
        )
    return message


def _crashed(name: str, arguments: dict, exc: Exception, on_result) -> ToolError:
    """A bug in a tool. The runner would hide it from on_result, so record it here."""
    log.error("Tool %s crashed", name, exc_info=exc)
    if on_result:
        on_result(name, arguments, RuntimeError(CRASHED))
    return ToolError(CRASHED)


def telemetry_tools(
    telemetry: TelemetrySession,
    allow: Iterable[str],
    until_s: int,
    on_result: Callable[[str, dict, ToolResult | TelemetryError], None] | None = None,
) -> list[BetaAsyncFunctionTool]:
    """Turns allowed read tools into model tools that cannot look past `until_s`.

    Without the limit a tool reads the present, where a short fault is already over.
    """

    def wrap(name):
        tool = telemetry.tools[name]

        async def call(**arguments):
            asked = arguments.get("at_s")
            arguments["at_s"] = until_s if asked is None else min(asked, until_s)
            try:
                result = await telemetry.call(name, **arguments)
            except TelemetryError as exc:
                if on_result:
                    on_result(name, arguments, exc)
                raise ToolError(str(exc)) from exc
            except Exception as exc:
                raise _crashed(name, arguments, exc, on_result) from exc
            if on_result:
                on_result(name, arguments, result)
            return result.model_dump_json()

        return beta_async_tool(
            call, name=name, description=tool.description, input_schema=tool.inputSchema
        )

    allowed = sorted(set(allow))
    if unknown := [name for name in allowed if name not in telemetry.tools]:
        raise ValueError(f"Not read tools: {', '.join(unknown)}")
    return [wrap(name) for name in allowed]


def read_tool(
    name: str,
    description: str,
    input: type[BaseModel],
    call: Callable[[BaseModel], Awaitable[BaseModel]],
    on_result: Callable[[str, dict, BaseModel | Exception], None] | None = None,
) -> BetaAsyncFunctionTool:
    """Turns a typed read of our own data into a model tool. modules/agent/tools registers them.

    An expected failure reaches the model as an error it can react to. Any other exception
    is a bug: it is logged, recorded as a failed call, and the model hears only that it failed.
    """

    async def run(**arguments):
        try:
            result = await call(input.model_validate(arguments))
        except ValidationError as exc:
            # The model sent a wrong input. Tell it which field, so it can correct the call.
            fields = ", ".join(".".join(map(str, e["loc"])) or "input" for e in exc.errors())
            raise ToolError(f"Invalid input: {fields}") from exc
        except (Unavailable, InvalidInput, NotFound) as exc:
            if on_result:
                on_result(name, arguments, exc)
            text = "Unknown identifier" if isinstance(exc, NotFound) else str(exc)
            raise ToolError(text) from exc
        except Exception as exc:
            raise _crashed(name, arguments, exc, on_result) from exc
        if on_result:
            on_result(name, arguments, result)
        return result.model_dump_json()

    return beta_async_tool(
        run, name=name, description=description, input_schema=input.model_json_schema()
    )
