"""Benchmark MongoDB Query 2 against the Spark DataFrame implementation."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from dss_project.benchmark import BENCHMARK_EVENTS_PER_TRIP, BENCHMARK_TRIPS, BENCHMARK_USERS
from dss_project.config import Settings
from dss_project.data_generation import generate_dataset
from dss_project.document import load_mongo, run_mongo_queries


def run_spark_query2_benchmark(
    settings: Settings,
    output_dir: Path,
    full_grid: bool = False,
) -> list[dict[str, object]]:
    """Compare MongoDB in-database Query 2 with Spark DataFrame Query 2.

    Parameters:
        settings (Settings): Database connection settings.
        output_dir (Path): Directory where generated data and results are written.
        full_grid (bool): Run the full assignment grid when True.

    Returns:
        list[dict[str, object]]: Runtime measurements by scenario.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    _ensure_spark_container()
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

        load_mongo(settings, scenario_dir)
        mongo_query_ms = run_mongo_queries(settings)["q2_user_trip_stats"]["elapsed_ms"]
        spark_query_ms = _run_spark_query2_in_container(scenario_dir)["elapsed_ms"]

        measurements.append(
            {
                **scenario,
                "mongodb_query2_ms": mongo_query_ms,
                "spark_query2_ms": spark_query_ms,
                "winner": "spark" if spark_query_ms < mongo_query_ms else "mongodb",
            }
        )

    (output_dir / "spark_query2_benchmark_results.json").write_text(
        json.dumps(measurements, indent=2),
        encoding="utf-8",
    )
    _write_markdown_table(output_dir / "spark_query2_benchmark_results.md", measurements)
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


def _ensure_spark_container() -> None:
    subprocess.run(
        ["docker", "compose", "up", "-d", "spark"],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _run_spark_query2_in_container(data_dir: Path) -> dict[str, object]:
    container_data_dir = f"/app/{data_dir.as_posix()}"
    command = [
        "docker",
        "compose",
        "exec",
        "-T",
        "spark",
        "/opt/spark/bin/spark-submit",
        "/app/scripts/run_spark.py",
        "document-query2",
        "--data-dir",
        container_data_dir,
    ]
    completed = subprocess.run(command, check=True, capture_output=True, text=True)
    return _parse_spark_json(completed.stdout)["spark_document_query_2"]


def _parse_spark_json(output: str) -> dict[str, object]:
    marker = '{\n  "spark_document_query_2"'
    start = output.rfind(marker)
    if start == -1:
        raise ValueError("Spark output did not contain the expected JSON payload")
    decoder = json.JSONDecoder()
    payload, _ = decoder.raw_decode(output[start:])
    return payload


def _write_markdown_table(path: Path, measurements: list[dict[str, object]]) -> None:
    lines = [
        "| users | trips | events/trip | MongoDB, ms | Spark, ms |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in measurements:
        mongo_ms = float(row["mongodb_query2_ms"])
        spark_ms = float(row["spark_query2_ms"])
        mongo_text = f"{mongo_ms:.2f}"
        spark_text = f"{spark_ms:.2f}"
        if mongo_ms < spark_ms:
            mongo_text = f"**{mongo_text}**"
        else:
            spark_text = f"**{spark_text}**"
        lines.append(
            f"| {row['users']} | {row['trips']} | {row['events_per_trip']} | "
            f"{mongo_text} | {spark_text} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
