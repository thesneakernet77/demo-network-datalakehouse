"""Main FastAPI application"""
import os
import uuid
import logging
from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from .config import settings

# Rate limiting configuration
limiter = Limiter(key_func=get_remote_address)

# Configure logging
logger = logging.getLogger(__name__)

# Helper function for safe error responses
def safe_error_response(e: Exception, context: str = "operation") -> str:
    """Log the full error but return a sanitized message to the client"""
    logger.error(f"{context} failed: {str(e)}", exc_info=True)
    return f"An error occurred during {context}. Please try again."

# Startup state tracking
startup_complete = False
from .database import get_db, init_db, SessionLocal
from .models import (
    CellTowerModel, KPIMetricsModel, AlertModel, SelfHealingActionModel,
    LLMConfigModel, SystemSettingsModel, ClouderaServicesModel, AAUModel, HVACUnitModel,
    SLAConfigModel, SLABreachModel, FinancialImpactModel, FinancialSummaryModel,
    SimulationScenarioModel, SimulationResultModel, DataCenterModel
)
from .schemas import (
    CellTower, CellTowerCreate, CellTowerListResponse,
    KPIMetrics, KPIMetricsCreate, KPIMetricsListResponse,
    Alert, AlertCreate, AlertListResponse,
    SelfHealingAction, SelfHealingActionCreate, ActionListResponse,
    GenerateTowersRequest, GenerateKPIsRequest, GenerateAlertsRequest, GenerateActionsRequest,
    LLMConfig, LLMConfigCreate, LLMConfigUpdate,
    SystemSettings, SystemSettingsCreate,
    ClouderaServices, ClouderaServicesCreate, ClouderaServicesUpdate, ClouderaServiceStatus,
    # SLA schemas
    SLAConfig, SLAConfigCreate, SLAConfigUpdate, SLABreach, SLABreachListResponse, SLAStatusResponse,
    # Financial schemas
    FinancialImpact, FinancialImpactListResponse, FinancialSummary,
    # Digital Twin schemas
    SimulationScenario, SimulationScenarioCreate, SimulationScenarioListResponse,
    SimulationResult, SimulationResultListResponse, RunSimulationRequest, SimulationComparisonResponse,
    # Executive Dashboard schemas
    ExecutiveSummaryResponse, ExecutiveKPIResponse,
    # Historical Analytics schemas
    KPITrendPoint, PeriodComparisonMetric, ExecutiveInsight,
    # Simulation Historical Context schemas
    HistoricalBaselines, SimilarHistoricalIncident, SimulationHistoricalContext,
)
from .historical_analytics import (
    get_kpi_trends,
    get_historical_kpi_averages,
    calculate_period_comparison,
    get_historical_revenue_loss,
    get_incident_statistics,
    get_historical_baselines,
    get_historical_alert_patterns,
    get_similar_historical_incidents,
    get_appropriate_kpi_model,
)
from .llm_insights import (
    generate_rule_based_executive_insights,
)
from .performance import (
    cache_response,
    run_queries_parallel,
    consolidate_count_query,
    response_cache,
)
from .generator import (
    generate_all_cell_towers,
    generate_kpi_metrics,
    generate_alert,
    generate_self_healing_action,
)

# Create FastAPI app
app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="Backend data generator for Network Data Lakehouse - NiFi Integration",
)

# Attach rate limiter to app
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS middleware
# In CML environments the reverse proxy already injects Access-Control-Allow-Origin
# headers (reflecting the requesting *.cloudera.site origin).  Adding our own on top
# creates a duplicate-value header that browsers reject, so we skip the middleware.
# Outside CML we use allow_origin_regex so that any *.cloudera.site subdomain plus
# localhost (for development) is accepted.
# To force-enable the middleware in CML (e.g. proxy doesn't inject CORS), set
# FORCE_CORS_MIDDLEWARE=1.
_is_cml = bool(os.getenv('CDSW_PROJECT') or os.getenv('CDSW_APP_PORT') or os.getenv('CDSW_READONLY_PORT'))
if not _is_cml or os.getenv('FORCE_CORS_MIDDLEWARE'):
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[],
        allow_origin_regex=settings.CORS_ORIGIN_REGEX,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def _auto_enable_llm_config(db: Session) -> bool:
    """
    Auto-enable LLM configuration if valid credentials exist in the database.
    This allows the backend to use LLM features as soon as config is saved,
    without requiring the UI to explicitly enable it.

    Returns True if LLM was auto-enabled.
    """
    from sqlalchemy import select

    # Check if config exists
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        print("ℹ️ No LLM configuration found - configure via API or UI")
        return False

    # Already enabled - nothing to do
    if config.enabled:
        print(f"🧠 LLM already enabled: provider={config.provider}")
        return True

    # Check if config has valid credentials
    provider = config.provider
    has_api_key = bool(config.api_key)
    has_jwt_token = bool(config.jwt_token)
    has_endpoint = bool(config.endpoint_url)

    # Validate credentials based on provider
    can_enable = False
    if provider in ["openai", "anthropic"]:
        can_enable = has_api_key
    elif provider in ["cloudera", "custom"]:
        can_enable = (has_api_key or has_jwt_token) and has_endpoint
    else:
        # Unknown provider - check if any auth method is available
        can_enable = has_api_key or has_jwt_token

    if can_enable:
        try:
            config.enabled = True
            db.commit()
            print(f"🧠 LLM auto-enabled at startup: provider={provider}")
            return True
        except Exception as e:
            print(f"⚠️ Failed to auto-enable LLM: {e}")
            db.rollback()
            return False
    else:
        print(f"ℹ️ LLM config exists but missing credentials (provider={provider}) - configure via API")
        return False


@app.on_event("startup")
async def startup_event():
    """Initialize database and start background tasks on startup"""
    global startup_complete
    try:
        init_db()
        print(f"✅ {settings.PROJECT_NAME} started successfully")
        print(f"📊 Database: {settings.DATABASE_URL}")
        print(f"🌐 API docs: http://localhost:8000/docs")

        # Auto-seed datacenters if the table is empty
        db = SessionLocal()
        try:
            dc_count = db.query(DataCenterModel).count()
            if dc_count == 0:
                print("📦 No datacenters found - auto-seeding datacenter data...")
                try:
                    from seed_datacenters import seed_datacenters_with_session
                    seed_datacenters_with_session(db)
                    print("✅ Datacenter auto-seeding complete")
                except Exception as e:
                    db.rollback()
                    print(f"⚠️ Failed to auto-seed datacenters: {e}")
            else:
                print(f"📦 Found {dc_count} existing datacenters")
        finally:
            db.close()

        # Auto-enable LLM if valid credentials exist in database
        db = SessionLocal()
        try:
            _auto_enable_llm_config(db)
        finally:
            db.close()

        # Initialize Graph RAG (Neo4j) if enabled
        try:
            from .graph_service import graph_service
            if graph_service.init():
                print("🔗 Neo4j knowledge graph connected")
                if settings.GRAPH_SYNC_ON_STARTUP:
                    from .graph_sync import graph_sync_pipeline
                    import asyncio
                    # Run sync in background to not block startup
                    asyncio.create_task(_run_graph_sync_background())
            else:
                print("ℹ️ Knowledge graph not available (Neo4j disabled or not reachable)")
        except Exception as e:
            print(f"ℹ️ Knowledge graph initialization skipped: {e}")

        # Start background data generation (historical data now generates in background)
        from .background_tasks import background_generator
        await background_generator.start()

        # Start data retention service (rollup + cleanup)
        from .data_retention import data_retention_service
        await data_retention_service.start()
        print("🗄️ Data retention service started (tiered rollup + cleanup)")

    except Exception as e:
        print(f"❌ Startup error (non-fatal): {e}")
        import traceback
        traceback.print_exc()

    # Always mark startup as complete so the server accepts connections
    # even if some initialization steps failed
    startup_complete = True
    print("🚀 Backend ready to accept connections")


async def _run_graph_sync_background():
    """Run initial graph sync in background after a small delay."""
    import asyncio
    await asyncio.sleep(5)  # Wait for data to be ready
    try:
        from .graph_sync import graph_sync_pipeline
        stats = graph_sync_pipeline.run_full_sync()
        print(f"🔗 Graph sync complete: {stats.get('status', 'unknown')}")
    except Exception as e:
        print(f"⚠️ Background graph sync failed (non-fatal): {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Stop background tasks and cleanup resources on shutdown"""
    from .background_tasks import background_generator
    from .data_retention import data_retention_service
    from .performance import shutdown_executor
    await background_generator.stop()
    await data_retention_service.stop()
    shutdown_executor()  # Cleanup thread pool
    # Close graph connection
    try:
        from .graph_service import graph_service
        graph_service.close()
    except Exception:
        pass
    # Close embedding service HTTP client
    try:
        from .embedding_service import embedding_service
        await embedding_service.close()
    except Exception:
        pass
    print("👋 Server shutdown complete")


# Include Agent Studio router
from .agent_studio.router import router as agent_studio_router
app.include_router(agent_studio_router)

# Include Graph RAG router
from .graph_router import router as graph_router
app.include_router(graph_router)

# Include Agent Sessions router
from .routers.agent_sessions import router as agent_sessions_router
app.include_router(agent_sessions_router)


@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "name": settings.PROJECT_NAME,
        "version": "1.0.0",
        "status": "running",
        "docs_url": "/docs",
        "endpoints": {
            "cell_towers": "/api/v1/towers",
            "kpi_metrics": "/api/v1/kpis",
            "alerts": "/api/v1/alerts",
            "actions": "/api/v1/actions",
            "generate_towers": "/api/v1/generate/towers",
            "generate_kpis": "/api/v1/generate/kpis",
            "generate_alerts": "/api/v1/generate/alerts",
            "generate_actions": "/api/v1/generate/actions",
            "agent_studio": "/api/v1/agent-studio",
            "graph_rag": "/api/v1/graph",
            "agent_sessions": "/api/v1/agent-sessions",
        },
    }


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring"""
    from .background_tasks import background_generator

    # Check if data is ready (towers generated, historical KPIs loaded)
    data_ready = background_generator.data_ready if hasattr(background_generator, 'data_ready') else True

    return {
        "status": "healthy" if startup_complete and data_ready else "starting",
        "ready": startup_complete and data_ready,
        "startup_complete": startup_complete,
        "data_ready": data_ready,
        "timestamp": datetime.now().isoformat()
    }


# ===== SYSTEM CONTROL ENDPOINTS =====

# Global LLM pause state (separate from data generation pause)
llm_paused = False


@app.get(f"{settings.API_V1_STR}/system/status")
async def get_system_status():
    """Get overall system status including data generation and LLM states"""
    from .background_tasks import background_generator

    return {
        "data_generation": {
            "running": background_generator.running,
            "paused": background_generator.is_paused(),
            "stats": background_generator.get_stats()
        },
        "llm": {
            "paused": llm_paused
        },
        "timestamp": datetime.now().isoformat()
    }


@app.post(f"{settings.API_V1_STR}/system/pause")
async def pause_system(
    data_generation: bool = Query(True, description="Pause data generation"),
    llm: bool = Query(True, description="Pause LLM queries")
):
    """Pause data generation and/or LLM queries to reduce system load"""
    global llm_paused
    from .background_tasks import background_generator

    results = {}

    if data_generation:
        background_generator.pause()
        results["data_generation"] = "paused"

    if llm:
        llm_paused = True
        results["llm"] = "paused"

    print(f"⏸️ System paused: {results}")
    return {
        "status": "paused",
        "paused": results,
        "timestamp": datetime.now().isoformat()
    }


@app.post(f"{settings.API_V1_STR}/system/resume")
async def resume_system(
    data_generation: bool = Query(True, description="Resume data generation"),
    llm: bool = Query(True, description="Resume LLM queries")
):
    """Resume data generation and/or LLM queries"""
    global llm_paused
    from .background_tasks import background_generator

    results = {}

    if data_generation:
        background_generator.resume()
        results["data_generation"] = "resumed"

    if llm:
        llm_paused = False
        results["llm"] = "resumed"

    print(f"▶️ System resumed: {results}")
    return {
        "status": "resumed",
        "resumed": results,
        "timestamp": datetime.now().isoformat()
    }


@app.get(f"{settings.API_V1_STR}/system/llm-paused")
async def is_llm_paused():
    """Check if LLM queries are paused (used by frontend to skip LLM calls)"""
    return {"paused": llm_paused}


# ===== CELL TOWERS ENDPOINTS =====

@app.post(f"{settings.API_V1_STR}/generate/towers", response_model=dict)
def generate_towers(
    request: GenerateTowersRequest,
    regenerate: bool = Query(False, description="Clear existing towers before generating new ones"),
    db: Session = Depends(get_db),
):
    """Generate and store cell towers (NiFi can trigger this to populate data)"""
    try:
        import time
        start_time = time.time()

        # If regenerate is True, clear existing towers first
        if regenerate:
            print(f"🗑️ Clearing existing towers...")
            db.execute(CellTowerModel.__table__.delete())
            db.commit()
            print(f"   Existing towers cleared")

        # Generate towers
        print(f"🚀 Generating cell towers...")
        towers_data = generate_all_cell_towers()

        # If specific region requested, filter
        if request.region:
            towers_data = [t for t in towers_data if t["region"] == request.region][:request.count]
        else:
            towers_data = towers_data[:request.count]

        print(f"   Generated {len(towers_data)} towers, inserting into database...")

        # Assign IDs manually for bulk insert performance
        for idx, tower in enumerate(towers_data, start=1):
            tower['id'] = idx

        # Use bulk insert for better performance
        db.execute(
            CellTowerModel.__table__.insert(),
            towers_data
        )
        db.commit()

        elapsed = time.time() - start_time
        print(f"✅ Inserted {len(towers_data)} towers in {elapsed:.2f}s")

        return {
            "status": "success",
            "message": f"Generated {len(towers_data)} cell towers in {elapsed:.2f}s",
            "count": len(towers_data),
            "elapsed_seconds": round(elapsed, 2),
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "tower generation"))


@app.get(f"{settings.API_V1_STR}/towers", response_model=CellTowerListResponse)
def get_towers(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=5000, description="Number of records to return"),
    region: Optional[str] = Query(None, description="Filter by region"),
    status: Optional[str] = Query(None, description="Filter by status"),
    manufacturer: Optional[str] = Query(None, description="Filter by manufacturer"),
    db: Session = Depends(get_db),
):
    """Get cell towers with pagination and filtering (for NiFi ingestion)"""
    query = select(CellTowerModel)

    # Apply filters
    if region:
        query = query.where(CellTowerModel.region == region)
    if status:
        query = query.where(CellTowerModel.status == status)
    if manufacturer:
        query = query.where(CellTowerModel.manufacturer == manufacturer)

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total_result = db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    result = db.execute(query)
    towers = result.scalars().all()

    return {
        "total": total,
        "page": skip // limit + 1,
        "page_size": limit,
        "items": towers,
    }


@app.get(f"{settings.API_V1_STR}/towers/{{tower_id}}", response_model=CellTower)
def get_tower(tower_id: str, db: Session = Depends(get_db)):
    """Get specific tower by ID"""
    query = select(CellTowerModel).where(CellTowerModel.tower_id == tower_id)
    result = db.execute(query)
    tower = result.scalar_one_or_none()

    if not tower:
        raise HTTPException(status_code=404, detail="Tower not found")

    return tower


@app.get(f"{settings.API_V1_STR}/towers/metadata/summary")
def get_tower_metadata_summary(db: Session = Depends(get_db)):
    """Get summary of tower metadata including backhaul types, regions with counts."""
    # Get backhaul types with counts
    backhaul_query = select(
        CellTowerModel.backhaul_type,
        func.count(CellTowerModel.tower_id).label('count')
    ).where(CellTowerModel.backhaul_type.isnot(None)).group_by(CellTowerModel.backhaul_type)
    backhaul_result = db.execute(backhaul_query).all()
    backhaul_types = [{"value": row[0], "count": row[1]} for row in backhaul_result if row[0]]

    # Get regions with counts
    region_query = select(
        CellTowerModel.region,
        func.count(CellTowerModel.tower_id).label('count')
    ).where(CellTowerModel.region.isnot(None)).group_by(CellTowerModel.region)
    region_result = db.execute(region_query).all()
    regions = [{"value": row[0], "count": row[1]} for row in region_result if row[0]]

    # Get statuses with counts
    status_query = select(
        CellTowerModel.status,
        func.count(CellTowerModel.tower_id).label('count')
    ).where(CellTowerModel.status.isnot(None)).group_by(CellTowerModel.status)
    status_result = db.execute(status_query).all()
    statuses = [{"value": row[0], "count": row[1]} for row in status_result if row[0]]

    # Get total tower count
    total_count = db.execute(select(func.count(CellTowerModel.tower_id))).scalar()

    return {
        "total_towers": total_count,
        "backhaul_types": backhaul_types,
        "technologies": [],  # Technology is stored as JSON array, skipping for now
        "regions": regions,
        "statuses": statuses,
    }


# ===== DATACENTER ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/datacenters")
def get_datacenters(
    region: Optional[str] = Query(None, description="Filter by region"),
    city: Optional[str] = Query(None, description="Filter by city"),
    status: Optional[str] = Query(None, description="Filter by status"),
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return"),
    db: Session = Depends(get_db),
):
    """
    Get list of datacenters with optional filtering.

    Supports filtering by:
    - region: Geographic region (e.g., 'NORTH_AMERICA', 'EUROPE')
    - city: City name (e.g., 'New York', 'Los Angeles')
    - status: Datacenter status (e.g., 'active', 'maintenance')
    """
    query = select(DataCenterModel)

    # Apply filters
    if region:
        query = query.where(DataCenterModel.region == region)
    if city:
        query = query.where(DataCenterModel.city == city)
    if status:
        query = query.where(DataCenterModel.status == status)

    # Get total count for pagination
    count_query = select(func.count(DataCenterModel.id))
    if region:
        count_query = count_query.where(DataCenterModel.region == region)
    if city:
        count_query = count_query.where(DataCenterModel.city == city)
    if status:
        count_query = count_query.where(DataCenterModel.status == status)
    total = db.execute(count_query).scalar() or 0

    # Apply pagination and ordering
    query = query.order_by(DataCenterModel.name).offset(skip).limit(limit)
    datacenters = db.execute(query).scalars().all()

    # Transform to response format
    items = []
    for dc in datacenters:
        items.append({
            "dc_id": dc.dc_id,
            "name": dc.name,
            "region": dc.region,
            "city": dc.city,
            "status": dc.status,
            "tier": dc.tier,
            "location": dc.location,
            "country": dc.country,
            "power_capacity_mw": dc.power_capacity_mw,
            "current_power_mw": dc.current_power_mw,
            "total_rack_units": dc.total_rack_units,
            "used_rack_units": dc.used_rack_units,
        })

    return {
        "total": total,
        "items": items,
    }


@app.get(f"{settings.API_V1_STR}/datacenters/metadata/summary")
def get_datacenter_metadata_summary(db: Session = Depends(get_db)):
    """
    Get summary of datacenter metadata including regions, cities, and statuses with counts.

    Returns aggregated counts for populating filter dropdowns in the UI.
    """
    # Get regions with counts
    region_query = select(
        DataCenterModel.region,
        func.count(DataCenterModel.dc_id).label('count')
    ).where(DataCenterModel.region.isnot(None)).group_by(DataCenterModel.region)
    region_result = db.execute(region_query).all()
    regions = [{"value": row[0], "count": row[1]} for row in region_result if row[0]]

    # Get cities with counts and their regions
    city_query = select(
        DataCenterModel.city,
        DataCenterModel.region,
        func.count(DataCenterModel.dc_id).label('count')
    ).where(DataCenterModel.city.isnot(None)).group_by(DataCenterModel.city, DataCenterModel.region)
    city_result = db.execute(city_query).all()
    cities = [{"value": row[0], "count": row[2], "region": row[1]} for row in city_result if row[0]]

    # Get statuses with counts
    status_query = select(
        DataCenterModel.status,
        func.count(DataCenterModel.dc_id).label('count')
    ).where(DataCenterModel.status.isnot(None)).group_by(DataCenterModel.status)
    status_result = db.execute(status_query).all()
    statuses = [{"value": row[0], "count": row[1]} for row in status_result if row[0]]

    # Get total datacenter count
    total_count = db.execute(select(func.count(DataCenterModel.dc_id))).scalar() or 0

    return {
        "total_datacenters": total_count,
        "regions": regions,
        "cities": cities,
        "statuses": statuses,
    }


# ===== KPI METRICS ENDPOINTS =====

@app.post(f"{settings.API_V1_STR}/generate/kpis", response_model=dict)
def generate_kpis(
    request: GenerateKPIsRequest,
    regenerate: bool = Query(False, description="Clear existing KPIs before generating new ones"),
    db: Session = Depends(get_db),
):
    """Generate KPI metrics for towers (can be triggered by NiFi scheduler)"""
    try:
        import time
        start_time = time.time()

        # Clear existing KPIs if regenerate is True
        if regenerate:
            db.execute(KPIMetricsModel.__table__.delete())
            db.commit()

        # Get tower IDs
        if request.tower_ids:
            tower_ids = request.tower_ids
        else:
            query = select(CellTowerModel.tower_id)
            result = db.execute(query)
            tower_ids = [row[0] for row in result.all()]

        if not tower_ids:
            raise HTTPException(status_code=400, detail="No towers found. Generate towers first.")

        # Generate KPIs for each tower using bulk insert
        kpi_batch = []
        for tower_id in tower_ids:
            for i in range(request.count):
                timestamp = datetime.now() - timedelta(minutes=i * 5)
                kpi_data = generate_kpi_metrics(tower_id, timestamp)
                kpi_batch.append(kpi_data)

        # Bulk insert all KPIs at once
        if kpi_batch:
            # Assign IDs manually for bulk insert performance
            for idx, kpi in enumerate(kpi_batch, start=1):
                kpi['id'] = idx

            db.execute(
                KPIMetricsModel.__table__.insert(),
                kpi_batch
            )
            db.commit()

        elapsed = time.time() - start_time
        total_generated = len(kpi_batch)

        return {
            "status": "success",
            "message": f"Generated {total_generated} KPI records in {elapsed:.2f}s",
            "count": total_generated,
            "towers": len(tower_ids),
            "elapsed_seconds": round(elapsed, 2),
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "KPI generation"))


@app.post(f"{settings.API_V1_STR}/generate/historical-kpis", response_model=dict)
def generate_historical_kpis(
    days: int = Query(60, ge=1, le=90, description="Number of days of historical data"),
    interval_minutes: int = Query(60, ge=5, le=1440, description="Interval between KPI records in minutes"),
    tower_ids: Optional[List[str]] = Query(None, description="Specific tower IDs (default: all towers)"),
    db: Session = Depends(get_db),
):
    """Generate historical KPI metrics for 60 days (or custom period) with configurable intervals"""
    try:
        import time
        start_time = time.time()

        # Get tower IDs
        if tower_ids:
            target_tower_ids = tower_ids
        else:
            query = select(CellTowerModel.tower_id)
            result = db.execute(query)
            target_tower_ids = [row[0] for row in result.all()]

        if not target_tower_ids:
            raise HTTPException(status_code=400, detail="No towers found. Generate towers first.")

        # Calculate number of records per tower
        total_minutes = days * 24 * 60
        records_per_tower = total_minutes // interval_minutes
        total_records_estimate = len(target_tower_ids) * records_per_tower

        print(f"🚀 Starting historical KPI generation...")
        print(f"   Towers: {len(target_tower_ids)}")
        print(f"   Days: {days}, Interval: {interval_minutes}m, Records/tower: {records_per_tower}")
        print(f"   Total records to generate: {total_records_estimate:,}")

        # Generate historical KPIs using bulk insert for maximum performance
        total_generated = 0
        batch_size = 50000  # Increased from 1000 to 50000 for much better performance
        current_batch = []
        id_counter = 1  # Counter for assigning IDs manually for bulk inserts

        for tower_idx, tower_id in enumerate(target_tower_ids):
            for i in range(records_per_tower):
                # Go backwards in time from now
                minutes_ago = i * interval_minutes
                timestamp = datetime.now() - timedelta(minutes=minutes_ago)

                kpi_data = generate_kpi_metrics(tower_id, timestamp)
                # Assign ID manually for bulk insert performance
                kpi_data['id'] = id_counter
                id_counter += 1
                # Store as dict for bulk_insert_mappings (faster than creating model instances)
                current_batch.append(kpi_data)
                total_generated += 1

                # Commit in large batches for performance
                if len(current_batch) >= batch_size:
                    db.execute(
                        KPIMetricsModel.__table__.insert(),
                        current_batch
                    )
                    db.commit()

                    elapsed = time.time() - start_time
                    progress_pct = (total_generated / total_records_estimate) * 100
                    records_per_sec = total_generated / elapsed if elapsed > 0 else 0
                    remaining_records = total_records_estimate - total_generated
                    eta_seconds = remaining_records / records_per_sec if records_per_sec > 0 else 0

                    print(f"   ⏳ Progress: {progress_pct:.1f}% ({total_generated:,}/{total_records_estimate:,} records) "
                          f"| Speed: {records_per_sec:.0f} rec/s | ETA: {eta_seconds:.0f}s")
                    current_batch = []

            # Progress update per tower
            if (tower_idx + 1) % 50 == 0:
                elapsed = time.time() - start_time
                progress_pct = (total_generated / total_records_estimate) * 100
                print(f"   📊 Processed {tower_idx + 1}/{len(target_tower_ids)} towers ({progress_pct:.1f}% complete)")

        # Commit remaining records
        if current_batch:
            db.execute(
                KPIMetricsModel.__table__.insert(),
                current_batch
            )
            db.commit()

        elapsed = time.time() - start_time
        records_per_sec = total_generated / elapsed if elapsed > 0 else 0
        print(f"✅ Completed in {elapsed:.1f}s ({records_per_sec:.0f} records/sec)")

        return {
            "status": "success",
            "message": f"Generated {total_generated} historical KPI records in {elapsed:.1f}s",
            "count": total_generated,
            "towers": len(target_tower_ids),
            "days": days,
            "interval_minutes": interval_minutes,
            "records_per_tower": records_per_tower,
            "elapsed_seconds": round(elapsed, 2),
            "records_per_second": round(records_per_sec, 0),
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "historical KPI generation"))


@app.get(f"{settings.API_V1_STR}/kpis", response_model=KPIMetricsListResponse)
def get_kpis(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return (max 1000)"),
    tower_id: Optional[str] = Query(None, description="Filter by tower ID"),
    start_time: Optional[datetime] = Query(None, description="Start timestamp"),
    end_time: Optional[datetime] = Query(None, description="End timestamp"),
    db: Session = Depends(get_db),
):
    """Get KPI metrics with pagination and filtering (for NiFi ingestion)"""
    query = select(KPIMetricsModel)

    # Apply filters
    if tower_id:
        query = query.where(KPIMetricsModel.tower_id == tower_id)
    if start_time:
        query = query.where(KPIMetricsModel.timestamp >= start_time)
    if end_time:
        query = query.where(KPIMetricsModel.timestamp <= end_time)

    # Order by timestamp descending
    query = query.order_by(KPIMetricsModel.timestamp.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total_result = db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    result = db.execute(query)
    kpis = result.scalars().all()

    return {
        "total": total,
        "page": skip // limit + 1,
        "page_size": limit,
        "items": kpis,
    }


@app.get(f"{settings.API_V1_STR}/kpis/aggregated")
def get_aggregated_kpis(
    days: int = Query(30, ge=1, le=90, description="Number of days to aggregate"),
    granularity: str = Query("daily", description="Aggregation granularity: hourly or daily"),
    tower_id: Optional[str] = Query(None, description="Filter by tower ID"),
    db: Session = Depends(get_db),
):
    """
    Get aggregated KPI data for charting.
    Returns daily/hourly summaries instead of raw records (much smaller payload).

    Example: 30 days of daily data = ~30 records vs 720,000 raw records
    """
    from sqlalchemy import text

    # Calculate time range
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days)

    # Build aggregation query based on granularity
    # SECURITY: Whitelist allowed granularity values to prevent SQL injection
    ALLOWED_GRANULARITIES = {
        "hourly": "date_trunc('hour', timestamp)",
        "daily": "date_trunc('day', timestamp)",
    }
    if granularity not in ALLOWED_GRANULARITIES:
        granularity = "daily"  # Default to safe value
    date_trunc = ALLOWED_GRANULARITIES[granularity]

    # Build the SQL query for aggregation - use parameterized query to prevent SQL injection
    base_query = f"""
        SELECT
            {date_trunc} as period,
            COUNT(*) as record_count,
            COUNT(DISTINCT tower_id) as tower_count,
            AVG(call_setup_success_rate) as avg_call_setup_success,
            AVG(call_drop_rate) as avg_call_drop_rate,
            AVG(handover_success_rate) as avg_handover_success,
            AVG(throughput_mbps) as avg_throughput,
            AVG(avg_latency) as avg_latency,
            AVG(packet_loss_rate) as avg_packet_loss,
            AVG(active_users) as avg_active_users,
            AVG(cpu_utilization) as avg_cpu,
            AVG(memory_utilization) as avg_memory,
            AVG(temperature) as avg_temperature
        FROM kpi_metrics
        WHERE timestamp >= :start_time
          AND timestamp <= :end_time
    """

    params = {"start_time": start_time, "end_time": end_time}

    if tower_id:
        base_query += " AND tower_id = :tower_id"
        params["tower_id"] = tower_id

    base_query += f" GROUP BY {date_trunc} ORDER BY period ASC"
    query = text(base_query)

    result = db.execute(query, params)
    rows = result.fetchall()

    # Convert to list of dicts
    aggregated_data = []
    for row in rows:
        aggregated_data.append({
            "period": row[0].isoformat() if row[0] else None,
            "record_count": row[1],
            "tower_count": row[2],
            "avg_call_setup_success": round(row[3], 2) if row[3] else 0,
            "avg_call_drop_rate": round(row[4], 2) if row[4] else 0,
            "avg_handover_success": round(row[5], 2) if row[5] else 0,
            "avg_throughput": round(row[6], 2) if row[6] else 0,
            "avg_latency": round(row[7], 2) if row[7] else 0,
            "avg_packet_loss": round(row[8], 2) if row[8] else 0,
            "avg_active_users": round(row[9], 0) if row[9] else 0,
            "avg_cpu": round(row[10], 2) if row[10] else 0,
            "avg_memory": round(row[11], 2) if row[11] else 0,
            "avg_temperature": round(row[12], 2) if row[12] else 0,
        })

    return {
        "days": days,
        "granularity": granularity,
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "data_points": len(aggregated_data),
        "items": aggregated_data,
    }


# ===== ALERTS ENDPOINTS =====

@app.post(f"{settings.API_V1_STR}/generate/alerts", response_model=dict)
def generate_alerts_endpoint(
    request: GenerateAlertsRequest,
    regenerate: bool = Query(False, description="Clear existing alerts before generating new ones"),
    db: Session = Depends(get_db),
):
    """Generate alerts for towers"""
    try:
        # Clear existing alerts if regenerate is True
        if regenerate:
            db.execute(AlertModel.__table__.delete())
            db.commit()

        # Get tower IDs
        if request.tower_ids:
            tower_ids = request.tower_ids
        else:
            query = select(CellTowerModel.tower_id)
            result = db.execute(query)
            tower_ids = [row[0] for row in result.all()]

        if not tower_ids:
            raise HTTPException(status_code=400, detail="No towers found. Generate towers first.")

        # Generate alerts with explicit IDs
        alert_batch = []
        for i in range(request.count):
            tower_id = tower_ids[i % len(tower_ids)]
            alert_data = generate_alert(tower_id)
            alert_data['id'] = i + 1
            alert_batch.append(alert_data)

        if alert_batch:
            db.execute(AlertModel.__table__.insert(), alert_batch)
            db.commit()

        return {
            "status": "success",
            "message": f"Generated {request.count} alerts",
            "count": request.count,
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "alert generation"))


@app.get(f"{settings.API_V1_STR}/alerts", response_model=AlertListResponse)
def get_alerts(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=10000, description="Number of records to return (max 10000)"),
    tower_id: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    start_time: Optional[str] = Query(None, description="ISO format datetime to filter alerts from"),
    end_time: Optional[str] = Query(None, description="ISO format datetime to filter alerts until"),
    db: Session = Depends(get_db),
):
    """Get alerts with pagination and filtering (for NiFi ingestion)"""
    query = select(AlertModel)

    # Apply filters
    if tower_id:
        query = query.where(AlertModel.tower_id == tower_id)
    if severity:
        query = query.where(AlertModel.severity == severity)
    if status:
        query = query.where(AlertModel.status == status)
    if start_time:
        from datetime import datetime as dt
        try:
            start_dt = dt.fromisoformat(start_time.replace('Z', '+00:00'))
            query = query.where(AlertModel.timestamp >= start_dt)
        except ValueError:
            pass  # Invalid format, ignore filter
    if end_time:
        from datetime import datetime as dt
        try:
            end_dt = dt.fromisoformat(end_time.replace('Z', '+00:00'))
            query = query.where(AlertModel.timestamp <= end_dt)
        except ValueError:
            pass  # Invalid format, ignore filter

    # Order by timestamp descending
    query = query.order_by(AlertModel.timestamp.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total_result = db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    result = db.execute(query)
    alerts = result.scalars().all()

    return {
        "total": total,
        "page": skip // limit + 1,
        "page_size": limit,
        "items": alerts,
    }


# ===== SELF-HEALING ACTIONS ENDPOINTS =====

@app.post(f"{settings.API_V1_STR}/generate/actions", response_model=dict)
def generate_actions_endpoint(
    request: GenerateActionsRequest,
    regenerate: bool = Query(False, description="Clear existing actions before generating new ones"),
    db: Session = Depends(get_db),
):
    """Generate self-healing actions"""
    try:
        # Clear existing actions if regenerate is True
        if regenerate:
            db.execute(SelfHealingActionModel.__table__.delete())
            db.commit()

        # Get tower IDs
        query = select(CellTowerModel.tower_id)
        result = db.execute(query)
        tower_ids = [row[0] for row in result.all()]

        if not tower_ids:
            raise HTTPException(status_code=400, detail="No towers found. Generate towers first.")

        # Get alert IDs if specified
        alert_ids = request.alert_ids if request.alert_ids else []

        # Get next available ID (handles case when not regenerating)
        max_id_result = db.execute(select(func.max(SelfHealingActionModel.id))).scalar()
        next_id = (max_id_result or 0) + 1

        # Generate actions with explicit IDs
        action_batch = []
        for i in range(request.count):
            tower_id = tower_ids[i % len(tower_ids)]
            alert_id = alert_ids[i % len(alert_ids)] if alert_ids else None
            action_data = generate_self_healing_action(tower_id, alert_id)
            action_data['id'] = next_id + i
            action_batch.append(action_data)

        if action_batch:
            # Use ON CONFLICT DO NOTHING to handle potential race conditions
            insert_stmt = pg_insert(SelfHealingActionModel.__table__).values(action_batch)
            insert_stmt = insert_stmt.on_conflict_do_nothing(index_elements=['id'])
            db.execute(insert_stmt)
            db.commit()

        return {
            "status": "success",
            "message": f"Generated {request.count} actions",
            "count": request.count,
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "action generation"))


@app.get(f"{settings.API_V1_STR}/actions", response_model=ActionListResponse)
def get_actions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=10000, description="Number of records to return (max 10000)"),
    tower_id: Optional[str] = Query(None),
    action_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    since_minutes: Optional[int] = Query(None, ge=1, le=1440, description="Only return actions from last N minutes (max 1440 = 24 hours)"),
    db: Session = Depends(get_db),
):
    """Get self-healing actions with pagination and filtering (for NiFi ingestion)"""
    query = select(SelfHealingActionModel)

    # Apply filters
    if tower_id:
        query = query.where(SelfHealingActionModel.tower_id == tower_id)
    if action_type:
        query = query.where(SelfHealingActionModel.action_type == action_type)
    if status:
        query = query.where(SelfHealingActionModel.status == status)

    # Time-based filter to avoid fetching old stale actions
    if since_minutes:
        cutoff_time = datetime.now() - timedelta(minutes=since_minutes)
        query = query.where(SelfHealingActionModel.start_time >= cutoff_time)

    # Order by start_time descending
    query = query.order_by(SelfHealingActionModel.start_time.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total_result = db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    result = db.execute(query)
    actions = result.scalars().all()

    return {
        "total": total,
        "page": skip // limit + 1,
        "page_size": limit,
        "items": actions,
    }


# ===== STATISTICS ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/stats")
def get_statistics(db: Session = Depends(get_db)):
    """Get overall statistics (useful for monitoring and NiFi dashboards)"""
    from .background_tasks import background_generator

    # Execute and fetch scalar in one step to avoid cursor issues
    tower_count = db.execute(select(func.count(CellTowerModel.id))).scalar()
    kpi_count = db.execute(select(func.count(KPIMetricsModel.id))).scalar()
    alert_count = db.execute(select(func.count(AlertModel.id))).scalar()
    action_count = db.execute(select(func.count(SelfHealingActionModel.id))).scalar()

    return {
        "towers": tower_count,
        "kpi_metrics": kpi_count,
        "alerts": alert_count,
        "actions": action_count,
        "timestamp": datetime.now().isoformat(),
        "background_generator": background_generator.get_stats(),
    }


# ===== WEATHER ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/weather/summary")
def get_weather_summary(db: Session = Depends(get_db)):
    """
    Get global weather summary for the dashboard.

    Returns aggregated weather conditions across all towers with:
    - Total towers with weather data
    - Towers with significant weather impact (>30%)
    - Weather conditions breakdown
    - Regional summaries
    - Extreme weather alerts
    """
    from .schemas import WeatherSummaryResponse, WeatherRegionSummary
    from collections import defaultdict

    # Query recent KPIs with weather data (last 10 minutes, one per tower)
    subquery = (
        select(
            KPIMetricsModel.tower_id,
            func.max(KPIMetricsModel.timestamp).label('max_ts')
        )
        .where(KPIMetricsModel.weather_conditions.isnot(None))
        .where(KPIMetricsModel.timestamp > datetime.now() - timedelta(minutes=10))
        .group_by(KPIMetricsModel.tower_id)
        .subquery()
    )

    query = (
        select(
            KPIMetricsModel.tower_id,
            KPIMetricsModel.weather_conditions,
            KPIMetricsModel.weather_impact,
            KPIMetricsModel.temperature_outdoor,
            KPIMetricsModel.precipitation_mm,
            KPIMetricsModel.wind_speed_kmh,
            CellTowerModel.geographic_region
        )
        .join(
            subquery,
            (KPIMetricsModel.tower_id == subquery.c.tower_id) &
            (KPIMetricsModel.timestamp == subquery.c.max_ts)
        )
        .outerjoin(CellTowerModel, KPIMetricsModel.tower_id == CellTowerModel.tower_id)
    )

    results = db.execute(query).fetchall()

    if not results:
        return WeatherSummaryResponse(
            timestamp=datetime.now(),
            total_towers_with_weather=0,
            towers_with_significant_impact=0,
            weather_conditions_summary={},
            regions=[],
            extreme_weather_towers=[],
            avg_global_impact=0.0
        )

    # Aggregate data
    conditions_count = defaultdict(int)
    region_data = defaultdict(lambda: {
        'tower_count': 0,
        'conditions': defaultdict(int),
        'temps': [],
        'winds': [],
        'precips': [],
        'impacts': [],
        'impacted_count': 0
    })
    extreme_towers = []
    significant_impact_count = 0
    total_impact = 0.0
    impact_count = 0

    for row in results:
        tower_id, conditions, impact, temp, precip, wind, region = row

        if conditions:
            conditions_count[conditions] += 1

        if impact is not None:
            total_impact += impact
            impact_count += 1
            if impact > 0.3:
                significant_impact_count += 1
            if impact > 0.5:
                extreme_towers.append(tower_id)

        # Regional aggregation
        region_key = region or 'Unknown'
        rd = region_data[region_key]
        rd['tower_count'] += 1
        if conditions:
            rd['conditions'][conditions] += 1
        if temp is not None:
            rd['temps'].append(temp)
        if wind is not None:
            rd['winds'].append(wind)
        if precip is not None:
            rd['precips'].append(precip)
        if impact is not None:
            rd['impacts'].append(impact)
            if impact > 0.1:
                rd['impacted_count'] += 1

    # Build region summaries
    region_summaries = []
    for region_name, rd in region_data.items():
        region_summaries.append(WeatherRegionSummary(
            region=region_name,
            tower_count=rd['tower_count'],
            conditions=dict(rd['conditions']),
            avg_temperature=round(sum(rd['temps']) / len(rd['temps']), 1) if rd['temps'] else None,
            avg_wind_speed=round(sum(rd['winds']) / len(rd['winds']), 1) if rd['winds'] else None,
            avg_precipitation=round(sum(rd['precips']) / len(rd['precips']), 2) if rd['precips'] else None,
            avg_weather_impact=round(sum(rd['impacts']) / len(rd['impacts']), 3) if rd['impacts'] else 0.0,
            towers_with_impact=rd['impacted_count']
        ))

    # Sort regions by impact
    region_summaries.sort(key=lambda x: x.avg_weather_impact, reverse=True)

    return WeatherSummaryResponse(
        timestamp=datetime.now(),
        total_towers_with_weather=len(results),
        towers_with_significant_impact=significant_impact_count,
        weather_conditions_summary=dict(conditions_count),
        regions=region_summaries,
        extreme_weather_towers=extreme_towers[:20],  # Limit to 20
        avg_global_impact=round(total_impact / impact_count, 3) if impact_count > 0 else 0.0
    )


@app.get(f"{settings.API_V1_STR}/weather/tower/{{tower_id}}")
def get_tower_weather(tower_id: str, db: Session = Depends(get_db)):
    """Get current weather data for a specific tower"""
    from .schemas import TowerWeatherResponse

    # Get most recent KPI with weather for this tower
    query = (
        select(
            KPIMetricsModel.weather_conditions,
            KPIMetricsModel.weather_impact,
            KPIMetricsModel.temperature_outdoor,
            KPIMetricsModel.precipitation_mm,
            KPIMetricsModel.wind_speed_kmh,
            KPIMetricsModel.timestamp
        )
        .where(KPIMetricsModel.tower_id == tower_id)
        .where(KPIMetricsModel.weather_conditions.isnot(None))
        .order_by(KPIMetricsModel.timestamp.desc())
        .limit(1)
    )

    result = db.execute(query).fetchone()

    if not result:
        return TowerWeatherResponse(tower_id=tower_id)

    return TowerWeatherResponse(
        tower_id=tower_id,
        weather_conditions=result[0],
        weather_impact=result[1],
        temperature_outdoor=result[2],
        precipitation_mm=result[3],
        wind_speed_kmh=result[4],
        last_updated=result[5]
    )


# ===== BACKGROUND GENERATOR CONTROL =====

@app.get(f"{settings.API_V1_STR}/generator/status")
def get_generator_status():
    """Get background data generator status"""
    from .background_tasks import background_generator
    return background_generator.get_stats()


@app.post(f"{settings.API_V1_STR}/generator/start")
async def start_generator():
    """Start background data generator"""
    from .background_tasks import background_generator
    await background_generator.start()
    return {"status": "started", "message": "Background generator started"}


@app.post(f"{settings.API_V1_STR}/generator/stop")
async def stop_generator():
    """Stop background data generator"""
    from .background_tasks import background_generator
    await background_generator.stop()
    return {"status": "stopped", "message": "Background generator stopped"}


# ===== AI OPTIMIZATION ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/ai-optimization")
def get_ai_optimization_settings():
    """
    Get current AI optimization settings.

    These settings control how often the LLM is used for alert analysis:
    - llm_sample_rate: Use LLM for 1 in N alerts (e.g., 5 = 20% use LLM)
    - tower_cooldown_minutes: Don't re-analyze same tower within this period
    - cache_ttl_minutes: How long to cache and reuse analysis results
    """
    from .background_tasks import background_generator
    return {
        "settings": background_generator.get_ai_optimization_settings(),
        "stats": {
            "ai_analyses_llm": background_generator.stats.get("ai_analyses_llm", 0),
            "ai_analyses_rule_based": background_generator.stats.get("ai_analyses_rule_based", 0),
            "ai_analyses_cached": background_generator.stats.get("ai_analyses_cached", 0),
            "ai_analyses_cooled_down": background_generator.stats.get("ai_analyses_cooled_down", 0),
        },
        "description": {
            "llm_sample_rate": "Use LLM for 1 in N alerts (higher = less AI cost). Set to 1 for all LLM, 10 for 10%.",
            "tower_cooldown_minutes": "Minutes before re-analyzing same tower. Set to 0 to disable.",
            "cache_ttl_minutes": "How long to cache analysis results. Set to 0 to disable caching.",
        }
    }


@app.put(f"{settings.API_V1_STR}/ai-optimization")
def update_ai_optimization_settings(
    llm_sample_rate: int = None,
    tower_cooldown_minutes: int = None,
    cache_ttl_minutes: int = None,
):
    """
    Update AI optimization settings to reduce LLM usage and costs.

    - llm_sample_rate: Use LLM for 1 in N alerts. Set to 1 for always, 10 for 10%.
    - tower_cooldown_minutes: Don't analyze same tower twice in this period.
    - cache_ttl_minutes: Cache analysis results for this duration.
    """
    from .background_tasks import background_generator
    updated = background_generator.set_ai_optimization_settings(
        llm_sample_rate=llm_sample_rate,
        tower_cooldown_minutes=tower_cooldown_minutes,
        cache_ttl_minutes=cache_ttl_minutes,
    )
    return {"updated": True, "settings": updated}


@app.post(f"{settings.API_V1_STR}/ai-optimization/clear-cache")
def clear_ai_caches():
    """Clear all AI analysis caches and tower cooldowns"""
    from .background_tasks import background_generator
    return background_generator.clear_ai_caches()


# ===== DATA RETENTION ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/retention/status")
def get_retention_status(db: Session = Depends(get_db)):
    """Get data retention service status and statistics"""
    from .data_retention import data_retention_service
    from .models import (
        KPIMetrics1MinModel, KPIMetrics5MinModel,
        KPIMetricsHourlyModel, KPIMetricsDailyModel
    )

    # Get record counts for each tier
    raw_count = db.execute(select(func.count(KPIMetricsModel.id))).scalar()
    min1_count = db.execute(select(func.count(KPIMetrics1MinModel.id))).scalar()
    min5_count = db.execute(select(func.count(KPIMetrics5MinModel.id))).scalar()
    hourly_count = db.execute(select(func.count(KPIMetricsHourlyModel.id))).scalar()
    daily_count = db.execute(select(func.count(KPIMetricsDailyModel.id))).scalar()

    return {
        "service_stats": data_retention_service.get_stats(),
        "record_counts": {
            "raw_5sec": raw_count,
            "aggregated_1min": min1_count,
            "aggregated_5min": min5_count,
            "aggregated_hourly": hourly_count,
            "aggregated_daily": daily_count,
            "total": raw_count + min1_count + min5_count + hourly_count + daily_count,
        },
        "timestamp": datetime.now().isoformat(),
    }


@app.post(f"{settings.API_V1_STR}/retention/cleanup")
async def trigger_cleanup():
    """Manually trigger data cleanup"""
    from .data_retention import data_retention_service
    await data_retention_service._cleanup_old_data()
    return {
        "status": "success",
        "message": "Cleanup triggered",
        "stats": data_retention_service.get_stats(),
    }


# ===== SLACK INTEGRATION ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/slack/status")
def get_slack_status(db: Session = Depends(get_db)):
    """Get Slack integration status"""
    from .slack_service import slack_service
    slack_service.load_config_from_db(db)
    return slack_service.get_status()


@app.post(f"{settings.API_V1_STR}/slack/test")
async def test_slack_notification(db: Session = Depends(get_db)):
    """Send a test notification to Slack"""
    from .slack_service import slack_service
    slack_service.load_config_from_db(db)

    if not slack_service.is_enabled():
        raise HTTPException(status_code=400, detail="Slack not configured. Configure Slack in Settings.")

    success = await slack_service.send_message({
        "text": "🧪 Test notification from Self-Healing Network Dashboard",
        "attachments": [
            {
                "color": "#3b82f6",
                "text": "If you see this message, Slack integration is working correctly!"
            }
        ]
    })

    if success:
        return {"status": "success", "message": "Test notification sent to Slack"}
    else:
        raise HTTPException(status_code=500, detail="Failed to send Slack notification")


@app.post(f"{settings.API_V1_STR}/slack/notify/alert")
async def send_alert_notification(request: dict, db: Session = Depends(get_db)):
    """Manually send an alert notification to Slack"""
    from .slack_service import slack_service
    slack_service.load_config_from_db(db)

    if not slack_service.is_enabled():
        raise HTTPException(status_code=400, detail="Slack not configured")

    success = await slack_service.notify_alert(
        tower_id=request.get('tower_id', 'UNKNOWN'),
        alert_type=request.get('alert_type', 'MANUAL_ALERT'),
        severity=request.get('severity', 'info'),
        description=request.get('description', 'Manual alert notification')
    )

    return {"status": "success" if success else "failed", "sent": success}


@app.post(f"{settings.API_V1_STR}/slack/notify/action")
async def send_action_notification(request: dict, db: Session = Depends(get_db)):
    """Manually send a self-healing action notification to Slack"""
    from .slack_service import slack_service
    slack_service.load_config_from_db(db)

    if not slack_service.is_enabled():
        raise HTTPException(status_code=400, detail="Slack not configured")

    success = await slack_service.notify_self_healing_action(
        tower_id=request.get('tower_id', 'UNKNOWN'),
        action_type=request.get('action_type', 'MANUAL_ACTION'),
        status=request.get('status', 'PENDING'),
        alert_id=request.get('alert_id'),
        effectiveness_score=request.get('effectiveness_score')
    )

    return {"status": "success" if success else "failed", "sent": success}


@app.post(f"{settings.API_V1_STR}/slack/notify/sdn")
async def send_sdn_notification(request: dict, db: Session = Depends(get_db)):
    """Send an SDN command notification to Slack (simulated)"""
    from .slack_service import slack_service
    slack_service.load_config_from_db(db)

    if not slack_service.is_enabled():
        raise HTTPException(status_code=400, detail="Slack not configured")

    success = await slack_service.notify_sdn_command(
        tower_id=request.get('tower_id', 'UNKNOWN'),
        command_type=request.get('command_type', 'UNKNOWN'),
        parameters=request.get('parameters', {}),
        simulated=request.get('simulated', True)
    )

    return {"status": "success" if success else "failed", "sent": success}


# ===== LLM CONFIGURATION ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/llm/config", response_model=LLMConfig)
def get_llm_config(db: Session = Depends(get_db)):
    """Get LLM configuration (shared across all users)"""
    # Try by ID first (more reliable), then by config_key
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        # Fallback to config_key lookup
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found. Create one first.")

    return config


@app.post(f"{settings.API_V1_STR}/llm/config", response_model=LLMConfig)
def create_or_update_llm_config(
    config_data: LLMConfigCreate,
    db: Session = Depends(get_db),
):
    """Create or update LLM configuration"""
    try:
        # Check if config exists by ID (single config record)
        query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
        result = db.execute(query)
        existing_config = result.scalar_one_or_none()

        if existing_config:
            # Update existing config
            for key, value in config_data.model_dump().items():
                setattr(existing_config, key, value)
            existing_config.config_key = "default"  # Ensure config_key is set
            db.commit()
            db.refresh(existing_config)
            return existing_config
        else:
            # Create new config with manual ID assignment
            new_config = LLMConfigModel(
                id=1,  # Single config record with ID 1
                config_key="default",
                **config_data.model_dump()
            )
            db.add(new_config)
            db.commit()
            db.refresh(new_config)
            return new_config
    except Exception as e:
        db.rollback()
        # If duplicate key error, try to update instead
        if "Duplicate key" in str(e) or "UNIQUE constraint" in str(e):
            try:
                db.rollback()
                query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
                result = db.execute(query)
                existing_config = result.scalar_one_or_none()
                if existing_config:
                    for key, value in config_data.model_dump().items():
                        setattr(existing_config, key, value)
                    existing_config.config_key = "default"
                    db.commit()
                    db.refresh(existing_config)
                    return existing_config
            except Exception as retry_error:
                db.rollback()
                raise HTTPException(status_code=500, detail=safe_error_response(retry_error, "LLM config update"))
        raise HTTPException(status_code=500, detail=safe_error_response(e, "LLM config creation"))


@app.patch(f"{settings.API_V1_STR}/llm/config", response_model=LLMConfig)
def update_llm_config(
    config_data: LLMConfigUpdate,
    db: Session = Depends(get_db),
):
    """Partially update LLM configuration"""
    try:
        # Get existing config
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            raise HTTPException(status_code=404, detail="LLM configuration not found. Create one first.")

        # Update only provided fields
        update_data = config_data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(config, key, value)

        db.commit()
        db.refresh(config)
        return config
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "LLM config update"))


@app.delete(f"{settings.API_V1_STR}/llm/config")
def delete_llm_config(db: Session = Depends(get_db)):
    """Delete LLM configuration"""
    try:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            raise HTTPException(status_code=404, detail="LLM configuration not found")

        db.delete(config)
        db.commit()

        return {"status": "success", "message": "LLM configuration deleted"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "LLM config deletion"))


# ===== LLM QUEUE SERVICE =====

from .llm_queue import llm_queue, LLMJob, JobStatus


def _prepare_llm_request(config, messages: list) -> tuple:
    """
    Prepare LLM request parameters based on provider config.
    Returns (api_url, headers, payload)
    """
    provider = config.provider.lower()

    if provider == 'openai':
        api_url = config.endpoint_url or "https://api.openai.com/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.api_key}"
        }
        payload = {
            "model": config.model_name or "gpt-4",
            "messages": messages,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens
        }

    elif provider == 'anthropic':
        api_url = config.endpoint_url or "https://api.anthropic.com/v1/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": config.api_key,
            "anthropic-version": "2023-06-01"
        }
        system_msg = next((m['content'] for m in messages if m['role'] == 'system'), None)
        anthropic_messages = [m for m in messages if m['role'] != 'system']
        payload = {
            "model": config.model_name or "anthropic-model",
            "messages": anthropic_messages,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature
        }
        if system_msg:
            payload["system"] = system_msg

    elif provider in ['cloudera', 'custom']:
        if not config.endpoint_url:
            raise HTTPException(status_code=400, detail=f"{provider} requires endpoint_url")

        api_url = config.endpoint_url
        if not api_url.endswith('/chat/completions'):
            if api_url.endswith('/v1'):
                api_url = f"{api_url}/chat/completions"
            elif '/v1' not in api_url:
                api_url = f"{api_url}/v1/chat/completions"
            else:
                api_url = f"{api_url}/chat/completions"

        headers = {"Content-Type": "application/json"}

        if config.jwt_token:
            headers["Authorization"] = f"Bearer {config.jwt_token}"
        elif config.api_key:
            headers["Authorization"] = f"Bearer {config.api_key}"

        payload = {
            "model": config.model_name or "default",
            "messages": messages,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens
        }
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    return api_url, headers, payload


@app.get(f"{settings.API_V1_STR}/llm/queue/status")
def get_llm_queue_status():
    """Get the current LLM queue status"""
    return llm_queue.get_queue_status()


@app.get(f"{settings.API_V1_STR}/llm/queue/job/{{job_id}}")
def get_llm_job_status(job_id: str):
    """Get status of a specific LLM job"""
    status = llm_queue.get_job_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="Job not found")
    return status


@app.post(f"{settings.API_V1_STR}/llm/queue/submit")
def submit_llm_job(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Submit an LLM request to the queue (async).
    Returns job_id for polling status.

    Use this for non-blocking requests where you poll for results.
    """
    # Get LLM config
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found")

    if not config.enabled:
        raise HTTPException(status_code=403, detail="LLM is not enabled")

    messages = request.get('messages', [])
    if not messages:
        raise HTTPException(status_code=400, detail="Messages are required")

    priority = request.get('priority', 0)

    # Prepare request
    api_url, headers, payload = _prepare_llm_request(config, messages)

    # Submit to queue
    job_id = llm_queue.submit_job(
        messages=messages,
        provider=config.provider,
        api_url=api_url,
        headers=headers,
        payload=payload,
        priority=priority
    )

    return {
        "job_id": job_id,
        "status": "pending",
        "queue_position": len(llm_queue.pending_queue),
        "message": "Job submitted. Poll /llm/queue/job/{job_id} for status."
    }


@app.post(f"{settings.API_V1_STR}/llm/complete")
def llm_complete(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Proxy LLM completion requests through the backend with queue management.
    This is a BLOCKING call - waits for result (with queue rate limiting).

    Request body should contain:
    - messages: List of message objects with role and content
    - priority: Optional priority (higher = processed sooner)
    """
    import time

    # Get LLM config
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found. Configure LLM first.")

    if not config.enabled:
        raise HTTPException(status_code=403, detail="LLM is not enabled")

    messages = request.get('messages', [])
    if not messages:
        raise HTTPException(status_code=400, detail="Messages are required")

    priority = request.get('priority', 0)

    # Prepare request
    api_url, headers, payload = _prepare_llm_request(config, messages)

    # Submit to queue
    job_id = llm_queue.submit_job(
        messages=messages,
        provider=config.provider,
        api_url=api_url,
        headers=headers,
        payload=payload,
        priority=priority
    )

    # Wait for slot to be available (rate limiting)
    max_wait = 120  # Max 2 minutes wait
    waited = 0
    while not llm_queue.can_process_now() and waited < max_wait:
        time.sleep(0.5)
        waited += 0.5

    if waited >= max_wait:
        raise HTTPException(status_code=503, detail="Queue timeout - too many pending requests")

    # Get job and process
    job = llm_queue.jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=500, detail="Job not found after submission")

    # Remove from pending queue since we're processing inline
    try:
        llm_queue.pending_queue.remove(job_id)
    except ValueError:
        pass  # Already removed

    # Mark as processing
    job.status = JobStatus.PROCESSING
    job.started_at = datetime.utcnow()
    llm_queue.active_requests += 1
    llm_queue.last_request_time = time.time()

    try:
        result = llm_queue.process_job_sync(job)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_response(e, "LLM request"))


@app.post(f"{settings.API_V1_STR}/llm/batch/submit")
def submit_llm_batch(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Submit multiple LLM requests as a batch (async, non-blocking).
    All requests are queued and processed in parallel.

    Request body:
    {
        "requests": [
            {"messages": [...], "priority": 0, "request_id": "custom-id-1"},
            {"messages": [...], "priority": 0, "request_id": "custom-id-2"},
            ...
        ],
        "parallel": true  // Optional: use fast parallel mode (default: true)
    }

    Returns batch_id and job_ids for polling status.
    """
    # Get LLM config
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found")

    if not config.enabled:
        raise HTTPException(status_code=403, detail="LLM is not enabled")

    requests_list = request.get('requests', [])
    if not requests_list:
        raise HTTPException(status_code=400, detail="No requests provided")

    if len(requests_list) > 50:
        raise HTTPException(status_code=400, detail="Maximum 50 requests per batch")

    # Validate each request has messages
    for idx, req in enumerate(requests_list):
        if not req.get('messages'):
            raise HTTPException(status_code=400, detail=f"Request {idx} missing messages")

    # Get base request parameters
    sample_messages = requests_list[0].get('messages', [])
    api_url, headers, base_payload = _prepare_llm_request(config, sample_messages)

    # Remove messages from base_payload (will be added per-request)
    base_payload.pop('messages', None)

    # Use parallel mode by default
    use_parallel = request.get('parallel', True)

    if use_parallel:
        batch_result = llm_queue.submit_batch_parallel(
            requests=requests_list,
            provider=config.provider,
            api_url=api_url,
            headers=headers,
            base_payload=base_payload
        )
    else:
        batch_result = llm_queue.submit_batch(
            requests=requests_list,
            provider=config.provider,
            api_url=api_url,
            headers=headers,
            base_payload=base_payload
        )

    return batch_result


@app.get(f"{settings.API_V1_STR}/llm/batch/status")
def get_llm_batch_status(
    job_ids: str = Query(..., description="Comma-separated list of job IDs")
):
    """
    Get status of multiple jobs (batch status).

    Query params:
    - job_ids: Comma-separated list of job IDs

    Returns aggregated status and individual job statuses.
    """
    job_id_list = [jid.strip() for jid in job_ids.split(',') if jid.strip()]

    if not job_id_list:
        raise HTTPException(status_code=400, detail="No job IDs provided")

    if len(job_id_list) > 100:
        raise HTTPException(status_code=400, detail="Maximum 100 job IDs per request")

    return llm_queue.get_batch_status(job_id_list)


@app.post(f"{settings.API_V1_STR}/llm/batch/wait")
def wait_for_llm_batch(
    request: dict,
    timeout: float = Query(120.0, description="Maximum time to wait in seconds")
):
    """
    Wait for a batch of jobs to complete (blocking).

    Request body:
    {
        "job_ids": ["job-id-1", "job-id-2", ...]
    }

    Returns when all jobs complete or timeout is reached.
    """
    job_ids = request.get('job_ids', [])

    if not job_ids:
        raise HTTPException(status_code=400, detail="No job IDs provided")

    if len(job_ids) > 100:
        raise HTTPException(status_code=400, detail="Maximum 100 job IDs per request")

    # Cap timeout at 5 minutes
    timeout = min(timeout, 300.0)

    return llm_queue.wait_for_batch(job_ids, timeout=timeout)


@app.post(f"{settings.API_V1_STR}/llm/batch/complete")
def llm_batch_complete(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Submit batch and wait for all results (blocking).
    Combines submit + wait in one call for convenience.

    Request body:
    {
        "requests": [
            {"messages": [...], "priority": 0},
            {"messages": [...], "priority": 0},
            ...
        ],
        "timeout": 120  // Optional: max wait time in seconds
    }

    Returns all results when complete.
    """
    # Get LLM config
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found")

    if not config.enabled:
        raise HTTPException(status_code=403, detail="LLM is not enabled")

    requests_list = request.get('requests', [])
    if not requests_list:
        raise HTTPException(status_code=400, detail="No requests provided")

    if len(requests_list) > 20:
        raise HTTPException(status_code=400, detail="Maximum 20 requests for blocking batch (use /batch/submit for larger batches)")

    timeout = min(request.get('timeout', 120), 300.0)

    # Validate each request has messages
    for idx, req in enumerate(requests_list):
        if not req.get('messages'):
            raise HTTPException(status_code=400, detail=f"Request {idx} missing messages")

    # Get base request parameters
    sample_messages = requests_list[0].get('messages', [])
    api_url, headers, base_payload = _prepare_llm_request(config, sample_messages)
    base_payload.pop('messages', None)

    # Submit batch with parallel processing
    batch_result = llm_queue.submit_batch_parallel(
        requests=requests_list,
        provider=config.provider,
        api_url=api_url,
        headers=headers,
        base_payload=base_payload
    )

    # Extract job IDs
    job_ids = [job['job_id'] for job in batch_result['jobs']]

    # Wait for completion
    final_status = llm_queue.wait_for_batch(job_ids, timeout=timeout)

    return {
        "batch_id": batch_result['batch_id'],
        "status": final_status
    }


# ===== SYSTEM SETTINGS ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/system/settings", response_model=SystemSettings)
def get_system_settings(db: Session = Depends(get_db)):
    """Get system settings (shared across all users)"""
    # Try by ID first (single settings record), then by setting_key
    query = select(SystemSettingsModel).where(SystemSettingsModel.id == 1)
    result = db.execute(query)
    settings_model = result.scalar_one_or_none()

    if not settings_model:
        # Fallback to setting_key lookup
        query = select(SystemSettingsModel).where(SystemSettingsModel.setting_key == "default")
        result = db.execute(query)
        settings_model = result.scalar_one_or_none()

    if not settings_model:
        raise HTTPException(status_code=404, detail="System settings not found. Create one first.")

    return settings_model


@app.post(f"{settings.API_V1_STR}/system/settings", response_model=SystemSettings)
def create_or_update_system_settings(
    settings_data: SystemSettingsCreate,
    db: Session = Depends(get_db),
):
    """Create or update system settings"""
    try:
        # Check if settings exist by ID (single settings record)
        query = select(SystemSettingsModel).where(SystemSettingsModel.id == 1)
        result = db.execute(query)
        existing_settings = result.scalar_one_or_none()

        if existing_settings:
            # Update existing settings
            for key, value in settings_data.model_dump().items():
                setattr(existing_settings, key, value)
            existing_settings.setting_key = "default"  # Ensure setting_key is set
            db.commit()
            db.refresh(existing_settings)
            return existing_settings
        else:
            # Create new settings with manual ID assignment
            new_settings = SystemSettingsModel(
                id=1,  # Single settings record with ID 1
                setting_key="default",
                **settings_data.model_dump()
            )
            db.add(new_settings)
            db.commit()
            db.refresh(new_settings)
            return new_settings
    except Exception as e:
        db.rollback()
        # If duplicate key error, try to update instead
        if "Duplicate key" in str(e) or "UNIQUE constraint" in str(e):
            try:
                db.rollback()
                query = select(SystemSettingsModel).where(SystemSettingsModel.id == 1)
                result = db.execute(query)
                existing_settings = result.scalar_one_or_none()
                if existing_settings:
                    for key, value in settings_data.model_dump().items():
                        setattr(existing_settings, key, value)
                    existing_settings.setting_key = "default"
                    db.commit()
                    db.refresh(existing_settings)
                    return existing_settings
            except Exception as retry_error:
                db.rollback()
                raise HTTPException(status_code=500, detail=safe_error_response(retry_error, "system settings save"))
        raise HTTPException(status_code=500, detail=safe_error_response(e, "system settings creation"))


# ===== CLOUDERA SERVICES ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/cloudera/services", response_model=ClouderaServices)
def get_cloudera_services(db: Session = Depends(get_db)):
    """Get Cloudera services configuration"""
    query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
    result = db.execute(query)
    services = result.scalar_one_or_none()

    if not services:
        # Fallback to config_key lookup
        query = select(ClouderaServicesModel).where(ClouderaServicesModel.config_key == "default")
        result = db.execute(query)
        services = result.scalar_one_or_none()

    if not services:
        raise HTTPException(status_code=404, detail="Cloudera services not configured. Create configuration first.")

    return services


@app.post(f"{settings.API_V1_STR}/cloudera/services", response_model=ClouderaServices)
def create_or_update_cloudera_services(
    services_data: ClouderaServicesCreate,
    db: Session = Depends(get_db),
):
    """Create or update Cloudera services configuration"""
    try:
        # Check if config exists by ID
        query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
        result = db.execute(query)
        existing_config = result.scalar_one_or_none()

        if existing_config:
            # Update existing config
            for key, value in services_data.model_dump().items():
                setattr(existing_config, key, value)
            existing_config.config_key = "default"
            db.commit()
            db.refresh(existing_config)
            return existing_config
        else:
            # Create new config with manual ID assignment
            new_config = ClouderaServicesModel(
                id=1,
                config_key="default",
                **services_data.model_dump()
            )
            db.add(new_config)
            db.commit()
            db.refresh(new_config)
            return new_config
    except Exception as e:
        db.rollback()
        if "Duplicate key" in str(e) or "UNIQUE constraint" in str(e):
            try:
                db.rollback()
                query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
                result = db.execute(query)
                existing_config = result.scalar_one_or_none()
                if existing_config:
                    for key, value in services_data.model_dump().items():
                        setattr(existing_config, key, value)
                    existing_config.config_key = "default"
                    db.commit()
                    db.refresh(existing_config)
                    return existing_config
            except Exception as retry_error:
                db.rollback()
                raise HTTPException(status_code=500, detail=safe_error_response(retry_error, "Cloudera services save"))
        raise HTTPException(status_code=500, detail=safe_error_response(e, "Cloudera services creation"))


@app.patch(f"{settings.API_V1_STR}/cloudera/services", response_model=ClouderaServices)
def update_cloudera_services(
    services_data: ClouderaServicesUpdate,
    db: Session = Depends(get_db),
):
    """Partially update Cloudera services configuration"""
    try:
        query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
        result = db.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            query = select(ClouderaServicesModel).where(ClouderaServicesModel.config_key == "default")
            result = db.execute(query)
            config = result.scalar_one_or_none()

        if not config:
            raise HTTPException(status_code=404, detail="Cloudera services not configured. Create configuration first.")

        # Update only provided fields
        update_data = services_data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(config, key, value)

        db.commit()
        db.refresh(config)
        return config
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "Cloudera services update"))


@app.get(f"{settings.API_V1_STR}/actions/status-summary")
def get_action_status_summary(db: Session = Depends(get_db)):
    """Get summary of action statuses for debugging"""
    from sqlalchemy import func as sqlfunc
    query = select(
        SelfHealingActionModel.status,
        sqlfunc.count(SelfHealingActionModel.id).label('count')
    ).group_by(SelfHealingActionModel.status)
    result = db.execute(query)
    rows = result.all()
    return {
        "status_distribution": {row[0]: row[1] for row in rows},
        "total": sum(row[1] for row in rows)
    }


@app.post(f"{settings.API_V1_STR}/actions/cleanup")
def cleanup_old_actions(
    older_than_minutes: int = Query(30, ge=5, le=1440, description="Delete PENDING actions older than N minutes"),
    db: Session = Depends(get_db),
):
    """
    Cleanup old PENDING actions that clog the queue.
    Only deletes actions that are still PENDING and older than the specified time.
    """
    try:
        cutoff_time = datetime.now() - timedelta(minutes=older_than_minutes)

        # Count actions to be deleted
        count_query = select(func.count(SelfHealingActionModel.id)).where(
            SelfHealingActionModel.status == 'PENDING',
            SelfHealingActionModel.start_time < cutoff_time
        )
        result = db.execute(count_query)
        count_to_delete = result.scalar()

        if count_to_delete == 0:
            return {
                "status": "success",
                "message": "No old PENDING actions to cleanup",
                "deleted": 0
            }

        # Delete old PENDING actions
        delete_query = SelfHealingActionModel.__table__.delete().where(
            SelfHealingActionModel.status == 'PENDING',
            SelfHealingActionModel.start_time < cutoff_time
        )
        db.execute(delete_query)
        db.commit()

        return {
            "status": "success",
            "message": f"Cleaned up {count_to_delete} old PENDING actions older than {older_than_minutes} minutes",
            "deleted": count_to_delete
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "action cleanup"))


@app.get(f"{settings.API_V1_STR}/cloudera/services/status")
def get_cloudera_services_status(db: Session = Depends(get_db)):
    """Get status of all Cloudera services"""
    query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        return {
            "configured": False,
            "services": []
        }

    services = [
        {"service": "nifi", "name": "Apache NiFi", "enabled": config.nifi_enabled, "status": config.nifi_status, "url": config.nifi_url},
        {"service": "kafka", "name": "Apache Kafka", "enabled": config.kafka_enabled, "status": config.kafka_status, "url": config.kafka_bootstrap_servers},
        {"service": "spark", "name": "Apache Spark", "enabled": config.spark_enabled, "status": config.spark_status, "url": config.spark_master_url},
        {"service": "kudu", "name": "Apache Kudu", "enabled": config.kudu_enabled, "status": config.kudu_status, "url": config.kudu_master_addresses},
        {"service": "iceberg", "name": "Apache Iceberg", "enabled": config.iceberg_enabled, "status": config.iceberg_status, "url": config.iceberg_catalog_url},
        {"service": "atlas", "name": "Apache Atlas", "enabled": config.atlas_enabled, "status": config.atlas_status, "url": config.atlas_url},
        {"service": "airflow", "name": "Apache Airflow", "enabled": config.airflow_enabled, "status": config.airflow_status, "url": config.airflow_url},
        {"service": "cml", "name": "Cloudera ML", "enabled": config.cml_enabled, "status": config.cml_status, "url": config.cml_workspace_url},
        {"service": "cdw", "name": "Cloudera Data Warehouse", "enabled": config.cdw_enabled, "status": config.cdw_status, "url": config.cdw_jdbc_url},
    ]

    return {
        "configured": True,
        "services": services,
        "summary": {
            "total": len(services),
            "enabled": sum(1 for s in services if s["enabled"]),
            "connected": sum(1 for s in services if s["status"] == "connected"),
        }
    }


@app.post(f"{settings.API_V1_STR}/cloudera/services/test/{{service_name}}")
async def test_cloudera_service_connection(
    service_name: str,
    db: Session = Depends(get_db)
):
    """Test connection to a specific Cloudera service"""
    import httpx

    query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="Cloudera services not configured")

    service_map = {
        "nifi": ("nifi_url", "nifi_enabled", "nifi_status"),
        "kafka": ("kafka_bootstrap_servers", "kafka_enabled", "kafka_status"),
        "spark": ("spark_master_url", "spark_enabled", "spark_status"),
        "kudu": ("kudu_master_addresses", "kudu_enabled", "kudu_status"),
        "iceberg": ("iceberg_catalog_url", "iceberg_enabled", "iceberg_status"),
        "atlas": ("atlas_url", "atlas_enabled", "atlas_status"),
        "airflow": ("airflow_url", "airflow_enabled", "airflow_status"),
        "cml": ("cml_workspace_url", "cml_enabled", "cml_status"),
        "cdw": ("cdw_jdbc_url", "cdw_enabled", "cdw_status"),
    }

    if service_name not in service_map:
        raise HTTPException(status_code=400, detail=f"Unknown service: {service_name}")

    url_field, enabled_field, status_field = service_map[service_name]
    url = getattr(config, url_field)
    enabled = getattr(config, enabled_field)

    if not enabled:
        return {"service": service_name, "status": "disabled", "message": "Service is not enabled"}

    if not url:
        setattr(config, status_field, "error")
        db.commit()
        return {"service": service_name, "status": "error", "message": "No URL configured"}

    # Try to connect to the service
    try:
        # For HTTP-based services, try a health check
        if service_name in ["nifi", "atlas", "airflow", "cml"]:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # NiFi uses /nifi-api/system-diagnostics
                # Atlas uses /api/atlas/admin/status
                # Airflow uses /health
                # CML varies
                health_endpoints = {
                    "nifi": "/nifi-api/system-diagnostics",
                    "atlas": "/api/atlas/admin/status",
                    "airflow": "/health",
                    "cml": "/api/v1/projects",
                }
                endpoint = health_endpoints.get(service_name, "/health")
                test_url = url.rstrip('/') + endpoint

                # Add auth headers if configured
                headers = {}
                if service_name == "atlas":
                    username = config.atlas_username
                    password = config.atlas_password
                    if username and password:
                        import base64
                        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                        headers["Authorization"] = f"Basic {credentials}"
                elif service_name == "airflow":
                    username = config.airflow_username
                    password = config.airflow_password
                    if username and password:
                        import base64
                        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                        headers["Authorization"] = f"Basic {credentials}"
                elif service_name == "cml":
                    api_key = config.cml_api_key
                    if api_key:
                        headers["Authorization"] = f"Bearer {api_key}"

                response = await client.get(test_url, headers=headers)
                if response.status_code < 400:
                    setattr(config, status_field, "connected")
                    db.commit()
                    return {"service": service_name, "status": "connected", "message": "Connection successful"}
                else:
                    setattr(config, status_field, "error")
                    db.commit()
                    return {"service": service_name, "status": "error", "message": f"HTTP {response.status_code}"}
        else:
            # For non-HTTP services (Kafka, Spark, Kudu, Iceberg, CDW), mark as configured but can't test directly
            setattr(config, status_field, "configured")
            db.commit()
            return {
                "service": service_name,
                "status": "configured",
                "message": f"{service_name.upper()} is configured. Connection test requires client libraries."
            }

    except httpx.ConnectError:
        setattr(config, status_field, "error")
        db.commit()
        return {"service": service_name, "status": "error", "message": "Connection refused"}
    except httpx.TimeoutException:
        setattr(config, status_field, "error")
        db.commit()
        return {"service": service_name, "status": "error", "message": "Connection timeout"}
    except Exception as e:
        setattr(config, status_field, "error")
        db.commit()
        return {"service": service_name, "status": "error", "message": str(e)}


# ============================================
# Tower Equipment Endpoints (AAU, HVAC, Power)
# ============================================

@app.get(f"{settings.API_V1_STR}/towers/{{tower_id}}/equipment")
def get_tower_equipment(tower_id: str, db: Session = Depends(get_db)):
    """Get all equipment for a specific tower (AAU, HVAC, Power info)"""
    import random
    from datetime import datetime, timedelta

    # Check if tower exists
    tower_query = select(CellTowerModel).where(CellTowerModel.tower_id == tower_id)
    tower = db.execute(tower_query).scalar_one_or_none()
    if not tower:
        raise HTTPException(status_code=404, detail=f"Tower {tower_id} not found")

    # Generate deterministic but realistic equipment data based on tower_id
    # Use tower_id hash for consistent random values
    seed = sum(ord(c) for c in tower_id)
    random.seed(seed)

    now = datetime.now()

    # Generate AAU data (1-3 AAUs per tower based on sectors)
    num_sectors = len(tower.sectors) if tower.sectors else 2
    aau_units = []
    for i in range(num_sectors):
        sector = tower.sectors[i] if tower.sectors and i < len(tower.sectors) else {}
        status_choices = ['operational'] * 8 + ['degraded'] + ['maintenance']
        aau_units.append({
            "aau_id": f"AAU-{tower_id}-{i:02d}",
            "sector_id": sector.get('cell_id', f"{tower_id}-S{i:02d}"),
            "manufacturer": random.choice(['Ericsson', 'Nokia', 'Huawei', 'Samsung', 'ZTE']),
            "model": random.choice(['AIR 6449', 'AirScale', 'AAU5613', 'MT6402', 'A9611']),
            "serial_number": f"SN-{random.randint(100000, 999999)}",
            "firmware_version": f"v{random.randint(2,5)}.{random.randint(0,9)}.{random.randint(0,99)}",
            "status": random.choice(status_choices),
            "frequency_bands": sector.get('frequency_band', '1800 MHz'),
            "max_tx_power_watts": random.uniform(40, 80),
            "current_tx_power_watts": random.uniform(20, 60),
            "antenna_ports": random.choice([4, 8, 16, 32, 64]),
            "mimo_config": random.choice(['2T2R', '4T4R', '8T8R', '32T32R', '64T64R']),
            "beamforming_enabled": random.choice([True, True, True, False]),
            "temperature_celsius": random.uniform(25, 55),
            "power_consumption_watts": random.uniform(200, 800),
            "vswr": random.uniform(1.1, 1.8),
            "efficiency_percent": random.uniform(75, 98),
            "installed_date": (now - timedelta(days=random.randint(180, 1800))).isoformat(),
            "last_maintenance": (now - timedelta(days=random.randint(7, 90))).isoformat(),
            "last_calibration": (now - timedelta(days=random.randint(1, 30))).isoformat(),
        })

    # Generate HVAC data (1 unit per tower)
    hvac_status_choices = ['operational'] * 8 + ['degraded'] + ['maintenance']
    hvac_unit = {
        "hvac_id": f"HVAC-{tower_id}",
        "manufacturer": random.choice(['Vertiv', 'Emerson', 'Schneider', 'Stulz', 'Rittal']),
        "model": random.choice(['Liebert DS', 'NetSure', 'InRow RC', 'CyberAir', 'LCP DX']),
        "serial_number": f"HVAC-SN-{random.randint(100000, 999999)}",
        "status": random.choice(hvac_status_choices),
        "cooling_capacity_kw": random.uniform(3, 15),
        "heating_capacity_kw": random.uniform(2, 8),
        "current_mode": random.choice(['cooling', 'cooling', 'cooling', 'heating', 'auto', 'fan_only']),
        "setpoint_celsius": random.uniform(20, 25),
        "current_temp_celsius": random.uniform(18, 30),
        "humidity_percent": random.uniform(30, 60),
        "power_consumption_watts": random.uniform(500, 2000),
        "compressor_status": random.choice(['running', 'running', 'running', 'idle', 'idle']),
        "filter_condition": random.choice(['good', 'good', 'good', 'replace_soon', 'replace_now']),
        "refrigerant_level_percent": random.uniform(85, 100),
        "high_temp_alarm": random.random() < 0.05,
        "low_temp_alarm": random.random() < 0.02,
        "compressor_fault": random.random() < 0.03,
        "installed_date": (now - timedelta(days=random.randint(365, 2500))).isoformat(),
        "last_maintenance": (now - timedelta(days=random.randint(14, 180))).isoformat(),
        "last_filter_change": (now - timedelta(days=random.randint(30, 365))).isoformat(),
    }

    # Generate Power System data
    power_status_choices = ['operational'] * 9 + ['degraded']
    power_system = {
        "power_id": f"PWR-{tower_id}",
        "primary_source": tower.power_source or "Grid",
        "backup_type": "Battery + Generator" if tower.has_generator else "Battery Only",
        "battery_backup_hours": tower.battery_backup_hours or random.uniform(4, 24),
        "battery_capacity_ah": random.uniform(100, 500),
        "battery_voltage": random.choice([48, 48, 48, 24]),
        "battery_health_percent": random.uniform(80, 100),
        "battery_temperature_celsius": random.uniform(20, 35),
        "current_load_kw": random.uniform(0.5, tower.avg_power_consumption_kw * 1.2 if tower.avg_power_consumption_kw else 3),
        "max_load_kw": (tower.avg_power_consumption_kw or 2) * 1.5,
        "grid_status": random.choice(['connected', 'connected', 'connected', 'connected', 'unstable']),
        "grid_voltage": random.uniform(220, 240),
        "grid_frequency_hz": random.uniform(49.8, 50.2),
        "generator_status": "standby" if tower.has_generator else "not_installed",
        "generator_type": tower.generator_type or "N/A",
        "generator_fuel_level_percent": random.uniform(60, 100) if tower.has_generator else None,
        "generator_runtime_hours": random.randint(50, 2000) if tower.has_generator else None,
        "generator_last_test": (now - timedelta(days=random.randint(7, 30))).isoformat() if tower.has_generator else None,
        "ups_status": random.choice(['online', 'online', 'online', 'online', 'bypass']),
        "surge_protection_status": random.choice(['active', 'active', 'active', 'triggered']),
        "power_efficiency_percent": random.uniform(88, 98),
        "last_outage": (now - timedelta(days=random.randint(30, 365))).isoformat(),
        "total_outages_ytd": random.randint(0, 5),
    }

    # Generate BBU (Baseband Unit) data
    bbu_status_choices = ['operational'] * 8 + ['degraded'] + ['maintenance']
    bbu_unit = {
        "bbu_id": f"BBU-{tower_id}",
        "manufacturer": tower.manufacturer or random.choice(['Ericsson', 'Nokia', 'Huawei', 'Samsung']),
        "model": random.choice(['Baseband 6630', 'AirScale BBU', 'BBU5900', 'DUS4102']),
        "serial_number": f"BBU-SN-{random.randint(100000, 999999)}",
        "firmware_version": tower.firmware_version or f"v{random.randint(3,6)}.{random.randint(0,9)}.{random.randint(0,99)}",
        "baseband_version": tower.baseband_version or f"BB-{random.randint(5,12)}.{random.randint(0,9)}",
        "status": random.choice(bbu_status_choices),
        "cpu_utilization_percent": random.uniform(20, 80),
        "memory_utilization_percent": random.uniform(30, 75),
        "temperature_celsius": random.uniform(30, 55),
        "active_connections": random.randint(50, tower.capacity if tower.capacity else 500),
        "max_connections": tower.capacity or 1000,
        "processing_capacity_gbps": random.uniform(5, 25),
        "current_throughput_gbps": random.uniform(1, 15),
        "technologies_supported": tower.technology or ['4G', '5G'],
        "sectors_connected": num_sectors,
        "fronthaul_status": random.choice(['connected', 'connected', 'connected', 'degraded']),
        "backhaul_status": random.choice(['connected', 'connected', 'connected', 'degraded']),
        "backhaul_type": tower.backhaul_type or "Fiber",
        "backhaul_capacity_mbps": tower.backhaul_capacity_mbps or 1000,
        "last_reboot": (now - timedelta(days=random.randint(1, 90))).isoformat(),
        "uptime_hours": random.randint(24, 2160),
        "last_config_change": (now - timedelta(days=random.randint(1, 30))).isoformat(),
    }

    return {
        "tower_id": tower_id,
        "aau_units": aau_units,
        "bbu": bbu_unit,
        "hvac": hvac_unit,
        "power": power_system,
        "summary": {
            "total_aau": len(aau_units),
            "aau_status": "healthy" if all(a['status'] == 'operational' for a in aau_units) else "degraded",
            "bbu_status": bbu_unit['status'],
            "hvac_status": hvac_unit['status'],
            "power_status": power_system['grid_status'],
            "overall_health": "healthy" if (
                all(a['status'] == 'operational' for a in aau_units) and
                bbu_unit['status'] == 'operational' and
                hvac_unit['status'] == 'operational' and
                power_system['grid_status'] == 'connected'
            ) else "degraded"
        }
    }


@app.get(f"{settings.API_V1_STR}/towers/{{tower_id}}/equipment/history")
def get_tower_equipment_history(
    tower_id: str,
    days: int = Query(7, ge=1, le=30, description="Number of days of history"),
    db: Session = Depends(get_db)
):
    """Get 7-day historical equipment metrics for a tower (AAU, BBU, HVAC, Power trends)"""
    import random
    import math
    from datetime import datetime, timedelta

    # Check if tower exists
    tower_query = select(CellTowerModel).where(CellTowerModel.tower_id == tower_id)
    tower = db.execute(tower_query).scalar_one_or_none()
    if not tower:
        raise HTTPException(status_code=404, detail=f"Tower {tower_id} not found")

    # Use tower_id hash for consistent base random values
    seed = sum(ord(c) for c in tower_id)
    random.seed(seed)

    # Base values for this tower (consistent)
    base_aau_temp = random.uniform(30, 45)
    base_aau_efficiency = random.uniform(82, 95)
    base_bbu_cpu = random.uniform(35, 60)
    base_bbu_memory = random.uniform(40, 65)
    base_bbu_temp = random.uniform(35, 48)
    base_hvac_temp = random.uniform(20, 24)
    base_hvac_setpoint = random.uniform(21, 24)
    base_power_load = random.uniform(1.5, 3.5)
    base_power_max = base_power_load * random.uniform(1.3, 1.8)
    base_battery_health = random.uniform(82, 98)

    now = datetime.now()
    history = []

    # Generate hourly data points for the requested days
    # Use 4-hour intervals to keep data manageable (6 points per day)
    interval_hours = 4
    num_points = (days * 24) // interval_hours

    for i in range(num_points):
        hours_ago = i * interval_hours
        timestamp = now - timedelta(hours=hours_ago)

        # Add realistic time-based variations
        hour_of_day = timestamp.hour
        day_of_week = timestamp.weekday()

        # Daily cycle: higher load during business hours (8-18)
        daily_factor = 1.0 + 0.15 * math.sin((hour_of_day - 6) * math.pi / 12) if 6 <= hour_of_day <= 18 else 0.85

        # Weekly cycle: slightly lower on weekends
        weekly_factor = 0.9 if day_of_week >= 5 else 1.0

        # Add some random noise (seeded by timestamp for consistency)
        random.seed(seed + int(timestamp.timestamp()))
        noise = random.uniform(-0.1, 0.1)

        # Calculate values with variations
        load_factor = daily_factor * weekly_factor * (1 + noise)
        temp_factor = 1 + (load_factor - 1) * 0.3  # Temperature correlates with load

        # AAU metrics (average across units)
        aau_temp = base_aau_temp * temp_factor + random.uniform(-3, 3)
        aau_efficiency = base_aau_efficiency - (aau_temp - base_aau_temp) * 0.3 + random.uniform(-2, 2)
        aau_efficiency = max(70, min(99, aau_efficiency))

        # BBU metrics
        bbu_cpu = base_bbu_cpu * load_factor + random.uniform(-5, 5)
        bbu_cpu = max(15, min(95, bbu_cpu))
        bbu_memory = base_bbu_memory * (1 + noise * 0.5) + random.uniform(-3, 3)
        bbu_memory = max(25, min(90, bbu_memory))
        bbu_temp = base_bbu_temp * temp_factor + random.uniform(-2, 2)

        # HVAC metrics
        hvac_current_temp = base_hvac_temp + (load_factor - 1) * 8 + random.uniform(-1, 1)
        hvac_humidity = 40 + random.uniform(-8, 8)
        hvac_power = 800 * load_factor + random.uniform(-100, 100)

        # Power metrics
        power_load = base_power_load * load_factor + random.uniform(-0.2, 0.2)
        power_load = max(0.5, power_load)
        grid_voltage = 230 + random.uniform(-5, 5)
        battery_health = base_battery_health - (i * 0.002) + random.uniform(-0.5, 0.5)  # Slight degradation over time
        battery_health = max(70, min(100, battery_health))

        history.append({
            "timestamp": timestamp.isoformat(),
            "aau": {
                "avg_temperature_celsius": round(aau_temp, 1),
                "avg_efficiency_percent": round(aau_efficiency, 1),
                "units_operational": random.choice([3, 3, 3, 3, 2]) if random.random() > 0.1 else 2,
                "total_units": 3,
            },
            "bbu": {
                "cpu_utilization_percent": round(bbu_cpu, 1),
                "memory_utilization_percent": round(bbu_memory, 1),
                "temperature_celsius": round(bbu_temp, 1),
                "throughput_gbps": round(random.uniform(2, 12) * load_factor, 2),
            },
            "hvac": {
                "current_temp_celsius": round(hvac_current_temp, 1),
                "setpoint_celsius": round(base_hvac_setpoint, 1),
                "humidity_percent": round(hvac_humidity, 1),
                "power_consumption_watts": round(hvac_power, 0),
                "compressor_running": random.random() > 0.2,
            },
            "power": {
                "current_load_kw": round(power_load, 2),
                "max_load_kw": round(base_power_max, 2),
                "load_percent": round((power_load / base_power_max) * 100, 1),
                "grid_voltage": round(grid_voltage, 1),
                "battery_health_percent": round(battery_health, 1),
                "ups_on_battery": random.random() < 0.02,  # Rare
            },
        })

    # Calculate statistics for the period
    aau_temps = [h['aau']['avg_temperature_celsius'] for h in history]
    aau_effs = [h['aau']['avg_efficiency_percent'] for h in history]
    bbu_cpus = [h['bbu']['cpu_utilization_percent'] for h in history]
    bbu_mems = [h['bbu']['memory_utilization_percent'] for h in history]
    bbu_temps = [h['bbu']['temperature_celsius'] for h in history]
    hvac_temps = [h['hvac']['current_temp_celsius'] for h in history]
    power_loads = [h['power']['current_load_kw'] for h in history]
    battery_healths = [h['power']['battery_health_percent'] for h in history]

    def calc_stats(values):
        return {
            "min": round(min(values), 1),
            "max": round(max(values), 1),
            "avg": round(sum(values) / len(values), 1),
            "current": round(values[0], 1),  # Most recent
        }

    def calc_trend(values):
        """Calculate if trending up, down, or stable"""
        if len(values) < 2:
            return "stable"
        recent_avg = sum(values[:len(values)//4]) / (len(values)//4) if len(values) >= 4 else values[0]
        older_avg = sum(values[-(len(values)//4):]) / (len(values)//4) if len(values) >= 4 else values[-1]
        diff_percent = ((recent_avg - older_avg) / older_avg) * 100 if older_avg != 0 else 0
        if diff_percent > 5:
            return "increasing"
        elif diff_percent < -5:
            return "decreasing"
        return "stable"

    return {
        "tower_id": tower_id,
        "period_days": days,
        "data_points": len(history),
        "interval_hours": interval_hours,
        "generated_at": now.isoformat(),
        "history": history[::-1],  # Oldest first for charting
        "statistics": {
            "aau": {
                "temperature": {**calc_stats(aau_temps), "trend": calc_trend(aau_temps), "unit": "°C"},
                "efficiency": {**calc_stats(aau_effs), "trend": calc_trend(aau_effs), "unit": "%"},
            },
            "bbu": {
                "cpu_utilization": {**calc_stats(bbu_cpus), "trend": calc_trend(bbu_cpus), "unit": "%"},
                "memory_utilization": {**calc_stats(bbu_mems), "trend": calc_trend(bbu_mems), "unit": "%"},
                "temperature": {**calc_stats(bbu_temps), "trend": calc_trend(bbu_temps), "unit": "°C"},
            },
            "hvac": {
                "temperature": {**calc_stats(hvac_temps), "trend": calc_trend(hvac_temps), "unit": "°C"},
            },
            "power": {
                "load": {**calc_stats(power_loads), "trend": calc_trend(power_loads), "unit": "kW"},
                "battery_health": {**calc_stats(battery_healths), "trend": calc_trend(battery_healths), "unit": "%"},
            },
        },
    }


# =============================================================================
# CORE NETWORK ELEMENTS (CHQ) ENDPOINTS
# =============================================================================

# Geographic regions and providers
GEOGRAPHIC_REGIONS = ["USA", "CANADA", "IRELAND", "UK", "EUROPE", "AFRICA", "MIDDLE_EAST", "APAC", "AUSTRALIA_NZ"]

REGION_PROVIDERS = {
    "USA": ["StarLink Mobile", "Liberty Wireless", "Eagle Telecom", "Frontier Connect"],
    "CANADA": ["Maple Communications", "Northern Bell", "Aurora Wireless", "Pacific Link"],
    "IRELAND": ["Celtic Mobile", "Emerald Telecom", "Shannon Communications", "Dublin Connect"],
    "UK": ["Crown Mobile", "Thames Telecom", "Highland Communications", "London Link"],
    "EUROPE": ["EuroTel", "Continental Mobile", "Alpine Communications", "Nordic Connect"],
    "AFRICA": ["Savanna Mobile", "Sahara Telecom", "Victoria Communications", "Cairo Connect"],
    "MIDDLE_EAST": ["Desert Mobile", "Oasis Telecom", "Gulf Communications", "Emirates Connect"],
    "APAC": ["Pacific Mobile", "Dragon Telecom", "Lotus Communications", "Sakura Connect"],
    "AUSTRALIA_NZ": ["Outback Mobile", "Southern Cross Telecom", "Kiwi Communications", "Pacific Connect"],
}

REGION_DC_CITIES = {
    "USA": [("New York", "US", 40.7128, -74.0060), ("Los Angeles", "US", 34.0522, -118.2437), ("Chicago", "US", 41.8781, -87.6298), ("Dallas", "US", 32.7767, -96.7970)],
    "CANADA": [("Toronto", "CA", 43.6532, -79.3832), ("Vancouver", "CA", 49.2827, -123.1207), ("Montreal", "CA", 45.5017, -73.5673)],
    "IRELAND": [("Dublin", "IE", 53.3498, -6.2603), ("Cork", "IE", 51.8985, -8.4756)],
    "UK": [("London", "GB", 51.5074, -0.1278), ("Manchester", "GB", 53.4808, -2.2426), ("Edinburgh", "GB", 55.9533, -3.1883)],
    "EUROPE": [("Frankfurt", "DE", 50.1109, 8.6821), ("Paris", "FR", 48.8566, 2.3522), ("Amsterdam", "NL", 52.3676, 4.9041)],
    "AFRICA": [("Johannesburg", "ZA", -26.2041, 28.0473), ("Cairo", "EG", 30.0444, 31.2357), ("Lagos", "NG", 6.5244, 3.3792)],
    "MIDDLE_EAST": [("Dubai", "AE", 25.2048, 55.2708), ("Riyadh", "SA", 24.7136, 46.6753)],
    "APAC": [("Singapore", "SG", 1.3521, 103.8198), ("Tokyo", "JP", 35.6762, 139.6503), ("Hong Kong", "HK", 22.3193, 114.1694), ("Mumbai", "IN", 19.0760, 72.8777)],
    "AUSTRALIA_NZ": [("Sydney", "AU", -33.8688, 151.2093), ("Melbourne", "AU", -37.8136, 144.9631), ("Auckland", "NZ", -36.8485, 174.7633)],
}


@app.get(f"{settings.API_V1_STR}/core-network/summary")
def get_core_network_summary(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get summary statistics for all core network elements"""
    import random

    # Generate deterministic data
    random.seed(42)

    # Filter regions and providers
    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    summary = {
        "total_data_centers": 0,
        "total_mscs": 0,
        "total_sgws": 0,
        "total_pgws": 0,
        "total_mmes": 0,
        "total_hlrs": 0,
        "total_smscs": 0,
        "health_summary": {
            "operational": 0,
            "degraded": 0,
            "maintenance": 0,
            "failed": 0,
        },
        "by_region": {},
    }

    for reg in regions:
        reg_providers = [provider] if provider and provider in REGION_PROVIDERS.get(reg, []) else REGION_PROVIDERS.get(reg, [])

        # Count elements per region
        dc_count = len(REGION_DC_CITIES.get(reg, []))
        msc_count = dc_count * 2
        sgw_count = dc_count * 3
        pgw_count = dc_count * 2
        mme_count = dc_count * 4
        hlr_count = dc_count * 2
        smsc_count = dc_count * 2

        summary["total_data_centers"] += dc_count
        summary["total_mscs"] += msc_count
        summary["total_sgws"] += sgw_count
        summary["total_pgws"] += pgw_count
        summary["total_mmes"] += mme_count
        summary["total_hlrs"] += hlr_count
        summary["total_smscs"] += smsc_count

        # Generate health statuses
        total_elements = dc_count + msc_count + sgw_count + pgw_count + mme_count + hlr_count + smsc_count
        random.seed(hash(reg) + 42)
        operational = int(total_elements * 0.85)
        degraded = int(total_elements * 0.08)
        maintenance = int(total_elements * 0.05)
        failed = total_elements - operational - degraded - maintenance

        summary["health_summary"]["operational"] += operational
        summary["health_summary"]["degraded"] += degraded
        summary["health_summary"]["maintenance"] += maintenance
        summary["health_summary"]["failed"] += max(0, failed)

        summary["by_region"][reg] = {
            "data_centers": dc_count,
            "mscs": msc_count,
            "sgws": sgw_count,
            "pgws": pgw_count,
            "mmes": mme_count,
            "hlrs": hlr_count,
            "smscs": smsc_count,
            "providers": reg_providers,
        }

    return summary


@app.get(f"{settings.API_V1_STR}/core-network/data-centers")
def get_data_centers(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all data centers (CHQs) with their hosted elements"""
    import random
    from datetime import datetime, timedelta

    data_centers = []
    dc_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:  # 2 DCs per city per provider
                random.seed(hash(f"{city}-{prov}") + 42)

                # Determine status
                status_roll = random.random()
                if status_roll < 0.85:
                    status = "operational"
                elif status_roll < 0.93:
                    status = "degraded"
                elif status_roll < 0.98:
                    status = "maintenance"
                else:
                    status = "failed"

                dc = {
                    "dc_id": f"DC-{reg[:3]}-{dc_id_counter:04d}",
                    "region": reg,
                    "provider": prov,
                    "name": f"{city} {prov} Data Center",
                    "location": f"{city}, {country}",
                    "city": city,
                    "country": country,
                    "latitude": lat + random.uniform(-0.1, 0.1),
                    "longitude": lon + random.uniform(-0.1, 0.1),
                    "tier": random.choice(["Tier 3", "Tier 3", "Tier 4", "Tier 4"]),
                    "status": status,

                    # Infrastructure
                    "total_rack_units": random.randint(500, 2000),
                    "used_rack_units": random.randint(300, 1500),
                    "power_capacity_mw": round(random.uniform(5, 25), 1),
                    "current_power_mw": round(random.uniform(3, 20), 1),
                    "cooling_capacity_mw": round(random.uniform(3, 15), 1),
                    "pue": round(random.uniform(1.2, 1.8), 2),

                    # Network Elements Hosted
                    "hosted_elements": {
                        "mscs": random.randint(1, 4),
                        "sgws": random.randint(2, 6),
                        "pgws": random.randint(1, 4),
                        "mmes": random.randint(2, 8),
                        "hlrs": random.randint(1, 3),
                        "smscs": random.randint(1, 3),
                    },

                    # Connectivity
                    "network_uplinks_gbps": random.choice([100, 200, 400, 800]),
                    "current_network_utilization_percent": round(random.uniform(30, 80), 1),
                    "connected_regions": random.sample([r for r in GEOGRAPHIC_REGIONS if r != reg], min(3, len(GEOGRAPHIC_REGIONS) - 1)),

                    # Hardware
                    "total_servers": random.randint(200, 1000),
                    "active_servers": random.randint(180, 950),
                    "avg_cpu_utilization": round(random.uniform(35, 75), 1),
                    "avg_memory_utilization": round(random.uniform(40, 80), 1),
                    "avg_storage_utilization": round(random.uniform(50, 85), 1),

                    # Environmental
                    "avg_temperature_celsius": round(random.uniform(18, 24), 1),
                    "avg_humidity_percent": round(random.uniform(40, 55), 1),
                    "ups_status": random.choice(["online", "online", "online", "on_battery", "bypass"]),
                    "generator_status": random.choice(["standby", "standby", "standby", "running", "maintenance"]),

                    # Timestamps
                    "commissioned_date": (datetime.now() - timedelta(days=random.randint(365, 3650))).isoformat(),
                    "last_maintenance": (datetime.now() - timedelta(days=random.randint(7, 90))).isoformat(),
                }

                data_centers.append(dc)
                dc_id_counter += 1

    return {
        "total": len(data_centers),
        "data_centers": data_centers,
    }


@app.get(f"{settings.API_V1_STR}/core-network/mscs")
def get_mscs(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Mobile Switching Centers (MSCs)"""
    import random
    from datetime import datetime, timedelta

    mscs = []
    msc_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 2 MSCs per data center location
                for i in range(2):
                    random.seed(hash(f"msc-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_calls = random.randint(50000, 200000)
                    active_calls = int(max_calls * random.uniform(0.3, 0.85))

                    msc = {
                        "msc_id": f"MSC-{reg[:3]}-{msc_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} MSC-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_call_capacity": max_calls,
                        "active_calls": active_calls,
                        "call_utilization_percent": round((active_calls / max_calls) * 100, 1),
                        "max_subscribers": max_calls * 10,
                        "registered_subscribers": int(max_calls * 10 * random.uniform(0.6, 0.9)),

                        # Performance
                        "call_setup_success_rate": round(random.uniform(97, 99.9), 2),
                        "call_completion_rate": round(random.uniform(95, 99.5), 2),
                        "avg_call_duration_seconds": round(random.uniform(120, 300), 0),
                        "handover_success_rate": round(random.uniform(96, 99.8), 2),
                        "failed_calls_24h": random.randint(50, 500),

                        # Hardware
                        "cpu_utilization": round(random.uniform(30, 75), 1),
                        "memory_utilization": round(random.uniform(40, 80), 1),
                        "disk_utilization": round(random.uniform(45, 75), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(30, 365))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 15))).isoformat(),
                    }

                    mscs.append(msc)
                    msc_id_counter += 1

    return {"total": len(mscs), "mscs": mscs}


@app.get(f"{settings.API_V1_STR}/core-network/sgws")
def get_sgws(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Serving Gateways (S-GWs)"""
    import random
    from datetime import datetime, timedelta

    sgws = []
    sgw_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 3 SGWs per data center location
                for i in range(3):
                    random.seed(hash(f"sgw-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_bearers = random.randint(100000, 500000)
                    active_bearers = int(max_bearers * random.uniform(0.4, 0.85))
                    max_throughput = random.uniform(40, 100)

                    sgw = {
                        "sgw_id": f"SGW-{reg[:3]}-{sgw_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} S-GW-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_bearers": max_bearers,
                        "active_bearers": active_bearers,
                        "bearer_utilization_percent": round((active_bearers / max_bearers) * 100, 1),
                        "max_throughput_gbps": round(max_throughput, 1),
                        "current_throughput_gbps": round(max_throughput * random.uniform(0.3, 0.8), 2),

                        # Performance
                        "gtp_tunnel_setup_success_rate": round(random.uniform(98, 99.95), 2),
                        "avg_latency_ms": round(random.uniform(5, 25), 1),
                        "packet_loss_rate": round(random.uniform(0.01, 0.5), 3),
                        "failed_bearer_setups_24h": random.randint(20, 300),

                        # Hardware
                        "cpu_utilization": round(random.uniform(35, 80), 1),
                        "memory_utilization": round(random.uniform(40, 75), 1),
                        "network_utilization_percent": round(random.uniform(30, 70), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(30, 180))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    sgws.append(sgw)
                    sgw_id_counter += 1

    return {"total": len(sgws), "sgws": sgws}


@app.get(f"{settings.API_V1_STR}/core-network/pgws")
def get_pgws(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Packet Data Network Gateways (P-GWs)"""
    import random
    from datetime import datetime, timedelta

    pgws = []
    pgw_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 2 PGWs per data center location
                for i in range(2):
                    random.seed(hash(f"pgw-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_sessions = random.randint(200000, 1000000)
                    active_sessions = int(max_sessions * random.uniform(0.35, 0.8))
                    max_throughput = random.uniform(100, 400)
                    total_ips = random.randint(500000, 2000000)

                    pgw = {
                        "pgw_id": f"PGW-{reg[:3]}-{pgw_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} P-GW-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_sessions": max_sessions,
                        "active_sessions": active_sessions,
                        "session_utilization_percent": round((active_sessions / max_sessions) * 100, 1),
                        "max_throughput_gbps": round(max_throughput, 1),
                        "current_throughput_gbps": round(max_throughput * random.uniform(0.25, 0.75), 2),

                        # Performance
                        "session_setup_success_rate": round(random.uniform(98, 99.9), 2),
                        "avg_latency_ms": round(random.uniform(8, 35), 1),
                        "packet_loss_rate": round(random.uniform(0.01, 0.3), 3),
                        "failed_sessions_24h": random.randint(50, 500),

                        # IP Pool
                        "total_ip_pool": total_ips,
                        "assigned_ips": int(total_ips * random.uniform(0.5, 0.85)),
                        "ip_utilization_percent": round(random.uniform(50, 85), 1),

                        # Hardware
                        "cpu_utilization": round(random.uniform(35, 75), 1),
                        "memory_utilization": round(random.uniform(40, 80), 1),
                        "network_utilization_percent": round(random.uniform(35, 75), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(30, 180))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    pgws.append(pgw)
                    pgw_id_counter += 1

    return {"total": len(pgws), "pgws": pgws}


@app.get(f"{settings.API_V1_STR}/core-network/mmes")
def get_mmes(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Mobility Management Entities (MMEs)"""
    import random
    from datetime import datetime, timedelta

    mmes = []
    mme_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 4 MMEs per data center location
                for i in range(4):
                    random.seed(hash(f"mme-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_ues = random.randint(100000, 500000)
                    connected_ues = int(max_ues * random.uniform(0.4, 0.85))

                    mme = {
                        "mme_id": f"MME-{reg[:3]}-{mme_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} MME-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_ue_capacity": max_ues,
                        "connected_ues": connected_ues,
                        "ue_utilization_percent": round((connected_ues / max_ues) * 100, 1),
                        "max_enbs": random.randint(500, 2000),
                        "connected_enbs_count": random.randint(300, 1500),

                        # Performance
                        "attach_success_rate": round(random.uniform(97, 99.9), 2),
                        "handover_success_rate": round(random.uniform(96, 99.8), 2),
                        "paging_success_rate": round(random.uniform(98, 99.95), 2),
                        "avg_attach_latency_ms": round(random.uniform(50, 200), 1),
                        "failed_attaches_24h": random.randint(100, 1000),

                        # Hardware
                        "cpu_utilization": round(random.uniform(35, 75), 1),
                        "memory_utilization": round(random.uniform(40, 80), 1),
                        "signaling_load_percent": round(random.uniform(30, 70), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(30, 180))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    mmes.append(mme)
                    mme_id_counter += 1

    return {"total": len(mmes), "mmes": mmes}


@app.get(f"{settings.API_V1_STR}/core-network/hlrs")
def get_hlrs(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Home Location Registers (HLRs)"""
    import random
    from datetime import datetime, timedelta

    hlrs = []
    hlr_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 2 HLRs per data center location
                for i in range(2):
                    random.seed(hash(f"hlr-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.90 else "degraded" if status_roll < 0.96 else "maintenance" if status_roll < 0.99 else "failed"

                    max_subs = random.randint(1000000, 10000000)
                    active_subs = int(max_subs * random.uniform(0.6, 0.9))

                    hlr = {
                        "hlr_id": f"HLR-{reg[:3]}-{hlr_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} HLR-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_subscribers": max_subs,
                        "active_subscribers": active_subs,
                        "subscriber_utilization": round((active_subs / max_subs) * 100, 1),

                        # Performance
                        "query_rate_per_second": random.randint(5000, 50000),
                        "avg_response_time_ms": round(random.uniform(2, 15), 1),
                        "failed_queries_24h": random.randint(10, 200),
                        "location_update_rate": random.randint(1000, 10000),

                        # Replication
                        "replication_status": random.choice(["synced", "synced", "synced", "syncing", "out_of_sync"]),
                        "replica_lag_ms": random.randint(0, 100) if random.random() > 0.1 else random.randint(100, 500),

                        # Hardware
                        "cpu_utilization": round(random.uniform(30, 70), 1),
                        "memory_utilization": round(random.uniform(45, 85), 1),
                        "disk_utilization": round(random.uniform(50, 80), 1),

                        # Timestamps
                        "last_backup": (datetime.now() - timedelta(hours=random.randint(1, 24))).isoformat(),
                        "last_sync": (datetime.now() - timedelta(minutes=random.randint(1, 30))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    hlrs.append(hlr)
                    hlr_id_counter += 1

    return {"total": len(hlrs), "hlrs": hlrs}


@app.get(f"{settings.API_V1_STR}/core-network/smscs")
def get_smscs(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all SMS Centers (SMSCs)"""
    import random
    from datetime import datetime, timedelta

    smscs = []
    smsc_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 2 SMSCs per data center location
                for i in range(2):
                    random.seed(hash(f"smsc-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_tps = random.randint(5000, 50000)
                    current_tps = int(max_tps * random.uniform(0.3, 0.8))
                    max_queue = random.randint(100000, 1000000)

                    smsc = {
                        "smsc_id": f"SMSC-{reg[:3]}-{smsc_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} SMSC-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_tps": max_tps,
                        "current_tps": current_tps,
                        "tps_utilization_percent": round((current_tps / max_tps) * 100, 1),
                        "queue_depth": random.randint(100, 50000),
                        "max_queue_depth": max_queue,

                        # Performance
                        "delivery_success_rate": round(random.uniform(97, 99.9), 2),
                        "avg_delivery_time_ms": round(random.uniform(500, 5000), 0),
                        "pending_messages": random.randint(1000, 100000),
                        "failed_messages_24h": random.randint(100, 5000),

                        # Hardware
                        "cpu_utilization": round(random.uniform(30, 70), 1),
                        "memory_utilization": round(random.uniform(40, 75), 1),
                        "storage_utilization": round(random.uniform(35, 70), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(7, 90))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    smscs.append(smsc)
                    smsc_id_counter += 1

    return {"total": len(smscs), "smscs": smscs}


@app.get(f"{settings.API_V1_STR}/core-network/all")
def get_all_core_network_elements(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all core network elements in one call"""
    return {
        "summary": get_core_network_summary(region, provider, db),
        "data_centers": get_data_centers(region, provider, db),
        "mscs": get_mscs(region, provider, db),
        "sgws": get_sgws(region, provider, db),
        "pgws": get_pgws(region, provider, db),
        "mmes": get_mmes(region, provider, db),
        "hlrs": get_hlrs(region, provider, db),
        "smscs": get_smscs(region, provider, db),
    }


# =============================================================================
# AI INSIGHTS ENDPOINTS - Autonomous Network Analysis
# =============================================================================

from .models import AIInsightModel
from .schemas import AIInsight as AIInsightSchema, AIInsightListResponse

# Cache for insights - regenerated every 30 seconds
_insights_cache = {
    "insights": [],
    "generated_at": None,
    "expires_at": None,
}


@app.get(f"{settings.API_V1_STR}/ai/insights", response_model=AIInsightListResponse)
def get_ai_insights(
    severity: Optional[str] = Query(None, description="Filter by severity (info, warning, critical)"),
    insight_type: Optional[str] = Query(None, description="Filter by insight type"),
    tower_id: Optional[str] = Query(None, description="Filter by affected tower ID"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of insights to return"),
    regenerate: bool = Query(False, description="Force regeneration of insights"),
    db: Session = Depends(get_db),
):
    """
    Get AI-generated insights about network state.

    Insights are rule-based analysis that runs automatically and doesn't require LLM.
    They analyze patterns across towers, alerts, actions, and sensor data to provide
    actionable recommendations.

    Categories include:
    - Network health overview (30-day trends)
    - Maintenance analysis (overdue, upcoming)
    - Equipment lifecycle analysis
    - Regional health distribution
    - Technology coverage analysis
    - Power and redundancy alerts
    - Equipment component health
    - Antenna alignment issues
    - Environmental conditions
    - Alert pattern detection
    - Self-healing effectiveness
    """
    from datetime import datetime
    from .ai_insights import generate_rule_based_insights

    now = datetime.utcnow()

    # Check if we need to regenerate insights
    cache_valid = (
        _insights_cache["expires_at"] is not None
        and _insights_cache["expires_at"] > now
        and not regenerate
    )

    if not cache_valid:
        # Generate fresh insights
        try:
            insights = generate_rule_based_insights(db)
            _insights_cache["insights"] = insights
            _insights_cache["generated_at"] = now
            _insights_cache["expires_at"] = now + timedelta(seconds=30)
            print(f"📊 Generated {len(insights)} AI insights")
        except Exception as e:
            logger.error(f"Failed to generate insights: {e}", exc_info=True)
            # Return cached insights if available, otherwise empty list
            if not _insights_cache["insights"]:
                return {
                    "total": 0,
                    "items": [],
                    "generated_at": now,
                }

    insights = _insights_cache["insights"]

    # Apply filters
    if severity:
        insights = [i for i in insights if i.severity == severity]
    if insight_type:
        insights = [i for i in insights if i.insight_type.value == insight_type]
    if tower_id:
        insights = [i for i in insights if tower_id in i.affected_tower_ids]

    # Convert to response format
    result_items = []
    for insight in insights[:limit]:
        result_items.append({
            "id": hash(insight.id) % 1000000,  # Generate a numeric ID
            "insight_id": insight.id,
            "insight_type": insight.insight_type.value,
            "severity": insight.severity,
            "title": insight.title,
            "description": insight.description,
            "recommendation": insight.recommendation,
            "confidence": insight.confidence,
            "affected_tower_ids": insight.affected_tower_ids[:100],  # Limit for response size
            "related_alert_ids": insight.related_alert_ids[:50],
            "metadata": insight.metadata,
            "expires_at": insight.expires_at.isoformat() if insight.expires_at else None,
            "created_at": insight.timestamp,
        })

    return {
        "total": len(result_items),
        "items": result_items,
        "generated_at": _insights_cache["generated_at"] or now,
    }


@app.get(f"{settings.API_V1_STR}/ai/status")
def get_ai_status(db: Session = Depends(get_db)):
    """
    Get status of the autonomous AI analysis system.

    Returns current state of insights generation, analysis queue, and action plans.
    """
    from datetime import datetime

    now = datetime.utcnow()

    # Count active insights
    insights_count = len(_insights_cache.get("insights", []))

    # Check LLM config for enabled status
    llm_query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    llm_result = db.execute(llm_query)
    llm_config = llm_result.scalar_one_or_none()
    llm_enabled = llm_config.enabled if llm_config else False

    # Count active analyses and plans
    from .models import AIAlertAnalysisModel, AIActionPlanModel

    # Get analysis counts
    try:
        analysis_count = db.execute(
            select(func.count(AIAlertAnalysisModel.id))
        ).scalar() or 0
    except:
        analysis_count = 0

    # Get plan counts
    try:
        pending_plans = db.execute(
            select(func.count(AIActionPlanModel.id)).where(
                AIActionPlanModel.status == 'pending'
            )
        ).scalar() or 0
        executing_plans = db.execute(
            select(func.count(AIActionPlanModel.id)).where(
                AIActionPlanModel.status == 'executing'
            )
        ).scalar() or 0
        completed_24h = db.execute(
            select(func.count(AIActionPlanModel.id)).where(
                AIActionPlanModel.status == 'completed',
                AIActionPlanModel.completed_at >= now - timedelta(hours=24)
            )
        ).scalar() or 0
        failed_24h = db.execute(
            select(func.count(AIActionPlanModel.id)).where(
                AIActionPlanModel.status == 'failed',
                AIActionPlanModel.completed_at >= now - timedelta(hours=24)
            )
        ).scalar() or 0
    except:
        pending_plans = 0
        executing_plans = 0
        completed_24h = 0
        failed_24h = 0

    return {
        "enabled": True,  # Rule-based insights always enabled
        "llm_enabled": llm_enabled,
        "insights_count": insights_count,
        "insights_last_generated": _insights_cache.get("generated_at"),
        "insights_expires_at": _insights_cache.get("expires_at"),
        "active_analyses": analysis_count,
        "pending_plans": pending_plans,
        "executing_plans": executing_plans,
        "completed_plans_24h": completed_24h,
        "failed_plans_24h": failed_24h,
        "timestamp": now.isoformat(),
    }


# =============================================================================
# AI ALERT ANALYSIS ENDPOINTS
# =============================================================================

from .models import AIAlertAnalysisModel
from .schemas import AIAlertAnalysis as AIAlertAnalysisSchema, AIAlertAnalysisListResponse

# Cache for recent analyses
_analysis_cache: Dict[str, Dict[str, Any]] = {}


@app.post(f"{settings.API_V1_STR}/ai/analyze/{{alert_id}}")
async def analyze_alert_endpoint(
    alert_id: str,
    use_llm: bool = Query(True, description="Use LLM analysis (if available) vs rule-based only"),
    db: Session = Depends(get_db),
):
    """
    Trigger AI analysis for a specific alert.

    This can be called manually or is triggered automatically when alerts are generated.

    Returns the analysis result including:
    - Root cause analysis
    - Recommendations
    - Confidence score
    - Whether to execute autonomously
    - Urgency score
    """
    from .ai_analyzer import analyze_alert_with_llm, analyze_alert_rule_based, get_llm_config

    # Check if alert exists
    alert_query = select(AlertModel).where(AlertModel.alert_id == alert_id)
    alert = db.execute(alert_query).scalar_one_or_none()

    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")

    # Perform analysis
    analysis = None
    if use_llm:
        llm_config = get_llm_config(db)
        if llm_config:
            analysis = await analyze_alert_with_llm(db, alert_id)

    if not analysis:
        # Fall back to rule-based
        analysis = analyze_alert_rule_based(db, alert_id)

    if not analysis:
        raise HTTPException(status_code=500, detail="Analysis failed")

    # Store in database
    try:
        max_id_result = db.execute(select(func.max(AIAlertAnalysisModel.id)))
        next_id = (max_id_result.scalar() or 0) + 1

        analysis_record = AIAlertAnalysisModel(
            id=next_id,
            analysis_id=f"analysis-{uuid.uuid4().hex[:12]}",
            alert_id=alert_id,
            tower_id=analysis.tower_id,
            summary=analysis.summary,
            root_cause=analysis.root_cause,
            recommendations=analysis.recommendations,
            confidence=analysis.confidence,
            reasoning=analysis.reasoning,
            should_execute_autonomously=analysis.should_execute_autonomously,
            urgency_score=analysis.urgency_score,
            sensor_data_used=analysis.sensor_data_used,
        )
        db.add(analysis_record)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to store analysis: {e}")

    return {
        "alert_id": alert_id,
        "tower_id": analysis.tower_id,
        "summary": analysis.summary,
        "root_cause": analysis.root_cause,
        "recommendations": analysis.recommendations,
        "confidence": analysis.confidence,
        "reasoning": analysis.reasoning,
        "should_execute_autonomously": analysis.should_execute_autonomously,
        "urgency_score": analysis.urgency_score,
        "sensor_data_used": analysis.sensor_data_used,
        "analysis_time_ms": analysis.analysis_time_ms,
    }


@app.get(f"{settings.API_V1_STR}/ai/analyses")
def get_analyses(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    alert_id: Optional[str] = Query(None, description="Filter by alert ID"),
    tower_id: Optional[str] = Query(None, description="Filter by tower ID"),
    autonomous_only: bool = Query(False, description="Only show analyses recommending autonomous execution"),
    db: Session = Depends(get_db),
):
    """
    Get recent AI analyses with filtering.
    """
    query = select(AIAlertAnalysisModel)

    if alert_id:
        query = query.where(AIAlertAnalysisModel.alert_id == alert_id)
    if tower_id:
        query = query.where(AIAlertAnalysisModel.tower_id == tower_id)
    if autonomous_only:
        query = query.where(AIAlertAnalysisModel.should_execute_autonomously == True)

    query = query.order_by(AIAlertAnalysisModel.created_at.desc())

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = db.execute(count_query).scalar() or 0

    # Get paginated results
    query = query.offset(skip).limit(limit)
    results = db.execute(query).scalars().all()

    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "analysis_id": r.analysis_id,
                "alert_id": r.alert_id,
                "tower_id": r.tower_id,
                "summary": r.summary,
                "root_cause": r.root_cause,
                "recommendations": r.recommendations,
                "confidence": r.confidence,
                "reasoning": r.reasoning,
                "should_execute_autonomously": r.should_execute_autonomously,
                "urgency_score": r.urgency_score,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in results
        ],
    }


@app.get(f"{settings.API_V1_STR}/ai/analyses/{{analysis_id}}")
def get_analysis(analysis_id: str, db: Session = Depends(get_db)):
    """
    Get a specific analysis by ID.
    """
    query = select(AIAlertAnalysisModel).where(
        AIAlertAnalysisModel.analysis_id == analysis_id
    )
    result = db.execute(query).scalar_one_or_none()

    if not result:
        raise HTTPException(status_code=404, detail=f"Analysis {analysis_id} not found")

    return {
        "id": result.id,
        "analysis_id": result.analysis_id,
        "alert_id": result.alert_id,
        "tower_id": result.tower_id,
        "summary": result.summary,
        "root_cause": result.root_cause,
        "recommendations": result.recommendations,
        "confidence": result.confidence,
        "reasoning": result.reasoning,
        "should_execute_autonomously": result.should_execute_autonomously,
        "urgency_score": result.urgency_score,
        "sensor_data_used": result.sensor_data_used,
        "created_at": result.created_at.isoformat() if result.created_at else None,
    }


# =============================================================================
# AI ACTION PLAN ENDPOINTS
# =============================================================================

from .models import AIActionPlanModel
from .schemas import AIActionPlan as AIActionPlanSchema, AIActionPlanListResponse


@app.get(f"{settings.API_V1_STR}/ai/plans")
def get_action_plans(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = Query(None, description="Filter by status (pending, executing, completed, failed)"),
    tower_id: Optional[str] = Query(None, description="Filter by tower ID"),
    priority: Optional[str] = Query(None, description="Filter by priority (low, medium, high, critical)"),
    db: Session = Depends(get_db),
):
    """
    Get AI action plans with filtering.
    """
    query = select(AIActionPlanModel)

    if status:
        query = query.where(AIActionPlanModel.status == status)
    if tower_id:
        query = query.where(AIActionPlanModel.tower_id == tower_id)
    if priority:
        query = query.where(AIActionPlanModel.priority == priority)

    query = query.order_by(AIActionPlanModel.created_at.desc())

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = db.execute(count_query).scalar() or 0

    # Get paginated results
    query = query.offset(skip).limit(limit)
    results = db.execute(query).scalars().all()

    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "plan_id": r.plan_id,
                "alert_id": r.alert_id,
                "tower_id": r.tower_id,
                "analysis_id": r.analysis_id,
                "root_cause": r.root_cause,
                "priority": r.priority,
                "status": r.status,
                "steps": r.steps,
                "current_step_index": r.current_step_index,
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                "success": r.success,
                "created_actions": r.created_actions,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in results
        ],
    }


@app.get(f"{settings.API_V1_STR}/ai/plans/{{plan_id}}")
def get_action_plan(plan_id: str, db: Session = Depends(get_db)):
    """
    Get a specific action plan by ID.
    """
    query = select(AIActionPlanModel).where(
        AIActionPlanModel.plan_id == plan_id
    )
    result = db.execute(query).scalar_one_or_none()

    if not result:
        raise HTTPException(status_code=404, detail=f"Action plan {plan_id} not found")

    return {
        "id": result.id,
        "plan_id": result.plan_id,
        "alert_id": result.alert_id,
        "tower_id": result.tower_id,
        "analysis_id": result.analysis_id,
        "root_cause": result.root_cause,
        "priority": result.priority,
        "status": result.status,
        "steps": result.steps,
        "current_step_index": result.current_step_index,
        "started_at": result.started_at.isoformat() if result.started_at else None,
        "completed_at": result.completed_at.isoformat() if result.completed_at else None,
        "execution_log": result.execution_log,
        "failure_reason": result.failure_reason,
        "success": result.success,
        "created_actions": result.created_actions,
        "created_at": result.created_at.isoformat() if result.created_at else None,
        "updated_at": result.updated_at.isoformat() if result.updated_at else None,
    }


@app.post(f"{settings.API_V1_STR}/ai/plans/{{plan_id}}/cancel")
def cancel_action_plan(plan_id: str, db: Session = Depends(get_db)):
    """
    Cancel a pending or executing action plan.
    """
    query = select(AIActionPlanModel).where(
        AIActionPlanModel.plan_id == plan_id
    )
    plan = db.execute(query).scalar_one_or_none()

    if not plan:
        raise HTTPException(status_code=404, detail=f"Action plan {plan_id} not found")

    if plan.status in ("completed", "failed", "cancelled"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel plan with status: {plan.status}")

    plan.status = "cancelled"
    plan.completed_at = datetime.utcnow()
    plan.failure_reason = "Cancelled by user"

    db.commit()

    return {"message": f"Plan {plan_id} cancelled", "status": "cancelled"}


@app.post(f"{settings.API_V1_STR}/ai/analyze-and-execute/{{alert_id}}")
async def analyze_and_execute_alert(
    alert_id: str,
    execute: bool = Query(True, description="Execute the plan after analysis"),
    db: Session = Depends(get_db),
):
    """
    Trigger full AI analysis and autonomous execution for an alert.

    This is the main endpoint for triggering the complete autonomous healing flow:
    1. Analyze alert with AI
    2. Create action plan
    3. Execute plan (if execute=True)
    """
    from .ai_analyzer import analyze_new_alert
    from .autonomous_executor import create_action_plan, execute_plan, save_plan_to_db

    # Check if alert exists
    alert_query = select(AlertModel).where(AlertModel.alert_id == alert_id)
    alert = db.execute(alert_query).scalar_one_or_none()

    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")

    # Perform analysis
    analysis = await analyze_new_alert(db, alert_id)

    if not analysis:
        raise HTTPException(status_code=500, detail="Analysis failed")

    # Create action plan
    plan = await create_action_plan(db, analysis)

    if not plan:
        return {
            "analysis": {
                "alert_id": analysis.alert_id,
                "summary": analysis.summary,
                "root_cause": analysis.root_cause,
                "recommendations": analysis.recommendations,
                "confidence": analysis.confidence,
                "should_execute_autonomously": analysis.should_execute_autonomously,
            },
            "plan": None,
            "message": "Analysis complete, but no action plan created",
        }

    # Save plan to database
    save_plan_to_db(db, plan)

    # Execute if requested and autonomous execution is recommended
    if execute and analysis.should_execute_autonomously:
        await execute_plan(db, plan)
        save_plan_to_db(db, plan)

    return {
        "analysis": {
            "alert_id": analysis.alert_id,
            "summary": analysis.summary,
            "root_cause": analysis.root_cause,
            "recommendations": analysis.recommendations,
            "confidence": analysis.confidence,
            "should_execute_autonomously": analysis.should_execute_autonomously,
            "urgency_score": analysis.urgency_score,
        },
        "plan": plan.to_dict(),
        "executed": execute and analysis.should_execute_autonomously,
    }


# ===== SLA MANAGEMENT ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/sla/config", response_model=SLAConfig)
def get_sla_config(db: Session = Depends(get_db)):
    """
    Get current SLA configuration.
    Returns default configuration if none exists.
    """
    query = select(SLAConfigModel).where(SLAConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        # Create and persist default configuration
        config = SLAConfigModel(
            id=1,
            config_key="default",
            uptime_target_percent=99.9,
            max_outage_duration_minutes=30,
            max_monthly_downtime_minutes=43,
            max_latency_ms=50.0,
            latency_p95_target_ms=30.0,
            latency_p99_target_ms=100.0,
            min_call_success_rate=99.0,
            max_call_drop_rate=1.0,
            max_packet_loss_percent=0.5,
            min_throughput_mbps=10.0,
            critical_response_minutes=15,
            warning_response_minutes=60,
            resolution_target_hours=4,
            revenue_per_user_per_hour=0.50,
            cost_per_outage_minute=1000.0,
            sla_breach_penalty_percent=10.0,
            warning_threshold_percent=90.0,
            critical_threshold_percent=95.0,
        )
        db.add(config)
        db.commit()
        db.refresh(config)

    return config


@app.post(f"{settings.API_V1_STR}/sla/config", response_model=SLAConfig)
def create_sla_config(config_data: SLAConfigCreate, db: Session = Depends(get_db)):
    """
    Create or replace SLA configuration.
    Only one config can exist (id=1).
    """
    # Delete existing config if any
    db.execute(SLAConfigModel.__table__.delete())

    # Create new config with required config_key
    new_config = SLAConfigModel(
        id=1,
        config_key="default",
        **config_data.model_dump()
    )
    db.add(new_config)
    db.commit()
    db.refresh(new_config)

    return new_config


@app.patch(f"{settings.API_V1_STR}/sla/config", response_model=SLAConfig)
def update_sla_config(config_update: SLAConfigUpdate, db: Session = Depends(get_db)):
    """
    Update SLA configuration with partial data.
    Creates default config if none exists.
    """
    query = select(SLAConfigModel).where(SLAConfigModel.id == 1)
    config = db.execute(query).scalar_one_or_none()

    if not config:
        # Create default config first with required config_key
        config = SLAConfigModel(id=1, config_key="default")
        db.add(config)

    # Update only provided fields
    update_data = config_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(config, field, value)

    config.updated_at = datetime.now()
    db.commit()
    db.refresh(config)

    return config


@app.get(f"{settings.API_V1_STR}/sla/status", response_model=SLAStatusResponse)
def get_sla_status(db: Session = Depends(get_db)):
    """
    Get current SLA compliance status.
    Calculates real-time metrics against SLA targets.
    """
    # Get SLA config (create default if needed)
    config_query = select(SLAConfigModel).where(SLAConfigModel.id == 1)
    config = db.execute(config_query).scalar_one_or_none()

    if not config:
        # Create and persist default configuration
        config = SLAConfigModel(
            id=1,
            config_key="default",
            uptime_target_percent=99.9,
            max_outage_duration_minutes=30,
            max_monthly_downtime_minutes=43,
            max_latency_ms=50.0,
            latency_p95_target_ms=30.0,
            latency_p99_target_ms=100.0,
            min_call_success_rate=99.0,
            max_call_drop_rate=1.0,
            max_packet_loss_percent=0.5,
            min_throughput_mbps=10.0,
            critical_response_minutes=15,
            warning_response_minutes=60,
            resolution_target_hours=4,
            revenue_per_user_per_hour=0.50,
            cost_per_outage_minute=1000.0,
            sla_breach_penalty_percent=10.0,
            warning_threshold_percent=90.0,
            critical_threshold_percent=95.0,
        )
        db.add(config)
        db.commit()
        db.refresh(config)

    # Calculate current metrics (last 24 hours)
    cutoff_time = datetime.now() - timedelta(hours=24)
    month_start = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Get tower uptime (towers with status != 'outage')
    total_towers = db.execute(select(func.count(CellTowerModel.id))).scalar() or 1
    healthy_towers = db.execute(
        select(func.count(CellTowerModel.id)).where(CellTowerModel.status != 'OUTAGE')
    ).scalar() or 0
    current_uptime = (healthy_towers / total_towers) * 100

    # Calculate monthly downtime
    outage_towers = total_towers - healthy_towers
    days_elapsed = (datetime.now() - month_start).days + 1
    monthly_downtime_minutes = (100 - current_uptime) / 100 * days_elapsed * 24 * 60

    # Get average KPI metrics from recent data
    kpi_stats = db.execute(
        select(
            func.avg(KPIMetricsModel.avg_latency),
            func.avg(KPIMetricsModel.call_setup_success_rate),
            func.avg(KPIMetricsModel.call_drop_rate)
        ).where(KPIMetricsModel.timestamp >= cutoff_time)
    ).first()

    current_latency = float(kpi_stats[0]) if kpi_stats[0] else 25.0
    current_call_success = float(kpi_stats[1]) if kpi_stats[1] else 98.5
    current_call_drop = float(kpi_stats[2]) if kpi_stats[2] else 1.5

    # Count active (unresolved) breaches
    active_breaches = db.execute(
        select(func.count(SLABreachModel.id)).where(
            SLABreachModel.resolved == False
        )
    ).scalar() or 0

    # Count warning alerts
    warning_alerts = db.execute(
        select(func.count(AlertModel.id)).where(
            AlertModel.severity == 'WARNING',
            AlertModel.status == 'ACTIVE',
            AlertModel.timestamp >= cutoff_time
        )
    ).scalar() or 0

    # Count breaches this month
    breaches_this_month = db.execute(
        select(func.count(SLABreachModel.id)).where(
            SLABreachModel.breach_start >= month_start
        )
    ).scalar() or 0

    # Calculate total penalty exposure
    penalty_per_breach = config.sla_breach_penalty_percent * 1000  # Estimated base
    total_penalty_exposure = breaches_this_month * penalty_per_breach

    # Calculate status
    uptime_compliant = current_uptime >= config.uptime_target_percent
    latency_compliant = current_latency <= config.max_latency_ms

    if uptime_compliant and latency_compliant and active_breaches == 0:
        status = "healthy"
    elif active_breaches > 0 or not uptime_compliant:
        status = "breach"
    else:
        status = "warning"

    return SLAStatusResponse(
        config=config,
        current_uptime_percent=round(current_uptime, 3),
        monthly_downtime_minutes=round(monthly_downtime_minutes, 2),
        current_latency_avg_ms=round(current_latency, 2),
        current_call_success_rate=round(current_call_success, 2),
        current_call_drop_rate=round(current_call_drop, 2),
        active_breaches=active_breaches,
        warning_alerts=warning_alerts,
        breaches_this_month=breaches_this_month,
        total_penalty_exposure=round(total_penalty_exposure, 2),
        status=status,
    )


@app.get(f"{settings.API_V1_STR}/sla/breaches", response_model=SLABreachListResponse)
def get_sla_breaches(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[str] = Query(None, description="Filter by status: active, resolved, acknowledged"),
    breach_type: Optional[str] = Query(None, description="Filter by type: uptime, latency, quality, response"),
    db: Session = Depends(get_db),
):
    """
    Get SLA breach history with filtering.
    """
    query = select(SLABreachModel)

    if status:
        query = query.where(SLABreachModel.status == status)
    if breach_type:
        query = query.where(SLABreachModel.breach_type == breach_type)

    query = query.order_by(SLABreachModel.breach_start.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total = db.execute(count_query).scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    breaches = db.execute(query).scalars().all()

    return SLABreachListResponse(
        total=total,
        page=skip // limit + 1,
        page_size=limit,
        items=breaches,
    )


@app.post(f"{settings.API_V1_STR}/sla/breaches/{{breach_id}}/acknowledge")
def acknowledge_sla_breach(breach_id: str, db: Session = Depends(get_db)):
    """
    Acknowledge an SLA breach.
    """
    query = select(SLABreachModel).where(SLABreachModel.breach_id == breach_id)
    breach = db.execute(query).scalar_one_or_none()

    if not breach:
        raise HTTPException(status_code=404, detail=f"Breach {breach_id} not found")

    breach.status = "acknowledged"
    breach.acknowledged_at = datetime.now()
    db.commit()

    return {"message": f"Breach {breach_id} acknowledged", "status": "acknowledged"}


@app.post(f"{settings.API_V1_STR}/sla/breaches/{{breach_id}}/resolve")
def resolve_sla_breach(breach_id: str, db: Session = Depends(get_db)):
    """
    Resolve an SLA breach.
    """
    query = select(SLABreachModel).where(SLABreachModel.breach_id == breach_id)
    breach = db.execute(query).scalar_one_or_none()

    if not breach:
        raise HTTPException(status_code=404, detail=f"Breach {breach_id} not found")

    breach.status = "resolved"
    breach.resolved_at = datetime.now()
    if breach.started_at:
        breach.duration_minutes = (datetime.now() - breach.started_at).total_seconds() / 60
    db.commit()

    return {"message": f"Breach {breach_id} resolved", "status": "resolved"}


# ===== FINANCIAL IMPACT ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/financial/impacts", response_model=FinancialImpactListResponse)
def get_financial_impacts(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    impact_type: Optional[str] = Query(None, description="Filter by type: revenue_loss, cost_avoidance, penalty, savings"),
    tower_id: Optional[str] = Query(None, description="Filter by tower ID"),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Get financial impact records with filtering.
    """
    query = select(FinancialImpactModel)

    if impact_type:
        query = query.where(FinancialImpactModel.impact_type == impact_type)
    if tower_id:
        query = query.where(FinancialImpactModel.tower_id == tower_id)
    if start_time:
        query = query.where(FinancialImpactModel.event_timestamp >= start_time)
    if end_time:
        query = query.where(FinancialImpactModel.event_timestamp <= end_time)

    query = query.order_by(FinancialImpactModel.event_timestamp.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total = db.execute(count_query).scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    impacts = db.execute(query).scalars().all()

    return FinancialImpactListResponse(
        total=total,
        page=skip // limit + 1,
        page_size=limit,
        items=impacts,
    )


@app.get(f"{settings.API_V1_STR}/financial/summary", response_model=FinancialSummary)
def get_financial_summary(
    period_days: int = Query(30, ge=1, le=365, description="Period in days for summary"),
    db: Session = Depends(get_db),
):
    """
    Get financial summary for a period.
    Calculates total impacts, cost avoidance, and ROI metrics.
    """
    cutoff_time = datetime.now() - timedelta(days=period_days)

    # Get SLA config for cost parameters
    config = db.execute(select(SLAConfigModel).where(SLAConfigModel.id == 1)).scalar_one_or_none()
    cost_per_outage_minute = config.cost_per_outage_minute if config else 1000.0
    revenue_per_user_per_hour = config.revenue_per_user_per_hour if config else 0.50

    # Calculate revenue at risk from current outages (use lowercase status as stored in database)
    outage_towers = db.execute(
        select(func.count(CellTowerModel.id)).where(CellTowerModel.status == 'outage')
    ).scalar() or 0

    # Estimate users affected (avg 500 users per tower)
    users_affected = outage_towers * 500
    revenue_at_risk = users_affected * revenue_per_user_per_hour * 24  # Daily revenue at risk

    # Calculate cost avoidance from successful self-healing actions
    successful_actions = db.execute(
        select(func.count(SelfHealingActionModel.id)).where(
            SelfHealingActionModel.status == 'COMPLETED',
            SelfHealingActionModel.start_time >= cutoff_time
        )
    ).scalar() or 0

    # Estimate 30 minutes saved per successful action
    minutes_saved = successful_actions * 30
    cost_avoidance = minutes_saved * cost_per_outage_minute

    # Calculate actual revenue loss from outages
    outage_alerts = db.execute(
        select(func.count(AlertModel.id)).where(
            AlertModel.type == 'CELL_OUTAGE',
            AlertModel.timestamp >= cutoff_time
        )
    ).scalar() or 0

    # Estimate 60 minute average outage duration
    total_outage_minutes = outage_alerts * 60
    actual_revenue_loss = total_outage_minutes * cost_per_outage_minute * 0.01  # Scale down

    # SLA penalty estimate
    breach_count = db.execute(
        select(func.count(SLABreachModel.id)).where(
            SLABreachModel.breach_start >= cutoff_time
        )
    ).scalar() or 0
    sla_penalties = breach_count * 5000  # $5000 per breach estimate

    # Calculate efficiency gain
    total_actions = db.execute(
        select(func.count(SelfHealingActionModel.id)).where(
            SelfHealingActionModel.start_time >= cutoff_time
        )
    ).scalar() or 1

    efficiency_gain_percent = (successful_actions / total_actions) * 100 if total_actions > 0 else 0

    # Get uptime percentage (use lowercase status as stored in database)
    total_towers = db.execute(select(func.count(CellTowerModel.id))).scalar() or 1
    healthy_towers = db.execute(
        select(func.count(CellTowerModel.id)).where(CellTowerModel.status != 'outage')
    ).scalar() or 0
    uptime_percent = (healthy_towers / total_towers) * 100

    # Count manual interventions (non-autonomous actions)
    manual_interventions = total_actions - successful_actions

    # Count near breaches (warnings that didn't breach)
    near_breaches = db.execute(
        select(func.count(SLABreachModel.id)).where(
            SLABreachModel.severity == 'warning',
            SLABreachModel.breach_start >= cutoff_time
        )
    ).scalar() or 0

    return FinancialSummary(
        id=1,
        summary_id=f"summary-{period_days}d",
        period_type="daily" if period_days <= 1 else ("weekly" if period_days <= 7 else "monthly"),
        period_start=cutoff_time,
        period_end=datetime.now(),
        region=None,
        total_revenue_at_risk=round(revenue_at_risk, 2),
        actual_revenue_loss=round(actual_revenue_loss, 2),
        revenue_protected=round(cost_avoidance, 2),
        operational_costs=round(actual_revenue_loss * 0.1, 2),  # Estimated at 10% of losses
        sla_penalties=round(sla_penalties, 2),
        ai_savings=round(cost_avoidance * 0.8, 2),  # 80% attributed to AI
        total_incidents=outage_alerts,
        auto_resolved_incidents=successful_actions,
        manual_interventions=manual_interventions,
        avg_resolution_time_minutes=30.0,  # Default 30 minutes
        uptime_percent=round(uptime_percent, 2),
        sla_breaches=breach_count,
        near_breaches=near_breaches,
        created_at=datetime.now(),
    )


# ===== DIGITAL TWIN / SIMULATION ENDPOINTS =====

@app.get(f"{settings.API_V1_STR}/simulation/scenarios", response_model=SimulationScenarioListResponse)
def get_simulation_scenarios(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    scenario_type: Optional[str] = Query(None, description="Filter by type: failure, capacity, maintenance, disaster"),
    db: Session = Depends(get_db),
):
    """
    Get saved simulation scenarios.
    """
    query = select(SimulationScenarioModel)

    if scenario_type:
        query = query.where(SimulationScenarioModel.scenario_type == scenario_type)

    query = query.order_by(SimulationScenarioModel.created_at.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total = db.execute(count_query).scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    scenarios = db.execute(query).scalars().all()

    return SimulationScenarioListResponse(
        total=total,
        page=skip // limit + 1,
        page_size=limit,
        items=scenarios,
    )


@app.post(f"{settings.API_V1_STR}/simulation/scenarios", response_model=SimulationScenario)
def create_simulation_scenario(
    scenario_data: SimulationScenarioCreate,
    db: Session = Depends(get_db),
):
    """
    Create a new simulation scenario.
    """
    scenario = SimulationScenarioModel(
        scenario_id=f"scenario-{uuid.uuid4().hex[:8]}",
        **scenario_data.model_dump()
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)

    return scenario


@app.post(f"{settings.API_V1_STR}/simulation/run", response_model=SimulationResult)
def run_simulation(
    request: RunSimulationRequest,
    db: Session = Depends(get_db),
):
    """
    Run a network simulation (Digital Twin).

    Simulates impact of various scenarios with extended parameters:
    - failure: Tower/equipment failures
    - capacity: Traffic surge scenarios
    - maintenance: Planned maintenance impact
    - disaster: Regional disaster scenarios

    Extended parameters:
    - region: Filter by geographic region
    - time_of_day: peak (1.5x load) or off_peak (0.7x load)
    - tower_types: List of technologies to target (5G, LTE, 3G)
    - cascading_failure: Enable cascading failure modeling
    - recovery_strategy: manual or ai_assisted
    - custom_sla_uptime: Custom uptime threshold for SLA calculation
    - custom_sla_latency: Custom latency threshold
    - backhaul_capacity_percent: Backhaul connection capacity (0-100)
    - datacenter_latency_ms: Additional datacenter latency
    - network_congestion_factor: Network congestion multiplier (1.0-3.0)
    - packet_loss_percent: Simulated packet loss rate
    """
    import random

    scenario_type = request.scenario_type or "failure"
    target_towers = request.target_towers or []
    parameters = request.parameters or {}

    # Extract extended parameters
    region_filter = parameters.get("region")
    time_of_day = parameters.get("time_of_day", "normal")  # peak, off_peak, normal
    tower_types = parameters.get("tower_types", [])  # ["5G", "LTE", "3G"]
    cascading_failure = parameters.get("cascading_failure", False)
    recovery_strategy = parameters.get("recovery_strategy", "manual")  # manual, ai_assisted
    custom_sla_uptime = parameters.get("custom_sla_uptime")  # e.g., 99.5
    custom_sla_latency = parameters.get("custom_sla_latency")  # e.g., 50ms

    # Network connectivity parameters
    backhaul_capacity_percent = parameters.get("backhaul_capacity_percent", 100)  # 0-100
    datacenter_latency_ms = parameters.get("datacenter_latency_ms", 0)  # Additional DC latency
    network_congestion_factor = parameters.get("network_congestion_factor", 1.0)  # 1.0-3.0
    packet_loss_percent = parameters.get("packet_loss_percent", 0)  # 0-100

    # Build tower query with filters
    tower_query = select(func.count(CellTowerModel.id))
    if region_filter:
        tower_query = tower_query.where(CellTowerModel.geographic_region == region_filter)
    if tower_types:
        # Filter by technology type (assuming technology field exists)
        tower_query = tower_query.where(CellTowerModel.technology.in_(tower_types))

    # Get tower counts
    total_towers = db.execute(tower_query).scalar() or 1000
    if total_towers == 0:
        total_towers = db.execute(select(func.count(CellTowerModel.id))).scalar() or 1000

    healthy_query = select(func.count(CellTowerModel.id)).where(CellTowerModel.status != 'OUTAGE')
    if region_filter:
        healthy_query = healthy_query.where(CellTowerModel.geographic_region == region_filter)
    healthy_towers = db.execute(healthy_query).scalar() or 0

    current_uptime = (healthy_towers / total_towers) * 100 if total_towers > 0 else 100

    # Get baseline KPI averages from historical data (7 days) for more robust baselines
    # This uses aggregated tables for efficiency and more representative averages
    use_historical_baseline = parameters.get("use_historical_baseline", True)

    if use_historical_baseline:
        try:
            # Use historical averages from aggregated tables (default: 168 hours = 7 days)
            historical_baselines = get_historical_kpi_averages(db, period_hours=168)
            baseline_latency = historical_baselines.get("avg_latency", 25.0)
            baseline_throughput = historical_baselines.get("throughput_mbps", 150.0)
            baseline_call_drop = historical_baselines.get("call_drop_rate", 1.5)
            baseline_users = historical_baselines.get("active_users", 500.0)
            baseline_data_source = historical_baselines.get("data_source", "historical")
        except Exception as e:
            logger.warning(f"Failed to get historical baselines, falling back to recent data: {e}")
            use_historical_baseline = False

    if not use_historical_baseline:
        # Fallback to recent KPIs (last hour)
        recent_kpis = db.execute(
            select(
                func.avg(KPIMetricsModel.avg_latency),
                func.avg(KPIMetricsModel.throughput_mbps),
                func.avg(KPIMetricsModel.call_drop_rate),
                func.avg(KPIMetricsModel.active_users)
            ).where(KPIMetricsModel.timestamp >= datetime.now() - timedelta(hours=1))
        ).first()

        baseline_latency = float(recent_kpis[0]) if recent_kpis[0] else 25.0
        baseline_throughput = float(recent_kpis[1]) if recent_kpis[1] else 150.0
        baseline_call_drop = float(recent_kpis[2]) if recent_kpis[2] else 1.5
        baseline_users = float(recent_kpis[3]) if recent_kpis[3] else 500.0
        baseline_data_source = "kpi_metrics (recent)"

    # Apply time of day modifier to baseline
    time_multiplier = 1.0
    if time_of_day == "peak":
        time_multiplier = 1.5
        baseline_users *= 1.5
        baseline_latency *= 1.2
    elif time_of_day == "off_peak":
        time_multiplier = 0.7
        baseline_users *= 0.6
        baseline_latency *= 0.8

    # Determine number of towers affected
    if target_towers:
        towers_affected = len(target_towers)
    else:
        towers_affected = max(1, int(total_towers * parameters.get("affected_percent", 5) / 100))

    # Apply cascading failure model
    cascade_multiplier = 1.0
    if cascading_failure:
        # Cascading failures affect 20-50% more towers over time
        cascade_multiplier = 1.0 + random.uniform(0.2, 0.5)
        towers_affected = min(total_towers, int(towers_affected * cascade_multiplier))

    # Calculate simulated impact based on scenario type
    if scenario_type == "failure":
        uptime_impact = (towers_affected / total_towers) * 100
        latency_impact = 1 + (towers_affected / total_towers) * 0.5
        throughput_impact = 1 - (towers_affected / total_towers) * 0.3
        call_drop_impact = 1 + (towers_affected / total_towers) * 2

    elif scenario_type == "capacity":
        surge_factor = parameters.get("surge_factor", 1.5)
        uptime_impact = (towers_affected / total_towers) * 10 * (surge_factor - 1)
        latency_impact = surge_factor
        throughput_impact = 1 / surge_factor
        call_drop_impact = surge_factor

    elif scenario_type == "maintenance":
        uptime_impact = (towers_affected / total_towers) * 100
        latency_impact = 1.1
        throughput_impact = 0.95
        call_drop_impact = 1.05

    elif scenario_type == "disaster":
        severity = parameters.get("severity", 0.5)
        uptime_impact = (towers_affected / total_towers) * 100 * severity * 2
        latency_impact = 1 + severity * 2
        throughput_impact = 1 - severity * 0.7
        call_drop_impact = 1 + severity * 5

    elif scenario_type == "capacity_planning":
        # Capacity Planning - uses LLM to analyze trends and forecast capacity needs
        import asyncio
        from .capacity_planner import run_capacity_planning

        print(f"Running capacity planning analysis...")

        # Run the async capacity planning
        loop = asyncio.new_event_loop()
        try:
            planning_result = loop.run_until_complete(
                run_capacity_planning(db, parameters)
            )
        finally:
            loop.close()

        # Generate a unique ID for the result
        max_result_id = db.execute(select(func.max(SimulationResultModel.id))).scalar() or 0
        new_result_id = max_result_id + 1

        # Build recommendations from planning result
        recommended_actions = [
            {"action": rec, "priority": i + 1}
            for i, rec in enumerate(planning_result.recommendations)
        ]

        # Determine overall risk level from forecasts
        risk_score = 0
        if planning_result.forecasts:
            risk_levels = {"low": 20, "medium": 50, "high": 75, "critical": 95}
            for forecast in planning_result.forecasts:
                if isinstance(forecast, dict):
                    risk_score = max(risk_score, risk_levels.get(forecast.get("risk_level", "low"), 20))

        # Create result with capacity planning specific metrics
        result = SimulationResultModel(
            id=new_result_id,
            result_id=f"result-{uuid.uuid4().hex[:8]}",
            scenario_id=f"adhoc-capacity_planning",
            simulation_start=datetime.now(),
            baseline_metrics={
                "tower_utilization": round(planning_result.current_tower_capacity_utilization, 1),
                "dc_utilization": round(planning_result.current_dc_capacity_utilization, 1),
                "bandwidth_utilization": round(planning_result.current_bandwidth_utilization_percent, 1),
                "total_active_users": planning_result.total_active_users,
                "total_throughput_gbps": planning_result.total_throughput_gbps,
                "data_source": ", ".join(planning_result.data_sources_used),
            },
            simulated_metrics={
                "scenario_type": "capacity_planning",
                "trend_direction": planning_result.trend_direction,
                "growth_rate_percent_per_month": planning_result.growth_rate_percent_per_month,
                "forecasts": planning_result.forecasts,
                "bandwidth_bottlenecks": planning_result.bandwidth_bottlenecks,
                "capacity_constraints": planning_result.capacity_constraints,
                "current_tower_utilization": round(planning_result.current_tower_capacity_utilization, 1),
                "current_dc_utilization": round(planning_result.current_dc_capacity_utilization, 1),
                "current_bandwidth_utilization": round(planning_result.current_bandwidth_utilization_percent, 1),
                "total_active_users": planning_result.total_active_users,
                "total_throughput_gbps": planning_result.total_throughput_gbps,
                "analysis_time_ms": planning_result.analysis_time_ms,
            },
            affected_towers=[],
            affected_tower_count=total_towers,
            affected_users_estimated=planning_result.total_active_users,
            affected_regions=[region_filter] if region_filter else [],
            cascading_failures=[],
            projected_revenue_loss=0,  # Capacity planning doesn't project revenue loss
            projected_sla_breaches=len(planning_result.bandwidth_bottlenecks),
            estimated_recovery_time_minutes=0,
            recommended_actions=recommended_actions,
            risk_score=risk_score,
            executive_summary=(
                f"Capacity Planning Analysis: {planning_result.trend_direction.title()} trend detected. "
                f"Growth rate: {planning_result.growth_rate_percent_per_month:.1f}%/month. "
                f"Tower utilization: {planning_result.current_tower_capacity_utilization:.1f}%, "
                f"DC utilization: {planning_result.current_dc_capacity_utilization:.1f}%. "
                f"Total throughput: {planning_result.total_throughput_gbps:.2f} Gbps. "
                f"{planning_result.llm_analysis}"
            ),
        )

        db.add(result)
        db.commit()
        db.refresh(result)

        return result

    else:
        uptime_impact = 1.0
        latency_impact = 1.0
        throughput_impact = 1.0
        call_drop_impact = 1.0

    # Apply network connectivity impacts
    # Backhaul capacity reduction increases latency and reduces throughput
    if backhaul_capacity_percent < 100:
        backhaul_factor = backhaul_capacity_percent / 100
        throughput_impact *= backhaul_factor
        latency_impact *= (2 - backhaul_factor)  # Lower capacity = higher latency

    # Datacenter latency adds directly to latency
    dc_latency_impact = datacenter_latency_ms

    # Network congestion affects all metrics
    if network_congestion_factor > 1.0:
        latency_impact *= network_congestion_factor
        throughput_impact /= network_congestion_factor
        call_drop_impact *= (1 + (network_congestion_factor - 1) * 0.5)

    # Packet loss affects call quality significantly
    if packet_loss_percent > 0:
        call_drop_impact *= (1 + packet_loss_percent / 10)
        throughput_impact *= (1 - packet_loss_percent / 100)

    # Calculate simulated metrics
    simulated_uptime = max(0, current_uptime - uptime_impact)
    simulated_latency = baseline_latency * latency_impact + dc_latency_impact
    simulated_throughput = max(0, baseline_throughput * throughput_impact)
    simulated_call_drop = min(100, baseline_call_drop * call_drop_impact)
    simulated_packet_loss = min(100, packet_loss_percent + (100 - simulated_uptime) * 0.1)

    # Get SLA config for financial calculations
    config = db.execute(select(SLAConfigModel).where(SLAConfigModel.id == 1)).scalar_one_or_none()
    cost_per_minute = config.cost_per_outage_minute if config else 1000.0
    revenue_per_user = config.revenue_per_user_per_hour if config else 0.50

    # Use custom SLA thresholds if provided
    sla_uptime_target = custom_sla_uptime if custom_sla_uptime else (config.uptime_target_percent if config else 99.9)
    sla_latency_target = custom_sla_latency if custom_sla_latency else (config.max_latency_ms if config else 50.0)

    # Estimate duration based on recovery strategy
    estimated_duration_hours = parameters.get("duration_hours", 2)
    if recovery_strategy == "ai_assisted":
        # AI-assisted recovery is 40% faster
        estimated_duration_hours *= 0.6
        recovery_time_minutes = int(estimated_duration_hours * 60)
    else:
        recovery_time_minutes = int(estimated_duration_hours * 60)

    # Revenue loss calculation
    users_affected = towers_affected * 500 * time_multiplier
    projected_revenue_loss = users_affected * revenue_per_user * estimated_duration_hours

    # SLA breach risk based on custom thresholds
    uptime_breach_risk = max(0, (sla_uptime_target - simulated_uptime) / sla_uptime_target * 100)
    latency_breach_risk = max(0, (simulated_latency - sla_latency_target) / sla_latency_target * 100)
    sla_breach_risk = min(100, max(uptime_breach_risk, latency_breach_risk))

    # Capacity utilization during incident
    remaining_towers = total_towers - towers_affected
    capacity_utilization = min(100, (total_towers / remaining_towers) * 100) if remaining_towers > 0 else 100

    # Calculate backhaul utilization
    backhaul_utilization = min(100, (100 / backhaul_capacity_percent) * 100 * network_congestion_factor) if backhaul_capacity_percent > 0 else 100

    # Generate context-aware recommendations
    recommendations = []

    # Tower-related recommendations
    if towers_affected > 10:
        recommendations.append(f"Pre-position {min(towers_affected, 20)} mobile cell units for rapid deployment")
    recommendations.append("Activate traffic steering to neighboring cells")

    # Recovery strategy recommendations
    if recovery_strategy == "ai_assisted":
        recommendations.append(f"AI-assisted recovery enabled - estimated {recovery_time_minutes} min resolution")
        recommendations.append("Autonomous healing will attempt parameter optimization and remote restart")
    else:
        recommendations.append(f"Manual recovery estimated at {recovery_time_minutes} min - consider AI-assisted mode")
        recommendations.append("Dispatch field crews to affected sites")

    # Cascading failure recommendations
    if cascading_failure:
        recommendations.append(f"Cascading failure model active - {int((cascade_multiplier - 1) * 100)}% additional impact expected")
        recommendations.append("Implement circuit breakers to isolate affected network segments")

    # Network connectivity recommendations
    if backhaul_capacity_percent < 80:
        recommendations.append(f"Backhaul at {backhaul_capacity_percent}% capacity - activate backup links")
    if datacenter_latency_ms > 20:
        recommendations.append(f"High DC latency ({datacenter_latency_ms}ms) - consider edge caching activation")
    if network_congestion_factor > 1.5:
        recommendations.append(f"Network congestion at {network_congestion_factor:.1f}x - implement QoS traffic shaping")
    if packet_loss_percent > 2:
        recommendations.append(f"Packet loss at {packet_loss_percent}% - check physical layer and routing")

    # Time-based recommendations
    if time_of_day == "peak":
        recommendations.append("Peak hours simulation - prioritize voice traffic and critical services")
    elif time_of_day == "off_peak":
        recommendations.append("Off-peak window - optimal time for maintenance activities")

    # Region-specific recommendations
    if region_filter:
        recommendations.append(f"Regional impact limited to {region_filter} - coordinate with regional NOC")

    # Generate a unique ID for the result
    max_result_id = db.execute(select(func.max(SimulationResultModel.id))).scalar() or 0
    new_result_id = max_result_id + 1

    # Build affected tower list (simulate which towers are affected)
    affected_tower_ids = []
    if target_towers:
        affected_tower_ids = target_towers
    else:
        # Get random tower IDs for simulation
        sample_towers = db.execute(
            select(CellTowerModel.tower_id).limit(towers_affected)
        ).scalars().all()
        affected_tower_ids = list(sample_towers)

    # Build recommendations as list of dicts for JSON storage
    recommended_actions = [{"action": rec, "priority": i + 1} for i, rec in enumerate(recommendations)]

    # Create result with extended metrics
    result = SimulationResultModel(
        id=new_result_id,
        result_id=f"result-{uuid.uuid4().hex[:8]}",
        scenario_id=f"adhoc-{scenario_type}",
        simulation_start=datetime.now(),
        baseline_metrics={
            "uptime_percent": round(current_uptime, 2),
            "latency_ms": round(baseline_latency, 2),
            "throughput_mbps": round(baseline_throughput, 2),
            "call_drop_rate": round(baseline_call_drop, 2),
            "active_users": round(baseline_users, 0),
            "backhaul_capacity": 100,
            "datacenter_latency_ms": 0,
            "packet_loss_percent": 0,
            "data_source": baseline_data_source,
        },
        simulated_metrics={
            "uptime_percent": round(simulated_uptime, 2),
            "latency_ms": round(simulated_latency, 2),
            "throughput_mbps": round(simulated_throughput, 2),
            "call_drop_rate": round(simulated_call_drop, 2),
            "users_affected": int(users_affected),
            "packet_loss_percent": round(simulated_packet_loss, 2),
            "backhaul_utilization": round(backhaul_utilization, 1),
            "recovery_time_minutes": recovery_time_minutes,
            "cascade_impact": round((cascade_multiplier - 1) * 100, 1) if cascading_failure else 0,
            "capacity_utilization": round(capacity_utilization, 1),
            "scenario_type": scenario_type,
        },
        affected_towers=affected_tower_ids,
        affected_tower_count=towers_affected,
        affected_users_estimated=int(users_affected),
        affected_regions=[region_filter] if region_filter else [],
        cascading_failures=[] if not cascading_failure else [f"cascade-impact-{int((cascade_multiplier - 1) * 100)}pct"],
        projected_revenue_loss=round(projected_revenue_loss, 2),
        projected_sla_breaches=1 if sla_breach_risk > 50 else 0,
        estimated_recovery_time_minutes=recovery_time_minutes,
        recommended_actions=recommended_actions,
        risk_score=int(min(100, sla_breach_risk)),
        executive_summary=f"{scenario_type.title()} scenario affecting {towers_affected} towers ({towers_affected/total_towers*100:.1f}%). "
                          f"Uptime: {round(simulated_uptime, 2)}%, Latency: {round(simulated_latency, 1)}ms. "
                          f"Revenue at risk: ${round(projected_revenue_loss, 0):,.0f}. "
                          f"Recovery: {recovery_time_minutes} min ({recovery_strategy}).",
    )

    db.add(result)
    db.commit()
    db.refresh(result)

    return result


@app.get(f"{settings.API_V1_STR}/simulation/results", response_model=SimulationResultListResponse)
def get_simulation_results(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    scenario_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Get historical simulation results.
    """
    query = select(SimulationResultModel)

    if scenario_type:
        # Filter by scenario_id which contains the scenario type
        query = query.where(SimulationResultModel.scenario_id.contains(scenario_type))

    query = query.order_by(SimulationResultModel.created_at.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total = db.execute(count_query).scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    results = db.execute(query).scalars().all()

    return SimulationResultListResponse(
        total=total,
        items=results,
    )


@app.delete(f"{settings.API_V1_STR}/simulation/results/{{result_id}}")
def delete_simulation_result(
    result_id: str,
    db: Session = Depends(get_db),
):
    """
    Delete a single simulation result by ID.
    """
    result = db.execute(
        select(SimulationResultModel).where(SimulationResultModel.result_id == result_id)
    ).scalar_one_or_none()

    if not result:
        raise HTTPException(status_code=404, detail=f"Simulation result {result_id} not found")

    db.delete(result)
    db.commit()

    return {"message": f"Simulation result {result_id} deleted successfully"}


@app.post(f"{settings.API_V1_STR}/simulation/results/delete-batch")
def delete_simulation_results_batch(
    result_ids: List[str],
    db: Session = Depends(get_db),
):
    """
    Delete multiple simulation results by IDs.
    Pass an array of result_ids in the request body.
    """
    if not result_ids:
        raise HTTPException(status_code=400, detail="No result IDs provided")

    deleted_count = 0
    for result_id in result_ids:
        result = db.execute(
            select(SimulationResultModel).where(SimulationResultModel.result_id == result_id)
        ).scalar_one_or_none()
        if result:
            db.delete(result)
            deleted_count += 1

    db.commit()

    return {
        "message": f"Deleted {deleted_count} simulation result(s)",
        "deleted_count": deleted_count,
        "requested_count": len(result_ids),
    }


@app.get(f"{settings.API_V1_STR}/simulation/compare", response_model=SimulationComparisonResponse)
def compare_simulations(
    result_ids: List[str] = Query(..., description="List of result IDs to compare"),
    db: Session = Depends(get_db),
):
    """
    Compare multiple simulation results side by side.
    """
    if len(result_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 result IDs required for comparison")

    results = []
    for result_id in result_ids:
        query = select(SimulationResultModel).where(SimulationResultModel.result_id == result_id)
        result = db.execute(query).scalar_one_or_none()
        if result:
            results.append(result)

    if len(results) < 2:
        raise HTTPException(status_code=404, detail="Not enough valid results found for comparison")

    # Calculate comparison metrics
    comparison_metrics = {
        "worst_uptime": min(r.simulated_metrics.get("uptime_percent", 100) for r in results),
        "highest_revenue_loss": max(r.projected_revenue_loss for r in results),
        "highest_sla_risk": max(r.sla_breach_risk for r in results),
        "most_affected_towers": max(r.towers_affected for r in results),
    }

    return SimulationComparisonResponse(
        results=results,
        comparison_metrics=comparison_metrics,
    )


@app.get(f"{settings.API_V1_STR}/simulation/historical-context", response_model=SimulationHistoricalContext)
def get_simulation_historical_context(
    scenario_type: str = Query("failure", description="Scenario type: failure, capacity, maintenance, disaster"),
    affected_towers: int = Query(10, ge=1, le=1000, description="Number of towers to be affected"),
    period_hours: int = Query(168, ge=24, le=720, description="Historical period to analyze (default: 7 days)"),
    db: Session = Depends(get_db),
):
    """
    Get historical context to inform Digital Twin simulations.

    Returns historical baselines, similar past incidents, and alert patterns
    to improve simulation accuracy and provide comparison data.

    The confidence score indicates how reliable the historical data is:
    - High (>0.8): Sufficient historical data for accurate baselines
    - Medium (0.5-0.8): Limited data, estimates may be less accurate
    - Low (<0.5): Minimal historical data, using defaults

    This endpoint is used by the Digital Twin to:
    1. Set realistic baseline metrics from historical averages
    2. Compare simulation results with similar past incidents
    3. Calibrate failure probabilities from historical patterns
    """
    try:
        # Get historical baselines
        baselines_data = get_historical_baselines(db, period_hours)
        baselines = HistoricalBaselines(
            kpi_baselines=baselines_data.get("kpi_baselines", {}),
            incident_baselines=baselines_data.get("incident_baselines", {}),
            network_baselines=baselines_data.get("network_baselines", {}),
            period_hours=period_hours,
            calculated_at=baselines_data.get("calculated_at", datetime.now().isoformat()),
        )

        # Get similar historical incidents
        similar_data = get_similar_historical_incidents(db, scenario_type, affected_towers, limit=5)
        similar_incidents = [SimilarHistoricalIncident(**inc) for inc in similar_data]

        # Get historical alert patterns
        alert_patterns = get_historical_alert_patterns(db, period_hours)

        # Check data availability in aggregated tables
        from .models import KPIMetrics1MinModel, KPIMetrics5MinModel, KPIMetricsHourlyModel, KPIMetricsDailyModel

        data_availability = {}
        for model, name in [
            (KPIMetrics1MinModel, "1min"),
            (KPIMetrics5MinModel, "5min"),
            (KPIMetricsHourlyModel, "hourly"),
            (KPIMetricsDailyModel, "daily"),
        ]:
            count = db.execute(select(func.count(model.id))).scalar() or 0
            data_availability[name] = {
                "records": count,
                "has_data": count > 0,
            }

        # Calculate confidence score based on data availability
        total_samples = baselines_data.get("kpi_baselines", {}).get("total_samples", 0)
        similar_count = len(similar_incidents)

        if total_samples > 1000 and similar_count >= 3:
            confidence_score = 0.9
        elif total_samples > 100 and similar_count >= 1:
            confidence_score = 0.7
        elif total_samples > 10:
            confidence_score = 0.5
        else:
            confidence_score = 0.3

        return SimulationHistoricalContext(
            baselines=baselines,
            similar_incidents=similar_incidents,
            alert_patterns=alert_patterns,
            data_availability=data_availability,
            confidence_score=confidence_score,
        )

    except Exception as e:
        logger.error(f"Failed to get simulation historical context: {e}")
        # Return minimal context on error
        return SimulationHistoricalContext(
            baselines=HistoricalBaselines(
                kpi_baselines={},
                incident_baselines={},
                network_baselines={},
                period_hours=period_hours,
                calculated_at=datetime.now().isoformat(),
            ),
            similar_incidents=[],
            alert_patterns={},
            data_availability={},
            confidence_score=0.1,
        )


# ===== AGENTIC CAPACITY PLANNING ENDPOINTS =====

from .schemas import (
    AgentThought,
    AgenticCapacityPlanningRequest,
    AgenticCapacityPlanningStartResponse,
    AgenticCapacityPlanningStatus,
)


@app.post(f"{settings.API_V1_STR}/capacity-planning/agentic/start", response_model=AgenticCapacityPlanningStartResponse)
def start_agentic_capacity_planning(
    request: AgenticCapacityPlanningRequest,
    db: Session = Depends(get_db),
):
    """
    Start an agentic capacity planning analysis.

    This endpoint initiates a multi-agent analysis pipeline:
    1. Data Collector Agent - Gathers tower/DC data by backhaul type
    2. Upgrade Analyzer Agent - Calculates bandwidth/latency improvement
    3. Hardware Checker Agent - Checks equipment compatibility and costs
    4. Capacity Forecaster Agent - LLM-powered forecasting

    Analysis Modes:
    - current_state: Analyze current capacity without upgrade scenarios
    - upgrade_scenario: Analyze impact of upgrading to target backhaul type
    - add_redundancy: Analyze adding redundant connections

    Returns an execution_id for polling status via GET endpoint.
    """
    from .agentic_capacity_planner import start_agentic_capacity_planning as start_planning

    execution_id = start_planning(
        db=db,
        analysis_mode=request.analysis_mode,
        target_backhaul_type=request.target_backhaul_type,
        current_backhaul_filter=request.current_backhaul_filter,
        region=request.region,
        city=request.city,
        datacenter_ids=request.datacenter_ids,
        tower_ids=request.tower_ids,
        include_towers=request.include_towers,
        include_datacenters=request.include_datacenters,
        include_cost_estimate=request.include_cost_estimate,
        forecast_periods=request.forecast_periods,
    )

    return AgenticCapacityPlanningStartResponse(
        execution_id=execution_id,
        status="running",
    )


@app.get(f"{settings.API_V1_STR}/capacity-planning/agentic/{{execution_id}}", response_model=AgenticCapacityPlanningStatus)
def get_agentic_capacity_planning_status(
    execution_id: str,
    db: Session = Depends(get_db),
):
    """
    Get the status of an agentic capacity planning execution.

    Poll this endpoint every 1-2 seconds while status is "running" to:
    - Track which agent is currently active
    - View the stream of agent "thoughts" and actions
    - Get progress percentage

    When status is "completed", the result field contains:
    - Capacity forecasts (30/60/90 days)
    - Upgrade impact analysis (if upgrade_scenario mode)
    - Hardware compatibility report
    - Cost estimates
    - LLM-generated recommendations
    """
    from .agentic_capacity_planner import get_execution_status

    status = get_execution_status(execution_id, db=db)

    if not status:
        raise HTTPException(status_code=404, detail=f"Execution {execution_id} not found")

    # Convert to response model
    thoughts = [AgentThought(**t) for t in status.get("thoughts", [])]

    return AgenticCapacityPlanningStatus(
        execution_id=status["execution_id"],
        status=status["status"],
        started_at=status["started_at"],
        completed_at=status.get("completed_at"),
        current_agent=status.get("current_agent"),
        current_agent_name=status.get("current_agent_name"),
        progress_percent=status.get("progress_percent", 0),
        thoughts=thoughts,
        analysis_mode=status.get("analysis_mode", "current_state"),
        target_backhaul_type=status.get("target_backhaul_type"),
        upgrade_analysis=status.get("upgrade_analysis"),
        hardware_compatibility=status.get("hardware_compatibility"),
        datacenter_analysis=status.get("datacenter_analysis"),
        result=status.get("result"),
        error=status.get("error"),
    )


# ===== EXECUTIVE DASHBOARD ENDPOINTS =====

def _fetch_executive_summary_data(db: Session, period_hours: int, cutoff_time: datetime) -> dict:
    """
    Fetch all executive summary data using parallel queries and consolidated GROUP BY.
    This is the uncached data fetcher - caching is handled at the endpoint level.
    """
    from sqlalchemy import Integer, cast, case

    # ===== CONSOLIDATED QUERIES =====
    # Instead of 5 separate COUNT queries for tower status, use 1 GROUP BY query
    # Instead of multiple alert COUNT queries, use 1 aggregated query

    def fetch_tower_status_counts():
        """Single query for all tower status counts"""
        result = db.execute(
            select(
                CellTowerModel.status,
                func.count(CellTowerModel.id)
            ).group_by(CellTowerModel.status)
        ).fetchall()
        return {row[0]: row[1] for row in result}

    def fetch_alert_stats():
        """Single query for all alert statistics"""
        result = db.execute(
            select(
                func.count(AlertModel.id).label('total'),
                func.sum(case((AlertModel.status == 'ACTIVE', 1), else_=0)).label('active'),
                func.sum(case(
                    (AlertModel.severity == 'CRITICAL', 1),
                    else_=0
                ) * case(
                    (AlertModel.status == 'ACTIVE', 1),
                    else_=0
                )).label('critical'),
                func.sum(case(
                    (AlertModel.severity == 'WARNING', 1),
                    else_=0
                ) * case(
                    (AlertModel.status == 'ACTIVE', 1),
                    else_=0
                )).label('warning'),
            ).where(AlertModel.timestamp >= cutoff_time)
        ).first()
        return {
            'total': result[0] or 0,
            'active': int(result[1] or 0),
            'critical': int(result[2] or 0),
            'warning': int(result[3] or 0),
        }

    def fetch_healing_stats():
        """Single query for self-healing statistics"""
        result = db.execute(
            select(
                func.count(SelfHealingActionModel.id).label('total'),
                func.sum(case(
                    (SelfHealingActionModel.status == 'COMPLETED', 1),
                    else_=0
                )).label('successful'),
            ).where(SelfHealingActionModel.start_time >= cutoff_time)
        ).first()
        return {
            'total': result[0] or 0,
            'successful': int(result[1] or 0),
        }

    def fetch_sla_config():
        """Fetch SLA configuration"""
        return db.execute(
            select(SLAConfigModel).where(SLAConfigModel.id == 1)
        ).scalar_one_or_none()

    def fetch_active_breaches():
        """Count active SLA breaches"""
        return db.execute(
            select(func.count(SLABreachModel.id)).where(SLABreachModel.resolved == False)
        ).scalar() or 0

    def fetch_kpi_averages():
        """Fetch KPI averages"""
        return db.execute(
            select(
                func.avg(KPIMetricsModel.avg_latency),
                func.avg(KPIMetricsModel.throughput_mbps),
                func.avg(KPIMetricsModel.call_drop_rate),
                func.avg(KPIMetricsModel.call_setup_success_rate)
            ).where(KPIMetricsModel.timestamp >= cutoff_time)
        ).first()

    def fetch_regional_performance():
        """Fetch regional performance data"""
        return db.execute(
            select(
                CellTowerModel.geographic_region,
                func.count(CellTowerModel.id),
                func.sum(cast(CellTowerModel.status == 'healthy', Integer))
            ).group_by(CellTowerModel.geographic_region)
        ).fetchall()

    # ===== SEQUENTIAL EXECUTION =====
    # Run queries sequentially to avoid SQLAlchemy session threading issues
    query_results = {
        "tower_status": fetch_tower_status_counts(),
        "alert_stats": fetch_alert_stats(),
        "healing_stats": fetch_healing_stats(),
        "sla_config": fetch_sla_config(),
        "active_breaches": fetch_active_breaches(),
        "kpi_averages": fetch_kpi_averages(),
        "regional": fetch_regional_performance(),
    }

    # ===== EXTRACT RESULTS =====
    tower_status = query_results.get("tower_status") or {}
    alert_stats = query_results.get("alert_stats") or {}
    healing_stats = query_results.get("healing_stats") or {}
    config = query_results.get("sla_config")
    active_breaches = query_results.get("active_breaches") or 0
    recent_kpis = query_results.get("kpi_averages")
    regions = query_results.get("regional", [])

    # Tower counts from consolidated query
    operational = tower_status.get('healthy', 0)
    degraded = tower_status.get('degraded', 0)
    outage = tower_status.get('outage', 0)
    maintenance = tower_status.get('maintenance', 0)
    total_towers = sum(tower_status.values()) or 1
    healthy_towers = total_towers - outage
    network_uptime = (healthy_towers / total_towers) * 100

    # Alert counts from consolidated query
    total_alerts = alert_stats.get('total', 0)
    critical_alerts = alert_stats.get('critical', 0)
    warning_alerts_count = alert_stats.get('warning', 0)

    # Self-healing stats from consolidated query
    total_actions = healing_stats.get('total', 0)
    successful_actions = healing_stats.get('successful', 0)

    # Financial metrics
    cost_per_minute = config.cost_per_outage_minute if config else 1000.0
    revenue_per_user = config.revenue_per_user_per_hour if config else 0.50

    # KPI averages
    avg_latency = float(recent_kpis[0]) if recent_kpis and recent_kpis[0] else 25.0
    avg_throughput = float(recent_kpis[1]) if recent_kpis and recent_kpis[1] else 150.0
    avg_call_drop = float(recent_kpis[2]) if recent_kpis and recent_kpis[2] else 1.5
    avg_call_success = float(recent_kpis[3]) if recent_kpis and recent_kpis[3] else 98.5

    return {
        'total_towers': total_towers,
        'healthy_towers': healthy_towers,
        'operational': operational,
        'degraded': degraded,
        'outage': outage,
        'maintenance': maintenance,
        'network_uptime': network_uptime,
        'total_alerts': total_alerts,
        'critical_alerts': critical_alerts,
        'warning_alerts_count': warning_alerts_count,
        'total_actions': total_actions,
        'successful_actions': successful_actions,
        'active_breaches': active_breaches,
        'cost_per_minute': cost_per_minute,
        'revenue_per_user': revenue_per_user,
        'avg_latency': avg_latency,
        'avg_throughput': avg_throughput,
        'avg_call_drop': avg_call_drop,
        'avg_call_success': avg_call_success,
        'regions': regions,
    }


@app.get(f"{settings.API_V1_STR}/executive/summary", response_model=ExecutiveSummaryResponse)
def get_executive_summary(
    period_hours: int = Query(24, ge=1, le=168, description="Period in hours for summary"),
    db: Session = Depends(get_db),
):
    """
    Get executive-level network summary.
    Aggregates key metrics for C-level dashboard.

    Performance optimizations:
    - Response caching (5 second TTL)
    - Consolidated GROUP BY queries (1 query instead of 5 for tower status)
    - Parallel query execution using thread pool
    """
    import hashlib

    # ===== RESPONSE CACHING =====
    # Cache key based on period_hours - TTL of 5 seconds
    cache_key = f"executive_summary:{period_hours}"
    cached_response = response_cache.get(cache_key)
    if cached_response is not None:
        logger.debug(f"Returning cached executive summary for period_hours={period_hours}")
        return cached_response

    cutoff_time = datetime.now() - timedelta(hours=period_hours)

    # Fetch all data using parallel queries
    data = _fetch_executive_summary_data(db, period_hours, cutoff_time)

    # Extract values from parallel query results
    total_towers = data['total_towers']
    operational = data['operational']
    degraded = data['degraded']
    outage = data['outage']
    maintenance = data['maintenance']
    network_uptime = data['network_uptime']
    total_alerts = data['total_alerts']
    critical_alerts = data['critical_alerts']
    warning_alerts_count = data['warning_alerts_count']
    total_actions = data['total_actions']
    successful_actions = data['successful_actions']
    active_breaches = data['active_breaches']
    cost_per_minute = data['cost_per_minute']
    revenue_per_user = data['revenue_per_user']
    avg_latency = data['avg_latency']
    avg_throughput = data['avg_throughput']
    avg_call_success = data['avg_call_success']
    regions = data['regions']

    # Derived calculations
    users_affected = outage * 500
    revenue_at_risk = users_affected * revenue_per_user * (period_hours / 24)
    ai_cost_savings = successful_actions * 30 * cost_per_minute * 0.01
    sla_compliance = 100 - (active_breaches * 2)

    # Manual interventions
    manual_interventions = total_actions - successful_actions

    # Estimated affected users
    affected_users_current = outage * 500

    # Revenue protected (estimated from successful actions)
    revenue_protected = successful_actions * 30 * cost_per_minute * 0.5

    # Actual revenue loss (estimated)
    actual_revenue_loss = outage * 500 * revenue_per_user * 24

    # SLA penalty exposure
    sla_penalty_exposure = active_breaches * 5000

    # Net financial impact
    net_financial_impact = round(actual_revenue_loss + sla_penalty_exposure - revenue_protected, 2)

    # Format regions for schema
    regions_list = []
    for region in regions:
        region_name = region[0] or "Unknown"
        total = region[1] or 1
        operational_count = region[2] or 0
        regions_list.append({
            "region": region_name,
            "towers": total,
            "uptime": round((operational_count / total) * 100, 1),
            "revenue_impact": round(total * 100, 2),  # Estimated
            "alerts": int(total_alerts / (len(regions) or 1)),  # Distributed evenly
        })

    # Top issues formatted for schema
    top_issues_list = [
        {"tower_id": "network-wide", "issue_type": "CELL_OUTAGE", "duration": 30, "impact": outage * 1000},
        {"tower_id": "network-wide", "issue_type": "HIGH_LATENCY", "duration": 15, "impact": int(total_alerts * 0.2) * 100},
        {"tower_id": "network-wide", "issue_type": "HIGH_CALL_DROP", "duration": 20, "impact": int(total_alerts * 0.15) * 100},
    ]

    # ===== NEW: Historical Analytics Integration =====

    # Get KPI trends from aggregated tables for charting
    try:
        kpi_trend_data = get_kpi_trends(db, period_hours, max_points=50)
        kpi_trend_points = [KPITrendPoint(**pt) for pt in kpi_trend_data] if kpi_trend_data else None
    except Exception as e:
        logger.warning(f"Failed to get KPI trends: {e}")
        kpi_trend_points = None

    # Get period comparison (current vs previous period) for real trends
    period_comparison_data = None  # Initialize for later use
    try:
        period_comparison_data = calculate_period_comparison(db, period_hours)
        period_comparison = [PeriodComparisonMetric(**pc) for pc in period_comparison_data] if period_comparison_data else None

        # Update trend indicators based on actual comparison data
        if period_comparison:
            uptime_cmp = next((pc for pc in period_comparison_data if pc["metric_name"] == "call_setup_success_rate"), None)
            latency_cmp = next((pc for pc in period_comparison_data if pc["metric_name"] == "avg_latency"), None)

            if uptime_cmp:
                trend_uptime = uptime_cmp.get("trend", "stable")
            else:
                trend_uptime = "stable" if network_uptime >= 98 else ("declining" if network_uptime < 95 else "stable")

            # Determine incident trend from comparison
            declining_count = sum(1 for pc in period_comparison_data if pc.get("trend") == "declining")
            improving_count = sum(1 for pc in period_comparison_data if pc.get("trend") == "improving")
            trend_incidents = "improving" if improving_count > declining_count else ("declining" if declining_count > improving_count else "stable")
        else:
            trend_uptime = "stable" if network_uptime >= 98 else ("declining" if network_uptime < 95 else "stable")
            trend_incidents = "improving" if total_alerts < 100 else ("declining" if total_alerts > 500 else "stable")
    except Exception as e:
        logger.warning(f"Failed to get period comparison: {e}")
        period_comparison = None
        trend_uptime = "stable" if network_uptime >= 98 else ("declining" if network_uptime < 95 else "stable")
        trend_incidents = "improving" if total_alerts < 100 else ("declining" if total_alerts > 500 else "stable")

    # Get historical revenue loss from actual alert data
    historical_loss = None  # Initialize for later use
    try:
        historical_loss = get_historical_revenue_loss(db, period_hours)
        historical_revenue_loss = historical_loss.get("total_loss", actual_revenue_loss)
    except Exception as e:
        logger.warning(f"Failed to get historical revenue loss: {e}")
        historical_revenue_loss = actual_revenue_loss

    # Get incident statistics for MTTR
    incident_stats = None  # Initialize for later use
    try:
        incident_stats = get_incident_statistics(db, period_hours)
        mttr_minutes = incident_stats.get("mttr_minutes", 30.0)
        actual_avg_resolution = mttr_minutes
    except Exception as e:
        logger.warning(f"Failed to get incident statistics: {e}")
        mttr_minutes = None
        actual_avg_resolution = 30.0

    # Generate rule-based AI insights - pass pre-computed data to avoid duplicate queries
    try:
        ai_insights_data = generate_rule_based_executive_insights(
            db,
            period_hours,
            precomputed_period_comparison=period_comparison_data,
            precomputed_revenue_loss=historical_loss,
            precomputed_incident_stats=incident_stats,
        )
        ai_insights = [ExecutiveInsight(**insight) for insight in ai_insights_data] if ai_insights_data else None
    except Exception as e:
        logger.warning(f"Failed to generate AI insights: {e}")
        ai_insights = None

    # Determine data source used
    kpi_model = get_appropriate_kpi_model(period_hours)
    data_source = kpi_model.__tablename__

    trend_revenue_impact = "improving" if ai_cost_savings > actual_revenue_loss else "stable"

    # Determine period string
    period = "realtime" if period_hours <= 1 else ("daily" if period_hours <= 24 else ("weekly" if period_hours <= 168 else "monthly"))

    response = ExecutiveSummaryResponse(
        timestamp=datetime.now(),
        period=period,
        period_hours=period_hours,
        total_towers=total_towers,
        healthy_towers=operational,
        degraded_towers=degraded,
        outage_towers=outage,
        maintenance_towers=maintenance,
        network_uptime_percent=round(network_uptime, 2),
        sla_compliance_percent=round(max(0, sla_compliance), 1),
        active_sla_breaches=active_breaches,
        near_breach_warnings=warning_alerts_count,
        breaches_this_period=active_breaches,
        revenue_at_risk=round(revenue_at_risk, 2),
        revenue_protected=round(revenue_protected, 2),
        actual_revenue_loss=round(actual_revenue_loss, 2),
        ai_cost_savings=round(ai_cost_savings, 2),
        sla_penalty_exposure=round(sla_penalty_exposure, 2),
        net_financial_impact=net_financial_impact,
        historical_revenue_loss=round(historical_revenue_loss, 2),
        total_alerts=total_alerts,
        critical_alerts=critical_alerts,
        warning_alerts=warning_alerts_count,
        auto_resolved=successful_actions,
        manual_interventions=manual_interventions,
        avg_resolution_time_minutes=round(actual_avg_resolution, 1),
        mttr_minutes=mttr_minutes,
        avg_latency_ms=round(avg_latency, 2),
        call_success_rate=round(avg_call_success, 2),
        throughput_mbps=round(avg_throughput, 2),
        affected_users_current=affected_users_current,
        regions=regions_list,
        top_issues=top_issues_list,
        trend_uptime=trend_uptime,
        trend_incidents=trend_incidents,
        trend_revenue_impact=trend_revenue_impact,
        # NEW: Historical data fields
        kpi_trend_data=kpi_trend_points,
        period_comparison=period_comparison,
        ai_insights=ai_insights,
        data_source=data_source,
    )

    # Cache response for 5 seconds to reduce database load
    response_cache.set(cache_key, response, ttl_seconds=5.0)
    return response


@app.get(f"{settings.API_V1_STR}/executive/kpis", response_model=ExecutiveKPIResponse)
def get_executive_kpis(
    granularity: str = Query("hourly", description="hourly or daily"),
    period_days: int = Query(7, ge=1, le=30),
    db: Session = Depends(get_db),
):
    """
    Get executive KPI trends for charting.
    Returns time-series data for key metrics.
    """
    from sqlalchemy import text

    cutoff_time = datetime.now() - timedelta(days=period_days)

    # Build aggregation query
    ALLOWED_GRANULARITIES = {
        "hourly": "date_trunc('hour', timestamp)",
        "daily": "date_trunc('day', timestamp)",
    }
    if granularity not in ALLOWED_GRANULARITIES:
        granularity = "daily"
    date_trunc = ALLOWED_GRANULARITIES[granularity]

    query = text(f"""
        SELECT
            {date_trunc} as period,
            AVG(avg_latency) as latency,
            AVG(throughput_mbps) as throughput,
            AVG(call_drop_rate) as call_drop,
            AVG(call_setup_success_rate) as call_success,
            COUNT(DISTINCT tower_id) as active_towers
        FROM kpi_metrics
        WHERE timestamp >= :cutoff
        GROUP BY {date_trunc}
        ORDER BY period ASC
    """)

    results = db.execute(query, {"cutoff": cutoff_time}).fetchall()

    data_points = []
    for row in results:
        data_points.append({
            "timestamp": row[0].isoformat() if row[0] else None,
            "latency_ms": round(float(row[1]), 2) if row[1] else 0,
            "throughput_mbps": round(float(row[2]), 2) if row[2] else 0,
            "call_drop_rate": round(float(row[3]), 2) if row[3] else 0,
            "call_success_rate": round(float(row[4]), 2) if row[4] else 0,
            "active_towers": row[5] or 0,
        })

    # Calculate summary KPIs
    total_towers = db.execute(select(func.count(CellTowerModel.id))).scalar() or 1
    healthy_towers = db.execute(
        select(func.count(CellTowerModel.id)).where(CellTowerModel.status != 'OUTAGE')
    ).scalar() or 0
    network_availability = (healthy_towers / total_towers) * 100

    # Self-healing stats
    total_actions = db.execute(
        select(func.count(SelfHealingActionModel.id)).where(
            SelfHealingActionModel.start_time >= cutoff_time
        )
    ).scalar() or 1
    successful_actions = db.execute(
        select(func.count(SelfHealingActionModel.id)).where(
            SelfHealingActionModel.start_time >= cutoff_time,
            SelfHealingActionModel.status == 'COMPLETED'
        )
    ).scalar() or 0
    self_healing_success_rate = (successful_actions / total_actions) * 100 if total_actions > 0 else 0

    # SLA compliance
    active_breaches = db.execute(
        select(func.count(SLABreachModel.id)).where(SLABreachModel.resolved == False)
    ).scalar() or 0
    sla_compliance = 100 - (active_breaches * 2)

    # Estimated customer impact (lower is better)
    outage_towers = total_towers - healthy_towers
    customer_impact_score = min(100, max(0, 100 - (outage_towers / total_towers * 100 * 10)))

    # Financial efficiency (savings vs losses ratio)
    financial_efficiency = min(100, self_healing_success_rate * 1.2)

    return ExecutiveKPIResponse(
        network_availability=round(network_availability, 2),
        mean_time_to_repair_minutes=30.0,
        self_healing_success_rate=round(self_healing_success_rate, 2),
        customer_impact_score=round(customer_impact_score, 2),
        financial_efficiency=round(financial_efficiency, 2),
        sla_compliance=round(max(0, sla_compliance), 2),
    )


# ===== DC/EQUIPMENT CAPACITY SUMMARY ENDPOINT =====

from .schemas import (
    DCEquipmentCapacitySummaryResponse,
    DCCapacitySummary,
    ComponentCapacitySummary,
)
from .models import (
    MSCModel, SGWModel, PGWModel, MMEModel, HLRModel, SMSCModel,
    ComponentMetricsHistoryModel,
)


@app.get(
    f"{settings.API_V1_STR}/capacity-planning/dc-equipment-summary",
    response_model=DCEquipmentCapacitySummaryResponse,
)
@cache_response(ttl_seconds=30, key_prefix="dc_equipment_summary")
def get_dc_equipment_capacity_summary(
    db: Session = Depends(get_db),
):
    """
    Get a summary of DC and core network equipment capacity.

    Returns per-DC capacity (power, cooling, rack, network) and per-component-type
    utilization summaries (MSC, SGW, PGW, MME, HLR, SMSC) with growth trends
    and upgrade priorities.

    This is a lightweight read-only endpoint that does not require running
    the full agentic pipeline.
    """
    try:
        # --- Fetch all data centers ---
        dcs = db.execute(select(DataCenterModel)).scalars().all()

        dc_summaries = []
        total_components = 0
        critical_issues = []
        upgrade_priorities = []

        # Component query config: (type, model, id_field, util_field)
        COMPONENT_QUERIES = [
            ("MSC", MSCModel, "msc_id", "call_utilization_percent"),
            ("SGW", SGWModel, "sgw_id", "bearer_utilization_percent"),
            ("PGW", PGWModel, "pgw_id", "session_utilization_percent"),
            ("MME", MMEModel, "mme_id", "ue_utilization_percent"),
            ("HLR", HLRModel, "hlr_id", "subscriber_utilization"),
            ("SMSC", SMSCModel, "smsc_id", None),  # calculated dynamically
        ]

        THRESHOLDS = {
            "MSC": {"upgrade": 70, "critical": 85},
            "SGW": {"upgrade": 65, "critical": 80},
            "PGW": {"upgrade": 65, "critical": 80},
            "MME": {"upgrade": 60, "critical": 75},
            "HLR": {"upgrade": 70, "critical": 85},
            "SMSC": {"upgrade": 60, "critical": 80},
        }

        # --- Per-DC summaries ---
        for dc in dcs:
            power_util = 0.0
            if dc.power_capacity_mw and dc.power_capacity_mw > 0:
                power_util = (dc.current_power_mw or 0) / dc.power_capacity_mw * 100

            rack_util = 0.0
            if dc.total_rack_units and dc.total_rack_units > 0:
                rack_util = (dc.used_rack_units or 0) / dc.total_rack_units * 100

            net_util = dc.current_network_utilization_percent or 0.0

            # Count hosted components
            components_by_type = {}
            hosted_fields = [
                ("MSC", dc.hosted_mscs),
                ("SGW", dc.hosted_sgws),
                ("PGW", dc.hosted_pgws),
                ("MME", dc.hosted_mmes),
                ("HLR", dc.hosted_hlrs),
                ("SMSC", dc.hosted_smscs),
            ]
            dc_total_components = 0
            for comp_type, hosted_list in hosted_fields:
                count = len(hosted_list) if hosted_list else 0
                if count > 0:
                    components_by_type[comp_type] = count
                    dc_total_components += count
            total_components += dc_total_components

            # Determine growth rate from recent history
            growth_rate = 0.0
            recent_history = db.execute(
                select(ComponentMetricsHistoryModel)
                .where(ComponentMetricsHistoryModel.datacenter_id == dc.dc_id)
                .where(ComponentMetricsHistoryModel.recorded_at >= datetime.now() - timedelta(days=30))
                .order_by(ComponentMetricsHistoryModel.recorded_at.asc())
            ).scalars().all()

            if len(recent_history) >= 4:
                quarter = len(recent_history) // 4
                first_q = recent_history[:quarter]
                last_q = recent_history[-quarter:]
                first_avg = sum(h.utilization_percent or 0 for h in first_q) / len(first_q)
                last_avg = sum(h.utilization_percent or 0 for h in last_q) / len(last_q)
                if first_avg > 0:
                    growth_rate = (last_avg - first_avg) / first_avg * 100
                    # Normalize to monthly
                    growth_rate = growth_rate  # Already ~30 day window

            # Determine upgrade priority
            max_util = max(power_util, rack_util, net_util)
            if max_util >= 90:
                priority = "critical"
                critical_issues.append(f"{dc.name}: resource utilization at {max_util:.1f}%")
            elif max_util >= 75:
                priority = "high"
            elif max_util >= 60:
                priority = "medium"
            else:
                priority = "low"

            if priority in ("critical", "high"):
                upgrade_priorities.append({
                    "dc_id": dc.dc_id,
                    "name": dc.name,
                    "city": dc.city,
                    "priority": priority,
                    "max_utilization": round(max_util, 1),
                    "reason": f"Power: {power_util:.1f}%, Rack: {rack_util:.1f}%, Network: {net_util:.1f}%",
                })

            dc_summaries.append(DCCapacitySummary(
                dc_id=dc.dc_id,
                name=dc.name,
                city=dc.city or "",
                region=dc.region or "",
                status=dc.status or "unknown",
                tier=dc.tier or "",
                power_capacity_mw=dc.power_capacity_mw or 0,
                current_power_mw=dc.current_power_mw or 0,
                power_utilization_percent=round(power_util, 1),
                cooling_capacity_mw=dc.cooling_capacity_mw or 0,
                pue=dc.pue or 0,
                total_rack_units=dc.total_rack_units or 0,
                used_rack_units=dc.used_rack_units or 0,
                rack_utilization_percent=round(rack_util, 1),
                network_uplinks_gbps=dc.network_uplinks_gbps or 0,
                network_utilization_percent=round(net_util, 1),
                avg_cpu_utilization=dc.avg_cpu_utilization or 0,
                avg_memory_utilization=dc.avg_memory_utilization or 0,
                avg_storage_utilization=dc.avg_storage_utilization or 0,
                total_components=dc_total_components,
                components_by_type=components_by_type,
                growth_rate_per_month=round(growth_rate, 2),
                upgrade_priority=priority,
            ))

        # --- Per-component-type summaries ---
        component_summaries = []
        for comp_type, model_cls, id_field, util_field in COMPONENT_QUERIES:
            components = db.execute(select(model_cls)).scalars().all()
            if not components:
                continue

            count = len(components)
            utilizations = []
            cpu_utils = []
            mem_utils = []

            for comp in components:
                if util_field and hasattr(comp, util_field):
                    u = getattr(comp, util_field) or 0
                elif comp_type == "SMSC":
                    max_tps = getattr(comp, "max_tps", None) or 1
                    cur_tps = getattr(comp, "current_tps", None) or 0
                    u = (cur_tps / max_tps) * 100
                else:
                    u = 0
                utilizations.append(u)
                cpu_utils.append(getattr(comp, "cpu_utilization", 0) or 0)
                mem_utils.append(getattr(comp, "memory_utilization", 0) or 0)

            avg_util = sum(utilizations) / count if count else 0
            max_util = max(utilizations) if utilizations else 0
            thresholds = THRESHOLDS.get(comp_type, {"upgrade": 70, "critical": 85})
            critical_count = sum(1 for u in utilizations if u >= thresholds["critical"])
            high_count = sum(1 for u in utilizations if thresholds["upgrade"] <= u < thresholds["critical"])

            # Trend from historical data
            history = db.execute(
                select(ComponentMetricsHistoryModel)
                .where(ComponentMetricsHistoryModel.component_type == comp_type)
                .where(ComponentMetricsHistoryModel.recorded_at >= datetime.now() - timedelta(days=30))
                .order_by(ComponentMetricsHistoryModel.recorded_at.asc())
            ).scalars().all()

            trend_direction = "stable"
            growth_rate_month = 0.0
            projected_days = None

            if len(history) >= 4:
                quarter = len(history) // 4
                first_q = history[:quarter]
                last_q = history[-quarter:]
                first_avg_h = sum(h.utilization_percent or 0 for h in first_q) / len(first_q) if first_q else 0
                last_avg_h = sum(h.utilization_percent or 0 for h in last_q) / len(last_q) if last_q else 0
                diff = last_avg_h - first_avg_h
                if first_avg_h > 0:
                    growth_rate_month = diff / first_avg_h * 100
                if diff > 2:
                    trend_direction = "increasing"
                elif diff < -2:
                    trend_direction = "decreasing"

                # Project days to 80% threshold
                if growth_rate_month > 0 and avg_util < 80:
                    remaining = 80 - avg_util
                    monthly_growth_abs = avg_util * growth_rate_month / 100
                    if monthly_growth_abs > 0:
                        projected_days = int(remaining / monthly_growth_abs * 30)

            if critical_count > 0:
                critical_issues.append(
                    f"{comp_type}: {critical_count} component(s) above critical threshold ({thresholds['critical']}%)"
                )

            component_summaries.append(ComponentCapacitySummary(
                component_type=comp_type,
                total_count=count,
                avg_utilization_percent=round(avg_util, 1),
                max_utilization_percent=round(max_util, 1),
                critical_count=critical_count,
                high_count=high_count,
                avg_cpu_utilization=round(sum(cpu_utils) / count if count else 0, 1),
                avg_memory_utilization=round(sum(mem_utils) / count if count else 0, 1),
                trend_direction=trend_direction,
                avg_growth_rate_per_month=round(growth_rate_month, 2),
                projected_days_to_threshold=projected_days,
            ))

        # Sort upgrade priorities by severity
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        upgrade_priorities.sort(key=lambda x: priority_order.get(x["priority"], 3))

        # Overall health score
        all_dc_utils = [
            max(dc.power_utilization_percent, dc.rack_utilization_percent, dc.network_utilization_percent)
            for dc in dc_summaries
        ] if dc_summaries else [0]
        avg_max_util = sum(all_dc_utils) / len(all_dc_utils)
        health_score = max(0, 100 - avg_max_util * 0.8)  # Higher utilization = lower health

        # Aggregate metrics
        avg_power = sum(dc.power_utilization_percent for dc in dc_summaries) / len(dc_summaries) if dc_summaries else 0
        avg_rack = sum(dc.rack_utilization_percent for dc in dc_summaries) / len(dc_summaries) if dc_summaries else 0
        avg_net = sum(dc.network_utilization_percent for dc in dc_summaries) / len(dc_summaries) if dc_summaries else 0

        return DCEquipmentCapacitySummaryResponse(
            timestamp=datetime.now().isoformat(),
            total_datacenters=len(dcs),
            total_components=total_components,
            avg_power_utilization=round(avg_power, 1),
            avg_rack_utilization=round(avg_rack, 1),
            avg_network_utilization=round(avg_net, 1),
            datacenters=dc_summaries,
            component_summaries=component_summaries,
            overall_health_score=round(health_score, 1),
            critical_issues=critical_issues,
            upgrade_priorities=upgrade_priorities[:10],  # Top 10
        )

    except Exception as e:
        logger.error(f"DC equipment capacity summary failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=safe_error_response(e, "DC equipment capacity summary"))
