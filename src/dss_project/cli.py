"""Command-line interface for the mobility project."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tabulate import tabulate

from dss_project.benchmark import run_light_benchmark, run_query_benchmark
from dss_project.config import get_settings
from dss_project.data_generation import generate_dataset
from dss_project.document import load_mongo, run_mongo_queries
from dss_project.graph_db import load_neo4j, run_neo4j_queries
from dss_project.graph_benchmark import run_graph_query_benchmark
from dss_project.relational import load_postgres, run_postgres_queries
from dss_project.schema_evolution import apply_mongo_battery_level_evolution
from dss_project.spark_benchmark import run_spark_query2_benchmark
from dss_project.spark_graph_benchmark import run_spark_graph_benchmark
from dss_project.spark_queries import (
    spark_document_query_2,
    spark_station_components_graphframes,
    spark_top_stations_pagerank_graphframes,
)


def main() -> None:
    """Parse CLI arguments and run the selected command."""
    parser = argparse.ArgumentParser(description="ADM mobility project utilities")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate-data")
    generate.add_argument("--data-dir", type=Path, default=Path("data"))
    generate.add_argument("--users", type=int, default=1000)
    generate.add_argument("--trips", type=int, default=10000)
    generate.add_argument("--events-per-trip", type=int, default=2)
    generate.add_argument("--stations", type=int, default=120)
    generate.add_argument("--seed", type=int, default=42)

    for command in ["load-postgres", "load-mongo", "load-neo4j"]:
        loader = subparsers.add_parser(command)
        loader.add_argument("--data-dir", type=Path, default=Path("data"))

    subparsers.add_parser("query-postgres")
    subparsers.add_parser("query-mongo")
    graph_query = subparsers.add_parser("query-neo4j")
    graph_query.add_argument("--user-id", type=int, default=1)

    spark_document = subparsers.add_parser("spark-document-query2")
    spark_document.add_argument("--data-dir", type=Path, default=Path("data"))

    spark_graph = subparsers.add_parser("spark-graph")
    spark_graph.add_argument("--data-dir", type=Path, default=Path("data"))

    benchmark = subparsers.add_parser("benchmark")
    benchmark.add_argument("--output-dir", type=Path, default=Path("data/benchmark"))
    benchmark.add_argument(
        "--db-queries",
        action="store_true",
        help="Benchmark PostgreSQL and MongoDB implementations of the four required queries.",
    )
    benchmark.add_argument(
        "--full-grid",
        action="store_true",
        help="Run the full 3 x 3 x 4 scalability grid. This can take a long time.",
    )
    benchmark.add_argument(
        "--spark-query2",
        action="store_true",
        help="Benchmark MongoDB in-database Query 2 against Spark DataFrame Query 2.",
    )
    benchmark.add_argument(
        "--graph-queries",
        action="store_true",
        help="Benchmark the two required Neo4j graph queries.",
    )
    benchmark.add_argument(
        "--spark-graph",
        action="store_true",
        help="Benchmark Spark PageRank and connected components for the station graph.",
    )
    subparsers.add_parser("evolve-mongo-battery-level")

    args = parser.parse_args()
    settings = get_settings()

    if args.command == "generate-data":
        generate_dataset(
            args.data_dir,
            users_count=args.users,
            trips_count=args.trips,
            events_per_trip=args.events_per_trip,
            stations_count=args.stations,
            seed=args.seed,
        )
        print(f"Generated data in {args.data_dir}")
    elif args.command == "load-postgres":
        load_postgres(settings, args.data_dir)
        print("Loaded PostgreSQL data")
    elif args.command == "load-mongo":
        load_mongo(settings, args.data_dir)
        print("Loaded MongoDB data")
    elif args.command == "load-neo4j":
        load_neo4j(settings, args.data_dir)
        print("Loaded Neo4j data")
    elif args.command == "query-postgres":
        _print_results(run_postgres_queries(settings))
    elif args.command == "query-mongo":
        _print_results(run_mongo_queries(settings))
    elif args.command == "query-neo4j":
        _print_results(run_neo4j_queries(settings, user_id=args.user_id))
    elif args.command == "spark-document-query2":
        _print_results({"spark_document_query_2": spark_document_query_2(args.data_dir)})
    elif args.command == "spark-graph":
        _print_results(
            {
                "spark_top_stations_by_pagerank": spark_top_stations_pagerank_graphframes(args.data_dir),
                "spark_station_components": spark_station_components_graphframes(args.data_dir),
            }
        )
    elif args.command == "benchmark":
        if args.spark_query2:
            print(json.dumps(run_spark_query2_benchmark(settings, args.output_dir, args.full_grid), indent=2))
        elif args.spark_graph:
            print(json.dumps(run_spark_graph_benchmark(args.output_dir, args.full_grid), indent=2))
        elif args.graph_queries:
            print(json.dumps(run_graph_query_benchmark(settings, args.output_dir, args.full_grid), indent=2))
        elif args.db_queries:
            print(json.dumps(run_query_benchmark(settings, args.output_dir, args.full_grid), indent=2))
        else:
            print(json.dumps(run_light_benchmark(args.output_dir), indent=2))
    elif args.command == "evolve-mongo-battery-level":
        print(json.dumps(apply_mongo_battery_level_evolution(settings), indent=2))


def _print_results(results: dict[str, dict[str, object]]) -> None:
    for name, result in results.items():
        print(f"\n{name} ({result['elapsed_ms']} ms)")
        rows = result["rows"]
        if rows:
            print(tabulate(rows, headers="keys" if isinstance(rows[0], dict) else (), tablefmt="github"))
        else:
            print("No rows")


if __name__ == "__main__":
    main()
