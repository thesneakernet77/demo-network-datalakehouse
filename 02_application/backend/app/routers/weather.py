"""Weather data endpoints for tower weather conditions and regional summaries."""
import logging
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from datetime import datetime, timedelta

from ..config import settings
from ..database import get_db
from ..models import KPIMetricsModel, CellTowerModel
from ..schemas import WeatherSummaryResponse, WeatherRegionSummary, TowerWeatherResponse
from .deps import safe_error_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Weather"])


@router.get(f"{settings.API_V1_STR}/weather/summary")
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


@router.get(f"{settings.API_V1_STR}/weather/tower/{{tower_id}}")
def get_tower_weather(tower_id: str, db: Session = Depends(get_db)):
    """Get current weather data for a specific tower"""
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
