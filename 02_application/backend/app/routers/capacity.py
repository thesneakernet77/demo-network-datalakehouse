"""Capacity planning endpoints (agentic and DC equipment summary)."""
import logging
from datetime import datetime, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from ..config import settings
from ..database import get_db
from ..models import (
    MSCModel, SGWModel, PGWModel, MMEModel, HLRModel, SMSCModel,
    ComponentMetricsHistoryModel, DataCenterModel,
)
from ..schemas import (
    AgentThought,
    AgenticCapacityPlanningRequest,
    AgenticCapacityPlanningStartResponse,
    AgenticCapacityPlanningStatus,
    DCEquipmentCapacitySummaryResponse,
    DCCapacitySummary,
    ComponentCapacitySummary,
)
from ..performance import cache_response
from .deps import safe_error_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Capacity"])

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


# ===== AGENTIC CAPACITY PLANNING ENDPOINTS =====


@router.post(f"{settings.API_V1_STR}/capacity-planning/agentic/start", response_model=AgenticCapacityPlanningStartResponse)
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
    from ..agentic_capacity_planner import start_agentic_capacity_planning as start_planning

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


@router.get(f"{settings.API_V1_STR}/capacity-planning/agentic/{{execution_id}}", response_model=AgenticCapacityPlanningStatus)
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
    from ..agentic_capacity_planner import get_execution_status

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


# ===== DC EQUIPMENT CAPACITY SUMMARY ENDPOINT =====


@router.get(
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
        critical_issues: List[str] = []
        upgrade_priorities: List[dict] = []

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
