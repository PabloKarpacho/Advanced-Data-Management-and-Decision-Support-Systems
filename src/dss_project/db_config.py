"""Tortoise ORM configuration used by Aerich migrations."""

from os import getenv

from dotenv import load_dotenv


load_dotenv()


def _postgres_url() -> str:
    """Build a PostgreSQL connection URL from environment variables."""
    host = getenv("POSTGRES_HOST", "localhost")
    port = getenv("POSTGRES_PORT", "5432")
    database = getenv("POSTGRES_DB", "mobility")
    user = getenv("POSTGRES_USER", "mobility")
    password = getenv("POSTGRES_PASSWORD", "mobility")
    return f"postgres://{user}:{password}@{host}:{port}/{database}"


TORTOISE_ORM = {
    "connections": {"default": _postgres_url()},
    "apps": {
        "models": {
            "models": ["dss_project.models", "aerich.models"],
            "default_connection": "default",
        },
    },
    "use_tz": False,
}

