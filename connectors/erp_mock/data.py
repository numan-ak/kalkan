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

ORDERS = {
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
