"""Benchmark Spark graph algorithms for station PageRank and components."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from dss_project.benchmark import BENCHMARK_EVENTS_PER_TRIP, BENCHMARK_TRIPS, BENCHMARK_USERS
from dss_project.spark_queries import GRAPHFRAMES_PACKAGE
from dss_project.data_generation import generate_dataset


def run_spark_graph_benchmark(
    output_dir: Path,
    full_grid: bool = False,
) -> list[dict[str, object]]:
    """Benchmark Spark PageRank and connected components for the station graph.

    Parameters:
        output_dir (Path): Directory where generated data and results are written.
        full_grid (bool): Run the full assignment grid when True.

    Returns:
        list[dict[str, object]]: Runtime measurements by scenario and algorithm.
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
        spark_results = _run_spark_graph_in_container(scenario_dir)
        measurements.extend(
            [
                {
                    **scenario,
                    "algorithm": "pagerank_top_3_stations",
                    "runtime_ms": spark_results["spark_top_stations_by_pagerank"]["elapsed_ms"],
                    "sample_rows": len(spark_results["spark_top_stations_by_pagerank"]["rows"]),
                },
                {
                    **scenario,
                    "algorithm": "station_connected_components",
                    "runtime_ms": spark_results["spark_station_components"]["elapsed_ms"],
                    "sample_rows": len(spark_results["spark_station_components"]["rows"]),
                },
            ]
        )

    (output_dir / "spark_graph_benchmark_results.json").write_text(
        json.dumps(measurements, indent=2),
        encoding="utf-8",
    )
    _write_markdown_table(output_dir / "spark_graph_benchmark_results.md", measurements)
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


def _run_spark_graph_in_container(data_dir: Path) -> dict[str, object]:
    container_data_dir = f"/app/{data_dir.as_posix()}"
    command = [
        "docker",
        "compose",
        "exec",
        "-T",
        "spark",
        "/opt/spark/bin/spark-submit",
        "--driver-memory", "4g",
        "--packages",
        GRAPHFRAMES_PACKAGE,
        "/app/scripts/run_spark.py",
        "graph",
        "--data-dir",
        container_data_dir,
    ]
    completed = subprocess.run(command, check=True, capture_output=True, text=True)
    return _parse_spark_json(completed.stdout)


def _parse_spark_json(output: str) -> dict[str, object]:
    marker = '{\n  "spark_top_stations_by_pagerank"'
    start = output.rfind(marker)
    if start == -1:
        raise ValueError("Spark output did not contain the expected graph JSON payload")
    decoder = json.JSONDecoder()
    payload, _ = decoder.raw_decode(output[start:])
    return payload


def _write_markdown_table(path: Path, measurements: list[dict[str, object]]) -> None:
    lines = [
        "| users | trips | events/trip | algorithm | runtime_ms | sample_rows |",
        "| ---: | ---: | ---: | --- | ---: | ---: |",
    ]
    for row in measurements:
        lines.append(
            f"| {row['users']} | {row['trips']} | {row['events_per_trip']} | "
            f"{row['algorithm']} | {float(row['runtime_ms']):.2f} | {row['sample_rows']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

