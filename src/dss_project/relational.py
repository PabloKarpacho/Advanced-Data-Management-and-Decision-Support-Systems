"""PostgreSQL loading and query implementations through Tortoise ORM."""

from __future__ import annotations

import asyncio
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from time import perf_counter

import pandas as pd
from tortoise import Tortoise
from tortoise.functions import Count

from dss_project.config import Settings
from dss_project.models import Event, Station, Trip, User


def load_postgres(settings: Settings, data_dir: Path) -> None:
    """Replace PostgreSQL data with generated CSV contents using Tortoise ORM.

    Parameters:
        settings (Settings): Database connection settings.
        data_dir (Path): Directory containing generated CSV files.

    Returns:
        None: Data is written into PostgreSQL.
    """
    asyncio.run(_load_postgres(settings, data_dir))


async def load_postgres_async(settings: Settings, data_dir: Path) -> None:
    """Async version of load_postgres for notebooks and async applications.

    Parameters:
        settings (Settings): Database connection settings.
        data_dir (Path): Directory containing generated CSV files.

    Returns:
        None: Data is written into PostgreSQL.
    """
    await _load_postgres(settings, data_dir)


def run_postgres_queries(settings: Settings) -> dict[str, dict[str, object]]:
    """Execute the four required relational queries through Tortoise ORM."""
    return asyncio.run(_run_postgres_queries(settings))


async def run_postgres_queries_async(settings: Settings) -> dict[str, dict[str, object]]:
    """Async version of run_postgres_queries for notebooks and async applications."""
    return await _run_postgres_queries(settings)


async def _load_postgres(settings: Settings, data_dir: Path) -> None:
    await _init_tortoise(settings)
    try:
        await Event.all().delete()
        await Trip.all().delete()
        await Station.all().delete()
        await User.all().delete()

        users = pd.read_csv(data_dir / "users.csv")
        stations = pd.read_csv(data_dir / "stations.csv")
        trips = pd.read_csv(data_dir / "trips.csv")
        events = pd.read_csv(data_dir / "events.csv")

        await User.bulk_create([_user_from_row(row) for row in users.to_dict("records")], batch_size=1000)
        await Station.bulk_create(
            [_station_from_row(row) for row in stations.to_dict("records")],
            batch_size=1000,
        )
        await Trip.bulk_create([_trip_from_row(row) for row in trips.to_dict("records")], batch_size=1000)
        if not events.empty:
            await Event.bulk_create(
                [_event_from_row(row) for row in events.to_dict("records")],
                batch_size=1000,
            )
    finally:
        await Tortoise.close_connections()


async def _run_postgres_queries(settings: Settings) -> dict[str, dict[str, object]]:
    await _init_tortoise(settings)
    try:
        return {
            "q1_trips_with_user_and_stations": await _timed(_query_1),
            "q2_user_trip_stats": await _timed(_query_2),
            "q3_station_trip_stats": await _timed(_query_3),
            "q4_trips_with_error": await _timed(_query_4),
        }
    finally:
        await Tortoise.close_connections()


async def _init_tortoise(settings: Settings) -> None:
    await Tortoise.init(
        db_url=(
            f"postgres://{settings.postgres_user}:{settings.postgres_password}"
            f"@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_db}"
        ),
        modules={"models": ["dss_project.models"]},
        use_tz=False,
    )
    await Tortoise.generate_schemas(safe=True)


async def _query_1() -> list[dict[str, object]]:
    trips = (
        await Trip.all()
        .select_related("user", "start_station", "end_station")
        .order_by("trip_id")
        .limit(20)
    )
    return [
        {
            "trip_id": trip.trip_id,
            "user_id": trip.user.user_id,
            "name": trip.user.name,
            "surname": trip.user.surname,
            "start_station": trip.start_station.name,
            "end_station": trip.end_station.name,
        }
        for trip in trips
    ]


async def _query_2() -> list[dict[str, object]]:
    users = await User.all().prefetch_related("trips").order_by("user_id").limit(20)
    rows = []
    for user in users:
        trips = list(user.trips)
        durations = [
            (trip.end_time - trip.start_time).total_seconds() / 60
            for trip in trips
        ]
        rows.append(
            {
                "user_id": user.user_id,
                "name": user.name,
                "surname": user.surname,
                "trips_count": len(trips),
                "avg_duration_minutes": round(sum(durations) / len(durations), 2)
                if durations
                else None,
            }
        )
    return rows


async def _query_3() -> list[dict[str, object]]:
    starts = await Trip.all().group_by("start_station_id").annotate(
        starts_count=Count("trip_id")
    ).values("start_station_id", "starts_count")
    ends = await Trip.all().group_by("end_station_id").annotate(
        ends_count=Count("trip_id")
    ).values("end_station_id", "ends_count")

    starts_by_station = {row["start_station_id"]: row["starts_count"] for row in starts}
    ends_by_station = {row["end_station_id"]: row["ends_count"] for row in ends}
    stations = await Station.all().order_by("station_id").limit(20)
    return [
        {
            "station_id": station.station_id,
            "name": station.name,
            "starts_count": starts_by_station.get(station.station_id, 0),
            "ends_count": ends_by_station.get(station.station_id, 0),
        }
        for station in stations
    ]


async def _query_4() -> list[dict[str, object]]:
    trips = (
        await Trip.filter(events__event_type="ERROR")
        .select_related("user")
        .distinct()
        .order_by("trip_id")
        .limit(20)
    )
    return [
        {
            "trip_id": trip.trip_id,
            "user_id": trip.user.user_id,
            "start_time": trip.start_time,
            "end_time": trip.end_time,
        }
        for trip in trips
    ]


async def _timed(query_func) -> dict[str, object]:
    started_at = perf_counter()
    rows = await query_func()
    elapsed_ms = (perf_counter() - started_at) * 1000
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": rows}


def _user_from_row(row: dict[str, object]) -> User:
    return User(
        user_id=int(row["user_id"]),
        name=str(row["name"]),
        surname=str(row["surname"]),
        birthdate=date.fromisoformat(str(row["birthdate"])),
        country=str(row["country"]),
    )


def _station_from_row(row: dict[str, object]) -> Station:
    return Station(
        station_id=int(row["station_id"]),
        name=str(row["name"]),
        city=str(row["city"]),
        capacity=int(row["capacity"]),
    )


def _trip_from_row(row: dict[str, object]) -> Trip:
    return Trip(
        trip_id=int(row["trip_id"]),
        user_id=int(row["user_id"]),
        start_station_id=int(row["start_station_id"]),
        end_station_id=int(row["end_station_id"]),
        start_time=datetime.fromisoformat(str(row["start_time"])),
        end_time=datetime.fromisoformat(str(row["end_time"])),
        total_cost=Decimal(str(row["total_cost"])),
    )


def _event_from_row(row: dict[str, object]) -> Event:
    return Event(
        event_id=int(row["event_id"]),
        trip_id=int(row["trip_id"]),
        event_time=datetime.fromisoformat(str(row["event_time"])),
        event_type=str(row["event_type"]),
        event_value=json.loads(str(row["event_value"])),
    )
