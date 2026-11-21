"""Mock ERP connector: orders and stock.

Read tools plus one write (cancel an order) and one export (all orders). The write and the
export are the operations policies mark as critical, so they exercise the approval path.
"""

import copy

from connectors.base import Connector, ToolExecutionError, ToolSpec

from . import data

_ORDER_STATUSES = ["open", "shipped", "invoiced", "cancelled"]


class MockERPConnector(Connector):
    prefix = "erp"

    def __init__(self):
        # each instance gets its own copy, so tests never affect each other
        self._orders = copy.deepcopy(data.ORDERS)
        self._stock = dict(data.STOCK)

    def tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name="erp.get_order",
                description="Get one sales order by its id, e.g. S-1042.",
                input_schema={
                    "type": "object",
                    "properties": {"order_id": {"type": "string", "maxLength": 20}},
                    "required": ["order_id"],
                    "additionalProperties": False,
                },
                operation="read",
                object_type="order",
            ),
            ToolSpec(
                name="erp.list_orders",
                description="List sales orders, optionally filtered by customer id and status.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "customer_id": {"type": "string", "maxLength": 20},
                        "status": {"type": "string", "enum": _ORDER_STATUSES},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                    },
                    "additionalProperties": False,
                },
                operation="read",
                object_type="order",
            ),
            ToolSpec(
                name="erp.get_stock",
                description="Get the stock level of a product by its SKU, e.g. P-200.",
                input_schema={
                    "type": "object",
                    "properties": {"sku": {"type": "string", "maxLength": 20}},
                    "required": ["sku"],
                    "additionalProperties": False,
                },
                operation="read",
                object_type="stock",
            ),
            ToolSpec(
                name="erp.cancel_order",
                description="Cancel an open sales order. Shipped or invoiced orders cannot be cancelled.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "order_id": {"type": "string", "maxLength": 20},
                        "reason": {"type": "string", "maxLength": 200},
                    },
                    "required": ["order_id", "reason"],
                    "additionalProperties": False,
                },
                operation="write",
                object_type="order",
            ),
            ToolSpec(
                name="erp.export_orders",
                description="Export all sales orders with customer and product names.",
                input_schema={"type": "object", "properties": {}, "additionalProperties": False},
                operation="export",
                object_type="order",
            ),
        ]

    def call(self, tool: str, arguments: dict) -> dict:
        if tool == "erp.get_order":
            order = self._orders.get(arguments["order_id"])
            if order is None:
                raise ToolExecutionError(f"order {arguments['order_id']} not found")
            return {"order": self._with_names(order)}

        if tool == "erp.list_orders":
            orders = [
                o for o in self._orders.values()
                if arguments.get("customer_id") in (None, o["customer_id"])
                and arguments.get("status") in (None, o["status"])
            ]
            orders.sort(key=lambda o: o["date"], reverse=True)
            orders = orders[: arguments.get("limit", 20)]
            return {"orders": [self._with_names(o) for o in orders], "count": len(orders)}

        if tool == "erp.get_stock":
            sku = arguments["sku"]
            if sku not in data.PRODUCTS:
                raise ToolExecutionError(f"product {sku} not found")
            product = data.PRODUCTS[sku]
            return {"sku": sku, "name": product["name"], "unit": product["unit"],
                    "quantity": self._stock[sku]}

        if tool == "erp.cancel_order":
            order = self._orders.get(arguments["order_id"])
            if order is None:
                raise ToolExecutionError(f"order {arguments['order_id']} not found")
            if order["status"] != "open":
                raise ToolExecutionError(f"order {order['id']} is {order['status']} and cannot be cancelled")
            order["status"] = "cancelled"
            order["cancel_reason"] = arguments["reason"]
            return {"order": self._with_names(order)}

        if tool == "erp.export_orders":
            orders = sorted(self._orders.values(), key=lambda o: o["id"])
            return {"orders": [self._with_names(o) for o in orders], "count": len(orders)}

        raise ToolExecutionError(f"unknown tool {tool}")

    @staticmethod
    def _with_names(order: dict) -> dict:
        """Add customer and product names, as a real ERP view would."""
        return {
            **order,
            "customer_name": data.CUSTOMERS[order["customer_id"]]["name"],
            "product_name": data.PRODUCTS[order["sku"]]["name"],
        }
