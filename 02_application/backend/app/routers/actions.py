"""Self-healing action endpoints."""
import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from sqlalchemy import func as sqlfunc
from sqlalchemy.dialects.postgresql import insert as pg_insert

from ..config import settings
from ..database import get_db
from ..models import CellTowerModel, SelfHealingActionModel
from ..schemas import (
    SelfHealingAction, SelfHealingActionCreate, ActionListResponse,
    GenerateActionsRequest,
)
from ..generator import generate_self_healing_action
from .deps import safe_error_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Actions"])


@router.post(f"{settings.API_V1_STR}/generate/actions", response_model=dict)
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


@router.get(f"{settings.API_V1_STR}/actions", response_model=ActionListResponse)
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


@router.get(f"{settings.API_V1_STR}/actions/status-summary")
def get_action_status_summary(db: Session = Depends(get_db)):
    """Get summary of action statuses for debugging"""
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


@router.post(f"{settings.API_V1_STR}/actions/cleanup")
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
