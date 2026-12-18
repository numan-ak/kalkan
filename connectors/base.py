"""The common interface every connector implements (FR-25).

A connector owns a tool-name prefix (``erp``, ``sf``) and exposes a fixed list of tools. Adding a
new enterprise system means writing one class with this interface; the gateway core does not
change.
"""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

Operation = Literal["read", "write", "delete", "export"]

_JSON_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "object": (dict,),
    "array": (list,),
}


@dataclass(frozen=True)
class ToolSpec:
    """One tool as the agent sees it, plus what the policy engine needs to know about it."""

    name: str  # e.g. "erp.get_order"; prefix = connector
    description: str
    input_schema: dict  # JSON Schema of the arguments
    operation: Operation  # used by RBAC policies (FR-08)
    object_type: str  # e.g. "order", "account"

    def to_mcp(self) -> dict:
        """The tool entry returned by ``tools/list``."""
        return {"name": self.name, "description": self.description, "inputSchema": self.input_schema}


class ToolExecutionError(Exception):
    """The tool ran but could not do what was asked (e.g. order not found).

    Returned to the agent as a tool result with ``isError: true``, as MCP recommends, so the
    model can read the message and correct itself.
    """


class ConnectorError(Exception):
    """The enterprise system itself failed (timeout, outage, bad credentials).

    Returned as JSON-RPC error -32050 without internal detail; other connectors are unaffected
    (NFR-07).
    """


class ArgumentError(ValueError):
    """The arguments do not match the tool's input schema."""


def validate_arguments(spec: ToolSpec, arguments: Any) -> dict:
    """Check arguments against the tool's schema: object, required keys, no unknown keys, types.

    A deliberately small subset of JSON Schema (type, enum, minimum, maximum, maxLength, pattern), enough
    for the flat argument objects our tools use. Rejecting unknown keys stops an agent from smuggling
    extra parameters to the backend.
    """
    if not isinstance(arguments, dict):
        raise ArgumentError("arguments must be an object")

    properties: dict = spec.input_schema.get("properties", {})
    for key in spec.input_schema.get("required", []):
        if key not in arguments:
            raise ArgumentError(f"missing argument: {key}")

    for key, value in arguments.items():
        if key not in properties:
            raise ArgumentError(f"unknown argument: {key}")
        rule = properties[key]
        expected = _JSON_TYPES.get(rule.get("type", ""), (object,))
        # bool is a subclass of int in Python; do not accept True as an integer
        if isinstance(value, bool) and bool not in expected:
            raise ArgumentError(f"argument {key} has the wrong type")
        if not isinstance(value, expected):
            raise ArgumentError(f"argument {key} has the wrong type")
        if "enum" in rule and value not in rule["enum"]:
            raise ArgumentError(f"argument {key} is not an allowed value")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in rule and value < rule["minimum"]:
                raise ArgumentError(f"argument {key} is too small")
            if "maximum" in rule and value > rule["maximum"]:
                raise ArgumentError(f"argument {key} is too large")
        if isinstance(value, str) and len(value) > rule.get("maxLength", 1000):
            raise ArgumentError(f"argument {key} is too long")
        if isinstance(value, str) and "pattern" in rule and not re.fullmatch(rule["pattern"], value):
            raise ArgumentError(f"argument {key} has the wrong format")

    return arguments


class Connector(ABC):
    """Base class for all connectors."""

    #: tool-name prefix owned by this connector, e.g. "erp"
    prefix: str

    @abstractmethod
    def tools(self) -> list[ToolSpec]:
        """All tools this connector offers."""

    @abstractmethod
    def call(self, tool: str, arguments: dict) -> dict:
        """Run a tool with already validated arguments and return a JSON-serialisable result.

        Raises ToolExecutionError for business errors and ConnectorError for system failures.
        """
