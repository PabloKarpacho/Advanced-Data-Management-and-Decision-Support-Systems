"""MongoDB document schema loading and query implementations."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

from pymongo import MongoClient

from dss_project.config import Settings


def load_mongo(settings: Settings, data_dir: Path) -> None:
    """Replace MongoDB trip documents with generated JSONL contents.

    Parameters:
        settings (Settings): Database connection settings.
        data_dir (Path): Directory containing mongo_trips.jsonl.

    Returns:
        None: Documents are written into MongoDB.
    """
    client = MongoClient(settings.mongo_uri)
    db = client[settings.mongo_db]
    trips = db.trips
    trips.drop()
    with (data_dir / "mongo_trips.jsonl").open("r", encoding="utf-8") as file:
        documents = [json.loads(line) for line in file if line.strip()]
    if documents:
        trips.insert_many(documents, ordered=False)
    trips.create_index("user.user_id")
    trips.create_index("start_station.station_id")
    trips.create_index("end_station.station_id")
    trips.create_index("events.event_type")
    client.close()


def run_mongo_queries(settings: Settings) -> dict[str, dict[str, object]]:
    """Execute the four required MongoDB queries and measure elapsed time."""
    client = MongoClient(settings.mongo_uri)
    trips = client[settings.mongo_db].trips
    try:
        queries = {
            "q1_trips_with_user_and_stations": [
                {
                    "$project": {
                        "_id": 0,
                        "trip_id": 1,
                        "user": 1,
                        "start_station_name": "$start_station.name",
                        "end_station_name": "$end_station.name",
                    }
                },
                {"$limit": 20},
            ],
            "q2_user_trip_stats": [
                {
                    "$group": {
                        "_id": "$user.user_id",
                        "name": {"$first": "$user.name"},
                        "surname": {"$first": "$user.surname"},
                        "trips_count": {"$sum": 1},
                        "avg_duration_minutes": {
                            "$avg": {
                                "$dateDiff": {
                                    "startDate": {"$toDate": "$start_time"},
                                    "endDate": {"$toDate": "$end_time"},
                                    "unit": "minute",
                                }
                            }
                        },
                    }
                },
                {"$sort": {"_id": 1}},
                {"$limit": 20},
            ],
            "q4_trips_with_error": [
                {"$match": {"events.event_type": "ERROR"}},
                {"$project": {"_id": 0, "trip_id": 1, "user.user_id": 1, "start_time": 1, "end_time": 1}},
                {"$limit": 20},
            ],
        }
        results = {name: _timed_aggregation(trips, pipeline) for name, pipeline in queries.items()}
        results["q3_station_trip_stats"] = _timed_station_stats(trips)
        return results
    finally:
        client.close()


def _timed_aggregation(collection, pipeline: list[dict]) -> dict[str, object]:
    started_at = perf_counter()
    rows = list(collection.aggregate(pipeline, allowDiskUse=True))
    elapsed_ms = (perf_counter() - started_at) * 1000
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": rows}


def _timed_station_stats(collection) -> dict[str, object]:
    started_at = perf_counter()
    starts = list(
        collection.aggregate(
            [
                {
                    "$group": {
                        "_id": "$start_station.station_id",
                        "name": {"$first": "$start_station.name"},
                        "starts_count": {"$sum": 1},
                    }
                }
            ]
        )
    )
    ends = list(
        collection.aggregate(
            [
                {
                    "$group": {
                        "_id": "$end_station.station_id",
                        "name": {"$first": "$end_station.name"},
                        "ends_count": {"$sum": 1},
                    }
                }
            ]
        )
    )
    by_station = {
        row["_id"]: {
            "station_id": row["_id"],
            "name": row["name"],
            "starts_count": row["starts_count"],
            "ends_count": 0,
        }
        for row in starts
    }
    for row in ends:
        current = by_station.get(
            row["_id"],
            {"station_id": row["_id"], "name": row["name"], "starts_count": 0, "ends_count": 0},
        )
        by_station[row["_id"]] = {**current, "ends_count": row["ends_count"]}
    rows = sorted(by_station.values(), key=lambda item: item["station_id"])[:20]
    elapsed_ms = (perf_counter() - started_at) * 1000
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": rows}
