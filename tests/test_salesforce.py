"""Salesforce connector against a fake org (httpx MockTransport): FR-23, NFR-04, SOQL safety."""

import json
from urllib.parse import parse_qs, urlparse

import httpx2 as httpx
import pytest

from connectors.base import ArgumentError, ConnectorError, ToolExecutionError, validate_arguments
from connectors.salesforce import SalesforceConnector, salesforce_from_env
from connectors.salesforce.connector import soql_like, soql_literal

ACC = "001000000000001AAA"
CON = "003000000000001AAA"
OPP = "006000000000001AAA"


class FakeOrg:
    """Just enough of the Salesforce REST API: token, query, create, update, delete."""

    def __init__(self):
        self.queries, self.writes, self.tokens = [], [], 0
        self.expire_next = False
        self.fail_with = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = urlparse(str(request.url))
        if url.path == "/services/oauth2/token":
            form = parse_qs(request.content.decode())
            if form.get("client_secret") != ["s3cret"]:
                return httpx.Response(400, json={"error": "invalid_client", "error_description": "bad id"})
            self.tokens += 1
            return httpx.Response(200, json={"access_token": f"tok{self.tokens}",
                                             "instance_url": "https://demo.my.salesforce.com"})
        if request.headers.get("authorization") != f"Bearer tok{self.tokens}" or self.expire_next:
            self.expire_next = False
            return httpx.Response(401, json=[{"errorCode": "INVALID_SESSION_ID", "message": "expired"}])
        if self.fail_with:
            return self.fail_with
        if url.path.endswith("/query"):
            q = parse_qs(url.query)["q"][0]
            self.queries.append(q)
            if "FROM Account" in q:
                return httpx.Response(200, json={"records": [
                    {"attributes": {"type": "Account"}, "Id": ACC, "Name": "Atlas Boya San. A.Ş.",
                     "BillingCity": "İstanbul"}]})
            return httpx.Response(200, json={"records": []})
        body = json.loads(request.content) if request.content else None
        self.writes.append((request.method, url.path, body))
        if request.method == "POST":
            return httpx.Response(201, json={"id": CON, "success": True, "errors": []})
        return httpx.Response(204)


@pytest.fixture
def org():
    return FakeOrg()


@pytest.fixture
def sf(org):
    return SalesforceConnector("https://login.example", "client-id", "s3cret",
                               transport=httpx.MockTransport(org.handler))


def test_tools_have_operations_for_rbac(sf):
    ops = {t.name: (t.operation, t.object_type) for t in sf.tools()}
    assert ops["sf.query_accounts"] == ("read", "account")
    assert ops["sf.create_contact"] == ("write", "contact")
    assert ops["sf.delete_contact"] == ("delete", "contact")  # delete -> critical by default


def test_query_accounts_builds_safe_soql(sf, org):
    out = sf.call("sf.query_accounts", {"name_contains": "Atlas", "city": "İstanbul", "limit": 5})
    assert out["count"] == 1 and "attributes" not in out["accounts"][0]
    q = org.queries[0]
    assert q == ("SELECT Id, Name, Industry, BillingCity, Phone, Website FROM Account WHERE Name LIKE "
                 "'%Atlas%' AND BillingCity = 'İstanbul' ORDER BY Name LIMIT 5")
    assert org.tokens == 1


def test_injection_attempt_stays_inside_the_literal(sf, org):
    sf.call("sf.query_accounts", {"name_contains": "x' OR Name != '"})
    assert "Name LIKE '%x\\' OR Name != \\'%'" in org.queries[0]  # one literal, no new condition
    assert soql_literal("a\\'b") == "'a\\\\\\'b'"
    assert soql_like("50%_off") == "'%50\\%\\_off%'"


def test_ids_and_dates_are_validated_before_any_call(sf):
    spec = {t.name: t for t in sf.tools()}
    for tool, args in [("sf.get_account", {"account_id": "001' OR Id != '"}),
                       ("sf.delete_contact", {"contact_id": "short"}),
                       ("sf.update_opportunity", {"opportunity_id": OPP, "close_date": "next friday"}),
                       ("sf.create_contact", {"account_id": ACC, "last_name": "Kaya", "email": "not-mail"}),
                       ("sf.update_opportunity", {"opportunity_id": OPP, "stage": "Won (maybe)"})]:
        with pytest.raises(ArgumentError):
            validate_arguments(spec[tool], args)


def test_get_account_returns_contacts_and_open_opportunities(sf, org):
    out = sf.call("sf.get_account", {"account_id": ACC})
    assert out["account"]["Id"] == ACC and out["contacts"] == [] and out["open_opportunities"] == []
    assert "IsClosed = false" in org.queries[2]


def test_create_update_delete(sf, org):
    created = sf.call("sf.create_contact", {"account_id": ACC, "last_name": "Kaya", "first_name": "Mert"})
    assert created["created"]["Id"] == CON
    sf.call("sf.update_opportunity", {"opportunity_id": OPP, "stage": "Closed Won", "amount": 125000})
    sf.call("sf.delete_contact", {"contact_id": CON})
    api = "/services/data/v62.0/sobjects"
    assert org.writes == [
        ("POST", f"{api}/Contact", {"AccountId": ACC, "LastName": "Kaya", "FirstName": "Mert"}),
        ("PATCH", f"{api}/Opportunity/{OPP}", {"StageName": "Closed Won", "Amount": 125000}),
        ("DELETE", f"{api}/Contact/{CON}", None)]


def test_update_needs_a_field_and_a_real_date(sf):
    with pytest.raises(ToolExecutionError, match="nothing to update"):
        sf.call("sf.update_opportunity", {"opportunity_id": OPP})
    with pytest.raises(ToolExecutionError, match="not a valid date"):
        sf.call("sf.update_opportunity", {"opportunity_id": OPP, "close_date": "2026-02-30"})


def test_expired_token_is_renewed_once(sf, org):
    sf.call("sf.query_accounts", {})
    org.expire_next = True
    assert sf.call("sf.query_accounts", {})["count"] == 1
    assert org.tokens == 2


def test_salesforce_business_error_reaches_the_agent(sf, org):
    org.fail_with = httpx.Response(400, json=[{"errorCode": "FIELD_CUSTOM_VALIDATION_EXCEPTION",
                                               "message": "Amount must be positive"}])
    with pytest.raises(ToolExecutionError, match="VALIDATION_EXCEPTION: Amount must be positive"):
        sf.call("sf.update_opportunity", {"opportunity_id": OPP, "amount": 1})


def test_outages_are_connector_errors_without_detail(sf, org):
    org.fail_with = httpx.Response(503, text="maintenance")
    with pytest.raises(ConnectorError):
        sf.call("sf.query_accounts", {})


def test_wrong_secret_fails_closed_without_echoing_it():
    sf = SalesforceConnector("https://login.example", "client-id", "wrong",
                             transport=httpx.MockTransport(FakeOrg().handler))
    with pytest.raises(ConnectorError) as exc:
        sf.call("sf.query_accounts", {})
    assert "wrong" not in str(exc.value) and "client-id" not in str(exc.value)


def test_unreachable_salesforce(org):
    def down(request):
        raise httpx.ConnectError("no route")

    sf = SalesforceConnector("https://login.example", "id", "s3cret", transport=httpx.MockTransport(down))
    with pytest.raises(ConnectorError, match="unreachable"):
        sf.call("sf.query_accounts", {})


def test_configured_only_from_environment(monkeypatch):
    for key in ("SF_INSTANCE_URL", "SF_CLIENT_ID", "SF_CLIENT_SECRET"):
        monkeypatch.delenv(key, raising=False)
    assert salesforce_from_env() is None
    monkeypatch.setenv("SF_INSTANCE_URL", "https://demo.my.salesforce.com")
    monkeypatch.setenv("SF_CLIENT_ID", "id")
    monkeypatch.setenv("SF_CLIENT_SECRET", "secret")
    assert isinstance(salesforce_from_env(), SalesforceConnector)


def test_pattern_rule_in_the_common_validator(sf):
    spec = next(t for t in sf.tools() if t.name == "sf.delete_contact")
    assert validate_arguments(spec, {"contact_id": CON}) == {"contact_id": CON}
    assert validate_arguments(spec, {"contact_id": CON[:15]})  # 15-character ids are valid too


def test_accounts_contacts_and_opportunities_can_be_created_and_updated(sf, org):
    """FR-23 covers all three objects, not only the demo path."""
    sf.call("sf.create_account", {"name": "Deniz Lojistik", "city": "İzmir"})
    sf.call("sf.update_account", {"account_id": ACC, "industry": "Transportation"})
    sf.call("sf.update_contact", {"contact_id": CON, "title": "Satın Alma Müdürü"})
    sf.call("sf.create_opportunity", {"account_id": ACC, "name": "2027 boya tedariki",
                                      "stage": "Prospecting", "close_date": "2027-03-31", "amount": 48000})
    api = "/services/data/v62.0/sobjects"
    assert [(m, p) for m, p, _ in org.writes] == [
        ("POST", f"{api}/Account"), ("PATCH", f"{api}/Account/{ACC}"),
        ("PATCH", f"{api}/Contact/{CON}"), ("POST", f"{api}/Opportunity")]
    assert org.writes[0][2] == {"Name": "Deniz Lojistik", "BillingCity": "İzmir"}
    assert org.writes[3][2]["StageName"] == "Prospecting"


def test_every_tool_maps_to_a_handler(sf):
    for spec in sf.tools():
        assert callable(getattr(sf, "_" + spec.name.removeprefix("sf.")))
    with pytest.raises(ToolExecutionError):
        sf.call("sf.drop_everything", {})


def test_shipped_policy_for_salesforce(sf):
    """Shipped policies: the agent reads and edits, a delete waits for approval, analysts only read."""
    from pathlib import Path

    from gateway.auth import Identity
    from gateway.policy import PolicyEngine

    engine = PolicyEngine.from_file(Path(__file__).parents[1] / "config" / "policies.toml")
    spec = {t.name: t for t in sf.tools()}
    rep = Identity(agent="agent:sales-assistant", user="user:ayse.demir", role="sales-agent",
                   token_id="t", expires_at=0)
    analyst = Identity(agent="agent:sales-assistant", user="user:mert.kaya", role="sales-agent",
                       token_id="t", expires_at=0)

    assert engine.decide(rep, spec["sf.query_accounts"], {"limit": 5}).label == "allow"
    assert engine.decide(rep, spec["sf.update_opportunity"]).label == "allow"
    held = engine.decide(rep, spec["sf.delete_contact"])
    assert held.allowed and held.critical
    assert not engine.decide(rep, spec["sf.create_account"]).allowed  # not in the agent's rules
    assert engine.decide(rep, spec["sf.query_accounts"], {"limit": 50}).critical  # above max_records
    assert engine.decide(analyst, spec["sf.get_account"]).allowed
    assert not engine.decide(analyst, spec["sf.update_opportunity"]).allowed  # user role: read only
