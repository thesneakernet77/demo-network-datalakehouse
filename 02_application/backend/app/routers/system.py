"""System control, generator, AI optimization, data retention, stats, and settings endpoints."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import Optional
from datetime import datetime, timedelta

from ..config import settings
from ..database import get_db
from ..models import (
    CellTowerModel, KPIMetricsModel, AlertModel, SelfHealingActionModel,
    SystemSettingsModel,
)
from ..schemas import SystemSettings, SystemSettingsCreate
from .deps import safe_error_response, llm_paused as _llm_paused_module
import app.routers.deps as deps_mod

logger = logging.getLogger(__name__)

router = APIRouter(tags=["System"])


# ===== SYSTEM CONTROL ENDPOINTS =====

@router.get(f"{settings.API_V1_STR}/system/status")
async def get_system_status():
    """Get overall system status including data generation and LLM states"""
    from ..background_tasks import background_generator

    return {
        "data_generation": {
            "running": background_generator.running,
            "paused": background_generator.is_paused(),
            "stats": background_generator.get_stats()
        },
        "llm": {
            "paused": deps_mod.llm_paused
        },
        "timestamp": datetime.now().isoformat()
    }


@router.post(f"{settings.API_V1_STR}/system/pause")
async def pause_system(
    data_generation: bool = Query(True, description="Pause data generation"),
    llm: bool = Query(True, description="Pause LLM queries")
):
    """Pause data generation and/or LLM queries to reduce system load"""
    from ..background_tasks import background_generator

    results = {}

    if data_generation:
        background_generator.pause()
        results["data_generation"] = "paused"

    if llm:
        deps_mod.llm_paused = True
        results["llm"] = "paused"

    print(f"⏸️ System paused: {results}")
    return {
        "status": "paused",
        "paused": results,
        "timestamp": datetime.now().isoformat()
    }


@router.post(f"{settings.API_V1_STR}/system/resume")
async def resume_system(
    data_generation: bool = Query(True, description="Resume data generation"),
    llm: bool = Query(True, description="Resume LLM queries")
):
    """Resume data generation and/or LLM queries"""
    from ..background_tasks import background_generator

    results = {}

    if data_generation:
        background_generator.resume()
        results["data_generation"] = "resumed"

    if llm:
        deps_mod.llm_paused = False
        results["llm"] = "resumed"

    print(f"▶️ System resumed: {results}")
    return {
        "status": "resumed",
        "resumed": results,
        "timestamp": datetime.now().isoformat()
    }


@router.get(f"{settings.API_V1_STR}/system/llm-paused")
async def is_llm_paused():
    """Check if LLM queries are paused (used by frontend to skip LLM calls)"""
    return {"paused": deps_mod.llm_paused}


# ===== STATISTICS ENDPOINTS =====

@router.get(f"{settings.API_V1_STR}/stats")
def get_statistics(db: Session = Depends(get_db)):
    """Get overall statistics (useful for monitoring and NiFi dashboards)"""
    from ..background_tasks import background_generator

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


# ===== BACKGROUND GENERATOR CONTROL =====

@router.get(f"{settings.API_V1_STR}/generator/status")
def get_generator_status():
    """Get background data generator status"""
    from ..background_tasks import background_generator
    return background_generator.get_stats()


@router.post(f"{settings.API_V1_STR}/generator/start")
async def start_generator():
    """Start background data generator"""
    from ..background_tasks import background_generator
    await background_generator.start()
    return {"status": "started", "message": "Background generator started"}


@router.post(f"{settings.API_V1_STR}/generator/stop")
async def stop_generator():
    """Stop background data generator"""
    from ..background_tasks import background_generator
    await background_generator.stop()
    return {"status": "stopped", "message": "Background generator stopped"}


# ===== AI OPTIMIZATION ENDPOINTS =====

@router.get(f"{settings.API_V1_STR}/ai-optimization")
def get_ai_optimization_settings():
    """Get current AI optimization settings."""
    from ..background_tasks import background_generator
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


@router.put(f"{settings.API_V1_STR}/ai-optimization")
def update_ai_optimization_settings(
    llm_sample_rate: int = None,
    tower_cooldown_minutes: int = None,
    cache_ttl_minutes: int = None,
):
    """Update AI optimization settings to reduce LLM usage and costs."""
    from ..background_tasks import background_generator
    updated = background_generator.set_ai_optimization_settings(
        llm_sample_rate=llm_sample_rate,
        tower_cooldown_minutes=tower_cooldown_minutes,
        cache_ttl_minutes=cache_ttl_minutes,
    )
    return {"updated": True, "settings": updated}


@router.post(f"{settings.API_V1_STR}/ai-optimization/clear-cache")
def clear_ai_caches():
    """Clear all AI analysis caches and tower cooldowns"""
    from ..background_tasks import background_generator
    return background_generator.clear_ai_caches()


# ===== DATA RETENTION ENDPOINTS =====

@router.get(f"{settings.API_V1_STR}/retention/status")
def get_retention_status(db: Session = Depends(get_db)):
    """Get data retention service status and statistics"""
    from ..data_retention import data_retention_service
    from ..models import (
        KPIMetrics1MinModel, KPIMetrics5MinModel,
        KPIMetricsHourlyModel, KPIMetricsDailyModel
    )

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


@router.post(f"{settings.API_V1_STR}/retention/cleanup")
async def trigger_cleanup():
    """Manually trigger data cleanup"""
    from ..data_retention import data_retention_service
    await data_retention_service._cleanup_old_data()
    return {
        "status": "success",
        "message": "Cleanup triggered",
        "stats": data_retention_service.get_stats(),
    }


# ===== SYSTEM SETTINGS ENDPOINTS =====

@router.get(f"{settings.API_V1_STR}/system/settings", response_model=SystemSettings)
def get_system_settings(db: Session = Depends(get_db)):
    """Get system settings (shared across all users)"""
    query = select(SystemSettingsModel).where(SystemSettingsModel.id == 1)
    result = db.execute(query)
    settings_model = result.scalar_one_or_none()

    if not settings_model:
        query = select(SystemSettingsModel).where(SystemSettingsModel.setting_key == "default")
        result = db.execute(query)
        settings_model = result.scalar_one_or_none()

    if not settings_model:
        raise HTTPException(status_code=404, detail="System settings not found. Create one first.")

    return settings_model


@router.post(f"{settings.API_V1_STR}/system/settings", response_model=SystemSettings)
def create_or_update_system_settings(
    settings_data: SystemSettingsCreate,
    db: Session = Depends(get_db),
):
    """Create or update system settings"""
    try:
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
        else:
            new_settings = SystemSettingsModel(
                id=1,
                setting_key="default",
                **settings_data.model_dump()
            )
            db.add(new_settings)
            db.commit()
            db.refresh(new_settings)
            return new_settings
    except Exception as e:
        db.rollback()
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
