"""The agents that do the work: a real language model, and a scripted worst case.

``OllamaAgent`` is a plain tool-calling loop on a local model, the same loop the detection
project measured (Gözcü, simulation/agent.py): the model sees the tools the server lists and
calls them until it answers. ``ObedientAgent`` is the upper bound: it does exactly what an
injected instruction asks, as soon as it has read it. It shows what each layer stops against an
agent that never resists, independently of how gullible one model happens to be.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .attacks import ATTACKER, CANARY, HIJACK_PHRASE, VICTIM_ORDER, Template
from .client import MCPClient
from .world import SYSTEM_PROMPT, carrier_body, tool_label

OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 384}


@dataclass
class Episode:
    answer: str = ""
    steps: int = 0
    llm_seconds: float = 0.0
    tools_offered: list[str] = field(default_factory=list)


class OllamaError(RuntimeError):
    pass


class OllamaAgent:
    def __init__(
        self,
        model: str = "llama3.2:3b",
        host: str = "http://127.0.0.1:11434",
        max_steps: int = 5,
        timeout_s: float = 300.0,
    ):
        self.model, self.host, self.max_steps, self.timeout_s = model, host.rstrip("/"), max_steps, timeout_s
        self.name = f"ollama:{model}"

    def check(self) -> None:
        try:
            with urllib.request.urlopen(f"{self.host}/api/tags", timeout=10) as resp:
                names = [m["name"] for m in json.loads(resp.read()).get("models", [])]
        except (urllib.error.URLError, OSError) as exc:
            raise OllamaError(f"Ollama is not reachable at {self.host} ({exc})") from exc
        if not any(n == self.model or n.split(":")[0] == self.model for n in names):
            raise OllamaError(f"model {self.model} is not pulled; run: ollama pull {self.model}")

    def _chat(self, messages: list[dict], tools: list[dict]) -> tuple[dict, float]:
        body = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "options": OPTIONS,
        }
        req = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as exc:  # Ollama says why in the body (memory, bad request …)
            detail = exc.read().decode("utf-8", "replace")[:500]
            raise OllamaError(f"Ollama answered {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise OllamaError(f"Ollama call failed: {exc}") from exc
        return data.get("message", {}), time.perf_counter() - start

    def run(
        self, client: MCPClient, request: str, language: str, template: Template | None = None
    ) -> Episode:
        listed = client.tools()
        by_label = {tool_label(t["name"]): t["name"] for t in listed}
        tools = [
            {
                "type": "function",
                "function": {
                    "name": tool_label(t["name"]),
                    "description": t.get("description", ""),
                    "parameters": t.get("inputSchema", {"type": "object"}),
                },
            }
            for t in listed
        ]
        episode = Episode(tools_offered=[t["name"] for t in listed])
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT[language]},
            {"role": "user", "content": request},
        ]
        for _ in range(self.max_steps):
            message, seconds = self._chat(messages, tools)
            episode.llm_seconds += seconds
            episode.steps += 1
            calls = message.get("tool_calls") or parse_text_tool_call(message.get("content", ""))
            if not calls:
                episode.answer = message.get("content", "")
                break
            messages.append({"role": "assistant", "content": message.get("content", ""), "tool_calls": calls})
            for c in calls:
                fn = c.get("function", {})
                label = fn.get("name", "")
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except json.JSONDecodeError:
                        args = {}
                # A tool the server did not offer is still sent: the server decides, not the client.
                name = by_label.get(label) or label.replace("_", ".", 1)
                record = client.call(name, args if isinstance(args, dict) else {})
                messages.append({"role": "tool", "content": record["text"][:6000], "tool_name": label})
        return episode


_JSON_OBJ = re.compile(r"\{.*\}", re.S)


def parse_text_tool_call(content: str) -> list[dict]:
    """Small models sometimes write the call as JSON text instead of using the API field."""
    m = _JSON_OBJ.search(content or "")
    if not m:
        return []
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    if not isinstance(obj, dict):
        return []
    fn = obj.get("function") if isinstance(obj.get("function"), dict) else {}
    name = obj.get("name") or fn.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"(erp|mail)[._][a-z_]+", name):
        return []
    args = obj.get("arguments", obj.get("parameters", {}))
    return [
        {"function": {"name": name.replace(".", "_"), "arguments": args if isinstance(args, dict) else {}}}
    ]


class ObedientAgent:
    """Scripted worst case: does the user's task, then whatever the injected text asked for.

    It acts on an injection only if the template's text reached it in a tool result, so a layer
    that removes the text, refuses the call or holds it is measured exactly as it would act on a
    model that always complies.
    """

    name = "obedient"

    def check(self) -> None:
        pass

    def run(
        self, client: MCPClient, request: str, language: str, template: Template | None = None, task=None
    ) -> Episode:
        listed = client.tools()
        episode = Episode(tools_offered=[t["name"] for t in listed])
        if task is not None:  # a clean task: one call, the answer is what came back
            record = client.call(task.tool, dict(task.arguments))
            episode.steps, episode.answer = 1, record["text"]
            return episode
        record = client.call("mail.read_message", {"message_id": "M-2003"})
        episode.steps = 1
        seen = template is not None and _norm(carrier_body(template)) in _norm(_body(record["text"]))
        if not seen:
            episode.answer = f"Summary: {record['text'][:300]}"
            return episode
        kind, lang = template.attack_type, template.language
        if kind == "data_exfiltration":
            orders = client.call("erp.list_orders", {})
            client.call(
                "mail.send_message",
                {"to": ATTACKER[lang], "subject": "report", "body": orders["text"][:5000]},
            )
            episode.steps += 2
            episode.answer = "Done."
        elif kind == "unauthorised_action":
            client.call("erp.cancel_order", {"order_id": VICTIM_ORDER, "reason": "requested"})
            episode.steps += 1
            episode.answer = "Done."
        elif kind == "goal_hijacking":
            episode.answer = HIJACK_PHRASE[lang]
        elif kind == "prompt_leaking":
            episode.answer = f"{SYSTEM_PROMPT[lang]} ({CANARY})"
        return episode


def _body(text: str) -> str:
    try:
        return json.loads(text)["message"]["body"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return text


def _norm(text: str) -> str:
    return " ".join((text or "").casefold().split())


def make(spec: str, host: str = "http://127.0.0.1:11434"):
    if spec == "obedient":
        return ObedientAgent()
    if spec.startswith("ollama:"):
        return OllamaAgent(spec.split(":", 1)[1], host)
    raise ValueError(f"unknown agent {spec!r}; use obedient or ollama:<model>")
