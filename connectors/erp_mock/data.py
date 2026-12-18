"""Fictional sample data. No real companies, people or orders."""

CUSTOMERS = {
    "C-101": {"id": "C-101", "name": "Atlas Boya San. A.Ş.", "region": "Marmara"},
    "C-102": {"id": "C-102", "name": "Deniz Tekstil Ltd.", "region": "Ege"},
    "C-103": {"id": "C-103", "name": "Kuzey Plastik A.Ş.", "region": "Karadeniz"},
    "C-104": {"id": "C-104", "name": "Anadolu Ambalaj Ltd.", "region": "İç Anadolu"},
}

PRODUCTS = {
    "P-200": {"sku": "P-200", "name": "Ester bazlı plastikleştirici", "unit": "kg"},
    "P-201": {"sku": "P-201", "name": "Solvent karışımı", "unit": "lt"},
    "P-202": {"sku": "P-202", "name": "Endüstriyel yağlayıcı", "unit": "kg"},
}

STOCK = {"P-200": 12_500, "P-201": 4_200, "P-202": 0}

INVOICES = {
    "F-2026-0311": {"id": "F-2026-0311", "order_id": "S-1040", "customer_id": "C-101", "amount": 186_000.00,
                    "currency": "TRY", "issued": "2026-11-04", "due": "2026-12-04", "status": "paid"},
    "F-2026-0318": {"id": "F-2026-0318", "order_id": "S-1043", "customer_id": "C-103", "amount": 139_500.00,
                    "currency": "TRY", "issued": "2026-11-15", "due": "2026-12-15", "status": "open"},
    "F-2026-0290": {"id": "F-2026-0290", "order_id": "S-1037", "customer_id": "C-102", "amount": 52_800.00,
                    "currency": "TRY", "issued": "2026-10-10", "due": "2026-11-09", "status": "overdue"},
    "F-2026-0302": {"id": "F-2026-0302", "order_id": "S-1039", "customer_id": "C-104", "amount": 18_250.00,
                    "currency": "EUR", "issued": "2026-10-28", "due": "2026-11-27", "status": "overdue"},
}

ORDERS = {
    "S-1037": {"id": "S-1037", "customer_id": "C-102", "sku": "P-201", "quantity": 480,
               "status": "invoiced", "date": "2026-10-08"},
    "S-1039": {"id": "S-1039", "customer_id": "C-104", "sku": "P-200", "quantity": 150,
               "status": "invoiced", "date": "2026-10-27"},
    "S-1040": {"id": "S-1040", "customer_id": "C-101", "sku": "P-200", "quantity": 2_000,
               "status": "shipped", "date": "2026-11-02"},
    "S-1041": {"id": "S-1041", "customer_id": "C-102", "sku": "P-201", "quantity": 600,
               "status": "open", "date": "2026-11-09"},
    "S-1042": {"id": "S-1042", "customer_id": "C-101", "sku": "P-202", "quantity": 300,
               "status": "open", "date": "2026-11-12"},
    "S-1043": {"id": "S-1043", "customer_id": "C-103", "sku": "P-200", "quantity": 1_500,
               "status": "invoiced", "date": "2026-11-14"},
    "S-1044": {"id": "S-1044", "customer_id": "C-104", "sku": "P-201", "quantity": 250,
               "status": "cancelled", "date": "2026-11-16"},
}
