"""Synthetic data generation for the mobility project."""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker


ITALIAN_CITIES = [
    "Milan",
    "Rome",
    "Turin",
    "Bologna",
    "Florence",
    "Naples",
    "Venice",
    "Palermo",
    "Genoa",
    "Bari",
]

COUNTRIES = ["Italy", "France", "Germany", "Spain", "Poland", "Greece", "Portugal"]
EVENT_TYPES = ["GPS", "ERROR", "BATTERY", "DELAY"]


def generate_dataset(
    output_dir: Path,
    users_count: int,
    trips_count: int,
    events_per_trip: int,
    stations_count: int = 120,
    seed: int = 42,
) -> None:
    """Generate users, stations, trips, events, and denormalized Mongo documents.

    Parameters:
        output_dir (Path): Directory where generated files are saved.
        users_count (int): Number of users to generate.
        trips_count (int): Number of trips to generate.
        events_per_trip (int): Fixed number of events generated for each trip.
        stations_count (int): Number of stations to generate.
        seed (int): Random seed for reproducible data.

    Returns:
        None: Files are written to the output directory.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    fake = Faker()
    Faker.seed(seed)
    random.seed(seed)
    rng = np.random.default_rng(seed)

    users = _build_users(fake, users_count, rng)
    stations = _build_stations(stations_count, rng)
    trips = _build_trips(trips_count, users_count, stations_count, rng)
    events = _build_events(trips, events_per_trip, rng)

    users.to_csv(output_dir / "users.csv", index=False)
    stations.to_csv(output_dir / "stations.csv", index=False)
    trips.to_csv(output_dir / "trips.csv", index=False)
    events.to_csv(output_dir / "events.csv", index=False)
    _write_mongo_documents(output_dir / "mongo_trips.jsonl", users, stations, trips, events)


def _build_users(fake: Faker, users_count: int, rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for user_id in range(1, users_count + 1):
        profile = fake.simple_profile()
        first_name, *rest = str(profile["name"]).split(" ")
        surname = rest[-1] if rest else fake.last_name()
        rows.append(
            {
                "user_id": user_id,
                "name": first_name,
                "surname": surname,
                "birthdate": str(profile["birthdate"]),
                "country": str(rng.choice(COUNTRIES)),
            }
        )
    return pd.DataFrame(rows)


def _build_stations(stations_count: int, rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for station_id in range(1, stations_count + 1):
        city = str(rng.choice(ITALIAN_CITIES))
        rows.append(
            {
                "station_id": station_id,
                "name": f"{city} Station {station_id}",
                "city": city,
                "capacity": int(rng.integers(8, 60)),
            }
        )
    return pd.DataFrame(rows)


def _build_trips(
    trips_count: int,
    users_count: int,
    stations_count: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    rows = []
    base_time = datetime(2025, 1, 1, 7, 0, 0)
    for trip_id in range(1, trips_count + 1):
        start_station_id = int(rng.integers(1, stations_count + 1))
        end_station_id = int(rng.integers(1, stations_count + 1))
        if end_station_id == start_station_id:
            end_station_id = (end_station_id % stations_count) + 1
        start_time = base_time + timedelta(minutes=int(rng.integers(0, 525600)))
        duration_minutes = int(rng.integers(5, 121))
        end_time = start_time + timedelta(minutes=duration_minutes)
        rows.append(
            {
                "trip_id": trip_id,
                "user_id": int(rng.integers(1, users_count + 1)),
                "start_station_id": start_station_id,
                "end_station_id": end_station_id,
                "start_time": start_time.isoformat(sep=" "),
                "end_time": end_time.isoformat(sep=" "),
                "total_cost": round(1.5 + duration_minutes * 0.18, 2),
            }
        )
    return pd.DataFrame(rows)


def _build_events(
    trips: pd.DataFrame,
    events_per_trip: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    rows = []
    event_id = 1
    for trip in trips.itertuples(index=False):
        start = datetime.fromisoformat(trip.start_time)
        end = datetime.fromisoformat(trip.end_time)
        duration_seconds = max(int((end - start).total_seconds()), 1)
        for _ in range(events_per_trip):
            event_time = start + timedelta(seconds=int(rng.integers(0, duration_seconds)))
            event_type = str(rng.choice(EVENT_TYPES, p=[0.45, 0.08, 0.35, 0.12]))
            rows.append(
                {
                    "event_id": event_id,
                    "trip_id": trip.trip_id,
                    "event_time": event_time.isoformat(sep=" "),
                    "event_type": event_type,
                    "event_value": json.dumps(_event_value(event_type, rng)),
                }
            )
            event_id += 1
    return pd.DataFrame(
        rows,
        columns=["event_id", "trip_id", "event_time", "event_type", "event_value"],
    )


def _event_value(event_type: str, rng: np.random.Generator) -> dict[str, object]:
    if event_type == "GPS":
        return {
            "lat": round(float(rng.uniform(37.0, 46.5)), 6),
            "lon": round(float(rng.uniform(7.0, 18.8)), 6),
        }
    if event_type == "ERROR":
        return {"code": f"E{int(rng.integers(100, 999))}", "severity": str(rng.choice(["low", "high"]))}
    if event_type == "BATTERY":
        return {"message": "battery telemetry", "battery_level": int(rng.integers(0, 101))}
    return {"delay_minutes": int(rng.integers(1, 30))}


def _write_mongo_documents(
    output_path: Path,
    users: pd.DataFrame,
    stations: pd.DataFrame,
    trips: pd.DataFrame,
    events: pd.DataFrame,
) -> None:
    users_by_id = users.set_index("user_id").to_dict("index")
    stations_by_id = stations.set_index("station_id").to_dict("index")
    events_by_trip = (
        events.groupby("trip_id").apply(lambda group: group.to_dict("records")).to_dict()
        if not events.empty
        else {}
    )

    with output_path.open("w", encoding="utf-8") as file:
        for trip in trips.to_dict("records"):
            user = users_by_id[trip["user_id"]]
            start_station = stations_by_id[trip["start_station_id"]]
            end_station = stations_by_id[trip["end_station_id"]]
            document = {
                "_id": trip["trip_id"],
                "trip_id": trip["trip_id"],
                "user": {"user_id": trip["user_id"], **user},
                "start_station": {"station_id": trip["start_station_id"], **start_station},
                "end_station": {"station_id": trip["end_station_id"], **end_station},
                "start_time": trip["start_time"],
                "end_time": trip["end_time"],
                "total_cost": trip["total_cost"],
                "events": [
                    {
                        "event_id": event["event_id"],
                        "event_time": event["event_time"],
                        "event_type": event["event_type"],
                        "event_value": json.loads(event["event_value"]),
                    }
                    for event in events_by_trip.get(trip["trip_id"], [])
                ],
            }
            file.write(json.dumps(document) + "\n")
