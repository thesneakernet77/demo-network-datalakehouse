"""Database connection and session management"""
from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from .config import settings

# Create PostgreSQL engine
engine = create_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,  # Verify connections are alive before using
)

# Create session factory
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

# Base class for models
Base = declarative_base()


# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Initialize database
def init_db():
    """Initialize database with table creation, migrations, and validation"""
    Base.metadata.create_all(bind=engine)
    # Run migrations for new columns
    _run_migrations()
    # Validate database is ready
    _validate_db_connection()


def _validate_db_connection():
    """Test database connection before proceeding"""
    from sqlalchemy import text
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("✅ Database connection validated")
    except Exception as e:
        print(f"❌ Database validation failed: {e}")
        raise


def _run_migrations():
    """Run database migrations to add new columns to existing tables"""
    from sqlalchemy import text

    migrations = [
        # System Settings - Slack integration columns
        ("system_settings", "slack_enabled", "ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS slack_enabled BOOLEAN DEFAULT FALSE"),
        ("system_settings", "slack_webhook_url", "ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS slack_webhook_url VARCHAR"),
        ("system_settings", "slack_channel", "ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS slack_channel VARCHAR DEFAULT '#network-alerts'"),
        ("system_settings", "slack_notify_alerts", "ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS slack_notify_alerts BOOLEAN DEFAULT TRUE"),
        ("system_settings", "slack_notify_actions", "ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS slack_notify_actions BOOLEAN DEFAULT TRUE"),
        ("system_settings", "slack_notify_critical_only", "ALTER TABLE system_settings ADD COLUMN IF NOT EXISTS slack_notify_critical_only BOOLEAN DEFAULT FALSE"),
    ]

    with engine.connect() as conn:
        for table, column, sql in migrations:
            try:
                # Check if column exists first - use parameterized query to prevent SQL injection
                check_query = text("SELECT column_name FROM information_schema.columns WHERE table_name = :table_name AND column_name = :column_name")
                result = conn.execute(check_query, {"table_name": table, "column_name": column})
                if result.fetchone() is None:
                    # Column doesn't exist, add it
                    conn.execute(text(sql))
                    conn.commit()
                    print(f"✅ Added column {column} to {table}")
            except Exception as e:
                # Fallback: try without IF NOT EXISTS for broader compatibility
                try:
                    check_query = text("SELECT column_name FROM information_schema.columns WHERE table_name = :table_name AND column_name = :column_name")
                    result = conn.execute(check_query, {"table_name": table, "column_name": column})
                    if result.fetchone() is None:
                        simple_sql = sql.replace(" IF NOT EXISTS", "")
                        conn.execute(text(simple_sql))
                        conn.commit()
                        print(f"✅ Added column {column} to {table}")
                except Exception as e2:
                    # Column might already exist - log for visibility
                    print(f"⚠️ Migration note for {table}.{column}: {e2}")
