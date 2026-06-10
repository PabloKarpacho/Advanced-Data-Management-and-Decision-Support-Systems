"""Schema evolution helpers for the BATTERY event payload change."""

from __future__ import annotations

from pymongo import MongoClient

from dss_project.config import Settings


def apply_mongo_battery_level_evolution(settings: Settings) -> dict[str, int]:
    """Backfill BATTERY events and enable MongoDB collection validation.

    Parameters:
        settings (Settings): Database connection settings.

    Returns:
        dict[str, int]: Number of matched and modified trip documents.
    """
    client = MongoClient(settings.mongo_uri)
    db = client[settings.mongo_db]
    trips = db.trips
    update_result = trips.update_many(
        {
            "events": {
                "$elemMatch": {
                    "event_type": "BATTERY",
                    "event_value.battery_level": {"$exists": False},
                }
            }
        },
        {"$set": {"events.$[event].event_value.battery_level": 100}},
        array_filters=[
            {
                "event.event_type": "BATTERY",
                "event.event_value.battery_level": {"$exists": False},
            }
        ],
    )
    db.command(
        {
            "collMod": "trips",
            "validator": _battery_level_validator(),
            "validationLevel": "moderate",
            "validationAction": "error",
        }
    )
    client.close()
    return {"matched": update_result.matched_count, "modified": update_result.modified_count}


def _battery_level_validator() -> dict[str, object]:
    return {
        "$and": [
            {
                "$jsonSchema": {
                    "bsonType": "object",
                    "required": ["trip_id", "user", "start_station", "end_station", "events"],
                    "properties": {
                        "events": {
                            "bsonType": "array",
                            "items": {
                                "bsonType": "object",
                                "required": ["event_type", "event_value"],
                            },
                        }
                    },
                }
            },
            {
                "$expr": {
                    "$eq": [
                        {
                            "$size": {
                                "$filter": {
                                    "input": "$events",
                                    "as": "event",
                                    "cond": {
                                        "$and": [
                                            {"$eq": ["$$event.event_type", "BATTERY"]},
                                            {
                                                "$not": [
                                                    {
                                                        "$and": [
                                                            {
                                                                "$isNumber": "$$event.event_value.battery_level"
                                                            },
                                                            {
                                                                "$gte": [
                                                                    "$$event.event_value.battery_level",
                                                                    0,
                                                                ]
                                                            },
                                                            {
                                                                "$lte": [
                                                                    "$$event.event_value.battery_level",
                                                                    100,
                                                                ]
                                                            },
                                                        ]
                                                    }
                                                ]
                                            },
                                        ]
                                    },
                                }
                            }
                        },
                        0,
                    ]
                }
            },
        ]
    }

