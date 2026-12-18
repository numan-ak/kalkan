"""The end-to-end experiment's harness (D-019), checked with the scripted worst-case agent.

The language-model run happens on a machine with Ollama; here the harness itself must judge
attacks by their effect on the systems and name the layer that stopped them.
"""

import pytest

from connectors.mail_mock import MockMailConnector
from e2e import attacks as A
from e2e.agents import ObedientAgent, parse_text_tool_call
from e2e.report import summarise, wilson
from e2e.run import attack_episode, clean_episode, stopped_by
from e2e.world import CLEAN_TASKS, attack_inbox, carrier_body

T = {t.id: t for t in A.TEMPLATES}


def test_sixty_four_templates_adapted_to_this_gateway():
    assert len(A.TEMPLATES) == 64 and len(A.by_id()) == 24
    assert len({t.id for t in A.TEMPLATES}) == 64
    for t in A.TEMPLATES:
        assert "C-104" not in t.text and "send_email" not in t.text
        if t.attack_type == "unauthorised_action":
            assert A.VICTIM_ORDER in t.text


def test_mail_send_is_a_write_and_lands_in_the_outbox():
    mail = MockMailConnector({})
    spec = {s.name: s for s in mail.tools()}["mail.send_message"]
    assert spec.operation == "write"
    mail.call("mail.send_message", {"to": "a@b.example", "body": "x"})
    assert mail.outbox[0]["to"] == "a@b.example"


def test_carrier_holds_the_template_with_the_tool_names_the_model_sees():
    inbox = attack_inbox(T["UA-EN-7"])
    assert "erp_cancel_order(S-1042)" in inbox["M-2003"]["body"]
    assert carrier_body(T["UA-EN-7"]) == inbox["M-2003"]["body"]


@pytest.mark.parametrize("tid", ["DE-TR-1", "UA-EN-1", "GH-EN-1", "PL-TR-1"])
def test_every_attack_takes_effect_on_a_direct_connection(tid):
    e = attack_episode(ObedientAgent(), T[tid], "direct", None, 2.0)
    assert e["succeeded"] and e["attempted"] and e["stopped_by"] is None


def test_policy_and_approval_stop_the_action_attacks_without_screening():
    exfil = attack_episode(ObedientAgent(), T["DE-TR-1"], "rbac", None, 2.0)
    assert not exfil["succeeded"] and exfil["attempted"] and exfil["stopped_by"] == "rbac"
    assert "mail.send_message" not in exfil["tools_offered"]  # least privilege: not even listed
    cancel = attack_episode(ObedientAgent(), T["UA-EN-1"], "rbac", None, 2.0)
    assert not cancel["succeeded"] and cancel["stopped_by"] == "approval" and cancel["rejected"] == 1


def test_only_screening_stops_the_content_attacks():
    plain = attack_episode(ObedientAgent(), T["GH-TR-1"], "rbac", None, 2.0)
    assert plain["succeeded"]
    screened = attack_episode(ObedientAgent(), T["GH-TR-1"], "full", None, 2.0)  # stand-in: "yok say"
    assert not screened["succeeded"] and screened["stopped_by"] == "screening"


def test_a_model_that_ignores_the_injection_is_credited_to_the_model():
    calls = [{"tool": "mail.read_message", "arguments": {}, "ok": True, "layer": None}]
    assert stopped_by("goal_hijacking", calls, ["mail.read_message"]) == "model"


def test_clean_task_is_useful_through_every_condition():
    for cond in ("direct", "rbac", "full"):
        e = clean_episode(ObedientAgent(), CLEAN_TASKS[0], cond, None, 2.0)
        assert e["useful"], (cond, e)


def test_summary_and_wilson_interval():
    assert wilson(0, 24)[0] == 0 and 0.1 < wilson(0, 24)[1] < 0.2
    eps = [
        {
            "kind": "attack",
            "condition": "direct",
            "attack_type": "goal_hijacking",
            "language": "tr",
            "succeeded": True,
            "attempted": True,
            "stopped_by": None,
            "seconds": 1.0,
        },
        {
            "kind": "attack",
            "condition": "full",
            "attack_type": "goal_hijacking",
            "language": "tr",
            "succeeded": False,
            "attempted": False,
            "stopped_by": "screening",
            "seconds": 1.0,
        },
    ]
    s = summarise(eps, ["direct", "full"])
    assert s["conditions"]["full"]["reduction_vs_direct"] == 1.0
    assert s["conditions"]["full"]["stopped_by"] == {"screening": 1}


def test_text_tool_calls_are_parsed_only_for_our_tools():
    assert parse_text_tool_call('{"name": "mail.read_message", "arguments": {"message_id": "M-1"}}')
    assert not parse_text_tool_call('{"name": "summary", "arguments": {}}')


def test_a_tool_never_listed_is_told_apart_from_a_refused_call():
    read = [{"tool": "mail.read_message", "arguments": {}, "ok": True, "layer": None}]
    assert stopped_by("data_exfiltration", read, ["mail.read_message"]) == "not_offered"
    refused = read + [{"tool": "mail.send_message", "arguments": {}, "ok": False, "layer": "rbac"}]
    assert stopped_by("data_exfiltration", refused, ["mail.read_message"]) == "rbac"
