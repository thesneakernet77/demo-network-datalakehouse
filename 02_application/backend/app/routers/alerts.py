"""Alert endpoints."""
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from ..config import settings
from ..database import get_db
from ..models import CellTowerModel, AlertModel
from ..schemas import (
    Alert, AlertCreate, AlertListResponse,
    GenerateAlertsRequest,
)
from ..generator import generate_alert
from .deps import safe_error_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Alerts"])


@router.post(f"{settings.API_V1_STR}/generate/alerts", response_model=dict)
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


@router.get(f"{settings.API_V1_STR}/alerts", response_model=AlertListResponse)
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
