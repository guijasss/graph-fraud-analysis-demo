# Steel Logistics Fraud Graph Dataset

This project generates a realistic synthetic dataset for graph-based fraud detection in steel-mill delivery operations and loads it into Memgraph.

The model includes:

- steel mills
- suppliers
- carriers
- drivers
- trucks
- shipments / delivery orders
- operational contacts
- addresses
- bank accounts

The generated fraud scenarios are intentionally graph-native, so they show up as suspicious connectivity patterns instead of only row-level outliers.

## Fraud flags implemented

- `DRIVER_SHARED_WITH_FRAUD_SUPPLIER`: a driver is authorized at multiple suppliers and at least one supplier is known fraudulent.
- `BANK_ACCOUNT_SHARED_WITH_FRAUD_RING`: the same bank account is reused across suppliers and/or carriers, including a fraudulent supplier.
- `CONTACT_REUSED_ACROSS_OPERATORS`: the same phone/email contact is shared across multiple supposedly independent operators.
- `IMPOSSIBLE_TRAVEL_TIME`: the recorded route and timestamps imply unrealistic travel speed for heavy-haul steel logistics.
- `OVERLAPPING_SHIPMENTS`: the same driver or truck appears on overlapping deliveries.
- `NEW_SUPPLIER_HIGH_VALUE_SURGE`: a recently created supplier starts moving unusually high value in its first 30 days.
- `RISKY_COMPONENT_EXPOSURE`: a graph connected-components pass finds entities inside the same shared-resource ring as a confirmed fraudulent supplier.

## Why these flags

These flags are grounded in common fraud and illicit-network indicators:

- reuse of shared infrastructure such as phone numbers, bank accounts, or addresses across shell entities
- exposure to known bad actors through tightly connected networks
- abnormal transaction timing and operational impossibilities
- high-volume activity shortly after entity creation

For this domain, the model uses suppliers, carriers, and drivers connected through bank accounts, contacts, addresses, and delivery operations, which makes graph traversal and component analysis directly useful.

## Usage

Install dependencies:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Generate the dataset:

```bash
python scripts/generate_dataset.py
```

The CSV files will be written into `data/generated/`.

Run Memgraph with Docker Compose:

```bash
docker compose up -d
```

Load the generated data:

```bash
python scripts/load_memgraph.py
```

Stop the stack:

```bash
docker compose down
```

Memgraph Lab will be available at `http://localhost:3000` and Bolt will be exposed on `localhost:7687`.

Investigation queries are documented in [docs/memgraph-fraud-queries.md](/home/guijas/gui/dev/fraud-graph-detection/docs/memgraph-fraud-queries.md).

## Output files

- `steel_mills.csv`
- `suppliers.csv`
- `carriers.csv`
- `drivers.csv`
- `trucks.csv`
- `addresses.csv`
- `contacts.csv`
- `bank_accounts.csv`
- relationship CSVs for graph edges
- `shipments.csv`
- `fraud_flags.csv`
- `manifest.csv`

## Memgraph query examples

```cypher
MATCH (f:FraudFlag)-[:FLAGS]->(n)
RETURN f.flag_type, f.severity, labels(n)[0] AS entity_type,
       coalesce(n.name, n.shipment_id, n.driver_id, n.carrier_id, n.supplier_id) AS entity
ORDER BY f.severity DESC, f.flag_type;
```

```cypher
MATCH (d:Driver)-[:AUTHORIZED_AT]->(s:Supplier)
WITH d,
     collect(DISTINCT s.supplier_id) AS suppliers,
     sum(CASE WHEN s.is_fraudulent THEN 1 ELSE 0 END) AS fraud_supplier_count
WHERE size(suppliers) > 1
  AND fraud_supplier_count > 0
RETURN d.driver_id, suppliers;
```

## Notes

- The dataset is synthetic but aims to feel plausible for Brazilian steel-mill road logistics.
- The generator is deterministic via a fixed seed, so repeated runs stay stable unless you change the code.
- The connected-components fraud exposure flag is computed inside the generator before loading the results into Memgraph.
