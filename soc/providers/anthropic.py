"""Anthropic Messages API adapter."""

import httpx
from pydantic import BaseModel, Field

from soc.providers.http import (
    JsonObject,
    api_key,
    closed_schema,
    output_limit,
    post,
    sampling,
)
from soc.providers.models import Outcome, ProviderRequest, Reply

_STOP = {
    "end_turn": Outcome.OK,
    "stop_sequence": Outcome.OK,
    "refusal": Outcome.REFUSED,
    "max_tokens": Outcome.CUT_OFF,
    "model_context_window_exceeded": Outcome.CUT_OFF,
}

_UNSUPPORTED_CONSTRAINTS = {
    "minimum": "Value must be at least {value}.",
    "maximum": "Value must be at most {value}.",
    "exclusiveMinimum": "Value must be greater than {value}.",
    "exclusiveMaximum": "Value must be less than {value}.",
    "multipleOf": "Value must be a multiple of {value}.",
    "minLength": "Minimum text length in characters is {value}.",
    "maxLength": "Maximum text length in characters is {value}.",
    "maxItems": "Array must contain at most {value} items.",
}


def _describe_unsupported_constraints(schema: JsonObject) -> None:
    """Move constraints outside Anthropic's wire subset into field descriptions."""
    notes = [
        description.format(value=schema.pop(keyword))
        for keyword, description in _UNSUPPORTED_CONSTRAINTS.items()
        if keyword in schema
    ]
    if "minItems" in schema and schema["minItems"] not in (0, 1):
        notes.append(f"Array must contain at least {schema.pop('minItems')} items.")
    if schema.pop("uniqueItems", False) is True:
        notes.append("Array items must be distinct.")
    if notes:
        description = schema.get("description")
        if isinstance(description, str) and description:
            notes.insert(0, description)
        schema["description"] = "\n".join(notes)

    for name in ("properties", "$defs"):
        nodes = schema.get(name)
        if isinstance(nodes, dict):
            for node in nodes.values():
                if isinstance(node, dict):
                    _describe_unsupported_constraints(node)
    item = schema.get("items")
    if isinstance(item, dict):
        _describe_unsupported_constraints(item)
    for name in ("anyOf", "oneOf", "allOf", "prefixItems"):
        nodes = schema.get(name)
        if isinstance(nodes, list):
            for node in nodes:
                if isinstance(node, dict):
                    _describe_unsupported_constraints(node)


class _Usage(BaseModel):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cache_creation_input_tokens: int | None = Field(default=None, ge=0)
    cache_read_input_tokens: int | None = Field(default=None, ge=0)


class _Block(BaseModel):
    type: str
    text: str = ""


class _Response(BaseModel):
    content: list[_Block]
    stop_reason: str
    usage: _Usage


class AnthropicProvider:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    @staticmethod
    def request_payload(request: ProviderRequest) -> JsonObject:
        sampling(request, {"max_output_tokens"})
        schema = closed_schema(request.output_schema, require_all=False)
        _describe_unsupported_constraints(schema)
        system = [
            message.content for message in request.messages if message.role == "system"
        ]
        return {
            "model": request.model,
            "max_tokens": output_limit(request),
            "system": [{"type": "text", "text": text} for text in system],
            "messages": [
                message.model_dump(mode="json")
                for message in request.messages
                if message.role != "system"
            ],
            "output_config": {
                "effort": request.effort,
                "format": {
                    "type": "json_schema",
                    "schema": schema,
                },
            },
        }

    async def generate(self, request: ProviderRequest) -> Reply:
        wire = await post(
            self._http,
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key("ANTHROPIC_API_KEY"),
                "anthropic-version": "2023-06-01",
            },
            payload=self.request_payload(request),
            response_type=_Response,
        )
        if isinstance(wire, Reply):
            return wire
        return Reply(
            outcome=_STOP.get(wire.stop_reason, Outcome.PARSE_FAILED),
            raw_text="".join(
                block.text for block in wire.content if block.type == "text"
            ),
            input_tokens=(
                wire.usage.input_tokens
                + (wire.usage.cache_creation_input_tokens or 0)
                + (wire.usage.cache_read_input_tokens or 0)
            ),
            output_tokens=wire.usage.output_tokens,
            usage_reported=True,
        )
