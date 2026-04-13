# Memgraph Fraud Investigation Queries

These queries are written for the graph produced by [scripts/load_memgraph.py](/home/guijas/gui/dev/fraud-graph-detection/scripts/load_memgraph.py).

This version keeps only five investigations where graph analysis clearly outperforms SQL in readability and extensibility:

- multi-entity reuse of the same driver
- shared bank-account rings
- shared contact reuse across operators
- shared address rings
- multi-resource fraud exposure components

Load the graph first:

```bash
python scripts/generate_dataset.py
python scripts/load_memgraph.py
```

## Using Memgraph Lab graph view

Memgraph Lab renders a visual graph when the query returns nodes, relationships, or paths.

- Use `RETURN p` when you `MATCH p=(...)`.
- Use `RETURN p1, p2` when several matched paths together explain the dependency.
- Avoid returning only strings and numbers if you want the graph canvas instead of a table.

Each section includes:

- a table query for summary and ranking
- a graph query for dependency exploration

## 1. Drivers reused across suppliers where one supplier is fraudulent

This surfaces drivers connected to multiple suppliers, including at least one known fraudulent supplier.

### Why graph shines here

The signal is relational rather than row-local: one driver is suspicious because of the shape of its neighborhood. SQL can aggregate an authorization bridge table, but it gets awkward once you want to keep the connected suppliers visible and continue exploring outward from the suspicious driver.

### Table

```cypher
MATCH (d:Driver)-[:AUTHORIZED_AT]->(s:Supplier)
WITH d,
     collect(DISTINCT s.supplier_id) AS supplier_ids,
     collect(DISTINCT s.name) AS supplier_names,
     sum(CASE WHEN s.is_fraudulent THEN 1 ELSE 0 END) AS fraud_supplier_count
WHERE size(supplier_ids) > 1
  AND fraud_supplier_count > 0
RETURN d.driver_id,
       d.name,
       supplier_ids,
       supplier_names,
       fraud_supplier_count
ORDER BY fraud_supplier_count DESC, d.driver_id;
```

### Graph

```cypher
MATCH p=(d:Driver)-[:AUTHORIZED_AT]->(s:Supplier)
WITH d,
     collect(p) AS paths,
     count(s) AS supplier_count,
     sum(CASE WHEN s.is_fraudulent THEN 1 ELSE 0 END) AS fraud_supplier_count
WHERE supplier_count > 1
  AND fraud_supplier_count > 0
UNWIND paths AS p
RETURN p
LIMIT 100;
```

## 2. Suppliers and carriers sharing a bank account with a fraudulent supplier

Shared payment infrastructure is a strong fraud-ring indicator in this dataset.

### Why graph shines here

This is a shared-resource ring pattern. In SQL, the equivalent usually means repeated self-joins over bridge tables plus deduplication logic. The graph version keeps the resource and its attached entities explicit, which makes the suspicious dependency easy to inspect visually.

### Table

```cypher
MATCH (bad:Supplier {is_fraudulent: true})-[:USES_BANK_ACCOUNT]->(b:BankAccount)<-[:USES_BANK_ACCOUNT]-(other)
WHERE other <> bad
RETURN b.bank_account_id,
       collect(DISTINCT bad.supplier_id) AS fraudulent_suppliers,
       collect(DISTINCT labels(other)[0] + ":" + coalesce(other.supplier_id, other.carrier_id, other.name)) AS linked_entities
ORDER BY b.bank_account_id;
```

### Graph

```cypher
MATCH p=(bad:Supplier {is_fraudulent: true})-[:USES_BANK_ACCOUNT]->(b:BankAccount)<-[:USES_BANK_ACCOUNT]-(other)
WHERE other <> bad
RETURN p
LIMIT 100;
```

## 3. Shared operational contacts reused across independent operators

This helps spot shell-company style coordination through reused phone numbers or emails.

### Why graph shines here

The question is about a contact-centered neighborhood: which supposedly separate operators collapse onto the same contact node. SQL can group and rejoin this, but it is a poor fit for interactive expansion from one suspicious contact to the connected suppliers and carriers.

### Table

```cypher
MATCH (c:Contact)<-[:HAS_CONTACT]-(n)
WITH c,
     collect(DISTINCT labels(n)[0] + ":" + coalesce(n.supplier_id, n.carrier_id, n.name)) AS linked_operators,
     count(DISTINCT n) AS operator_count
WHERE operator_count > 1
RETURN c.contact_id,
       c.phone,
       c.email,
       linked_operators,
       operator_count
ORDER BY operator_count DESC, c.contact_id;
```

### Graph

```cypher
MATCH p=(n)-[:HAS_CONTACT]->(c:Contact)
WITH c, collect(p) AS paths, count(DISTINCT n) AS operator_count
WHERE operator_count > 1
UNWIND paths AS p
RETURN p
LIMIT 100;
```

## 4. Shared address rings involving fraudulent suppliers

This catches suspicious co-location between entities that should appear independent.

### Why graph shines here

This is another shared-resource ring, but with operational geography instead of payment infrastructure. In SQL, each additional resource type usually requires another copy of the same self-join-heavy pattern. In the graph model, it is the same traversal shape with a different edge label.

### Table

```cypher
MATCH (bad:Supplier {is_fraudulent: true})-[:LOCATED_AT]->(a:Address)<-[:LOCATED_AT]-(other)
WHERE other <> bad
RETURN a.address_id,
       a.label,
       a.city,
       a.state,
       collect(DISTINCT bad.supplier_id) AS fraudulent_suppliers,
       collect(DISTINCT labels(other)[0] + ":" + coalesce(other.supplier_id, other.carrier_id, other.name)) AS co_located_entities
ORDER BY a.address_id;
```

### Graph

```cypher
MATCH p=(bad:Supplier {is_fraudulent: true})-[:LOCATED_AT]->(a:Address)<-[:LOCATED_AT]-(other)
WHERE other <> bad
RETURN p
LIMIT 100;
```

## 5. Multi-resource fraud exposure component around known bad suppliers

This expands from a known fraudulent supplier through bank accounts, contacts, and addresses to the surrounding risk ring.

### Why graph shines here

This is the most graph-native investigation in the dataset. The query traverses through several relationship types and asks for the connected component around known bad actors. In SQL, the equivalent tends to become multiple bridge-table joins plus `UNION`s, and if you want to go deeper than one hop it often turns into a recursive CTE. In the graph, connectivity is the query.

### Table

```cypher
MATCH (bad:Supplier {is_fraudulent: true})-[:USES_BANK_ACCOUNT|HAS_CONTACT|LOCATED_AT]-(resource)-[:USES_BANK_ACCOUNT|HAS_CONTACT|LOCATED_AT]-(neighbor)
WHERE neighbor <> bad
RETURN bad.supplier_id AS fraudulent_supplier,
       labels(resource)[0] AS resource_type,
       coalesce(resource.bank_account_id, resource.contact_id, resource.address_id) AS resource_id,
       labels(neighbor)[0] AS neighbor_type,
       coalesce(neighbor.supplier_id, neighbor.carrier_id, neighbor.name) AS neighbor_id_or_name
ORDER BY fraudulent_supplier, resource_type, resource_id, neighbor_type;
```

### Graph

```cypher
MATCH p=(bad:Supplier {is_fraudulent: true})-[:USES_BANK_ACCOUNT|HAS_CONTACT|LOCATED_AT]-(resource)-[:USES_BANK_ACCOUNT|HAS_CONTACT|LOCATED_AT]-(neighbor)
WHERE neighbor <> bad
RETURN p
LIMIT 100;
```

## Suggested workflow

1. Start with query 5 to see the broadest risk ring around known fraudulent suppliers.
2. Use queries 2 through 4 to understand which specific shared resources create that ring.
3. Use query 1 to inspect people reused across suspicious suppliers.
4. Switch from the table form to the graph form whenever you want to see the dependency structure directly in Memgraph Lab.
