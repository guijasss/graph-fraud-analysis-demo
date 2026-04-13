#!/usr/bin/env python3
"""Generate a realistic steel-mill logistics fraud graph dataset."""

from __future__ import annotations

import csv
import math
import random
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "data" / "generated"
BASE_TIME = datetime(2026, 1, 1, 6, 0, 0)
SEED = 17
random.seed(SEED)


STEEL_MILLS = [
    ("M001", "Usina Araguaia", "Volta Redonda", "RJ", "Slabs"),
    ("M002", "Siderurgica Serra Azul", "Ouro Branco", "MG", "Billets"),
    ("M003", "Complexo Tubarao", "Serra", "ES", "Coils"),
    ("M004", "Usina Vale do Aco", "Ipatinga", "MG", "Pig Iron"),
]

SUPPLIER_NAMES = [
    "Minas Ferro Gusa", "Pedra Norte Mineracao", "Vale da Escoria Industrial",
    "Rotor Comercial de Sucata", "Ribeira Carbono", "Metal Sul Insumos",
    "EcoForno Refratarios", "Ponte Alta Logistica de Patio", "Alfa Coque e Redutores",
    "Candeias Materiais Siderurgicos", "Boreal Agregados", "Nova Lima Fundentes",
    "Triangulo Minerio Processado", "Mantiqueira Fundicao e Carga", "Cedro Recuperadora",
    "Horizonte Industrial de Gusa", "Vetor Sinter Feed", "Atlas Fluxantes",
]

CARRIER_NAMES = [
    "Rota de Aco Transportes", "Eixo Sul Cargas", "Serra Forte Logistica",
    "Ponteio Rodoviario", "Malha Bruta Transportes", "Via Forno Express",
    "Estrada Real Carrier", "Nordeste Patio e Carga", "Carga Patio Integrada",
    "Nucleo Pesado Transportes", "Linha Quente Fretes", "Planalto Roll-On",
]

FIRST_NAMES = [
    "Carlos", "Marcos", "Julio", "Roberto", "Leandro", "Fabio", "Ailton", "Paulo",
    "Edson", "Mateus", "Rafael", "Bruno", "Daniel", "Joao", "Thiago", "Andre",
    "Silvio", "Gilberto", "Sergio", "Luciano", "Wagner", "Fernando", "Douglas",
]

LAST_NAMES = [
    "Souza", "Oliveira", "Lima", "Santos", "Pereira", "Gomes", "Mendes", "Alves",
    "Ramos", "Ferreira", "Carvalho", "Teixeira", "Barbosa", "Araujo", "Moraes",
    "Costa", "Silva", "Assis", "Batista", "Correia", "Macedo",
]

MATERIALS = [
    ("iron_ore", 240, 520),
    ("scrap_metal", 80, 260),
    ("limestone", 55, 140),
    ("metallurgical_coke", 260, 540),
    ("pig_iron", 520, 950),
    ("refractory_bricks", 600, 1500),
]

CITY_COORDS = {
    "Volta Redonda,RJ": (-22.5201, -44.1047),
    "Ouro Branco,MG": (-20.5235, -43.6949),
    "Serra,ES": (-20.1286, -40.3078),
    "Ipatinga,MG": (-19.4706, -42.5476),
    "Belo Horizonte,MG": (-19.9167, -43.9345),
    "Sete Lagoas,MG": (-19.4658, -44.2467),
    "Joao Monlevade,MG": (-19.8126, -43.1734),
    "Betim,MG": (-19.9670, -44.1983),
    "Contagem,MG": (-19.9317, -44.0539),
    "Congonhas,MG": (-20.5051, -43.8578),
    "Vitoria,ES": (-20.3155, -40.3128),
    "Linhares,ES": (-19.3911, -40.0722),
    "Divinopolis,MG": (-20.1389, -44.8839),
    "Timoteo,MG": (-19.5828, -42.6446),
    "Nova Era,MG": (-19.7500, -43.0333),
}

ROAD_MULTIPLIER = 1.23


def ensure_output_dir() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def timestamp(days: int, hour: int = 8) -> str:
    return (BASE_TIME + timedelta(days=days, hours=hour)).isoformat(timespec="seconds")


def random_tax_id(kind: str) -> str:
    if kind == "cnpj":
        return "".join(str(random.randint(0, 9)) for _ in range(14))
    return "".join(str(random.randint(0, 9)) for _ in range(11))


def make_phone(idx: int) -> str:
    return f"+55-31-9{(20000000 + idx):08d}"


def make_email(name: str, domain: str) -> str:
    local = name.lower().replace(" ", ".").replace("&", "e")
    return f"{local}@{domain}"


def coord_for(city: str, state: str) -> tuple[float, float]:
    return CITY_COORDS[f"{city},{state}"]


def road_km(origin_city: str, origin_state: str, dest_city: str, dest_state: str) -> float:
    lat1, lon1 = coord_for(origin_city, origin_state)
    lat2, lon2 = coord_for(dest_city, dest_state)
    radius_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(radius_km * c * ROAD_MULTIPLIER, 1)


def write_csv(name: str, rows: list[dict]) -> None:
    if not rows:
        return
    path = OUTPUT_DIR / name
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def connected_components(adjacency: dict[str, set[str]]) -> list[set[str]]:
    seen: set[str] = set()
    components: list[set[str]] = []
    for start in adjacency:
        if start in seen:
            continue
        stack = [start]
        component: set[str] = set()
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            component.add(node)
            stack.extend(adjacency.get(node, set()) - seen)
        components.append(component)
    return components


def build_entities() -> dict[str, list[dict]]:
    mills = []
    mill_addresses = []
    addresses = []
    contacts = []
    bank_accounts = []
    suppliers = []
    carriers = []
    drivers = []
    trucks = []
    supplier_contacts = []
    carrier_contacts = []
    supplier_addresses = []
    carrier_addresses = []
    mill_address_edges = []
    supplier_bank_accounts = []
    carrier_bank_accounts = []
    driver_supplier_access = []
    driver_carrier_assignments = []

    for mill_id, name, city, state, commodity in STEEL_MILLS:
        mills.append(
            {
                "mill_id": mill_id,
                "name": name,
                "city": city,
                "state": state,
                "commodity_focus": commodity,
            }
        )
        address_id = f"A_{mill_id}"
        addresses.append(
            {
                "address_id": address_id,
                "label": f"{name} Gate Complex",
                "street": f"Rodovia Industrial {random.randint(100, 950)}",
                "district": "Distrito Metalurgico",
                "city": city,
                "state": state,
                "postal_code": f"{random.randint(30000, 99999)}-000",
                "latitude": coord_for(city, state)[0],
                "longitude": coord_for(city, state)[1],
            }
        )
        mill_address_edges.append({"mill_id": mill_id, "address_id": address_id, "role": "PLANT"})

    supplier_cities = [
        ("Belo Horizonte", "MG"), ("Sete Lagoas", "MG"), ("Joao Monlevade", "MG"),
        ("Betim", "MG"), ("Contagem", "MG"), ("Congonhas", "MG"),
        ("Divinopolis", "MG"), ("Timoteo", "MG"), ("Nova Era", "MG"),
    ]
    carrier_cities = [
        ("Belo Horizonte", "MG"), ("Sete Lagoas", "MG"), ("Joao Monlevade", "MG"),
        ("Betim", "MG"), ("Contagem", "MG"), ("Vitoria", "ES"), ("Linhares", "ES"),
    ]
    domains = ["operacoes.com.br", "log.br", "supply.com.br", "industrial.com.br"]
    banks = ["Banco do Brasil", "Itau", "Bradesco", "Santander", "Sicoob"]

    fraud_supplier_ids = {"S004", "S013"}
    new_high_risk_supplier = "S013"
    shared_address_id = "A_SHARED_RING"
    shared_contact_id = "C_SHARED_RING"
    shared_bank_id = "B_SHARED_RING"

    addresses.append(
        {
            "address_id": shared_address_id,
            "label": "Galpao Compartilhado 7",
            "street": "Avenida do Patio 777",
            "district": "Distrito Industrial",
            "city": "Betim",
            "state": "MG",
            "postal_code": "32600-700",
            "latitude": coord_for("Betim", "MG")[0],
            "longitude": coord_for("Betim", "MG")[1],
        }
    )
    contacts.append(
        {
            "contact_id": shared_contact_id,
            "contact_name": "Central Operacional Patio 7",
            "phone": make_phone(999),
            "email": "operacao@patio7-log.com.br",
        }
    )
    bank_accounts.append(
        {
            "bank_account_id": shared_bank_id,
            "bank_name": "Banco do Brasil",
            "branch_code": "3381",
            "account_number_masked": "0112233-9",
            "pix_key": "financeiro.patio7@pix.br",
        }
    )

    for idx, name in enumerate(SUPPLIER_NAMES, start=1):
        supplier_id = f"S{idx:03d}"
        city, state = random.choice(supplier_cities)
        is_fraud = supplier_id in fraud_supplier_ids
        created_days_ago = random.randint(5, 20) if supplier_id == new_high_risk_supplier else random.randint(220, 1600)
        status = "SUSPENDED" if is_fraud else "ACTIVE"
        risk_tier = "high" if is_fraud else random.choice(["low", "low", "medium"])
        suppliers.append(
            {
                "supplier_id": supplier_id,
                "name": name,
                "supplier_type": random.choice(["ore_processor", "scrap_yard", "flux_supplier", "refractory_vendor"]),
                "tax_id": random_tax_id("cnpj"),
                "created_at": (BASE_TIME - timedelta(days=created_days_ago)).date().isoformat(),
                "status": status,
                "is_fraudulent": str(is_fraud).lower(),
                "risk_tier": risk_tier,
                "city": city,
                "state": state,
            }
        )
        address_id = shared_address_id if supplier_id in {"S004", "S013"} else f"A_{supplier_id}"
        if address_id != shared_address_id:
            addresses.append(
                {
                    "address_id": address_id,
                    "label": f"{name} Yard",
                    "street": f"Rua Industrial {random.randint(10, 990)}",
                    "district": "Zona de Carga",
                    "city": city,
                    "state": state,
                    "postal_code": f"{random.randint(30000, 39999)}-000",
                    "latitude": coord_for(city, state)[0],
                    "longitude": coord_for(city, state)[1],
                }
            )
        supplier_addresses.append({"supplier_id": supplier_id, "address_id": address_id, "role": "HQ"})

        contact_id = shared_contact_id if supplier_id in {"S004", "S013"} else f"C_{supplier_id}"
        if contact_id != shared_contact_id:
            domain = random.choice(domains)
            contacts.append(
                {
                    "contact_id": contact_id,
                    "contact_name": f"{name} Operacoes",
                    "phone": make_phone(idx),
                    "email": make_email(name, domain),
                }
            )
        supplier_contacts.append({"supplier_id": supplier_id, "contact_id": contact_id, "role": "OPERATIONS"})

        bank_id = shared_bank_id if supplier_id in {"S004", "S013"} else f"B_{supplier_id}"
        if bank_id != shared_bank_id:
            bank_accounts.append(
                {
                    "bank_account_id": bank_id,
                    "bank_name": random.choice(banks),
                    "branch_code": f"{random.randint(1000, 9999)}",
                    "account_number_masked": f"{random.randint(1000000, 9999999)}-{random.randint(0, 9)}",
                    "pix_key": f"financeiro.{supplier_id.lower()}@pix.br",
                }
            )
        supplier_bank_accounts.append({"supplier_id": supplier_id, "bank_account_id": bank_id, "role": "PAYMENT"})

    risky_carriers = {"C003", "C010"}
    for idx, name in enumerate(CARRIER_NAMES, start=1):
        carrier_id = f"C{idx:03d}"
        city, state = random.choice(carrier_cities)
        carriers.append(
            {
                "carrier_id": carrier_id,
                "name": name,
                "tax_id": random_tax_id("cnpj"),
                "fleet_size": random.randint(8, 65),
                "status": "UNDER_REVIEW" if carrier_id in risky_carriers else "ACTIVE",
                "city": city,
                "state": state,
            }
        )
        address_id = shared_address_id if carrier_id == "C010" else f"A_{carrier_id}"
        if address_id != shared_address_id:
            addresses.append(
                {
                    "address_id": address_id,
                    "label": f"{name} Garage",
                    "street": f"Avenida do Transporte {random.randint(10, 990)}",
                    "district": "Distrito Rodoviario",
                    "city": city,
                    "state": state,
                    "postal_code": f"{random.randint(30000, 99999)}-000",
                    "latitude": coord_for(city, state)[0],
                    "longitude": coord_for(city, state)[1],
                }
            )
        carrier_addresses.append({"carrier_id": carrier_id, "address_id": address_id, "role": "GARAGE"})

        contact_id = shared_contact_id if carrier_id in {"C003", "C010"} else f"CNT_{carrier_id}"
        if contact_id not in {shared_contact_id}:
            contacts.append(
                {
                    "contact_id": contact_id,
                    "contact_name": f"{name} Torre de Controle",
                    "phone": make_phone(100 + idx),
                    "email": make_email(name, "transportes.com.br"),
                }
            )
        carrier_contacts.append({"carrier_id": carrier_id, "contact_id": contact_id, "role": "DISPATCH"})

        bank_id = shared_bank_id if carrier_id == "C010" else f"BC_{carrier_id}"
        if bank_id not in {shared_bank_id}:
            bank_accounts.append(
                {
                    "bank_account_id": bank_id,
                    "bank_name": random.choice(banks),
                    "branch_code": f"{random.randint(1000, 9999)}",
                    "account_number_masked": f"{random.randint(1000000, 9999999)}-{random.randint(0, 9)}",
                    "pix_key": f"repasse.{carrier_id.lower()}@pix.br",
                }
            )
        carrier_bank_accounts.append({"carrier_id": carrier_id, "bank_account_id": bank_id, "role": "SETTLEMENT"})

    for idx in range(1, 161):
        driver_id = f"D{idx:03d}"
        carrier_id = random.choice([row["carrier_id"] for row in carriers])
        name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
        drivers.append(
            {
                "driver_id": driver_id,
                "name": name,
                "cpf": random_tax_id("cpf"),
                "license_number": f"MG-{random.randint(1000000, 9999999)}",
                "license_category": random.choice(["E", "E", "D"]),
                "status": "ACTIVE",
                "home_city": random.choice(supplier_cities + carrier_cities)[0],
                "home_state": random.choice(["MG", "MG", "ES"]),
            }
        )
        driver_carrier_assignments.append({"driver_id": driver_id, "carrier_id": carrier_id, "role": "EMPLOYED"})
        authorized_suppliers = random.sample(
            [row["supplier_id"] for row in suppliers if row["supplier_id"] not in fraud_supplier_ids],
            k=1,
        )
        if driver_id in {"D005", "D019", "D021", "D033", "D120"}:
            authorized_suppliers = ["S004", random.choice(["S002", "S006", "S011", "S017"])]
        if driver_id in {"D042", "D055", "D073"}:
            authorized_suppliers = ["S013", random.choice(["S001", "S008", "S014"])]
        for supplier_id in authorized_suppliers:
            driver_supplier_access.append({"driver_id": driver_id, "supplier_id": supplier_id, "access_type": "YARD_BADGE"})

    for idx in range(1, 121):
        truck_id = f"T{idx:03d}"
        carrier_id = random.choice([row["carrier_id"] for row in carriers])
        trucks.append(
            {
                "truck_id": truck_id,
                "carrier_id": carrier_id,
                "plate": f"{random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ')}{random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ')}{random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ')}{random.randint(1000, 9999)}",
                "capacity_tons": random.choice([27, 30, 32, 35]),
                "truck_type": random.choice(["road_train", "dump_truck", "flatbed"]),
                "model_year": random.randint(2014, 2024),
                "status": "ACTIVE",
            }
        )

    return {
        "steel_mills": mills,
        "suppliers": suppliers,
        "carriers": carriers,
        "drivers": drivers,
        "trucks": trucks,
        "addresses": addresses,
        "contacts": contacts,
        "bank_accounts": bank_accounts,
        "supplier_addresses": supplier_addresses,
        "carrier_addresses": carrier_addresses,
        "mill_addresses": mill_address_edges,
        "supplier_contacts": supplier_contacts,
        "carrier_contacts": carrier_contacts,
        "supplier_bank_accounts": supplier_bank_accounts,
        "carrier_bank_accounts": carrier_bank_accounts,
        "driver_supplier_access": driver_supplier_access,
        "driver_carrier_assignments": driver_carrier_assignments,
    }


def build_shipments(entities: dict[str, list[dict]]) -> list[dict]:
    mills = entities["steel_mills"]
    suppliers = entities["suppliers"]
    carriers = entities["carriers"]
    drivers = entities["drivers"]
    trucks = entities["trucks"]

    supplier_map = {row["supplier_id"]: row for row in suppliers}
    carrier_map = {row["carrier_id"]: row for row in carriers}
    mill_map = {row["mill_id"]: row for row in mills}
    driver_carrier = {
        row["driver_id"]: row["carrier_id"] for row in entities["driver_carrier_assignments"]
    }
    carrier_drivers = defaultdict(list)
    for driver_id, carrier_id in driver_carrier.items():
        carrier_drivers[carrier_id].append(driver_id)
    carrier_trucks = defaultdict(list)
    for truck in trucks:
        carrier_trucks[truck["carrier_id"]].append(truck["truck_id"])

    shipments = []
    shipment_id = 1
    suspicious_shipments = {"SH0023", "SH0068", "SH0144", "SH0220"}
    driver_available_at: dict[str, datetime] = {}
    truck_available_at: dict[str, datetime] = {}

    for day in range(90):
        daily_count = random.randint(6, 10)
        for _ in range(daily_count):
            supplier = random.choice(suppliers)
            mill = random.choice(mills)
            preferred_carriers = [c for c in carriers if c["status"] == "ACTIVE"]
            if supplier["supplier_id"] in {"S004", "S013"} and random.random() < 0.65:
                preferred_carriers = [carrier_map["C003"], carrier_map["C010"]] + preferred_carriers[:2]
            carrier = random.choice(preferred_carriers)
            if not carrier_drivers[carrier["carrier_id"]] or not carrier_trucks[carrier["carrier_id"]]:
                continue
            proposed_depart_at = BASE_TIME + timedelta(days=day, hours=random.randint(1, 18))
            available_drivers = [
                driver_id
                for driver_id in carrier_drivers[carrier["carrier_id"]]
                if driver_available_at.get(driver_id, BASE_TIME) <= proposed_depart_at
            ]
            if available_drivers:
                driver_id = random.choice(available_drivers)
            else:
                driver_id = min(
                    carrier_drivers[carrier["carrier_id"]],
                    key=lambda driver: driver_available_at.get(driver, BASE_TIME),
                )
                proposed_depart_at = max(proposed_depart_at, driver_available_at.get(driver_id, BASE_TIME))

            available_trucks = [
                truck_id
                for truck_id in carrier_trucks[carrier["carrier_id"]]
                if truck_available_at.get(truck_id, BASE_TIME) <= proposed_depart_at
            ]
            if available_trucks:
                truck_id = random.choice(available_trucks)
            else:
                truck_id = min(
                    carrier_trucks[carrier["carrier_id"]],
                    key=lambda truck: truck_available_at.get(truck, BASE_TIME),
                )
                proposed_depart_at = max(proposed_depart_at, truck_available_at.get(truck_id, BASE_TIME))
            material, min_val, max_val = random.choice(MATERIALS)
            weight = round(random.uniform(24.0, 35.0), 1)
            route_km = road_km(supplier["city"], supplier["state"], mill["city"], mill["state"])
            avg_speed = random.uniform(42, 58)
            travel_hours = max(4.0, route_km / avg_speed)
            loading_hours = random.uniform(1.5, 4.5)
            depart_at = proposed_depart_at
            arrival_at = depart_at + timedelta(hours=travel_hours + loading_hours)
            unit_price = random.uniform(min_val, max_val)
            invoice_amount = round(weight * unit_price, 2)
            if supplier["supplier_id"] == "S013" and day < 25:
                invoice_amount = round(invoice_amount * random.uniform(2.6, 4.4), 2)
                weight = round(min(weight + random.uniform(0.5, 2.5), 35.0), 1)
            shipment_code = f"SH{shipment_id:04d}"
            if shipment_code in suspicious_shipments:
                arrival_at = depart_at + timedelta(hours=max(1.5, travel_hours / 4))
            else:
                driver_available_at[driver_id] = arrival_at + timedelta(hours=random.uniform(4.0, 10.0))
                truck_available_at[truck_id] = arrival_at + timedelta(hours=random.uniform(4.0, 10.0))

            shipments.append(
                {
                    "shipment_id": shipment_code,
                    "order_number": f"DO-{day + 1:03d}-{shipment_id:04d}",
                    "material": material,
                    "weight_tons": weight,
                    "value_brl": invoice_amount,
                    "origin_supplier_id": supplier["supplier_id"],
                    "destination_mill_id": mill["mill_id"],
                    "carrier_id": carrier["carrier_id"],
                    "driver_id": driver_id,
                    "truck_id": truck_id,
                    "planned_departure_at": depart_at.isoformat(timespec="seconds"),
                    "actual_departure_at": depart_at.isoformat(timespec="seconds"),
                    "actual_arrival_at": arrival_at.isoformat(timespec="seconds"),
                    "route_km": route_km,
                    "status": "DELIVERED",
                    "brokered_load": "true" if carrier["carrier_id"] in {"C003", "C010"} and random.random() < 0.45 else "false",
                }
            )
            shipment_id += 1

    overlapping = [
        ("D005", "C003", "T011", "S004", "M001", 12),
        ("D005", "C003", "T011", "S013", "M003", 12),
        ("D042", "C010", "T020", "S013", "M002", 18),
        ("D042", "C010", "T020", "S004", "M004", 18),
    ]
    for driver_id, carrier_id, truck_id, supplier_id, mill_id, day in overlapping:
        supplier = supplier_map[supplier_id]
        mill = mill_map[mill_id]
        route_km = road_km(supplier["city"], supplier["state"], mill["city"], mill["state"])
        depart_at = BASE_TIME + timedelta(days=day, hours=7, minutes=random.randint(0, 30))
        arrival_at = depart_at + timedelta(hours=max(2.0, route_km / 55))
        shipments.append(
            {
                "shipment_id": f"SH{shipment_id:04d}",
                "order_number": f"DO-OVL-{shipment_id:04d}",
                "material": random.choice(MATERIALS)[0],
                "weight_tons": round(random.uniform(25.0, 34.0), 1),
                "value_brl": round(random.uniform(12000, 42000), 2),
                "origin_supplier_id": supplier_id,
                "destination_mill_id": mill_id,
                "carrier_id": carrier_id,
                "driver_id": driver_id,
                "truck_id": truck_id,
                "planned_departure_at": depart_at.isoformat(timespec="seconds"),
                "actual_departure_at": depart_at.isoformat(timespec="seconds"),
                "actual_arrival_at": arrival_at.isoformat(timespec="seconds"),
                "route_km": route_km,
                "status": "DELIVERED",
                "brokered_load": "true",
            }
        )
        shipment_id += 1

    return shipments


def compute_flags(entities: dict[str, list[dict]], shipments: list[dict]) -> list[dict]:
    flags = []
    flag_counter = 1
    fraud_suppliers = {row["supplier_id"] for row in entities["suppliers"] if row["is_fraudulent"] == "true"}

    def add_flag(flag_type: str, severity: str, entity_type: str, entity_id: str, description: str, evidence: str) -> None:
        nonlocal flag_counter
        flags.append(
            {
                "flag_id": f"F{flag_counter:04d}",
                "flag_type": flag_type,
                "severity": severity,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "description": description,
                "evidence": evidence,
            }
        )
        flag_counter += 1

    suppliers_by_driver = defaultdict(set)
    for rel in entities["driver_supplier_access"]:
        suppliers_by_driver[rel["driver_id"]].add(rel["supplier_id"])
    for driver_id, supplier_ids in suppliers_by_driver.items():
        if len(supplier_ids) < 2 or not (supplier_ids & fraud_suppliers):
            continue
        add_flag(
            "DRIVER_SHARED_WITH_FRAUD_SUPPLIER",
            "high",
            "Driver",
            driver_id,
            "Driver is authorized at multiple suppliers including a confirmed fraudulent supplier.",
            f"suppliers={sorted(supplier_ids)}",
        )

    entities_using_bank = defaultdict(list)
    for rel in entities["supplier_bank_accounts"]:
        entities_using_bank[rel["bank_account_id"]].append(("Supplier", rel["supplier_id"]))
    for rel in entities["carrier_bank_accounts"]:
        entities_using_bank[rel["bank_account_id"]].append(("Carrier", rel["carrier_id"]))
    for bank_id, linked in entities_using_bank.items():
        linked_ids = {entity_id for _, entity_id in linked}
        if len(linked_ids) < 2:
            continue
        if not fraud_suppliers.intersection(linked_ids):
            continue
        for entity_type, entity_id in linked:
            add_flag(
                "BANK_ACCOUNT_SHARED_WITH_FRAUD_RING",
                "critical" if entity_type == "Supplier" else "high",
                entity_type,
                entity_id,
                "The same settlement account is shared with a fraudulent supplier.",
                f"bank_account_id={bank_id}; linked_entities={linked}",
            )

    contact_usage = defaultdict(list)
    for rel in entities["supplier_contacts"]:
        contact_usage[rel["contact_id"]].append(("Supplier", rel["supplier_id"]))
    for rel in entities["carrier_contacts"]:
        contact_usage[rel["contact_id"]].append(("Carrier", rel["carrier_id"]))
    for contact_id, linked in contact_usage.items():
        unique_entities = {entity_id for _, entity_id in linked}
        if len(unique_entities) < 3:
            continue
        for entity_type, entity_id in linked:
            add_flag(
                "CONTACT_REUSED_ACROSS_OPERATORS",
                "medium",
                entity_type,
                entity_id,
                "The same operational contact is reused by multiple independent operators.",
                f"contact_id={contact_id}; linked_entities={linked}",
            )

    shipment_by_driver = defaultdict(list)
    shipment_by_truck = defaultdict(list)
    supplier_created = {
        row["supplier_id"]: datetime.fromisoformat(f"{row['created_at']}T00:00:00")
        for row in entities["suppliers"]
    }
    supplier_spend_first_30 = defaultdict(float)
    supplier_shipments_first_30 = defaultdict(int)

    for shipment in shipments:
        depart = datetime.fromisoformat(shipment["actual_departure_at"])
        arrive = datetime.fromisoformat(shipment["actual_arrival_at"])
        shipment_by_driver[shipment["driver_id"]].append((depart, arrive, shipment))
        shipment_by_truck[shipment["truck_id"]].append((depart, arrive, shipment))
        supplier_id = shipment["origin_supplier_id"]
        if depart <= supplier_created[supplier_id] + timedelta(days=30):
            supplier_spend_first_30[supplier_id] += float(shipment["value_brl"])
            supplier_shipments_first_30[supplier_id] += 1

        duration_hours = (arrive - depart).total_seconds() / 3600.0
        implied_speed = float(shipment["route_km"]) / max(duration_hours, 0.1)
        if implied_speed > 75:
            add_flag(
                "IMPOSSIBLE_TRAVEL_TIME",
                "high",
                "Shipment",
                shipment["shipment_id"],
                "Observed route duration implies unrealistic average speed for heavy steel logistics.",
                f"route_km={shipment['route_km']}; duration_hours={duration_hours:.2f}; avg_speed={implied_speed:.2f}",
            )

    for supplier_id, total_value in supplier_spend_first_30.items():
        created_at = supplier_created[supplier_id]
        supplier_age_days = (BASE_TIME + timedelta(days=90) - created_at).days
        if supplier_age_days <= 180 and total_value >= 180000:
            add_flag(
                "NEW_SUPPLIER_HIGH_VALUE_SURGE",
                "high",
                "Supplier",
                supplier_id,
                "Recently created supplier ramped into unusually high delivered value in the first 30 days.",
                f"first_30_day_value_brl={round(total_value, 2)}; shipment_count={supplier_shipments_first_30[supplier_id]}",
            )

    for bucket, bucket_name in ((shipment_by_driver, "Driver"), (shipment_by_truck, "Truck")):
        for entity_id, windows in bucket.items():
            windows.sort(key=lambda item: item[0])
            for current, nxt in zip(windows, windows[1:]):
                if nxt[0] < current[1]:
                    add_flag(
                        "OVERLAPPING_SHIPMENTS",
                        "critical" if bucket_name == "Truck" else "high",
                        bucket_name,
                        entity_id,
                        "Entity appears on overlapping deliveries that cannot happen simultaneously.",
                        f"shipments={[current[2]['shipment_id'], nxt[2]['shipment_id']]}",
                    )

    adjacency: dict[str, set[str]] = defaultdict(set)
    node_meta: dict[str, dict[str, object]] = {}
    for supplier in entities["suppliers"]:
        node_meta[f"Supplier:{supplier['supplier_id']}"] = {
            "kind": "Supplier",
            "fraudulent": supplier["is_fraudulent"] == "true",
        }
    for carrier in entities["carriers"]:
        node_meta[f"Carrier:{carrier['carrier_id']}"] = {"kind": "Carrier", "fraudulent": False}
    for address in entities["addresses"]:
        node_meta[f"Address:{address['address_id']}"] = {"kind": "Address", "fraudulent": False}
    for contact in entities["contacts"]:
        node_meta[f"Contact:{contact['contact_id']}"] = {"kind": "Contact", "fraudulent": False}
    for bank in entities["bank_accounts"]:
        node_meta[f"BankAccount:{bank['bank_account_id']}"] = {"kind": "BankAccount", "fraudulent": False}

    for node in node_meta:
        adjacency.setdefault(node, set())

    for rel in entities["supplier_addresses"]:
        left = f"Supplier:{rel['supplier_id']}"
        right = f"Address:{rel['address_id']}"
        adjacency[left].add(right)
        adjacency[right].add(left)
    for rel in entities["carrier_addresses"]:
        left = f"Carrier:{rel['carrier_id']}"
        right = f"Address:{rel['address_id']}"
        adjacency[left].add(right)
        adjacency[right].add(left)
    for rel in entities["supplier_contacts"]:
        left = f"Supplier:{rel['supplier_id']}"
        right = f"Contact:{rel['contact_id']}"
        adjacency[left].add(right)
        adjacency[right].add(left)
    for rel in entities["carrier_contacts"]:
        left = f"Carrier:{rel['carrier_id']}"
        right = f"Contact:{rel['contact_id']}"
        adjacency[left].add(right)
        adjacency[right].add(left)
    for rel in entities["supplier_bank_accounts"]:
        left = f"Supplier:{rel['supplier_id']}"
        right = f"BankAccount:{rel['bank_account_id']}"
        adjacency[left].add(right)
        adjacency[right].add(left)
    for rel in entities["carrier_bank_accounts"]:
        left = f"Carrier:{rel['carrier_id']}"
        right = f"BankAccount:{rel['bank_account_id']}"
        adjacency[left].add(right)
        adjacency[right].add(left)
    for component in connected_components(adjacency):
        fraud_nodes = [node for node in component if node_meta[node].get("fraudulent")]
        if not fraud_nodes:
            continue
        entity_nodes = [
            node for node in component
            if node_meta[node]["kind"] in {"Supplier", "Carrier"}
        ]
        resource_nodes = [
            node for node in component
            if node_meta[node]["kind"] in {"Address", "Contact", "BankAccount"}
        ]
        if len(entity_nodes) < 3 or len(resource_nodes) < 2 or len(component) > 12:
            continue
        for node in entity_nodes:
            if node in fraud_nodes:
                continue
            kind, entity_id = node.split(":", 1)
            add_flag(
                "RISKY_COMPONENT_EXPOSURE",
                "medium",
                kind,
                entity_id,
                "Entity belongs to the same shared-resource component as a confirmed fraudulent supplier.",
                f"component_size={len(component)}; fraud_anchors={fraud_nodes}",
            )

    deduped = {}
    for flag in flags:
        deduped[(flag["flag_type"], flag["entity_type"], flag["entity_id"], flag["evidence"])] = flag
    return list(deduped.values())


def build_relationships(shipments: list[dict]) -> dict[str, list[dict]]:
    shipment_supplier = []
    shipment_mill = []
    shipment_carrier = []
    shipment_driver = []
    shipment_truck = []

    for shipment in shipments:
        shipment_supplier.append({"shipment_id": shipment["shipment_id"], "supplier_id": shipment["origin_supplier_id"]})
        shipment_mill.append({"shipment_id": shipment["shipment_id"], "mill_id": shipment["destination_mill_id"]})
        shipment_carrier.append({"shipment_id": shipment["shipment_id"], "carrier_id": shipment["carrier_id"]})
        shipment_driver.append({"shipment_id": shipment["shipment_id"], "driver_id": shipment["driver_id"]})
        shipment_truck.append({"shipment_id": shipment["shipment_id"], "truck_id": shipment["truck_id"]})

    return {
        "shipment_suppliers": shipment_supplier,
        "shipment_mills": shipment_mill,
        "shipment_carriers": shipment_carrier,
        "shipment_drivers": shipment_driver,
        "shipment_trucks": shipment_truck,
    }


def build_manifest(rows: dict[str, list[dict]], flags: list[dict], shipments: list[dict]) -> list[dict]:
    return [
        {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "seed": SEED,
            "supplier_count": len(rows["suppliers"]),
            "carrier_count": len(rows["carriers"]),
            "driver_count": len(rows["drivers"]),
            "truck_count": len(rows["trucks"]),
            "mill_count": len(rows["steel_mills"]),
            "shipment_count": len(shipments),
            "flag_count": len(flags),
        }
    ]


def main() -> None:
    ensure_output_dir()
    rows = build_entities()
    shipments = build_shipments(rows)
    flags = compute_flags(rows, shipments)
    shipment_relationships = build_relationships(shipments)

    for name, dataset in rows.items():
        write_csv(f"{name}.csv", dataset)
    write_csv("shipments.csv", shipments)
    write_csv("fraud_flags.csv", flags)
    for name, dataset in shipment_relationships.items():
        write_csv(f"{name}.csv", dataset)
    write_csv("manifest.csv", build_manifest(rows, flags, shipments))

    print(f"Wrote dataset into {OUTPUT_DIR}")
    print(f"Suppliers={len(rows['suppliers'])} Carriers={len(rows['carriers'])} Drivers={len(rows['drivers'])} Shipments={len(shipments)} Flags={len(flags)}")


if __name__ == "__main__":
    main()
