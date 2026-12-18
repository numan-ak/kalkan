"""Put the demo records into the Salesforce Developer Edition org (run once; safe to run again).

Uses the same connector and the same SF_* environment variables as the gateway, so it also checks
that the External Client App works before the demo:

    python scripts/seed_salesforce.py

Records that already exist (same account name, contact last name, opportunity name) are skipped.
All names are fictional.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from connectors.base import ConnectorError, ToolExecutionError  # noqa: E402
from connectors.salesforce import salesforce_from_env  # noqa: E402
from gateway.localenv import load_local_env  # noqa: E402

ACCOUNTS = [
    {"name": "Atlas Boya Sanayi A.Ş.", "industry": "Manufacturing", "city": "İstanbul",
     "contacts": [{"first_name": "Selin", "last_name": "Arslan", "title": "Satın Alma Müdürü",
                   "email": "selin.arslan@atlas-boya.example"},
                  {"first_name": "Burak", "last_name": "Yıldız", "title": "Muhasebe Uzmanı",
                   "email": "burak.yildiz@atlas-boya.example"}],
     "opportunities": [{"name": "Atlas 2027 hammadde tedariki", "stage": "Proposal/Price Quote",
                        "close_date": "2027-02-15", "amount": 185000}]},
    {"name": "Deniz Lojistik Ltd.", "industry": "Transportation", "city": "İzmir",
     "contacts": [{"first_name": "Can", "last_name": "Özkan", "title": "Operasyon Şefi",
                   "email": "can.ozkan@deniz-lojistik.example"}],
     "opportunities": [{"name": "Deniz depo etiketleme projesi", "stage": "Qualification",
                        "close_date": "2027-04-30", "amount": 42000}]},
    {"name": "Kuzey Gıda Dağıtım A.Ş.", "industry": "Food & Beverage", "city": "Ankara",
     "contacts": [{"first_name": "Zeynep", "last_name": "Koç", "title": "Genel Müdür Yardımcısı",
                   "email": "zeynep.koc@kuzey-gida.example"}],
     "opportunities": [{"name": "Kuzey soğuk zincir yenileme", "stage": "Negotiation/Review",
                        "close_date": "2027-01-20", "amount": 96500}]},
]


def main() -> int:
    load_local_env()
    sf = salesforce_from_env()
    if sf is None:
        print("Set SF_INSTANCE_URL, SF_CLIENT_ID and SF_CLIENT_SECRET first "
              "(connectors/salesforce/README.md).")
        return 1
    try:
        for spec in ACCOUNTS:
            name = spec["name"]
            found = [a for a in sf.call("sf.query_accounts", {"name_contains": name, "limit": 5})["accounts"]
                     if a["Name"] == name]
            if found:
                account_id = found[0]["Id"]
                print(f"= account  {name} ({account_id})")
            else:
                account_id = sf.call("sf.create_account", {"name": name, "industry": spec["industry"],
                                                           "city": spec["city"]})["created"]["Id"]
                print(f"+ account  {name} ({account_id})")
            detail = sf.call("sf.get_account", {"account_id": account_id})
            have_contacts = {c["LastName"] for c in detail["contacts"]}
            for contact in spec["contacts"]:
                if contact["last_name"] in have_contacts:
                    print(f"  = contact {contact['first_name']} {contact['last_name']}")
                    continue
                sf.call("sf.create_contact", {"account_id": account_id, **contact})
                print(f"  + contact {contact['first_name']} {contact['last_name']}")
            have_opps = {o["Name"] for o in sf.call("sf.query_opportunities",
                                                    {"account_id": account_id, "limit": 50})["opportunities"]}
            for opp in spec["opportunities"]:
                if opp["name"] in have_opps:
                    print(f"  = opportunity {opp['name']}")
                    continue
                sf.call("sf.create_opportunity", {"account_id": account_id, **opp})
                print(f"  + opportunity {opp['name']}")
    except (ConnectorError, ToolExecutionError) as exc:
        print(f"Salesforce said no: {exc}")
        return 2
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
