"""Salesforce connector: accounts, contacts and opportunities through the REST API (FR-23)."""

from .connector import SalesforceConnector, salesforce_from_env

__all__ = ["SalesforceConnector", "salesforce_from_env"]
