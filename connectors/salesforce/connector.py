"""Salesforce connector (FR-23): accounts, contacts and opportunities through the REST API.

Authentication is the OAuth 2.0 client credentials flow of an External Client App in the
Developer Edition org: the gateway holds a client id and secret (environment variables only,
NFR-04) and Salesforce runs every call as the app's "run as" user. Setup: README.md here.

The agent never writes SOQL. Each tool has fixed fields and filters, and every value from the
agent is validated (ids, dates, enums) and escaped before it goes into a query, so a tool call
cannot be turned into a different query (SOQL injection).
"""

from __future__ import annotations

import os
import re
import threading
from datetime import date

import httpx2 as httpx

from connectors.base import Connector, ConnectorError, ToolExecutionError, ToolSpec

API_VERSION = "v62.0"
ID = r"[a-zA-Z0-9]{15}(?:[a-zA-Z0-9]{3})?"  # Salesforce record id, 15 or 18 characters
DATE = r"\d{4}-\d{2}-\d{2}"
STAGES = ["Prospecting", "Qualification", "Needs Analysis", "Value Proposition", "Id. Decision Makers",
          "Perception Analysis", "Proposal/Price Quote", "Negotiation/Review", "Closed Won", "Closed Lost"]

ACCOUNT_FIELDS = "Id, Name, Industry, BillingCity, Phone, Website"
CONTACT_FIELDS = "Id, FirstName, LastName, Title, Email, Phone, AccountId"
OPPORTUNITY_FIELDS = "Id, Name, StageName, Amount, CloseDate, AccountId"


def soql_literal(value: str) -> str:
    """A quoted SOQL string literal; quotes and backslashes are escaped."""
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def soql_like(value: str) -> str:
    """A LIKE pattern matching `value` anywhere; the wildcards % and _ in it are taken literally."""
    escaped = value.replace("\\", "\\\\").replace("'", "\\'").replace("%", "\\%").replace("_", "\\_")
    return f"'%{escaped}%'"


def _obj(name, description, properties, required=(), operation="read", object_type="account"):
    return ToolSpec(name=name, description=description, operation=operation, object_type=object_type,
                    input_schema={"type": "object", "properties": properties, "required": list(required),
                                  "additionalProperties": False})


LIMIT = {"type": "integer", "minimum": 1, "maximum": 50}
RECORD_ID = {"type": "string", "pattern": ID}
TEXT80 = {"type": "string", "maxLength": 80}
EMAIL = {"type": "string", "maxLength": 80, "pattern": r"[^@\s]+@[^@\s]+\.[^@\s]+"}
PHONE = {"type": "string", "maxLength": 40}
STAGE = {"type": "string", "enum": STAGES}
CLOSE_DATE = {"type": "string", "pattern": DATE}
AMOUNT = {"type": "number", "minimum": 0}
ACCOUNT_PROPS = {"industry": {"type": "string", "maxLength": 40}, "city": {"type": "string", "maxLength": 40},
                 "phone": PHONE, "website": {"type": "string", "maxLength": 255}}


class SalesforceConnector(Connector):
    prefix = "sf"

    def __init__(self, instance_url: str, client_id: str, client_secret: str,
                 api_version: str = API_VERSION, timeout_s: float = 10.0,
                 transport: httpx.BaseTransport | None = None):
        self._base = instance_url.rstrip("/")
        self._client_id, self._client_secret = client_id, client_secret
        self._version = api_version
        self._http = httpx.Client(timeout=timeout_s, transport=transport)
        self._token: str | None = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ tools
    def tools(self) -> list[ToolSpec]:
        return [
            _obj("sf.query_accounts", "Find accounts by (part of the) name, city or industry.",
                 {"name_contains": {"type": "string", "maxLength": 80},
                  "city": {"type": "string", "maxLength": 40},
                  "industry": {"type": "string", "maxLength": 40}, "limit": LIMIT}),
            _obj("sf.get_account", "One account with its contacts and open opportunities.",
                 {"account_id": RECORD_ID}, ["account_id"]),
            _obj("sf.query_contacts", "Contacts of an account, or found by (part of the) last name.",
                 {"account_id": RECORD_ID, "last_name_contains": {"type": "string", "maxLength": 80},
                  "limit": LIMIT}, object_type="contact"),
            _obj("sf.query_opportunities", "Opportunities, filtered by account and/or stage.",
                 {"account_id": RECORD_ID, "stage": {"type": "string", "enum": STAGES}, "limit": LIMIT},
                 object_type="opportunity"),
            _obj("sf.create_contact", "Create a contact under an account.",
                 {"account_id": RECORD_ID, "first_name": {"type": "string", "maxLength": 40},
                  "last_name": {"type": "string", "maxLength": 80},
                  "title": TEXT80, "email": EMAIL, "phone": PHONE},
                 ["account_id", "last_name"], operation="write", object_type="contact"),
            _obj("sf.update_opportunity", "Change the stage, amount or close date of an opportunity.",
                 {"opportunity_id": RECORD_ID, "stage": {"type": "string", "enum": STAGES},
                  "amount": {"type": "number", "minimum": 0},
                  "close_date": {"type": "string", "pattern": DATE}},
                 ["opportunity_id"], operation="write", object_type="opportunity"),
            _obj("sf.delete_contact", "Delete a contact.", {"contact_id": RECORD_ID}, ["contact_id"],
                 operation="delete", object_type="contact"),
            _obj("sf.create_account", "Create an account.",
                 {"name": TEXT80, **ACCOUNT_PROPS}, ["name"], operation="write"),
            _obj("sf.update_account", "Change the industry, city, phone or website of an account.",
                 {"account_id": RECORD_ID, **ACCOUNT_PROPS}, ["account_id"], operation="write"),
            _obj("sf.update_contact", "Change the title, email or phone of a contact.",
                 {"contact_id": RECORD_ID, "title": TEXT80, "email": EMAIL, "phone": PHONE},
                 ["contact_id"], operation="write", object_type="contact"),
            _obj("sf.create_opportunity", "Create an opportunity under an account.",
                 {"account_id": RECORD_ID, "name": {"type": "string", "maxLength": 120},
                  "stage": STAGE, "close_date": CLOSE_DATE, "amount": AMOUNT},
                 ["account_id", "name", "stage", "close_date"], operation="write", object_type="opportunity"),
        ]

    def call(self, tool: str, arguments: dict) -> dict:
        handler = getattr(self, "_" + tool.removeprefix("sf."), None)
        if handler is None:
            raise ToolExecutionError(f"unknown tool {tool}")
        return handler(**arguments)

    # ------------------------------------------------------------------ reads
    def _query_accounts(self, name_contains=None, city=None, industry=None, limit=10):
        where = []
        if name_contains:
            where.append(f"Name LIKE {soql_like(name_contains)}")
        if city:
            where.append(f"BillingCity = {soql_literal(city)}")
        if industry:
            where.append(f"Industry = {soql_literal(industry)}")
        rows = self._soql(f"SELECT {ACCOUNT_FIELDS} FROM Account{_where(where)} ORDER BY Name LIMIT {limit}")
        return {"accounts": rows, "count": len(rows)}

    def _get_account(self, account_id):
        rows = self._soql(f"SELECT {ACCOUNT_FIELDS} FROM Account WHERE Id = {soql_literal(account_id)}")
        if not rows:
            raise ToolExecutionError(f"account {account_id} not found")
        contacts = self._soql(f"SELECT {CONTACT_FIELDS} FROM Contact WHERE AccountId = "
                              f"{soql_literal(account_id)} ORDER BY LastName LIMIT 20")
        opportunities = self._soql(f"SELECT {OPPORTUNITY_FIELDS} FROM Opportunity WHERE AccountId = "
                                   f"{soql_literal(account_id)} AND IsClosed = false "
                                   "ORDER BY CloseDate LIMIT 20")
        return {"account": rows[0], "contacts": contacts, "open_opportunities": opportunities}

    def _query_contacts(self, account_id=None, last_name_contains=None, limit=10):
        where = []
        if account_id:
            where.append(f"AccountId = {soql_literal(account_id)}")
        if last_name_contains:
            where.append(f"LastName LIKE {soql_like(last_name_contains)}")
        rows = self._soql(f"SELECT {CONTACT_FIELDS} FROM Contact{_where(where)} "
                          f"ORDER BY LastName LIMIT {limit}")
        return {"contacts": rows, "count": len(rows)}

    def _query_opportunities(self, account_id=None, stage=None, limit=10):
        where = []
        if account_id:
            where.append(f"AccountId = {soql_literal(account_id)}")
        if stage:
            where.append(f"StageName = {soql_literal(stage)}")
        rows = self._soql(f"SELECT {OPPORTUNITY_FIELDS} FROM Opportunity{_where(where)} "
                          f"ORDER BY CloseDate LIMIT {limit}")
        return {"opportunities": rows, "count": len(rows)}

    # ------------------------------------------------------------------ writes
    def _create_contact(self, account_id, last_name, first_name=None, title=None, email=None, phone=None):
        return self._create("Contact", {"AccountId": account_id, "LastName": last_name,
                                        "FirstName": first_name, "Title": title, "Email": email,
                                        "Phone": phone})

    def _update_opportunity(self, opportunity_id, stage=None, amount=None, close_date=None):
        _check_date(close_date)
        return self._update("Opportunity", opportunity_id,
                            {"StageName": stage, "Amount": amount, "CloseDate": close_date})

    def _create_account(self, name, industry=None, city=None, phone=None, website=None):
        return self._create("Account", {"Name": name, "Industry": industry, "BillingCity": city,
                                        "Phone": phone, "Website": website})

    def _update_account(self, account_id, industry=None, city=None, phone=None, website=None):
        return self._update("Account", account_id, {"Industry": industry, "BillingCity": city,
                                                    "Phone": phone, "Website": website})

    def _update_contact(self, contact_id, title=None, email=None, phone=None):
        return self._update("Contact", contact_id, {"Title": title, "Email": email, "Phone": phone})

    def _create_opportunity(self, account_id, name, stage, close_date, amount=None):
        _check_date(close_date)
        return self._create("Opportunity", {"AccountId": account_id, "Name": name, "StageName": stage,
                                            "CloseDate": close_date, "Amount": amount})

    def _create(self, sobject: str, fields: dict) -> dict:
        body = {k: v for k, v in fields.items() if v is not None}
        created = self._request("POST", f"/sobjects/{sobject}", json=body)
        return {"created": {"Id": created["id"], **body}}

    def _update(self, sobject: str, record_id: str, fields: dict) -> dict:
        body = {k: v for k, v in fields.items() if v is not None}
        if not body:
            raise ToolExecutionError("nothing to update: give at least one field")
        self._request("PATCH", f"/sobjects/{sobject}/{record_id}", json=body)
        return {"updated": {"Id": record_id, **body}}

    def _delete_contact(self, contact_id):
        self._request("DELETE", f"/sobjects/Contact/{contact_id}")
        return {"deleted": {"Id": contact_id}}

    # ------------------------------------------------------------------ HTTP
    def _soql(self, query: str) -> list[dict]:
        data = self._request("GET", "/query", params={"q": query})
        return [{k: v for k, v in r.items() if k != "attributes"} for r in data.get("records", [])]

    def _authenticate(self) -> str:
        try:
            reply = self._http.post(f"{self._base}/services/oauth2/token",
                                    data={"grant_type": "client_credentials", "client_id": self._client_id,
                                          "client_secret": self._client_secret})
        except httpx.HTTPError as exc:
            raise ConnectorError(f"salesforce unreachable: {type(exc).__name__}") from None
        if reply.status_code != 200:
            # never include the response body: it may echo the client id
            raise ConnectorError(f"salesforce authentication failed ({reply.status_code})")
        data = reply.json()
        if data.get("instance_url"):
            self._base = data["instance_url"].rstrip("/")
        return data["access_token"]

    def _request(self, method: str, path: str, retry: bool = True, **kwargs) -> dict:
        with self._lock:
            if self._token is None:
                self._token = self._authenticate()
            token = self._token
        url = f"{self._base}/services/data/{self._version}{path}"
        try:
            reply = self._http.request(method, url, headers={"Authorization": f"Bearer {token}"}, **kwargs)
        except httpx.HTTPError as exc:
            raise ConnectorError(f"salesforce unreachable: {type(exc).__name__}") from None
        if reply.status_code == 401 and retry:  # token expired: fetch a new one once
            with self._lock:
                self._token = None
            return self._request(method, path, retry=False, **kwargs)
        if reply.status_code >= 500:
            raise ConnectorError(f"salesforce error {reply.status_code}")
        if reply.status_code >= 400:
            raise ToolExecutionError(_salesforce_message(reply))
        return reply.json() if reply.content else {}


def _check_date(value: str | None) -> None:
    """The pattern only checks the shape; 2026-02-30 has the shape but is no date."""
    if value is not None:
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ToolExecutionError("close_date is not a valid date") from None


def _where(conditions: list[str]) -> str:
    return " WHERE " + " AND ".join(conditions) if conditions else ""


def _salesforce_message(reply: httpx.Response) -> str:
    """Salesforce's own error message (e.g. a validation rule), shortened."""
    try:
        errors = reply.json()
        first = errors[0] if isinstance(errors, list) else errors
        message = f"{first.get('errorCode', 'ERROR')}: {first.get('message', '')}"
    except (ValueError, AttributeError, IndexError):
        message = f"request failed ({reply.status_code})"
    return re.sub(r"\s+", " ", message)[:300]


def salesforce_from_env() -> SalesforceConnector | None:
    """Configured from SF_INSTANCE_URL, SF_CLIENT_ID and SF_CLIENT_SECRET; None if they are missing."""
    keys = ("SF_INSTANCE_URL", "SF_CLIENT_ID", "SF_CLIENT_SECRET")
    url, client_id, secret = (os.environ.get(k) for k in keys)
    if not (url and client_id and secret):
        return None
    return SalesforceConnector(url, client_id, secret, os.environ.get("SF_API_VERSION", API_VERSION))
