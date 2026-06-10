"""Neo4j graph schema loading and query implementations."""

from __future__ import annotations

from pathlib import Path
from time import perf_counter

import pandas as pd
from neo4j import GraphDatabase

from dss_project.config import Settings


def load_neo4j(settings: Settings, data_dir: Path) -> None:
    """Replace Neo4j graph data with generated CSV contents.

    Parameters:
        settings (Settings): Database connection settings.
        data_dir (Path): Directory containing generated CSV files.

    Returns:
        None: Nodes and relationships are written into Neo4j.
    """
    driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))
    users = pd.read_csv(data_dir / "users.csv")
    stations = pd.read_csv(data_dir / "stations.csv")
    trips = pd.read_csv(data_dir / "trips.csv")

    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
        session.run("CREATE CONSTRAINT user_id IF NOT EXISTS FOR (u:USER) REQUIRE u.user_id IS UNIQUE")
        session.run("CREATE CONSTRAINT trip_id IF NOT EXISTS FOR (t:TRIP) REQUIRE t.trip_id IS UNIQUE")
        session.run(
            "CREATE CONSTRAINT station_id IF NOT EXISTS FOR (s:STATION) REQUIRE s.station_id IS UNIQUE"
        )
        _batched(session, users.to_dict("records"), _create_users_query())
        _batched(session, stations.to_dict("records"), _create_stations_query())
        _batched(session, trips.to_dict("records"), _create_trips_query())
    driver.close()


def run_neo4j_queries(settings: Settings, user_id: int = 1) -> dict[str, dict[str, object]]:
    """Execute the required Neo4j graph queries and measure elapsed time."""
    driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))
    queries = {
        "reachable_stations_for_user": (
            """
            MATCH (:USER {user_id: $user_id})-[:PERFORMED]->(:TRIP)-[:STARTS_AT|ENDS_AT]->(s:STATION)
            RETURN DISTINCT s.station_id AS station_id, s.name AS name, s.city AS city
            ORDER BY station_id
            LIMIT 20
            """,
            {"user_id": user_id},
        ),
        "top_3_important_stations_by_degree": (
            """
            MATCH (t:TRIP)-[:STARTS_AT|ENDS_AT]->(s:STATION)
            WITH s, COUNT(t) AS trips_count
            RETURN s.station_id AS station_id, s.name AS name, trips_count
            ORDER BY trips_count DESC, station_id ASC
            LIMIT 3
            """,
            {},
        ),
    }
    try:
        with driver.session() as session:
            return {name: _timed_cypher(session, cypher, params) for name, (cypher, params) in queries.items()}
    finally:
        driver.close()


def _batched(session, rows: list[dict], query: str, batch_size: int = 1000) -> None:
    for start in range(0, len(rows), batch_size):
        session.run(query, rows=rows[start : start + batch_size])


def _create_users_query() -> str:
    return """
    UNWIND $rows AS row
    CREATE (:USER {
        user_id: row.user_id,
        name: row.name,
        surname: row.surname,
        birthdate: row.birthdate,
        country: row.country
    })
    """


def _create_stations_query() -> str:
    return """
    UNWIND $rows AS row
    CREATE (:STATION {
        station_id: row.station_id,
        name: row.name,
        city: row.city,
        capacity: row.capacity
    })
    """


def _create_trips_query() -> str:
    return """
    UNWIND $rows AS row
    MATCH (u:USER {user_id: row.user_id})
    MATCH (ss:STATION {station_id: row.start_station_id})
    MATCH (es:STATION {station_id: row.end_station_id})
    CREATE (t:TRIP {
        trip_id: row.trip_id,
        start_time: row.start_time,
        end_time: row.end_time,
        total_cost: row.total_cost
    })
    CREATE (u)-[:PERFORMED]->(t)
    CREATE (t)-[:STARTS_AT]->(ss)
    CREATE (t)-[:ENDS_AT]->(es)
    """


def _timed_cypher(session, cypher: str, params: dict[str, object]) -> dict[str, object]:
    started_at = perf_counter()
    rows = [record.data() for record in session.run(cypher, **params)]
    elapsed_ms = (perf_counter() - started_at) * 1000
    return {"elapsed_ms": round(elapsed_ms, 2), "rows": rows}
