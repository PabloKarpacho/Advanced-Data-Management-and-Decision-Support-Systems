"""Run Spark tasks inside the docker-compose Spark container."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dss_project.spark_queries import (
    spark_document_query_2,
    spark_station_components_graphframes,
    spark_top_stations_pagerank_graphframes,
)


def main() -> None:
    """Run one of the project Spark tasks and print JSON output."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "task",
        choices=["document-query2", "graph"],
        help="Spark task to run.",
    )
    parser.add_argument("--data-dir", type=Path, default=Path("/app/data"))
    args = parser.parse_args()

    if args.task == "document-query2":
        result = {"spark_document_query_2": spark_document_query_2(args.data_dir)}
    else:
        result = {
            "spark_top_stations_by_pagerank": spark_top_stations_pagerank_graphframes(args.data_dir),
            "spark_station_components": spark_station_components_graphframes(args.data_dir),
        }
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
