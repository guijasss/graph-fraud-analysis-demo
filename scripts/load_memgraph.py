#!/usr/bin/env python3
"""Load the generated steel-logistics fraud dataset into Memgraph."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from gqlalchemy import Memgraph


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = ROOT / "data" / "generated"


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def cast_properties(row: dict[str, str]) -> dict[str, object]:
    parsed: dict[str, object] = {}
    for key, value in row.items():
        if value in {"true", "false"}:
            parsed[key] = value == "true"
            continue
        if key.endswith("_tons") or key.endswith("_km") or key.endswith("_size") or key.endswith("_count"):
            parsed[key] = float(value) if "." in value else int(value)
            continue
        if key.endswith("_brl") or key in {"latitude", "longitude"}:
            parsed[key] = float(value)
            continue
        parsed[key] = value
    return parsed


def merge_nodes(db: Memgraph, label: str, key_field: str, rows: list[dict[str, str]]) -> None:
    query = f"""
    MERGE (n:{label} {{{key_field}: $key}})
    SET n += $props
    """
    for row in rows:
        props = cast_properties(row)
        db.execute(query, {"key": props[key_field], "props": props})


def merge_relationships(
    db: Memgraph,
    left_label: str,
    left_key: str,
    right_label: str,
    right_key: str,
    rel_type: str,
    rows: list[dict[str, str]],
) -> None:
    query = f"""
    MATCH (a:{left_label} {{{left_key}: $left_value}})
    MATCH (b:{right_label} {{{right_key}: $right_value}})
    MERGE (a)-[r:{rel_type}]->(b)
    """
    for row in rows:
        db.execute(
            query,
            {
                "left_value": row[left_key],
                "right_value": row[right_key],
            },
        )


def load_schema(db: Memgraph) -> None:
    statements = [
        "CREATE INDEX ON :Supplier(supplier_id);",
        "CREATE INDEX ON :Carrier(carrier_id);",
        "CREATE INDEX ON :Driver(driver_id);",
        "CREATE INDEX ON :Truck(truck_id);",
        "CREATE INDEX ON :SteelMill(mill_id);",
        "CREATE INDEX ON :Shipment(shipment_id);",
        "CREATE INDEX ON :FraudFlag(flag_id);",
        "CREATE INDEX ON :BankAccount(bank_account_id);",
        "CREATE INDEX ON :Contact(contact_id);",
        "CREATE INDEX ON :Address(address_id);",
    ]
    for statement in statements:
        try:
            db.execute(statement)
        except Exception:
            pass


def clear_database(db: Memgraph) -> None:
    db.execute("MATCH (n) DETACH DELETE n;")


def load_dataset(db: Memgraph, data_dir: Path) -> None:
    merge_nodes(db, "SteelMill", "mill_id", read_rows(data_dir / "steel_mills.csv"))
    merge_nodes(db, "Supplier", "supplier_id", read_rows(data_dir / "suppliers.csv"))
    merge_nodes(db, "Carrier", "carrier_id", read_rows(data_dir / "carriers.csv"))
    merge_nodes(db, "Driver", "driver_id", read_rows(data_dir / "drivers.csv"))
    merge_nodes(db, "Truck", "truck_id", read_rows(data_dir / "trucks.csv"))
    merge_nodes(db, "Address", "address_id", read_rows(data_dir / "addresses.csv"))
    merge_nodes(db, "Contact", "contact_id", read_rows(data_dir / "contacts.csv"))
    merge_nodes(db, "BankAccount", "bank_account_id", read_rows(data_dir / "bank_accounts.csv"))
    merge_nodes(db, "Shipment", "shipment_id", read_rows(data_dir / "shipments.csv"))
    merge_nodes(db, "FraudFlag", "flag_id", read_rows(data_dir / "fraud_flags.csv"))

    merge_relationships(db, "Supplier", "supplier_id", "Address", "address_id", "LOCATED_AT", read_rows(data_dir / "supplier_addresses.csv"))
    merge_relationships(db, "Carrier", "carrier_id", "Address", "address_id", "LOCATED_AT", read_rows(data_dir / "carrier_addresses.csv"))
    merge_relationships(db, "SteelMill", "mill_id", "Address", "address_id", "LOCATED_AT", read_rows(data_dir / "mill_addresses.csv"))
    merge_relationships(db, "Supplier", "supplier_id", "Contact", "contact_id", "HAS_CONTACT", read_rows(data_dir / "supplier_contacts.csv"))
    merge_relationships(db, "Carrier", "carrier_id", "Contact", "contact_id", "HAS_CONTACT", read_rows(data_dir / "carrier_contacts.csv"))
    merge_relationships(db, "Supplier", "supplier_id", "BankAccount", "bank_account_id", "USES_BANK_ACCOUNT", read_rows(data_dir / "supplier_bank_accounts.csv"))
    merge_relationships(db, "Carrier", "carrier_id", "BankAccount", "bank_account_id", "USES_BANK_ACCOUNT", read_rows(data_dir / "carrier_bank_accounts.csv"))
    merge_relationships(db, "Driver", "driver_id", "Supplier", "supplier_id", "AUTHORIZED_AT", read_rows(data_dir / "driver_supplier_access.csv"))
    merge_relationships(db, "Driver", "driver_id", "Carrier", "carrier_id", "EMPLOYED_BY", read_rows(data_dir / "driver_carrier_assignments.csv"))
    merge_relationships(db, "Shipment", "shipment_id", "Supplier", "supplier_id", "ORIGINATES_FROM", read_rows(data_dir / "shipment_suppliers.csv"))
    merge_relationships(db, "Shipment", "shipment_id", "SteelMill", "mill_id", "DELIVERS_TO", read_rows(data_dir / "shipment_mills.csv"))
    merge_relationships(db, "Shipment", "shipment_id", "Carrier", "carrier_id", "OPERATED_BY", read_rows(data_dir / "shipment_carriers.csv"))
    merge_relationships(db, "Shipment", "shipment_id", "Driver", "driver_id", "DRIVEN_BY", read_rows(data_dir / "shipment_drivers.csv"))
    merge_relationships(db, "Shipment", "shipment_id", "Truck", "truck_id", "USES_TRUCK", read_rows(data_dir / "shipment_trucks.csv"))

    flag_rows = read_rows(data_dir / "fraud_flags.csv")
    for row in flag_rows:
        entity_type = row["entity_type"]
        entity_id = row["entity_id"]
        key_field = {
            "Supplier": "supplier_id",
            "Carrier": "carrier_id",
            "Driver": "driver_id",
            "Truck": "truck_id",
            "Shipment": "shipment_id",
        }[entity_type]
        db.execute(
            f"""
            MATCH (f:FraudFlag {{flag_id: $flag_id}})
            MATCH (e:{entity_type} {{{key_field}: $entity_id}})
            MERGE (f)-[:FLAGS]->(e)
            """,
            {"flag_id": row["flag_id"], "entity_id": entity_id},
        )


def print_examples() -> None:
    print("Example Memgraph queries:")
    print(
        """
MATCH (f:FraudFlag)-[:FLAGS]->(n)
RETURN f.flag_type, f.severity, labels(n)[0] AS entity_type, coalesce(n.name, n.shipment_id, n.driver_id, n.carrier_id, n.supplier_id) AS entity
ORDER BY f.severity DESC, f.flag_type;
        """.strip()
    )
    print(
        """
MATCH (d:Driver)-[:AUTHORIZED_AT]->(s:Supplier)
WITH d, collect(DISTINCT s.supplier_id) AS suppliers,
     sum(CASE WHEN s.is_fraudulent THEN 1 ELSE 0 END) AS fraud_supplier_count
WHERE size(suppliers) > 1 AND fraud_supplier_count > 0
RETURN d.driver_id, suppliers;
        """.strip()
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the generated fraud dataset into Memgraph.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=7687, type=int)
    parser.add_argument("--username", default="")
    parser.add_argument("--password", default="")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--preserve", action="store_true", help="Keep existing graph content.")
    args = parser.parse_args()

    db = Memgraph(host=args.host, port=args.port, username=args.username, password=args.password)
    load_schema(db)
    if not args.preserve:
        clear_database(db)
    load_dataset(db, args.data_dir)
    manifest = read_rows(args.data_dir / "manifest.csv")[0]
    print(f"Loaded dataset into Memgraph from {args.data_dir}")
    print(
        f"Suppliers={manifest['supplier_count']} Carriers={manifest['carrier_count']} Drivers={manifest['driver_count']} "
        f"Shipments={manifest['shipment_count']} Flags={manifest['flag_count']}"
    )
    print_examples()


if __name__ == "__main__":
    main()
