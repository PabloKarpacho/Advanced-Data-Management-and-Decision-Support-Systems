from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE events
        ADD CONSTRAINT chk_battery_event_has_level
        CHECK (
            event_type <> 'BATTERY'
            OR CASE
                WHEN event_value ? 'battery_level'
                     AND jsonb_typeof(event_value->'battery_level') = 'number'
                     AND (event_value->>'battery_level') ~ '^[0-9]+$'
                THEN (event_value->>'battery_level')::int BETWEEN 0 AND 100
                ELSE FALSE
            END
        );
    """


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        ALTER TABLE events
        DROP CONSTRAINT IF EXISTS chk_battery_event_has_level;
    """


MODELS_STATE = {}

