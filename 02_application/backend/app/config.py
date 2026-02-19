"""Configuration for backend data generator"""
import os
from pydantic_settings import BaseSettings

# Get project root directory (parent of backend folder)
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _build_database_url() -> str:
    """Build DATABASE_URL from environment variables set via .project-metadata.yaml."""
    # Use DATABASE_URL directly if provided
    db_url = os.environ.get("DATABASE_URL")
    if db_url:
        return db_url
    # Otherwise build from individual env vars (also set in .project-metadata.yaml)
    user = os.environ.get("DB_USER", "telco_user")
    password = os.environ.get("DB_PASSWORD", "telco_secure_pass_2024")
    host = os.environ.get("DB_HOST", "localhost")
    port = os.environ.get("DB_PORT", "5432")
    name = os.environ.get("DB_NAME", "telco_network")
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


class Settings(BaseSettings):
    # API Configuration
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Network Data Lakehouse - Data Generator"

    # Database Configuration
    # PostgreSQL for reliable MVCC and proper UPDATE handling
    DATABASE_URL: str = _build_database_url()

    # Data Generation Configuration
    TOTAL_TOWERS: int = 2000
    KPI_GENERATION_INTERVAL_SECONDS: int = 5
    ALERT_CHECK_INTERVAL_SECONDS: int = 10
    HEALING_ACTION_INTERVAL_SECONDS: int = 15

    # Pagination
    DEFAULT_PAGE_SIZE: int = 100
    MAX_PAGE_SIZE: int = 1000

    # CORS – regex applied via allow_origin_regex in main.py
    # Matches localhost, *.cloudera.site, and *.previewhub.dev for development
    CORS_ORIGIN_REGEX: str = os.environ.get(
        "CORS_ORIGIN_REGEX",
        r"https?://(localhost(:\d+)?|.*\.cloudera\.site|.*\.previewhub\.dev|127\.0\.0\.1(:\d+)?)"
    )

    # Neo4j Graph Database Configuration
    NEO4J_URI: str = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    NEO4J_USER: str = os.environ.get("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: str = os.environ.get("NEO4J_PASSWORD", "noc_graph_2024")
    NEO4J_DATABASE: str = os.environ.get("NEO4J_DATABASE", "neo4j")
    GRAPH_RAG_ENABLED: bool = os.environ.get("GRAPH_RAG_ENABLED", "true").lower() == "true"
    EMBEDDING_DIMENSIONS: int = int(os.environ.get("EMBEDDING_DIMENSIONS", "384"))
    GRAPH_SYNC_ON_STARTUP: bool = os.environ.get("GRAPH_SYNC_ON_STARTUP", "true").lower() == "true"

    class Config:
        case_sensitive = True


settings = Settings()
