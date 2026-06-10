"""Tortoise ORM models for the relational PostgreSQL schema."""

from tortoise import fields
from tortoise.models import Model


class User(Model):
    """Registered user of the city mobility platform."""

    user_id = fields.IntField(primary_key=True)
    name = fields.CharField(max_length=100)
    surname = fields.CharField(max_length=100)
    birthdate = fields.DateField()
    country = fields.CharField(max_length=100)

    trips: fields.ReverseRelation["Trip"]

    class Meta:
        table = "users"


class Station(Model):
    """Vehicle pickup and drop-off station."""

    station_id = fields.IntField(primary_key=True)
    name = fields.CharField(max_length=160)
    city = fields.CharField(max_length=100)
    capacity = fields.IntField()

    started_trips: fields.ReverseRelation["Trip"]
    ended_trips: fields.ReverseRelation["Trip"]

    class Meta:
        table = "stations"


class Trip(Model):
    """Complete trip performed by a registered user."""

    trip_id = fields.IntField(primary_key=True)
    user: fields.ForeignKeyRelation[User] = fields.ForeignKeyField(
        "models.User",
        related_name="trips",
    )
    start_station: fields.ForeignKeyRelation[Station] = fields.ForeignKeyField(
        "models.Station",
        related_name="started_trips",
    )
    end_station: fields.ForeignKeyRelation[Station] = fields.ForeignKeyField(
        "models.Station",
        related_name="ended_trips",
    )
    start_time = fields.DatetimeField()
    end_time = fields.DatetimeField()
    total_cost = fields.DecimalField(max_digits=8, decimal_places=2)

    events: fields.ReverseRelation["Event"]

    class Meta:
        table = "trips"


class Event(Model):
    """Event generated during a trip."""

    event_id = fields.IntField(primary_key=True)
    trip: fields.ForeignKeyRelation[Trip] = fields.ForeignKeyField(
        "models.Trip",
        related_name="events",
        on_delete=fields.CASCADE,
    )
    event_time = fields.DatetimeField()
    event_type = fields.CharField(max_length=20)
    event_value = fields.JSONField()

    class Meta:
        table = "events"

