"""Financial impact tracking and summary endpoints."""
import logging
from typing import Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from ..config import settings
from ..database import get_db
from ..models import (
    FinancialImpactModel, FinancialSummaryModel,
    SLAConfigModel, SLABreachModel,
    CellTowerModel, SelfHealingActionModel, AlertModel,
)
from ..schemas import (
    FinancialImpact, FinancialImpactListResponse, FinancialSummary,
)
from .deps import safe_error_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Financial"])


@router.get(f"{settings.API_V1_STR}/financial/impacts", response_model=FinancialImpactListResponse)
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
        items=impacts,
    )


@router.get(f"{settings.API_V1_STR}/financial/summary", response_model=FinancialSummary)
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
