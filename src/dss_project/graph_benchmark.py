"""Benchmark Neo4j graph queries for the required scalability scenarios."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

from dss_project.benchmark import BENCHMARK_EVENTS_PER_TRIP, BENCHMARK_TRIPS, BENCHMARK_USERS
from dss_project.config import Settings
from dss_project.data_generation import generate_dataset
from dss_project.graph_db import load_neo4j, run_neo4j_queries


def run_graph_query_benchmark(
    settings: Settings,
    output_dir: Path,
    full_grid: bool = False,
) -> list[dict[str, object]]:
    """Benchmark the two required Neo4j graph queries.

    Parameters:
        settings (Settings): Database connection settings.
        output_dir (Path): Directory where generated data and results are written.
        full_grid (bool): Run the full assignment grid when True.

    Returns:
        list[dict[str, object]]: Runtime measurements by scenario and query.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    measurements = []
    for scenario in _benchmark_scenarios(full_grid):
        scenario_dir = output_dir / (
            f"u{scenario['users']}_t{scenario['trips']}_e{scenario['events_per_trip']}"
        )
        generate_dataset(
            scenario_dir,
            users_count=scenario["users"],
            trips_count=scenario["trips"],
            events_per_trip=scenario["events_per_trip"],
        )
        load_started = perf_counter()
        load_neo4j(settings, scenario_dir)
        load_ms = round((perf_counter() - load_started) * 1000, 2)
        query_results = run_neo4j_queries(settings, user_id=1)
        for query_name, result in query_results.items():
            measurements.append(
                {
                    **scenario,
                    "query": query_name,
                    "load_ms": load_ms,
                    "query_ms": result["elapsed_ms"],
                    "sample_rows": len(result["rows"]),
                }
            )

    (output_dir / "graph_query_benchmark_results.json").write_text(
        json.dumps(measurements, indent=2),
        encoding="utf-8",
    )
    _write_markdown_table(output_dir / "graph_query_benchmark_results.md", measurements)
    return measurements


def _benchmark_scenarios(full_grid: bool) -> list[dict[str, int]]:
    if full_grid:
        return [
            {"users": users, "trips": trips, "events_per_trip": events_per_trip}
            for users in BENCHMARK_USERS
            for trips in BENCHMARK_TRIPS
            for events_per_trip in BENCHMARK_EVENTS_PER_TRIP
        ]
    # Covers all required parameter values: users 1k/10k/50k, trips 10k/50k/100k, events 0/2/5/10.
    return [
        {"users": 1_000, "trips": 10_000, "events_per_trip": 0},
        {"users": 1_000, "trips": 10_000, "events_per_trip": 2},
        {"users": 1_000, "trips": 10_000, "events_per_trip": 5},
        {"users": 1_000, "trips": 10_000, "events_per_trip": 10},
        {"users": 10_000, "trips": 50_000, "events_per_trip": 2},
        {"users": 50_000, "trips": 100_000, "events_per_trip": 2},
    ]


def _write_markdown_table(path: Path, measurements: list[dict[str, object]]) -> None:
    lines = [
        "| users | trips | events/trip | query | load_ms | query_ms | sample_rows |",
        "| ---: | ---: | ---: | --- | ---: | ---: | ---: |",
    ]
    for row in measurements:
        lines.append(
            f"| {row['users']} | {row['trips']} | {row['events_per_trip']} | "
            f"{row['query']} | {float(row['load_ms']):.2f} | "
            f"{float(row['query_ms']):.2f} | {row['sample_rows']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

