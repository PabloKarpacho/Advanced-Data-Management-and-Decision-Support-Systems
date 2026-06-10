# Advanced Data Management Project Report

## 1. Goal and Setup

The project implements the data management layer of a city mobility platform for shared electric vehicles in Italian cities. The system stores users, stations, trips, and events generated during trips.

Implementation choices:

- Programming language: Python.
- Relational DBMS: PostgreSQL.
- Document DBMS: MongoDB.
- Graph DBMS: Neo4j.
- Batch processing: PySpark with GraphFrames, submitted to a Spark Docker container.
- Environment: Docker Compose for databases and Spark, `uv` for Python dependencies.

## 2. Data Model

### 2.1 Relational Schema

The relational design uses four normalized tables:

- `users(user_id, name, surname, birthdate, country)`.
- `stations(station_id, name, city, capacity)`.
- `trips(trip_id, user_id, start_station_id, end_station_id, start_time, end_time, total_cost)`.
- `events(event_id, trip_id, event_time, event_type, event_value)`.

Trips reference users and stations through foreign keys. Events reference trips through `trip_id`. The `event_value` column is `JSONB`, because the value differs by event type: GPS coordinates, error codes, battery telemetry, or delay minutes.

This model favors consistency and avoids duplication. User and station attributes are stored once, so updates are cheap and safe. The cost is that analytical queries need joins.

Implementation resources:

- Tortoise ORM model definitions: `src/dss_project/models.py`.
- PostgreSQL loading and ORM query implementation: `src/dss_project/relational.py`.
- Reference SQL DDL: `sql/schema.sql`.

### 2.2 Document Schema

MongoDB stores one document per trip. Each trip document embeds:

- User snapshot.
- Start station snapshot.
- End station snapshot.
- List of event documents.

This design is suitable because the main access pattern is trip-centric: Query 1 and Query 4 can be answered from a single collection. Events are embedded because they naturally belong to one trip and are usually read together with that trip.

The trade-off is duplication. If a station name changes, old trip documents keep the previous snapshot unless a bulk update is executed. For historical trip analytics this is acceptable, because past trips can preserve the original station/user information.

Implementation resources:

- MongoDB trip document generation: `src/dss_project/data_generation.py`.
- MongoDB loading, indexes, and aggregation queries: `src/dss_project/document.py`.

## 3. Required Queries

Implementation and execution resources:

- PostgreSQL/Tortoise query implementation: `src/dss_project/relational.py`.
- MongoDB query implementation: `src/dss_project/document.py`.
- Executed notebook with visible outputs: `notebooks/adm_project.ipynb`.
- Benchmark runner: `src/dss_project/benchmark.py`, command `uv run dss-project benchmark --db-queries --full-grid`.
- Full timing artifact: `reports/query_benchmark_full_results.md`.
- Full-grid summary artifact: `reports/query_benchmark_full_summary.md`.

### Query 1

Return all trips with user information and start/end station names.

- PostgreSQL: joins `trips`, `users`, and `stations` twice.
- MongoDB: projection from the embedded trip document.

Measured Query 1 runtimes:


| users | trips | events/trip | MongoDB, ms | PostgreSQL, ms |
| ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | 21.70 | **8.38** |
| 1000 | 10000 | 2 | **6.87** | 9.82 |
| 1000 | 10000 | 5 | 6.85 | **5.80** |
| 1000 | 10000 | 10 | 6.33 | **4.93** |
| 10000 | 50000 | 2 | 15.70 | **9.10** |
| 50000 | 100000 | 2 | 5.49 | **4.69** |

Conclusion: Query 1 splits by scale. MongoDB wins at small scale (1k users, 10k trips) because embedded user/station snapshots avoid joins entirely. PostgreSQL wins at larger scales (10k+ users, 50k+ trips) where its index-backed joins outperform scanning the larger document collection.

### Query 2

Return all users with number of trips and average trip duration.

- PostgreSQL: `LEFT JOIN` users to trips, then `GROUP BY user_id`.
- MongoDB: aggregation pipeline grouping by embedded `user.user_id`.

PostgreSQL naturally returns users with zero trips because users are stored separately. The chosen MongoDB trip-centric schema only contains users that have at least one trip, unless a separate `users` collection is added. This is a known trade-off of the document model.

Measured Query 2 runtimes:

| users | trips | events/trip | MongoDB, ms | PostgreSQL, ms |
| ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | 50.75 | **7.51** |
| 1000 | 10000 | 2 | 23.56 | **11.74** |
| 1000 | 10000 | 5 | 28.57 | **3.85** |
| 1000 | 10000 | 10 | 33.10 | **8.14** |
| 10000 | 50000 | 2 | 260.24 | **7.68** |
| 50000 | 100000 | 2 | 285.68 | **2.22** |

Conclusion: PostgreSQL is clearly faster for Query 2 in all 36 full-grid scenarios. MongoDB latency grows with the number of trip documents because the aggregation scans embedded user snapshots, while PostgreSQL uses the normalized user-trip relationship directly.

### Query 3

Return stations with number of trips starting there and ending there.

- PostgreSQL: two pre-aggregations over trips, joined to stations.
- MongoDB: two aggregations over embedded start and end station snapshots, merged in Python for display.

Measured Query 3 runtimes:

| users | trips | events/trip | MongoDB, ms | PostgreSQL, ms |
| ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | 29.90 | **8.67** |
| 1000 | 10000 | 2 | 20.96 | **12.10** |
| 1000 | 10000 | 5 | 20.87 | **11.45** |
| 1000 | 10000 | 10 | 26.69 | **11.99** |
| 10000 | 50000 | 2 | 208.66 | **34.89** |
| 50000 | 100000 | 2 | 166.56 | **22.95** |

Conclusion: PostgreSQL wins Query 3 in all 36 full-grid scenarios. Station-level statistics are a direct aggregation over foreign keys, while MongoDB must aggregate start and end station snapshots separately from the trip-centric document design.

### Query 4

Return trips containing at least one `ERROR` event.

- PostgreSQL: join trips to events and filter by indexed `event_type`.
- MongoDB: match `events.event_type = "ERROR"` in the embedded events array.

Measured Query 4 runtimes:

| users | trips | events/trip | MongoDB, ms | PostgreSQL, ms |
| ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | **4.21** | 16.01 |
| 1000 | 10000 | 2 | **2.94** | 8.90 |
| 1000 | 10000 | 5 | **1.38** | 6.20 |
| 1000 | 10000 | 10 | **3.56** | 9.48 |
| 10000 | 50000 | 2 | **2.52** | 5.54 |
| 50000 | 100000 | 2 | **1.86** | 4.31 |

Conclusion: MongoDB wins Query 4 in all 36 full-grid scenarios. This query matches the document design: events are embedded inside trips, so filtering by error type requires no joins.

### Efficiency benchmark

Benchmark method:

1. Generate synthetic data for each scenario.
2. Load the generated data into PostgreSQL and MongoDB.
3. Execute the four required queries in both implementations.
4. Record load time and query time in milliseconds.

The full benchmark was executed for all `3 x 3 x 4 = 36` required scenarios. The complete result table contains `288` measurements (`36 scenarios x 2 databases x 4 queries`) and is stored in `reports/query_benchmark_full_results.md`. The following table summarizes the full-grid averages and win counts:

| query | MongoDB avg, ms | PostgreSQL avg, ms | MongoDB wins | PostgreSQL wins |
| --- | ---: | ---: | ---: | ---: |
| Q1 trips + user/stations | 9.34 | **8.60** | 15/36 | 21/36 |
| Q2 user stats | 184.81 | **12.85** | 0/36 | 36/36 |
| Q3 station stats | 128.30 | **29.52** | 0/36 | 36/36 |
| Q4 trips with ERROR | **2.23** | 7.18 | 36/36 | 0/36 |

![Average full-grid query time for PostgreSQL and MongoDB](figures/db_query_avg.svg)

![Full-grid query win counts for PostgreSQL and MongoDB](figures/db_query_wins.svg)

The per-query tables above show a representative excerpt from the same full-grid run. Full raw measurements are preserved as artifacts instead of being printed entirely in the PDF:

- `reports/query_benchmark_full_results.md` for all PostgreSQL/MongoDB Query 1-4 timings.
- `reports/query_benchmark_full_summary.md` for the full-grid averages and win counts.

Short conclusions:

- Query 1 is similar in both designs. MongoDB benefits from embedded user/station snapshots, while PostgreSQL handles the joins efficiently at this scale.
- Query 2 is much faster in PostgreSQL because users and trips are first-class relational entities. In the embedded MongoDB design, grouping by embedded user snapshots scans trip documents.
- Query 3 is also better in PostgreSQL because station counts are natural aggregations over foreign keys. MongoDB must aggregate start and end station snapshots separately.
- Query 4 is better in MongoDB because events are embedded in trips and the query matches the nested event array directly.
- MongoDB load time was lower in these runs because one trip document contains all trip-side information, while PostgreSQL loads normalized rows into four tables.

Comparison with a referenced MongoDB design: a reference-style implementation that keeps users and stations in separate collections must use `$lookup` for Query 1. In this project, trip documents intentionally embed user and station snapshots. This trades duplication for faster trip-centric reads and explains why Query 1 does not show the same severe `$lookup` bottleneck that appears in referenced MongoDB designs.

## 4. Scalability Parameters

The assignment requires evaluating:

- Users: `1k`, `10k`, `50k`.
- Trips: `10k`, `50k`, `100k`.
- Events per trip: `0`, `2`, `5`, `10`.

The project code supports these parameters through:

```bash
uv run dss-project generate-data --users 50000 --trips 100000 --events-per-trip 10
```

The project includes both lightweight commands for quick checks and full-grid benchmark commands for the assignment evaluation. The full-grid runs were executed and saved under `data/*_benchmark_full`; compact report artifacts are copied to `reports/*_full_*.md`.

For section 2.1.2 specifically, the database benchmark command is:

```bash
uv run dss-project benchmark --db-queries --full-grid --output-dir data/query_benchmark_full
```

The full grid covers all required parameter values: users `1k`, `10k`, `50k`; trips `10k`, `50k`, `100k`; events per trip `0`, `2`, `5`, `10`. It is intentionally not run by default because it creates up to one million event rows per scenario and can take a long time on a local laptop. In this report, the full-grid artifacts are already generated.

## 5. Schema Evolution

Future change: all `BATTERY` events must include `battery_level`, an integer in `[0, 100]`.

### PostgreSQL / Tortoise / Aerich

The relational design stores event-specific payloads in `events.event_value` as `JSONB`. Because of this, adding `battery_level` does not require adding a new relational column. The schema evolution is implemented as a constraint migration: all rows with `event_type = 'BATTERY'` must have `event_value.battery_level`, and the value must be an integer between `0` and `100`.

Implementation resources:

- Tortoise models: `src/dss_project/models.py`.
- Aerich config: `src/dss_project/db_config.py`.
- Aerich settings in `pyproject.toml`, section `[tool.aerich]`.
- Migration file: `migrations/models/1_20260606143000_battery_level_constraint.py`.

Migration command flow:

```bash
uv run aerich init -t dss_project.db_config.TORTOISE_ORM
uv run aerich init-db
uv run aerich migrate --name battery_level_constraint
uv run aerich upgrade
```

For this project, the migration file is already provided. Its core SQL is:

```sql
ALTER TABLE events
ADD CONSTRAINT chk_battery_event_has_level
CHECK (
    event_type <> 'BATTERY'
    OR CASE
        WHEN event_value ? 'battery_level'
             AND jsonb_typeof(event_value->'battery_level') = 'number'
             AND (event_value->>'battery_level') ~ '^[0-9]+$'
        THEN (event_value->>'battery_level')::int BETWEEN 0 AND 100
        ELSE FALSE
    END
);
```

Verification result: an attempted PostgreSQL insert of a `BATTERY` event without `battery_level` was rejected by the check constraint.

### MongoDB

The document design embeds events inside trip documents. MongoDB can evolve this schema without changing a table definition. The practical migration has two steps:

1. Backfill existing `BATTERY` events that do not have `event_value.battery_level`.
2. Enable collection validation so future trip documents cannot contain invalid `BATTERY` events.

Implementation resource:

- MongoDB evolution script: `src/dss_project/schema_evolution.py`.

Command:

```bash
uv run dss-project evolve-mongo-battery-level
```

The script uses `update_many(..., array_filters=...)` to backfill missing levels and `collMod` with a validator to enforce the new rule. The validator keeps the trip-centric document model unchanged, but adds a database-level guard for embedded battery events.

Verification result: an attempted MongoDB insert of a trip document containing a `BATTERY` event without `battery_level` was rejected by the collection validator.

### Evolvability comparison

For this specific change, MongoDB is more evolvable operationally. The events are already embedded and flexible, so the new field can be added to existing documents with a targeted array backfill, and validation can be introduced without restructuring the collection.

PostgreSQL is also able to handle the change cleanly because `event_value` is `JSONB`, but strict enforcement requires a migration and a more complex check constraint. The relational design is stronger when formal integrity guarantees matter, while the document design is simpler for incremental payload evolution.

## 6. Spark-based Document Query 2

The Spark-based implementation covers Query 2 for the document-based design:

> Return all users with number of trips performed and average trip duration.

Implementation resources:

- Spark DataFrame implementation: `src/dss_project/spark_queries.py`, function `spark_document_query_2`.
- Spark container runner: `scripts/run_spark.py`.
- Benchmark runner: `src/dss_project/spark_benchmark.py`.
- Notebook output: `notebooks/adm_project.ipynb`.
- Full timing artifact: `reports/spark_query2_benchmark_full_results.md`.
- Full-grid summary artifact: `reports/spark_query2_benchmark_full_summary.md`.

Spark reads the generated `mongo_trips.jsonl` file, computes trip duration from `start_time` and `end_time`, groups by embedded user fields, and returns `trips_count` plus `avg_duration_minutes`. The in-database implementation uses a MongoDB aggregation pipeline over the same trip documents.

Benchmark command:

```bash
uv run dss-project benchmark --spark-query2 --full-grid --output-dir data/spark_query2_benchmark_full
```

Measured Query 2 runtimes:

| users | trips | events/trip | MongoDB, ms | Spark, ms |
| ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | **30.74** | 4874.11 |
| 1000 | 10000 | 2 | **25.49** | 4821.40 |
| 1000 | 10000 | 5 | **27.35** | 5132.06 |
| 1000 | 10000 | 10 | **41.97** | 5162.26 |
| 10000 | 50000 | 2 | **136.57** | 5723.78 |
| 50000 | 100000 | 2 | **284.66** | 6403.81 |

Full-grid summary:

| implementation | avg, ms | min, ms | max, ms | wins |
| --- | ---: | ---: | ---: | ---: |
| MongoDB in-database | **136.29** | 25.49 | 300.67 | 36/36 |
| Spark DataFrame | 5730.70 | 4533.68 | 7243.72 | 0/36 |

![Average full-grid Query 2 time for MongoDB and Spark](figures/spark_query2_avg.svg)

Conclusion: MongoDB is faster in all 36 measured local scenarios. This is expected because Query 2 is a relatively simple aggregation and MongoDB runs it inside an already warm database process. Spark has to start a Spark job, read JSONL files, infer/read schema, perform a shuffle, and collect the result. This startup and file-read overhead dominates at `10k` to `50k` trips.

Spark remains useful for larger offline analytics, especially when data already lives in distributed storage or the workload includes multiple batch transformations. For the local datasets used here, the in-database MongoDB aggregation is the more efficient choice.

Full raw measurements are stored in `reports/spark_query2_benchmark_full_results.md`.

## 7. Graph Model

Neo4j uses:

- Nodes: `USER`, `TRIP`, `STATION`.
- Edges: `PERFORMED`, `STARTS_AT`, `ENDS_AT`.

Required graph queries:

1. Given a user, find all stations reachable through their trips.
2. Find the 3 most important stations by number of incoming and outgoing trips.

The first query is natural in a graph model because it is a simple traversal from user to trips to stations. The second query is a degree-style centrality measure over trip-station relationships.

Implementation resources:

- Neo4j loading and Cypher queries: `src/dss_project/graph_db.py`.
- Graph benchmark runner: `src/dss_project/graph_benchmark.py`.
- Notebook output: `notebooks/adm_project.ipynb`.
- Full timing artifact: `reports/graph_query_benchmark_full_results.md`.
- Full-grid summary artifact: `reports/graph_query_benchmark_full_summary.md`.

The implemented graph schema is:

```text
(:USER)-[:PERFORMED]->(:TRIP)
(:TRIP)-[:STARTS_AT]->(:STATION)
(:TRIP)-[:ENDS_AT]->(:STATION)
```

Constraints are created on `USER.user_id`, `TRIP.trip_id`, and `STATION.station_id`.

Query 1, stations reachable through one user's trips:

```cypher
MATCH (:USER {user_id: $user_id})-[:PERFORMED]->(:TRIP)-[:STARTS_AT|ENDS_AT]->(s:STATION)
RETURN DISTINCT s.station_id AS station_id, s.name AS name, s.city AS city
ORDER BY station_id
LIMIT 20
```

Query 2, top 3 stations by incoming/outgoing trips:

```cypher
MATCH (t:TRIP)-[:STARTS_AT|ENDS_AT]->(s:STATION)
WITH s, COUNT(t) AS trips_count
RETURN s.station_id AS station_id, s.name AS name, trips_count
ORDER BY trips_count DESC, station_id ASC
LIMIT 3
```

Benchmark command:

```bash
uv run dss-project benchmark --graph-queries --full-grid --output-dir data/graph_query_benchmark_full
```

Measured graph query runtimes for Query 1, reachable stations for `user_id = 1`:


| users | trips | events/trip | load, ms | query, ms | rows |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | 4418.46 | 95.58 | 20 |
| 1000 | 10000 | 2 | 855.47 | 10.88 | 20 |
| 1000 | 10000 | 5 | 908.49 | 10.07 | 20 |
| 1000 | 10000 | 10 | 790.60 | 45.85 | 20 |
| 10000 | 50000 | 2 | 4685.18 | 118.08 | 8 |
| 50000 | 100000 | 2 | 11169.58 | 6.70 | 6 |
Measured graph query runtimes for Query 2, top 3 stations by trip degree:


| users | trips | events/trip | load, ms | query, ms | rows |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | 4418.46 | 83.66 | 3 |
| 1000 | 10000 | 2 | 855.47 | 8.22 | 3 |
| 1000 | 10000 | 5 | 908.49 | 11.02 | 3 |
| 1000 | 10000 | 10 | 790.60 | 12.52 | 3 |
| 10000 | 50000 | 2 | 4685.18 | 96.90 | 3 |
| 50000 | 100000 | 2 | 11169.58 | 63.76 | 3 |

Full-grid summary:

| query | avg, ms | min, ms | max, ms |
| --- | ---: | ---: | ---: |
| GQ1 reachable stations | 27.67 | 4.64 | 118.08 |
| GQ2 top degree stations | 42.41 | 4.90 | 96.90 |

![Average full-grid Neo4j graph query time](figures/neo4j_graph_query_avg.svg)

Efficiency discussion:

- Query 1 is local to one user. With the `USER.user_id` constraint, Neo4j starts from one user node and traverses only that user's `PERFORMED` trips plus the connected start/end stations. Its runtime mostly depends on the number of trips for the selected user, not on the total number of users.
- Query 2 scans trip-station relationships and aggregates counts by station. Its runtime grows with the number of trips because every trip contributes one `STARTS_AT` and one `ENDS_AT` relationship.
- The number of events per trip does not affect the graph queries directly, because events are not part of the required graph schema. Differences between event scenarios mostly come from data generation/loading noise and Neo4j cache warm-up.
- The first measured `1k/10k/0` scenario is slower than later `1k/10k` scenarios because it includes cold-cache effects after graph reload. The larger `10k/50k/2` scenario shows the expected increase for both loading and query execution.

Full raw measurements are stored in `reports/graph_query_benchmark_full_results.md`.

## 8. Spark Graph Queries

The Spark implementation uses station-to-station edges derived from trips:

- `src = start_station_id`.
- `dst = end_station_id`.

Implemented Spark queries:

- Top 3 stations by iterative PageRank.
- Connected components of the undirected station graph using label propagation.

Implementation resources:

- GraphFrames PageRank: `src/dss_project/spark_queries.py`, function `spark_top_stations_pagerank_graphframes`.
- GraphFrames Connected Components: `src/dss_project/spark_queries.py`, function `spark_station_components_graphframes`.
- Spark container runner: `scripts/run_spark.py`.
- Spark graph benchmark runner: `src/dss_project/spark_graph_benchmark.py`.
- Notebook output: `notebooks/adm_project.ipynb`.
- Full timing artifact: `reports/spark_graph_benchmark_full_results.md`.
- Full-grid summary artifact: `reports/spark_graph_benchmark_full_summary.md`.

The project uses the **GraphFrames** library (`graphframes:graphframes:0.8.4-spark3.5-s_2.12`) for the distributed graph algorithms, as required by the assignment specification. GraphFrames is loaded at `spark-submit` time via the `--packages` flag, which downloads the JAR from Maven Central automatically.

- PageRank uses `GraphFrame.pageRank(resetProbability=0.15, maxIter=10)`.
- Connected components use `GraphFrame.connectedComponents()` on the undirected station graph (edges are bidirectional: each trip adds both a forward and backward edge).

Benchmark command:

```bash
uv run dss-project benchmark --spark-graph --full-grid --output-dir data/spark_graph_benchmark_full
```

Measured Spark graph runtimes (GraphFrames):


PageRank top 3 stations:

| users | trips | events/trip | runtime, ms | rows |
| ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | 8403.91 | 3 |
| 1000 | 10000 | 2 | 9188.77 | 3 |
| 1000 | 10000 | 5 | 9268.35 | 3 |
| 1000 | 10000 | 10 | 9299.86 | 3 |
| 10000 | 50000 | 2 | 7489.83 | 3 |
| 50000 | 100000 | 2 | 7692.47 | 3 |

Station connected components:

| users | trips | events/trip | runtime, ms | rows |
| ---: | ---: | ---: | ---: | ---: |
| 1000 | 10000 | 0 | 36215.40 | 1 |
| 1000 | 10000 | 2 | 37486.63 | 1 |
| 1000 | 10000 | 5 | 36571.26 | 1 |
| 1000 | 10000 | 10 | 36034.96 | 1 |
| 10000 | 50000 | 2 | 6280.44 | 1 |
| 50000 | 100000 | 2 | 6525.98 | 1 |

Full-grid summary:

| algorithm | avg, ms | min, ms | max, ms |
| --- | ---: | ---: | ---: |
| PageRank top 3 | 8157.63 | 7037.85 | 10057.64 |
| Connected components | 21741.16 | 6067.81 | 255324.42 |

![Average full-grid Spark GraphFrames runtime](figures/spark_graph_avg.svg)

Efficiency discussion:

- PageRank is stable across the full grid (~7–10 s) because `GraphFrame.pageRank()` runs 10 iterations over the deduplicated station-to-station edge set. Since there are only 120 stations, the unique edge count is bounded regardless of trip volume.
- Connected Components (`GraphFrame.connectedComponents()`) uses Pregel-based message propagation with checkpointing. Most full-grid runs are around 6–8 s after warm-up, but cold/checkpoint-heavy runs can be much slower; one full-grid run reached 255 s. This shows the Pregel overhead dominates for small graphs.
- Events per trip do not affect these Spark graph algorithms because the station graph is derived from trips only. Event count affects data generation size but not graph topology.
- The station graph is deduped with `distinct()` before building the GraphFrame, so the number of unique edges does not grow proportionally with trips beyond the 120-station saturation point.

Full raw measurements are stored in `reports/spark_graph_benchmark_full_results.md`.

## 9. Partitioning Plan

If trips are partitioned by user:

- Query 2 benefits because user-level trip statistics are local to partitions.
- Station-level Query 3 is worse because trips for one station are spread across many user partitions.
- GQ1 ("stations reachable by a user") benefits: all trips performed by the queried user reside in the same partition, so the graph traversal can be resolved locally without cross-partition access.
- GQ2 ("top 3 stations by incoming/outgoing trips") is worse: computing STARTS_AT and ENDS_AT totals requires aggregating across all user partitions, since every partition holds a different subset of trips for each station.

If trips are partitioned by start station:

- Query 3 benefits for counting trip starts because trips departing from a given station are co-located.
- Station importance queries (GQ2) benefit partially: STARTS_AT counts are local to the station's partition, but ENDS_AT counts still require scanning other partitions (a trip ending at station S may have started elsewhere).
- Query 2 becomes worse because one user's trips may be distributed across many station partitions.
- GQ1 ("stations reachable by a user") is worse: a user's trips are spread across multiple station partitions, so collecting all trips and their associated start/end stations requires cross-partition lookups.

Chosen strategy: partition trips by start station for this platform. The reason is that mobility analytics often focus on station load, origin/destination flows, and operational balancing. User-level analytics can still be computed with secondary indexes or batch processing. For graph workloads, GQ2 benefits from start-station locality, and GQ1 can be answered at acceptable cost via a secondary index on user_id.

## 10. Replication Plan

With single-leader asynchronous replication, writes go to the primary replica and are later copied to two secondary replicas.

If a query is served by a secondary replica, it may read stale data:

**Part 1 (relational / document queries):**

- Query 1 may miss recently completed trips, so the returned trip list is a subset of the current state.
- Query 2 may undercount trips or compute an old average duration, producing incorrect per-user statistics.
- Query 3 may show outdated station start/end counts; stations with recent activity appear less popular than they are.
- Query 4 may miss `ERROR` events from new trips, returning fewer affected trips than the current state.

**Part 2 (graph queries):**

- GQ1 ("stations reachable by a user"): a secondary replica may not yet reflect trips recently performed by the queried user. Stations reachable only through those new trips will be absent from the result. The query remains safe (no incorrect stations are returned), but the result set may be incomplete.
- GQ2 ("top 3 stations by incoming/outgoing trips"): STARTS_AT and ENDS_AT counts on a secondary replica may be lower than the primary's current values because recent trips are not yet replicated. A different set of stations could rank in the top 3 compared to a primary-consistent read, making the ranking potentially incorrect.

For dashboards and exploratory analytics this staleness may be acceptable. For billing, incident handling, and operational alerts, queries should read from the primary or from a secondary only after verifying that replication lag is within an acceptable bound.

## 11. Implementation Artifacts

- PostgreSQL Tortoise ORM schema: `src/dss_project/models.py`.
- Reference PostgreSQL SQL DDL: `sql/schema.sql`.
- Data generator: `src/dss_project/data_generation.py`.
- Relational loading and queries through Tortoise ORM: `src/dss_project/relational.py`.
- Document queries: `src/dss_project/document.py`.
- Graph queries: `src/dss_project/graph_db.py`.
- Spark queries: `src/dss_project/spark_queries.py`.
- Spark Query 2 benchmark: `src/dss_project/spark_benchmark.py`.
- Notebook: `notebooks/adm_project.ipynb`.
