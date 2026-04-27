# AutoCare Connect — Federated Car Service Knowledge Graph Chatbot

A unified, knowledge-graph-powered chatbot that lets service center employees across India query car service history, spare parts usage, and recommended service plans in real time — even when each garage runs its own independent database.

---

## 1. Problem Statement

A nationwide car garage chain ("AutoCare Connect") provides service for all major brands (Maruti Suzuki, Hyundai, Tata, Mahindra, Toyota, Honda, Kia, Volkswagen, Skoda, MG, etc.) across multiple states and cities in India.

The challenge:

- Each service center maintains its **own local database** (no centralized repo).
- A car serviced in Delhi may later visit a Bengaluru center — that center has **no visibility** into past service history.
- For **first-time cars** (never seen before in any branch), the technician has no historical baseline to recommend service on.
- Spare-part usage patterns (which OEM/aftermarket parts work well for which model) are siloed at each branch.
- Employees waste time on phone calls, emails, and guesswork.

We need a system that:

1. Federates queries across distributed garage databases without forcing migration.
2. Gives employees a chat interface to ask natural-language questions about a car (by VIN / registration number).
3. Falls back to a **knowledge graph** to recommend services based on similar cars (same make + model + year + variant) when no history exists.
4. Tracks which spare parts were used, by whom, when, and on what vehicle — across branches.

---

## 2. Why a Knowledge Graph?

Relational tables are great for transactional records, but they collapse under questions like:

- "What services do most 2019 Hyundai Creta diesels need at the 60,000 km mark?"
- "Which spare-part brand has the lowest re-replacement rate for Maruti Swift clutch plates?"
- "Show me all cars that share both a model and a recurring fault pattern with this VIN."

These are **multi-hop, relationship-heavy** questions. A knowledge graph (KG) models entities (Car, Brand, Model, Part, Service, Technician, Branch, Customer) and the relationships between them (`SERVICED_AT`, `USED_PART`, `HAS_MODEL`, `SIMILAR_TO`, `COMMON_ISSUE_WITH`), which makes recommendation and similarity queries natural.

The graph also acts as a **virtual integration layer** over the federated SQLite databases — each branch DB is mapped into the same shared ontology, so a query against the graph transparently fans out to the right branch.

### Hybrid Approach

| Layer | Tech | Purpose |
|---|---|---|
| Source of truth (per branch) | **SQLite** (one DB per branch) | Transactional data — appointments, invoices, parts inventory |
| Federated graph | **NetworkX** (in-memory) or **RDFLib** / **Neo4j Community** | Cross-branch relationships, similarity, recommendations |
| Retrieval | **Hybrid: SQL for facts, Cypher/graph traversal for patterns** | Answer both "what" and "why/what's similar" |
| Chat orchestration | **LangChain / LlamaIndex + LLM** (OpenAI / Anthropic / local) | NL → structured query, summarize results |
| Web UI | **Streamlit** or **Flask + HTMX** | Chat interface for employees |

---

## 3. High-Level Architecture

```
                ┌───────────────────────────────────────────────┐
                │              Web Chat UI (Streamlit)          │
                │   "Show me service history for MH12AB1234"    │
                └───────────────────────┬───────────────────────┘
                                        │
                                        ▼
                ┌───────────────────────────────────────────────┐
                │         Chat Orchestrator (LLM Agent)         │
                │  - Intent classification                       │
                │  - Entity extraction (VIN, reg no, brand)      │
                │  - Query planner (SQL vs Graph vs Hybrid)      │
                └─────┬───────────────────────────────────┬─────┘
                      │                                   │
                      ▼                                   ▼
       ┌──────────────────────────┐      ┌──────────────────────────────┐
       │   Federated SQL Router   │      │      Knowledge Graph         │
       │   - Resolves which       │      │   - Cars, Models, Parts,     │
       │     branch holds the car │      │     Services, Technicians    │
       │   - Fans out queries     │      │   - SIMILAR_TO, USED_PART,   │
       └────┬────────┬────────┬───┘      │     COMMON_ISSUE_WITH        │
            │        │        │          └──────────────┬───────────────┘
            ▼        ▼        ▼                         │
       ┌────────┐┌────────┐┌────────┐                   │
       │Delhi DB││Mumbai  ││Bengalu ││  …               │
       │SQLite  ││SQLite  ││SQLite  ││                  │
       └────────┘└────────┘└────────┘                   │
            │        │        │                         │
            └────────┴────────┴────────► ETL / Sync ────┘
                  (nightly + on-write triggers)
```

---

## 4. Domain Model

### Core Entities

- **Brand** — Maruti, Hyundai, Tata, etc.
- **Model** — Swift, Creta, Nexon (belongs to a Brand)
- **Variant** — Petrol/Diesel/CNG/EV, manual/auto, year
- **Car** — A specific physical vehicle, identified by VIN + registration number
- **Customer** — Owner of a Car
- **Branch** — A service center (city, state, manager)
- **Technician** — Employee at a Branch
- **ServiceRecord** — A single visit (date, branch, technician, kilometers, services performed, total cost)
- **ServiceType** — Oil change, brake-pad replacement, AC service, periodic 10k/20k/40k service, etc.
- **Part** — Spare part (OEM + aftermarket variants), with brand, price, compatible models
- **PartUsage** — Which part was used in which ServiceRecord
- **Issue** — A reported fault ("AC not cooling", "engine knocking")

### Key Graph Relationships

```
(Car)-[:OF_MODEL]->(Model)-[:OF_BRAND]->(Brand)
(Car)-[:OWNED_BY]->(Customer)
(Car)-[:SERVICED_AT {date, km}]->(Branch)
(ServiceRecord)-[:PERFORMED_ON]->(Car)
(ServiceRecord)-[:AT_BRANCH]->(Branch)
(ServiceRecord)-[:BY_TECHNICIAN]->(Technician)
(ServiceRecord)-[:INCLUDED_SERVICE]->(ServiceType)
(ServiceRecord)-[:USED_PART {qty, cost}]->(Part)
(ServiceRecord)-[:RESOLVED_ISSUE]->(Issue)
(Part)-[:COMPATIBLE_WITH]->(Model)
(Model)-[:SIMILAR_TO {score}]->(Model)
(Issue)-[:COMMON_FOR]->(Model)
```

---

## 5. Sample Scenarios the Bot Must Handle

The chatbot should be evaluated against these representative queries. Sample data must cover all of them.

### Scenario A — Returning Car (history exists in some branch)
> *"Pull up service history for KA01MJ4567"*
- Resolve VIN/reg → find owning branch DB → return chronological visits.
- Show: last service date, km, services performed, parts used, cost, technician.

### Scenario B — Cross-Branch Visit
> *"Customer is at our Pune center but says car was last serviced in Chennai. What did Chennai do?"*
- Federated query: scan all branch DBs for the VIN, return Chennai record.

### Scenario C — First-Time Car (no history anywhere)
> *"This is a 2022 Hyundai Creta 1.5 diesel, 45,000 km, never serviced with us. What should we do?"*
- Knowledge graph traversal: find Service Records for cars with same Model + Variant + km bucket → return most common services + parts used + average cost.

### Scenario D — Spare Part Lookup
> *"What brake pads are usually used for Maruti Swift VDi 2018?"*
- Graph: `Model -> COMPATIBLE_WITH -> Part` ranked by usage count and re-failure rate.

### Scenario E — Recurring Issue Pattern
> *"This Tata Nexon is here for AC failure for the third time. Is this a known issue?"*
- Graph: `Model -> COMMON_FOR -> Issue` with frequency stats across all branches.

### Scenario F — Technician Recommendation
> *"Who at this branch has the most experience with VW DSG gearbox repair?"*
- Branch-scoped: rank technicians by ServiceRecord count for that ServiceType.

### Scenario G — Cost Estimate
> *"Estimate cost for a 60k periodic service on a Honda City 2020 petrol."*
- Aggregate historical cost from similar cars, with confidence interval.

### Scenario H — Inventory Check
> *"Do we have OEM oil filter for Mahindra XUV700 in stock at this branch?"*
- Pure SQL query against current branch DB.

---

## 6. Sample Data Plan

Sample data must be generated to populate **all scenarios above** convincingly. Recommended scale for a demo:

| Entity | Count |
|---|---|
| Brands | 10 |
| Models | ~40 (4 per brand) |
| Variants | ~120 |
| Branches | 8 (across Delhi, Mumbai, Bengaluru, Chennai, Pune, Hyderabad, Kolkata, Ahmedabad) |
| Technicians | ~50 (5–8 per branch) |
| Customers | 500 |
| Cars | 600 (some shared across branches via cross-branch visits) |
| ServiceRecords | ~3,000 |
| Parts | ~150 |
| PartUsages | ~8,000 |
| Issues | 30 |

A Python script (`scripts/seed_data.py`) using `Faker` + deterministic seed will generate consistent data across all branch SQLite files.

**Important seed requirements:**
- At least 20 cars must have visits in **multiple branches** (Scenario B).
- At least 50 cars must be "first-time" (only referenced as queries, no history) (Scenario C).
- Include 3–5 known recurring issues per popular model (Scenario E).
- Parts must have realistic OEM vs aftermarket split with cost variance.

---

## 7. Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Ecosystem for KG + LLM |
| Per-branch DB | SQLite | Lightweight, file-per-branch matches the federated story |
| ORM | SQLAlchemy | Multi-engine support for federation |
| Knowledge Graph | NetworkX (MVP) → Neo4j (prod option) | Start in-memory, swap to Neo4j later |
| LLM | OpenAI GPT-4o / Anthropic Claude / local Ollama | Plug-in via env var |
| Agent framework | LangChain | SQL agent + custom graph tool |
| Web UI | Streamlit | Fastest path to interactive chat UI |
| Vector store (optional) | ChromaDB | For semantic retrieval over service notes |
| Testing | pytest | — |

---

## 8. Project Structure

```
autocare-connect/
├── README.md
├── requirements.txt
├── .env.example
├── config/
│   └── branches.yaml           # branch_id -> sqlite path mapping
├── data/
│   ├── branches/
│   │   ├── delhi.db
│   │   ├── mumbai.db
│   │   └── ...
│   └── reference/
│       └── catalog.db          # brands, models, parts catalog (shared ref data)
├── scripts/
│   ├── init_schema.py          # creates schema in each branch DB
│   ├── seed_data.py            # generates sample data for all scenarios
│   └── build_graph.py          # ETL from SQLite -> knowledge graph
├── src/
│   ├── __init__.py
│   ├── db/
│   │   ├── models.py           # SQLAlchemy models
│   │   ├── federation.py       # multi-DB router
│   │   └── queries.py          # canned SQL helpers
│   ├── graph/
│   │   ├── schema.py           # graph node/edge definitions
│   │   ├── builder.py          # builds NetworkX graph from SQL
│   │   └── queries.py          # similarity, recommendation traversals
│   ├── agent/
│   │   ├── orchestrator.py     # main LLM agent
│   │   ├── tools.py            # tools the agent can call (sql, graph, inventory)
│   │   └── prompts.py
│   └── ui/
│       └── app.py              # Streamlit chat UI
└── tests/
    ├── test_federation.py
    ├── test_graph_queries.py
    └── test_scenarios.py       # one test per Scenario A–H above
```

---

## 9. Database Schema (per branch SQLite)

```sql
CREATE TABLE customers (
    customer_id   TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    phone         TEXT,
    email         TEXT,
    city          TEXT
);

CREATE TABLE cars (
    vin                 TEXT PRIMARY KEY,
    registration_no     TEXT UNIQUE NOT NULL,
    customer_id         TEXT REFERENCES customers(customer_id),
    brand               TEXT NOT NULL,
    model               TEXT NOT NULL,
    variant             TEXT,
    year                INTEGER,
    fuel_type           TEXT,
    transmission        TEXT
);

CREATE TABLE technicians (
    technician_id   TEXT PRIMARY KEY,
    name            TEXT,
    specialization  TEXT,
    years_exp       INTEGER
);

CREATE TABLE service_records (
    service_id      TEXT PRIMARY KEY,
    vin             TEXT REFERENCES cars(vin),
    technician_id   TEXT REFERENCES technicians(technician_id),
    service_date    DATE,
    odometer_km     INTEGER,
    service_type    TEXT,
    notes           TEXT,
    total_cost      REAL,
    branch_id       TEXT          -- denormalized for cross-branch ETL
);

CREATE TABLE parts_catalog (
    part_id         TEXT PRIMARY KEY,
    part_name       TEXT,
    part_brand      TEXT,
    is_oem          BOOLEAN,
    unit_price      REAL,
    compatible_models TEXT          -- CSV; normalized in graph layer
);

CREATE TABLE part_usage (
    usage_id        TEXT PRIMARY KEY,
    service_id      TEXT REFERENCES service_records(service_id),
    part_id         TEXT REFERENCES parts_catalog(part_id),
    quantity        INTEGER,
    unit_cost       REAL
);

CREATE TABLE inventory (
    branch_id       TEXT,
    part_id         TEXT REFERENCES parts_catalog(part_id),
    stock_qty       INTEGER,
    PRIMARY KEY (branch_id, part_id)
);

CREATE TABLE issues_reported (
    issue_id        TEXT PRIMARY KEY,
    service_id      TEXT REFERENCES service_records(service_id),
    issue_category  TEXT,
    description     TEXT,
    resolved        BOOLEAN
);
```

---

## 10. Knowledge Graph Build Pipeline

`scripts/build_graph.py` runs on a schedule (nightly) and on demand:

1. Iterate over every branch SQLite DB listed in `config/branches.yaml`.
2. For each row, materialize nodes and edges into a NetworkX `MultiDiGraph`.
3. Compute derived edges:
   - `Model SIMILAR_TO Model` based on shared parts + shared issues + same segment.
   - `Issue COMMON_FOR Model` if frequency above a threshold.
4. Persist graph as `data/graph.gpickle` (or push to Neo4j if `NEO4J_URI` is set).
5. Expose query helpers in `src/graph/queries.py`:
   - `recommend_services_for_new_car(brand, model, variant, km) -> List[ServiceRecommendation]`
   - `common_issues_for_model(model_id) -> List[Issue]`
   - `parts_used_for_service(model_id, service_type) -> List[Part]`

---

## 11. Agent Tools (the LLM can call these)

| Tool name | Input | Returns |
|---|---|---|
| `lookup_car_by_reg` | registration_no | Car + owning_branch |
| `get_service_history` | vin | List[ServiceRecord] (federated across all branches) |
| `recommend_services_for_new_car` | brand, model, year, fuel, km | Ranked service list with avg cost |
| `find_common_parts` | model, service_type | Top-N parts with usage counts |
| `find_recurring_issues` | model | Known issues with frequency |
| `check_inventory` | branch_id, part_name | stock_qty |
| `estimate_cost` | model, service_type | (mean, p25, p75) cost |
| `get_top_technician` | branch_id, specialization | Technician |

The orchestrator uses an LLM with these tools as function-callable. The system prompt instructs it to: identify the car first, route to history if exists, otherwise route to graph-based recommendation.

---

## 12. UI — Streamlit Chat

A single-page chat where the employee:

1. Selects their **branch** (sets context for inventory/technician queries).
2. Optionally pastes a **registration number or VIN** into a sidebar field.
3. Chats in natural language.
4. Sees structured cards under the chat: car card, service-history table, parts table, recommended-services table.

---

## 13. Setup & Run

```bash
# 1. Clone and install
git clone <this-repo>
cd autocare-connect
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
# edit .env to set OPENAI_API_KEY (or ANTHROPIC_API_KEY)

# 3. Initialize databases and seed sample data
python scripts/init_schema.py
python scripts/seed_data.py

# 4. Build the knowledge graph
python scripts/build_graph.py

# 5. Run the chat UI
streamlit run src/ui/app.py
```

Open `http://localhost:8501`, pick a branch, and start chatting.

---

## 14. Test Plan

`tests/test_scenarios.py` covers Scenarios A–H with assertions on:

- Federation correctly routes to the right branch.
- Graph recommendations for first-time cars return non-empty, ranked results.
- Cost estimates fall within expected bounds against synthetic data.
- Inventory queries return current stock per branch.

---

## 15. Roadmap

- **v0.1 (this README)** — Architecture, schema, sample-data plan locked.
- **v0.2** — SQLite seeding + NetworkX graph + 3 agent tools (history, recommend, inventory).
- **v0.3** — Full Scenario A–H coverage + Streamlit UI.
- **v0.4** — Swap NetworkX → Neo4j; add vector retrieval over technician notes.
- **v1.0** — Auth per branch, audit log, real-time CDC sync from branch DBs.

---

## 16. Open Questions to Resolve Before Coding

1. Which LLM provider is the default? (OpenAI / Anthropic / local Ollama)
2. Are technicians allowed to **write** through the bot (create a new service record), or read-only for v1?
3. Privacy: should customer PII be redacted in cross-branch responses?
4. Does each branch need a different schema variation, or are they all identical? (Assumption here: identical.)
5. Should the graph hold all data, or only a "summary projection" while details stay in SQL?

---

## License

Internal POC — not for redistribution.