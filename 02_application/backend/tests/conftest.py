"""Pytest configuration and fixtures for backend tests."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app, get_db
from app.database import Base
from app.models import (
    CellTowerModel,
    KPIMetricsModel,
    AlertModel,
    SelfHealingActionModel,
    SLAConfigModel,
    SLABreachModel,
)


# Create in-memory SQLite database for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database session for each test."""
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session):
    """Create a test client with database override."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_tower(db_session):
    """Create a sample tower for testing."""
    tower = CellTowerModel(
        id=1,
        tower_id="TWR-TEST-001",
        status="healthy",
        latitude=40.7128,
        longitude=-74.0060,
        geographic_region="USA",
        provider="TestProvider",
        region="Northeast",
        city="New York",
        country="USA",
    )
    db_session.add(tower)
    db_session.commit()
    return tower


@pytest.fixture
def sample_alert(db_session, sample_tower):
    """Create a sample alert for testing."""
    alert = AlertModel(
        id=1,
        alert_id="ALT-TEST-001",
        tower_id=sample_tower.tower_id,
        type="HIGH_LATENCY",
        severity="WARNING",
        status="ACTIVE",
        description="Test alert",
    )
    db_session.add(alert)
    db_session.commit()
    return alert


@pytest.fixture
def sample_action(db_session, sample_tower, sample_alert):
    """Create a sample action for testing."""
    from datetime import datetime
    action = SelfHealingActionModel(
        id=1,
        action_id="ACT-TEST-001",
        tower_id=sample_tower.tower_id,
        alert_id=sample_alert.alert_id,
        action_type="PARAMETER_OPTIMIZATION",
        status="COMPLETED",
        description="Test action",
        start_time=datetime.now(),
        effectiveness_score=0.85,
    )
    db_session.add(action)
    db_session.commit()
    return action


@pytest.fixture
def sample_kpi(db_session, sample_tower):
    """Create a sample KPI metric for testing."""
    from datetime import datetime
    kpi = KPIMetricsModel(
        id=1,
        metric_id="KPI-TEST-001",
        tower_id=sample_tower.tower_id,
        timestamp=datetime.now(),
        call_setup_success_rate=98.5,
        call_drop_rate=1.5,
        avg_latency=25.0,
        throughput_mbps=150.0,
    )
    db_session.add(kpi)
    db_session.commit()
    return kpi


@pytest.fixture
def sample_sla_config(db_session):
    """Create a sample SLA config for testing."""
    config = SLAConfigModel(
        id=1,
        uptime_target_percent=99.9,
        max_latency_ms=50.0,
        min_throughput_mbps=100.0,
        cost_per_outage_minute=1000.0,
        revenue_per_user_per_hour=0.50,
    )
    db_session.add(config)
    db_session.commit()
    return config
