# ADM City Mobility Project

Educational Advanced Data Management project that compares relational, document-oriented, graph, and Spark-based data management approaches for a short-term electric vehicle sharing platform.

## Contents

- PostgreSQL relational schema for users, stations, trips, and trip events.
- MongoDB trip documents with embedded user/station snapshots and embedded events.
- Neo4j graph model with `USER`, `TRIP`, and `STATION` nodes plus `PERFORMED`, `STARTS_AT`, and `ENDS_AT` relationships.
- Python CLI for synthetic data generation, database loading, query execution, and benchmarks.
- Spark implementations for document Query 2, station PageRank, and station connected components.
- Project report: [reports/report.pdf](reports/report.pdf).
- Notebook with executable experiments: [notebooks/adm_project.ipynb](notebooks/adm_project.ipynb).

## Requirements

- Python 3.12 or newer.
- [uv](https://docs.astral.sh/uv/) for dependency management.
- Docker and Docker Compose.
- Java/JDK is optional on the host machine. Spark can be run through the Docker container.

## Quick Start

```bash
cp .env.example .env
uv sync
docker compose up -d
uv run dss-project generate-data --users 1000 --trips 10000 --events-per-trip 2
uv run dss-project load-postgres
uv run dss-project load-mongo
uv run dss-project load-neo4j
```

After loading data, run the implemented queries:

```bash
uv run dss-project query-postgres
uv run dss-project query-mongo
uv run dss-project query-neo4j --user-id 1
```

## Spark Commands

If Java/JDK is installed on the host:

```bash
uv run dss-project spark-document-query2
uv run dss-project spark-graph
```

If Java is not installed on the host, use the Spark container:

```bash
docker compose exec spark /opt/spark/bin/spark-submit /app/scripts/run_spark.py document-query2
docker compose exec spark /opt/spark/bin/spark-submit \
  --packages graphframes:graphframes:0.8.4-spark3.5-s_2.12 \
  /app/scripts/run_spark.py graph
```

## Benchmarks

The full assignment grid contains `3 x 3 x 4 = 36` scenarios, with up to `100000` trips and `10` events per trip. Full-grid runs can take a long time on a laptop, so the default benchmark command runs a small sanity-check set:

```bash
uv run dss-project benchmark
```

The output is written to `data/benchmark/benchmark_results.json`.

Compare PostgreSQL and MongoDB for Part 2.1.2:

```bash
uv run dss-project benchmark --db-queries --output-dir data/query_benchmark
```

Run the full assignment grid for PostgreSQL and MongoDB:

```bash
uv run dss-project benchmark --db-queries --full-grid --output-dir data/query_benchmark_full
```

Compare MongoDB Query 2 with Spark DataFrame Query 2 for Part 2.1.4:

```bash
uv run dss-project benchmark --spark-query2 --output-dir data/spark_query2_benchmark
```

Run the full assignment grid for Spark Query 2:

```bash
uv run dss-project benchmark --spark-query2 --full-grid --output-dir data/spark_query2_benchmark_full
```

Run Neo4j graph query benchmarks for Part 2.2.1:

```bash
uv run dss-project benchmark --graph-queries --output-dir data/graph_query_benchmark
```

Run the full assignment grid for Neo4j graph queries:

```bash
uv run dss-project benchmark --graph-queries --full-grid --output-dir data/graph_query_benchmark_full
```

Run Spark graph algorithm benchmarks for Part 2.2.2:

```bash
uv run dss-project benchmark --spark-graph --output-dir data/spark_graph_benchmark
```

Run the full assignment grid for Spark graph algorithms:

```bash
uv run dss-project benchmark --spark-graph --full-grid --output-dir data/spark_graph_benchmark_full
```

Generate a custom dataset manually:

```bash
uv run dss-project generate-data --users 50000 --trips 100000 --events-per-trip 10
```

## Schema Evolution

Part 2.1.3 adds support for `BATTERY.event_value.battery_level`.

PostgreSQL/Tortoise/Aerich:

```bash
uv run aerich init -t dss_project.db_config.TORTOISE_ORM
uv run aerich init-db
uv run aerich upgrade
```

The migration artifact is [migrations/models/1_20260606143000_battery_level_constraint.py](migrations/models/1_20260606143000_battery_level_constraint.py).

MongoDB:

```bash
uv run dss-project evolve-mongo-battery-level
```

This command backfills missing `battery_level` values for existing `BATTERY` events and enables a collection validator for future documents.

## Notebook

```bash
uv run jupyter notebook notebooks/adm_project.ipynb
```

The notebook uses the same CLI commands as this README, so the project logic is not duplicated. On machines without host Java, replace Spark notebook commands with the `docker compose exec spark /opt/spark/bin/spark-submit ...` commands from the Spark section.

## Docker Services

- PostgreSQL: `localhost:5432`, database/user/password: `mobility`.
- MongoDB: `localhost:27017`, root user/password: `mobility`.
- Neo4j Browser: `http://localhost:7474`, user `neo4j`, password `mobility-password`.
- Spark master UI: `http://localhost:8080`.

Stop containers:

```bash
docker compose down
```

Stop containers and remove database volumes:

```bash
docker compose down -v
```

## Project Structure

```text
.
|-- docker-compose.yml                         # PostgreSQL, MongoDB, Neo4j, and Spark services
|-- pyproject.toml                             # Python project metadata and dependencies
|-- uv.lock                                    # Locked dependency versions for reproducible uv installs
|-- .env.example                               # Local environment variable template
|-- README.md                                  # Setup, run, and benchmark instructions
|-- Project_ADM_2025_2026(1).pdf               # Original assignment specification
|-- project_desc.md                            # Text copy/summary of the project assignment
|-- sql/
|   `-- schema.sql                             # Reference PostgreSQL DDL
|-- migrations/
|   `-- models/
|       `-- 1_20260606143000_battery_level_constraint.py
|                                               # Aerich migration for BATTERY battery_level validation
|-- notebooks/
|   `-- adm_project.ipynb                      # Executable notebook with project experiments
|-- reports/
|   |-- report.pdf                             # Final PDF report
|   |-- report.md                              # Report source
|   |-- report.html                            # Generated HTML report
|   |-- report.css                             # Report styling
|   |-- figures/                               # SVG charts used in the report
|   `-- *_full_results.md                      # Full-grid benchmark tables used by the report
|-- scripts/
|   |-- run_spark.py                           # Spark container entrypoint
|   |-- update_report.py                       # Report table refresh helper
|   `-- build_full_grid_charts.py              # Chart generator for benchmark summaries
`-- src/
    `-- dss_project/
        |-- cli.py                             # CLI command dispatcher
        |-- config.py                          # Environment-based settings
        |-- db_config.py                       # Tortoise/Aerich configuration
        |-- models.py                          # PostgreSQL schema as Tortoise ORM models
        |-- data_generation.py                 # Synthetic CSV and MongoDB JSONL data generation
        |-- relational.py                      # PostgreSQL loading and query implementation
        |-- document.py                        # MongoDB loading, indexes, and queries
        |-- graph_db.py                        # Neo4j loading and Cypher queries
        |-- spark_queries.py                   # Spark DataFrame and GraphFrames queries
        |-- benchmark.py                       # PostgreSQL/MongoDB benchmark runner
        |-- spark_benchmark.py                 # MongoDB vs Spark Query 2 benchmark runner
        |-- graph_benchmark.py                 # Neo4j graph query benchmark runner
        |-- spark_graph_benchmark.py           # Spark GraphFrames benchmark runner
        `-- schema_evolution.py                # MongoDB schema evolution helper
```

Generated data is written under `data/` and is intentionally ignored by git. Recreate it with `generate-data` or the benchmark commands above.
