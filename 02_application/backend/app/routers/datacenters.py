"""Datacenter endpoints."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import Optional

from ..config import settings
from ..database import get_db
from ..models import DataCenterModel

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Datacenters"])


@router.get(f"{settings.API_V1_STR}/datacenters")
def get_datacenters(
    region: Optional[str] = Query(None, description="Filter by region"),
    city: Optional[str] = Query(None, description="Filter by city"),
    status: Optional[str] = Query(None, description="Filter by status"),
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return"),
    db: Session = Depends(get_db),
):
    """Get list of datacenters with optional filtering."""
    query = select(DataCenterModel)

    if region:
        query = query.where(DataCenterModel.region == region)
    if city:
        query = query.where(DataCenterModel.city == city)
    if status:
        query = query.where(DataCenterModel.status == status)

    count_query = select(func.count(DataCenterModel.id))
    if region:
        count_query = count_query.where(DataCenterModel.region == region)
    if city:
        count_query = count_query.where(DataCenterModel.city == city)
    if status:
        count_query = count_query.where(DataCenterModel.status == status)
    total = db.execute(count_query).scalar() or 0

    query = query.order_by(DataCenterModel.name).offset(skip).limit(limit)
    datacenters = db.execute(query).scalars().all()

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


@router.get(f"{settings.API_V1_STR}/datacenters/metadata/summary")
def get_datacenter_metadata_summary(db: Session = Depends(get_db)):
    """Get summary of datacenter metadata including regions, cities, and statuses with counts."""
    region_query = select(
        DataCenterModel.region,
        func.count(DataCenterModel.dc_id).label('count')
    ).where(DataCenterModel.region.isnot(None)).group_by(DataCenterModel.region)
    region_result = db.execute(region_query).all()
    regions = [{"value": row[0], "count": row[1]} for row in region_result if row[0]]

    city_query = select(
        DataCenterModel.city,
        DataCenterModel.region,
        func.count(DataCenterModel.dc_id).label('count')
    ).where(DataCenterModel.city.isnot(None)).group_by(DataCenterModel.city, DataCenterModel.region)
    city_result = db.execute(city_query).all()
    cities = [{"value": row[0], "count": row[2], "region": row[1]} for row in city_result if row[0]]

    status_query = select(
        DataCenterModel.status,
        func.count(DataCenterModel.dc_id).label('count')
    ).where(DataCenterModel.status.isnot(None)).group_by(DataCenterModel.status)
    status_result = db.execute(status_query).all()
    statuses = [{"value": row[0], "count": row[1]} for row in status_result if row[0]]

    total_count = db.execute(select(func.count(DataCenterModel.dc_id))).scalar() or 0

    return {
        "total_datacenters": total_count,
        "regions": regions,
        "cities": cities,
        "statuses": statuses,
    }
