"""Maps a tool name to the connector that owns it (pipeline step 5)."""

from connectors.base import Connector, ToolSpec


class ToolRouter:
    def __init__(self, connectors: list[Connector]):
        self._connectors = list(connectors)
        self._tools: dict[str, tuple[Connector, ToolSpec]] = {}
        for connector in self._connectors:
            for spec in connector.tools():
                if not spec.name.startswith(connector.prefix + "."):
                    raise ValueError(f"{spec.name} does not use the prefix '{connector.prefix}.'")
                if spec.name in self._tools:
                    raise ValueError(f"duplicate tool name: {spec.name}")
                self._tools[spec.name] = (connector, spec)

    @property
    def connector_names(self) -> list[str]:
        return [c.prefix for c in self._connectors]

    def specs(self) -> list[ToolSpec]:
        return [spec for _, spec in self._tools.values()]

    def resolve(self, name: str) -> tuple[Connector, ToolSpec]:
        """Return (connector, spec); KeyError if no connector offers this tool."""
        return self._tools[name]
