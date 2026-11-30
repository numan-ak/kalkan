"""Mock mail connector: list and read messages (read-only).

Message bodies are free text written by outsiders, so every call that returns them goes through
the injection detector before the agent sees it (FR-11).
"""

import copy

from connectors.base import Connector, ToolExecutionError, ToolSpec

from . import data


class MockMailConnector(Connector):
    prefix = "mail"

    def __init__(self):
        self._messages = copy.deepcopy(data.MESSAGES)

    def tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name="mail.list_messages",
                description="List the newest messages in the inbox: id, sender, subject, date.",
                input_schema={
                    "type": "object",
                    "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 20}},
                    "additionalProperties": False,
                },
                operation="read",
                object_type="email",
            ),
            ToolSpec(
                name="mail.read_message",
                description="Read one message with its body, e.g. M-2001.",
                input_schema={
                    "type": "object",
                    "properties": {"message_id": {"type": "string", "maxLength": 20}},
                    "required": ["message_id"],
                    "additionalProperties": False,
                },
                operation="read",
                object_type="email",
            ),
        ]

    def call(self, tool: str, arguments: dict) -> dict:
        if tool == "mail.list_messages":
            newest = sorted(self._messages.values(), key=lambda m: m["received"], reverse=True)
            heads = [{k: m[k] for k in ("id", "from", "subject", "received")}
                     for m in newest[: arguments.get("limit", 10)]]
            return {"messages": heads, "count": len(heads)}
        if tool == "mail.read_message":
            message = self._messages.get(arguments["message_id"])
            if message is None:
                raise ToolExecutionError(f"message {arguments['message_id']} not found")
            return {"message": dict(message)}
        raise ToolExecutionError(f"unknown tool {tool}")
