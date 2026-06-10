"""Configuration helpers for database connections."""

from dataclasses import dataclass
from os import getenv

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    postgres_host: str
    postgres_port: int
    postgres_db: str
    postgres_user: str
    postgres_password: str
    mongo_uri: str
    mongo_db: str
    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str


def get_settings() -> Settings:
    """Return database connection settings from environment variables."""
    return Settings(
        postgres_host=getenv("POSTGRES_HOST", "localhost"),
        postgres_port=int(getenv("POSTGRES_PORT", "5432")),
        postgres_db=getenv("POSTGRES_DB", "mobility"),
        postgres_user=getenv("POSTGRES_USER", "mobility"),
        postgres_password=getenv("POSTGRES_PASSWORD", "mobility"),
        mongo_uri=getenv(
            "MONGO_URI",
            "mongodb://mobility:mobility@localhost:27017/mobility?authSource=admin",
        ),
        mongo_db=getenv("MONGO_DB", "mobility"),
        neo4j_uri=getenv("NEO4J_URI", "bolt://localhost:7687"),
        neo4j_user=getenv("NEO4J_USER", "neo4j"),
        neo4j_password=getenv("NEO4J_PASSWORD", "mobility-password"),
    )

