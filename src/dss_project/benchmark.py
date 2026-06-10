"""Small benchmark runner for the required scalability parameters."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

import pandas as pd

from dss_project.config import Settings
from dss_project.data_generation import generate_dataset
from dss_project.document import load_mongo, run_mongo_queries
from dss_project.relational import load_postgres, run_postgres_queries


BENCHMARK_USERS = [1_000, 10_000, 50_000]
BENCHMARK_TRIPS = [10_000, 50_000, 100_000]
BENCHMARK_EVENTS_PER_TRIP = [0, 2, 5, 10]


def run_light_benchmark(output_dir: Path) -> list[dict[str, object]]:
    """Run a lightweight benchmark sample and save JSON results.

    Parameters:
        output_dir (Path): Directory where temporary data and results are written.

    Returns:
        list[dict[str, object]]: Benchmark measurements.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    scenarios = [
        {"users": 1_000, "trips": 10_000, "events_per_trip": 0},
        {"users": 1_000, "trips": 10_000, "events_per_trip": 2},
        {"users": 10_000, "trips": 50_000, "events_per_trip": 2},
    ]
    results = []
    for scenario in scenarios:
        scenario_dir = output_dir / (
            f"u{scenario['users']}_t{scenario['trips']}_e{scenario['events_per_trip']}"
        )
        started_at = perf_counter()
        generate_dataset(
            scenario_dir,
            users_count=scenario["users"],
            trips_count=scenario["trips"],
            events_per_trip=scenario["events_per_trip"],
        )
        generation_ms = (perf_counter() - started_at) * 1000
        query_2_ms = _document_query_2_with_pandas(scenario_dir)
        results.append(
            {
                **scenario,
                "generation_ms": round(generation_ms, 2),
                "document_query_2_pandas_ms": query_2_ms,
            }
        )

    result_path = output_dir / "benchmark_results.json"
    result_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def run_query_benchmark(
    settings: Settings,
    output_dir: Path,
    full_grid: bool = False,
) -> list[dict[str, object]]:
    """Benchmark the four required queries in PostgreSQL and MongoDB.

    Parameters:
        settings (Settings): Database connection settings.
        output_dir (Path): Directory where generated data and results are written.
        full_grid (bool): Run the full assignment grid when True.

    Returns:
        list[dict[str, object]]: Query timings by scenario, database, and query.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    scenarios = _benchmark_scenarios(full_grid)
    measurements = []

    for scenario in scenarios:
        scenario_dir = output_dir / (
            f"u{scenario['users']}_t{scenario['trips']}_e{scenario['events_per_trip']}"
        )
        generation_started = perf_counter()
        generate_dataset(
            scenario_dir,
            users_count=scenario["users"],
            trips_count=scenario["trips"],
            events_per_trip=scenario["events_per_trip"],
        )
        generation_ms = round((perf_counter() - generation_started) * 1000, 2)

        postgres_load_ms = _time_call(load_postgres, settings, scenario_dir)
        postgres_results = run_postgres_queries(settings)
        measurements.extend(
            _query_measurements(
                scenario,
                "postgres_tortoise",
                generation_ms,
                postgres_load_ms,
                postgres_results,
            )
        )

        mongo_load_ms = _time_call(load_mongo, settings, scenario_dir)
        mongo_results = run_mongo_queries(settings)
        measurements.extend(
            _query_measurements(
                scenario,
                "mongodb_embedded",
                generation_ms,
                mongo_load_ms,
                mongo_results,
            )
        )

    json_path = output_dir / "query_benchmark_results.json"
    json_path.write_text(json.dumps(measurements, indent=2, default=str), encoding="utf-8")
    _write_markdown_table(output_dir / "query_benchmark_results.md", measurements)
    return measurements


def _document_query_2_with_pandas(data_dir: Path) -> float:
    """Measure Query 2 on JSONL trip documents using pandas.

    Parameters:
        data_dir (Path): Directory containing mongo_trips.jsonl.

    Returns:
        float: Query runtime in milliseconds.
    """
    started_at = perf_counter()
    trips = pd.read_json(data_dir / "mongo_trips.jsonl", lines=True)
    users = pd.DataFrame([row for row in trips["user"]])
    durations = (
        pd.to_datetime(trips["end_time"]) - pd.to_datetime(trips["start_time"])
    ).dt.total_seconds() / 60
    query_frame = pd.DataFrame(
        {
            "user_id": users["user_id"],
            "name": users["name"],
            "surname": users["surname"],
            "duration_minutes": durations,
        }
    )
    query_frame.groupby(["user_id", "name", "surname"]).agg(
        trips_count=("user_id", "count"),
        avg_duration_minutes=("duration_minutes", "mean"),
    )
    return round((perf_counter() - started_at) * 1000, 2)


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


def _time_call(func, *args) -> float:
    started_at = perf_counter()
    func(*args)
    return round((perf_counter() - started_at) * 1000, 2)


def _query_measurements(
    scenario: dict[str, int],
    database: str,
    generation_ms: float,
    load_ms: float,
    results: dict[str, dict[str, object]],
) -> list[dict[str, object]]:
    return [
        {
            **scenario,
            "database": database,
            "query": query_name,
            "generation_ms": generation_ms,
            "load_ms": load_ms,
            "query_ms": query_result["elapsed_ms"],
            "sample_rows": len(query_result["rows"]),
        }
        for query_name, query_result in results.items()
    ]


def _write_markdown_table(path: Path, measurements: list[dict[str, object]]) -> None:
    headers = [
        "users",
        "trips",
        "events_per_trip",
        "database",
        "query",
        "load_ms",
        "query_ms",
    ]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in measurements:
        lines.append("| " + " | ".join(str(row[column]) for column in headers) + " |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
