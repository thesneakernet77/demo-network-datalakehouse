"""
AI Insights Module - Rule-based insight generators for autonomous network analysis.

This module provides rule-based analysis that works WITHOUT requiring an LLM.
It generates insights from network data patterns, sensor readings, and historical trends.

Ported from src/services/aiAgentService.ts generateRuleBasedInsights()
"""

import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set
from enum import Enum
from dataclasses import dataclass, field
from collections import defaultdict

from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_

from .models import CellTowerModel as CellTower, KPIMetricsModel as KPIMetrics, AlertModel as Alert, SelfHealingActionModel as SelfHealingAction
from .sensor_generator import (
    generate_equipment_sensor_data,
    generate_antenna_sensor_data,
    generate_environmental_sensor,
)


class InsightType(str, Enum):
    """Types of AI insights"""
    PATTERN_DETECTED = "pattern_detected"
    ANOMALY_FORECAST = "anomaly_forecast"
    ROOT_CAUSE = "root_cause"
    OPTIMIZATION = "optimization"
    CAPACITY_WARNING = "capacity_warning"
    DEGRADATION_TREND = "degradation_trend"


@dataclass
class ChartDataPoint:
    """Single data point for insight charts"""
    date: str
    value: float
    label: Optional[str] = None


@dataclass
class ChartSeries:
    """Chart series data"""
    name: str
    data: List[ChartDataPoint]


@dataclass
class InsightChartData:
    """Chart data for insights"""
    type: str  # 'line', 'bar', 'area', 'pie'
    title: str
    x_axis_label: Optional[str] = None
    y_axis_label: Optional[str] = None
    data: List[ChartDataPoint] = field(default_factory=list)
    series: List[ChartSeries] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "title": self.title,
            "xAxisLabel": self.x_axis_label,
            "yAxisLabel": self.y_axis_label,
            "data": [{"date": d.date, "value": d.value, "label": d.label} for d in self.data],
            "series": [
                {"name": s.name, "data": [{"date": d.date, "value": d.value, "label": d.label} for d in s.data]}
                for s in self.series
            ],
        }


@dataclass
class AIInsight:
    """AI-generated insight about network state"""
    id: str
    timestamp: datetime
    insight_type: InsightType
    severity: str  # 'info', 'warning', 'critical'
    title: str
    description: str
    recommendation: str
    confidence: float
    affected_tower_ids: List[str]
    related_alert_ids: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    expires_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat(),
            "type": self.insight_type.value,
            "severity": self.severity,
            "title": self.title,
            "description": self.description,
            "recommendation": self.recommendation,
            "confidence": self.confidence,
            "affectedTowers": self.affected_tower_ids,
            "relatedAlerts": self.related_alert_ids,
            "metadata": self.metadata,
            "expiresAt": self.expires_at.isoformat() if self.expires_at else None,
        }


def get_daily_aggregated_kpis(db: Session, days: int = 30) -> List[Dict[str, Any]]:
    """Get daily aggregated KPI statistics for the last N days using a single efficient query"""
    start_date = datetime.utcnow() - timedelta(days=days)

    # Single query with GROUP BY instead of 30 separate queries
    results = db.query(
        func.date(KPIMetrics.timestamp).label('day'),
        func.avg(KPIMetrics.call_setup_success_rate).label('avg_call_setup'),
        func.avg(KPIMetrics.handover_success_rate).label('avg_handover'),
        func.avg(KPIMetrics.call_drop_rate).label('avg_call_drop'),
        func.count(KPIMetrics.metric_id).label('count')
    ).filter(
        KPIMetrics.timestamp >= start_date
    ).group_by(
        func.date(KPIMetrics.timestamp)
    ).order_by(
        func.date(KPIMetrics.timestamp)
    ).all()

    daily_data = []
    for row in results:
        if row.count > 0:
            daily_data.append({
                "date": row.day.strftime("%Y-%m-%d") if hasattr(row.day, 'strftime') else str(row.day),
                "avgCallSetupSuccess": float(row.avg_call_setup or 0),
                "avgHandoverSuccess": float(row.avg_handover or 0),
                "avgCallDropRate": float(row.avg_call_drop or 0),
                "count": row.count,
            })

    return daily_data


def get_daily_alert_counts(db: Session, days: int = 30) -> List[Dict[str, Any]]:
    """Get daily alert counts by severity for the last N days using a single efficient query"""
    start_date = datetime.utcnow() - timedelta(days=days)

    # Single query with GROUP BY instead of 30 separate queries
    results = db.query(
        func.date(Alert.timestamp).label('day'),
        Alert.severity,
        func.count(Alert.alert_id).label('count')
    ).filter(
        Alert.timestamp >= start_date
    ).group_by(
        func.date(Alert.timestamp),
        Alert.severity
    ).order_by(
        func.date(Alert.timestamp)
    ).all()

    # Aggregate results by day
    daily_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "critical": 0, "warning": 0, "info": 0})
    for row in results:
        day_str = row.day.strftime("%Y-%m-%d") if hasattr(row.day, 'strftime') else str(row.day)
        daily_counts[day_str]["total"] += row.count
        if row.severity in ('critical', 'warning', 'info'):
            daily_counts[day_str][row.severity] += row.count

    # Convert to sorted list
    daily_data = [
        {"date": day, **counts}
        for day, counts in sorted(daily_counts.items())
    ]

    return daily_data


def get_daily_action_stats(db: Session, days: int = 30) -> List[Dict[str, Any]]:
    """Get daily self-healing action statistics for the last N days using a single efficient query"""
    start_date = datetime.utcnow() - timedelta(days=days)

    # Single query with GROUP BY instead of 30 separate queries
    results = db.query(
        func.date(SelfHealingAction.start_time).label('day'),
        SelfHealingAction.status,
        func.count(SelfHealingAction.action_id).label('count'),
        func.avg(SelfHealingAction.effectiveness_score).label('avg_effectiveness')
    ).filter(
        SelfHealingAction.start_time >= start_date
    ).group_by(
        func.date(SelfHealingAction.start_time),
        SelfHealingAction.status
    ).order_by(
        func.date(SelfHealingAction.start_time)
    ).all()

    # Aggregate results by day
    daily_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "total": 0, "completed": 0, "failed": 0, "effectiveness_sum": 0, "effectiveness_count": 0
    })
    for row in results:
        day_str = row.day.strftime("%Y-%m-%d") if hasattr(row.day, 'strftime') else str(row.day)
        daily_stats[day_str]["total"] += row.count
        if row.status == 'COMPLETED':
            daily_stats[day_str]["completed"] += row.count
        elif row.status == 'FAILED':
            daily_stats[day_str]["failed"] += row.count
        if row.avg_effectiveness is not None:
            daily_stats[day_str]["effectiveness_sum"] += float(row.avg_effectiveness) * row.count
            daily_stats[day_str]["effectiveness_count"] += row.count

    # Convert to sorted list with computed averages
    daily_data = []
    for day, stats in sorted(daily_stats.items()):
        avg_eff = stats["effectiveness_sum"] / stats["effectiveness_count"] if stats["effectiveness_count"] > 0 else 0
        daily_data.append({
            "date": day,
            "total": stats["total"],
            "completed": stats["completed"],
            "failed": stats["failed"],
            "avgEffectiveness": avg_eff,
        })

    return daily_data


def generate_rule_based_insights(
    db: Session,
    towers: Optional[List[CellTower]] = None,
    alerts: Optional[List[Alert]] = None,
    actions: Optional[List[SelfHealingAction]] = None,
) -> List[AIInsight]:
    """
    Generate rule-based insights from network data.

    This is the main entry point that generates 13+ categories of insights
    without requiring an LLM. Runs automatically in the backend.
    """
    insights: List[AIInsight] = []
    now = datetime.utcnow()

    # Fetch data if not provided
    if towers is None:
        towers = db.query(CellTower).all()
    if alerts is None:
        # Get active alerts (not resolved)
        alerts = db.query(Alert).filter(Alert.status == 'active').all()
    if actions is None:
        # Get recent actions (last 30 days)
        actions = db.query(SelfHealingAction).filter(
            SelfHealingAction.start_time >= now - timedelta(days=30)
        ).all()

    # Get 30-day historical data for charts
    daily_kpis = get_daily_aggregated_kpis(db, 30)
    daily_alerts = get_daily_alert_counts(db, 30)
    daily_actions = get_daily_action_stats(db, 30)

    # Generate sensor data for analysis
    equipment_sensors = []
    antenna_sensors = []
    environmental_sensors = []

    for tower in towers[:50]:  # Sample first 50 towers for performance
        # Convert SQLAlchemy model to dict for sensor generators
        tower_dict = {
            'tower_id': tower.tower_id,
            'status': tower.status,
            'latitude': tower.latitude,
            'longitude': tower.longitude,
            'region': tower.region,
            'climate_zone': tower.climate_zone,
            'manufacturer': tower.manufacturer,
            'hardware_model': tower.hardware_model,
            'technology': tower.technology,
            'sectors': tower.sectors,
        }
        equipment_sensors.append(generate_equipment_sensor_data(tower_dict))
        antenna_sensors.append(generate_antenna_sensor_data(tower_dict))
        environmental_sensors.append(generate_environmental_sensor(tower_dict))

    # ============================================
    # 1. NETWORK HEALTH OVERVIEW (30-day Analysis)
    # ============================================
    healthy_towers = [t for t in towers if t.status == 'healthy']
    degraded_towers = [t for t in towers if t.status == 'degraded']
    outage_towers = [t for t in towers if t.status == 'outage']
    maintenance_towers = [t for t in towers if t.status == 'maintenance']
    health_score = (len(healthy_towers) / len(towers)) * 100 if towers else 0

    # Build KPI trend chart
    kpi_trend_chart = InsightChartData(
        type="line",
        title="30-Day Network KPI Trends",
        x_axis_label="Date",
        y_axis_label="Percentage",
        series=[
            ChartSeries(
                name="Call Setup Success Rate",
                data=[ChartDataPoint(date=d["date"], value=d["avgCallSetupSuccess"], label=f"{d['avgCallSetupSuccess']:.1f}%") for d in daily_kpis]
            ),
            ChartSeries(
                name="Handover Success Rate",
                data=[ChartDataPoint(date=d["date"], value=d["avgHandoverSuccess"], label=f"{d['avgHandoverSuccess']:.1f}%") for d in daily_kpis]
            ),
            ChartSeries(
                name="Call Drop Rate (inverted)",
                data=[ChartDataPoint(date=d["date"], value=100-d["avgCallDropRate"], label=f"{100-d['avgCallDropRate']:.1f}%") for d in daily_kpis]
            ),
        ]
    )

    # Build alert trend chart
    alert_trend_chart = InsightChartData(
        type="bar",
        title="30-Day Alert History",
        x_axis_label="Date",
        y_axis_label="Alert Count",
        data=[ChartDataPoint(date=d["date"], value=d["total"], label=f"{d['total']} alerts") for d in daily_alerts],
        series=[
            ChartSeries(name="Critical", data=[ChartDataPoint(date=d["date"], value=d["critical"], label=str(d["critical"])) for d in daily_alerts]),
            ChartSeries(name="Warning", data=[ChartDataPoint(date=d["date"], value=d["warning"], label=str(d["warning"])) for d in daily_alerts]),
            ChartSeries(name="Info", data=[ChartDataPoint(date=d["date"], value=d["info"], label=str(d["info"])) for d in daily_alerts]),
        ]
    )

    # Calculate 30-day averages
    avg_call_setup = sum(d["avgCallSetupSuccess"] for d in daily_kpis) / len(daily_kpis) if daily_kpis else 0
    avg_handover = sum(d["avgHandoverSuccess"] for d in daily_kpis) / len(daily_kpis) if daily_kpis else 0
    total_alerts_30d = sum(d["total"] for d in daily_alerts)
    total_actions_30d = sum(d["total"] for d in daily_actions)

    insights.append(AIInsight(
        id=f"rule-network-health-{int(now.timestamp())}",
        timestamp=now,
        insight_type=InsightType.PATTERN_DETECTED,
        severity="info" if health_score >= 95 else "warning" if health_score >= 85 else "critical",
        title="Network Health Overview (30-Day Analysis)",
        description=f"Overall network health: {health_score:.1f}%. {len(healthy_towers)} healthy, {len(degraded_towers)} degraded, {len(outage_towers)} outage, {len(maintenance_towers)} in maintenance out of {len(towers)} total towers.\n\n30-Day Summary:\n• Avg Call Setup Success: {avg_call_setup:.1f}%\n• Avg Handover Success: {avg_handover:.1f}%\n• Total Alerts: {total_alerts_30d}\n• Total Self-Healing Actions: {total_actions_30d}",
        recommendation=(
            "Network is operating within normal parameters. Continue monitoring."
            if health_score >= 95 else
            "Some towers need attention. Review degraded towers for preventive maintenance."
            if health_score >= 85 else
            "Network health below threshold. Immediate attention required for outage towers."
        ),
        confidence=0.95,
        affected_tower_ids=[t.tower_id for t in towers],
        related_alert_ids=[a.alert_id for a in alerts],
        metadata={
            "charts": [kpi_trend_chart.to_dict(), alert_trend_chart.to_dict()],
            "thirtyDayStats": {
                "avgCallSetupSuccess": avg_call_setup,
                "avgHandoverSuccess": avg_handover,
                "totalAlerts": total_alerts_30d,
                "totalActions": total_actions_30d,
                "dataPointCount": len(daily_kpis),
            },
        },
        expires_at=now + timedelta(hours=1),
    ))

    # ============================================
    # 2. MAINTENANCE DUE ANALYSIS
    # ============================================
    overdue_maintenance = [t for t in towers if t.next_maintenance_due and t.next_maintenance_due < now]
    upcoming_maintenance = [
        t for t in towers
        if t.next_maintenance_due and now <= t.next_maintenance_due <= now + timedelta(days=7)
    ]

    if overdue_maintenance:
        regions = set(t.region for t in overdue_maintenance)
        critical_count = len([t for t in overdue_maintenance if t.sla_tier == 'Critical'])
        insights.append(AIInsight(
            id=f"rule-overdue-maintenance-{int(now.timestamp())}",
            timestamp=now,
            insight_type=InsightType.ANOMALY_FORECAST,
            severity="critical" if len(overdue_maintenance) > 10 else "warning",
            title=f"Overdue Maintenance: {len(overdue_maintenance)} Towers",
            description=f"{len(overdue_maintenance)} towers have overdue maintenance. This increases risk of equipment failure and service degradation. Affected regions: {', '.join(regions)}.",
            recommendation=f"Schedule maintenance for overdue towers immediately. Priority: {critical_count} Critical SLA towers.",
            confidence=0.90,
            affected_tower_ids=[t.tower_id for t in overdue_maintenance],
            expires_at=now + timedelta(hours=6),
        ))

    if upcoming_maintenance:
        insights.append(AIInsight(
            id=f"rule-upcoming-maintenance-{int(now.timestamp())}",
            timestamp=now,
            insight_type=InsightType.PATTERN_DETECTED,
            severity="info",
            title=f"Upcoming Maintenance: {len(upcoming_maintenance)} Towers",
            description=f"{len(upcoming_maintenance)} towers have maintenance due within 7 days. Plan maintenance windows to minimize service impact.",
            recommendation="Schedule maintenance during low-traffic periods. Coordinate with NOC for traffic rerouting.",
            confidence=0.95,
            affected_tower_ids=[t.tower_id for t in upcoming_maintenance],
            expires_at=now + timedelta(days=1),
        ))

    # ============================================
    # 3. EQUIPMENT AGE/LIFECYCLE ANALYSIS
    # ============================================
    old_equipment = [
        t for t in towers
        if t.commissioned_date and (now - t.commissioned_date).days > (7 * 365)
    ]

    if old_equipment:
        by_manufacturer: Dict[str, int] = defaultdict(int)
        for t in old_equipment:
            by_manufacturer[t.manufacturer] += 1
        mfr_breakdown = ", ".join(f"{m}: {c}" for m, c in by_manufacturer.items())

        insights.append(AIInsight(
            id=f"rule-aging-equipment-{int(now.timestamp())}",
            timestamp=now,
            insight_type=InsightType.ANOMALY_FORECAST,
            severity="warning" if len(old_equipment) > len(towers) * 0.2 else "info",
            title=f"Aging Equipment: {len(old_equipment)} Towers (>7 years)",
            description=f"{len(old_equipment)} towers ({(len(old_equipment) / len(towers)) * 100:.1f}%) have equipment older than 7 years. By manufacturer: {mfr_breakdown}. Older equipment has higher failure rates.",
            recommendation="Plan equipment refresh cycle. Prioritize towers with Critical SLA tier and high traffic areas.",
            confidence=0.85,
            affected_tower_ids=[t.tower_id for t in old_equipment],
            expires_at=now + timedelta(days=1),
        ))

    # ============================================
    # 4. REGIONAL DISTRIBUTION ANALYSIS
    # ============================================
    region_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"total": 0, "healthy": 0, "capacity": 0})
    for t in towers:
        region_stats[t.region]["total"] += 1
        if t.status == "healthy":
            region_stats[t.region]["healthy"] += 1
        region_stats[t.region]["capacity"] += t.capacity or 0

    for region, stats in region_stats.items():
        health_rate = (stats["healthy"] / stats["total"]) * 100 if stats["total"] > 0 else 0
        if health_rate < 90:
            region_tower_ids = [t.tower_id for t in towers if t.region == region]
            region_alert_ids = [a.alert_id for a in alerts if any(t.tower_id == a.tower_id for t in towers if t.region == region)]

            insights.append(AIInsight(
                id=f"rule-region-health-{region}-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ROOT_CAUSE,
                severity="critical" if health_rate < 80 else "warning",
                title=f"{region} Region Health: {health_rate:.1f}%",
                description=f"{region} has {stats['healthy']}/{stats['total']} healthy towers ({health_rate:.1f}%). Total capacity: {stats['capacity']:,} users. Below optimal threshold.",
                recommendation=f"Investigate degraded towers in {region}. Consider load balancing to neighboring regions.",
                confidence=0.90,
                affected_tower_ids=region_tower_ids,
                related_alert_ids=region_alert_ids,
                expires_at=now + timedelta(hours=2),
            ))

    # ============================================
    # 5. TECHNOLOGY DISTRIBUTION INSIGHT
    # ============================================
    tech_coverage: Dict[str, int] = defaultdict(int)
    for t in towers:
        if t.technology:
            for tech in t.technology:
                tech_coverage[tech] += 1

    five_g_towers = tech_coverage.get("5G", 0)
    four_g_towers = tech_coverage.get("4G", 0)

    if five_g_towers > 0:
        five_g_tower_ids = [t.tower_id for t in towers if t.technology and "5G" in t.technology]
        insights.append(AIInsight(
            id=f"rule-5g-coverage-{int(now.timestamp())}",
            timestamp=now,
            insight_type=InsightType.PATTERN_DETECTED,
            severity="info",
            title=f"5G Network Coverage: {(five_g_towers / len(towers)) * 100:.1f}%",
            description=f"5G coverage: {five_g_towers} towers ({(five_g_towers / len(towers)) * 100:.1f}%). 4G coverage: {four_g_towers} towers ({(four_g_towers / len(towers)) * 100:.1f}%). Technology mix analysis for capacity planning.",
            recommendation="Continue 5G rollout in high-density areas. Ensure 4G fallback coverage in all regions.",
            confidence=0.95,
            affected_tower_ids=five_g_tower_ids,
            expires_at=now + timedelta(days=1),
        ))

    # ============================================
    # 6. BACKHAUL REDUNDANCY ANALYSIS
    # ============================================
    no_redundancy = [t for t in towers if not t.has_redundancy]
    critical_no_redundancy = [t for t in no_redundancy if t.sla_tier == "Critical"]

    if critical_no_redundancy:
        backhaul_types = set(t.backhaul_type for t in critical_no_redundancy if t.backhaul_type)
        insights.append(AIInsight(
            id=f"rule-critical-redundancy-{int(now.timestamp())}",
            timestamp=now,
            insight_type=InsightType.ANOMALY_FORECAST,
            severity="warning",
            title=f"Critical SLA Towers Without Redundancy: {len(critical_no_redundancy)}",
            description=f"{len(critical_no_redundancy)} Critical SLA tier towers lack backhaul redundancy. Single point of failure risk. Backhaul types: {', '.join(backhaul_types)}.",
            recommendation="Prioritize redundancy upgrades for Critical SLA towers. Consider microwave backup for fiber-only sites.",
            confidence=0.85,
            affected_tower_ids=[t.tower_id for t in critical_no_redundancy],
            expires_at=now + timedelta(days=1),
        ))

    # ============================================
    # 7. POWER RESILIENCE ANALYSIS
    # ============================================
    low_battery = [t for t in towers if (t.battery_backup_hours or 0) < 4]
    no_generator = [t for t in towers if not t.has_generator and t.sla_tier == "Critical"]

    if low_battery or no_generator:
        affected = list(set([t.tower_id for t in low_battery] + [t.tower_id for t in no_generator]))
        insights.append(AIInsight(
            id=f"rule-power-resilience-{int(now.timestamp())}",
            timestamp=now,
            insight_type=InsightType.ANOMALY_FORECAST,
            severity="warning" if len(no_generator) > 5 else "info",
            title="Power Resilience Alert",
            description=f"{len(low_battery)} towers have <4 hours battery backup. {len(no_generator)} Critical SLA towers lack generator backup. Power grid failures could cause extended outages.",
            recommendation="Upgrade battery capacity for low-backup towers. Install generators at Critical SLA sites.",
            confidence=0.80,
            affected_tower_ids=affected,
            expires_at=now + timedelta(days=1),
        ))

    # ============================================
    # 8. EQUIPMENT COMPONENT HEALTH ANALYSIS
    # ============================================
    if equipment_sensors:
        critical_components = []
        degraded_components = []
        low_remaining_life = []

        for sensor in equipment_sensors:
            for comp in sensor.get("component_health", []):
                if comp["status"] in ("critical", "failed"):
                    critical_components.append({
                        "tower_id": sensor["tower_id"],
                        "component": f"{comp['component_name']} ({comp['component_type']})",
                        "health": comp["health_score"],
                        "status": comp["status"],
                        "remaining_days": comp["estimated_remaining_life_days"],
                    })
                elif comp["status"] == "degraded":
                    degraded_components.append({
                        "tower_id": sensor["tower_id"],
                        "component": f"{comp['component_name']} ({comp['component_type']})",
                        "health": comp["health_score"],
                        "remaining_days": comp["estimated_remaining_life_days"],
                    })

                if comp["estimated_remaining_life_days"] < 30 and comp["status"] != "failed":
                    low_remaining_life.append({
                        "tower_id": sensor["tower_id"],
                        "component": f"{comp['component_name']} ({comp['component_type']})",
                        "remaining_days": comp["estimated_remaining_life_days"],
                    })

        # Critical/Failed Components Insight
        if critical_components:
            affected_tower_ids = list(set(c["tower_id"] for c in critical_components))
            component_breakdown: Dict[str, int] = defaultdict(int)
            for c in critical_components:
                comp_type = c["component"].split("(")[1].rstrip(")") if "(" in c["component"] else "unknown"
                component_breakdown[comp_type] += 1
            breakdown_str = ", ".join(f"{k}: {v}" for k, v in component_breakdown.items())

            top_affected = "\n".join(
                f"• {c['tower_id']}: {c['component']} - {c['health']:.0f}% health ({c['status']})"
                for c in critical_components[:5]
            )

            insights.append(AIInsight(
                id=f"rule-critical-components-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ROOT_CAUSE,
                severity="critical",
                title=f"Critical Equipment Components: {len(critical_components)}",
                description=f"{len(critical_components)} equipment components are in critical or failed state across {len(affected_tower_ids)} towers.\n\nComponent breakdown: {breakdown_str}\n\nTop affected:\n{top_affected}",
                recommendation="Immediate replacement required for failed components. Schedule emergency maintenance for critical components. Prioritize by SLA tier.",
                confidence=0.95,
                affected_tower_ids=affected_tower_ids,
                metadata={
                    "criticalComponents": critical_components[:20],
                    "componentBreakdown": dict(component_breakdown),
                },
                expires_at=now + timedelta(hours=1),
            ))

        # Degraded Components Insight
        if degraded_components:
            affected_tower_ids = list(set(c["tower_id"] for c in degraded_components))
            avg_health = sum(c["health"] for c in degraded_components) / len(degraded_components)
            sample = "\n".join(
                f"• {c['tower_id']}: {c['component']} - {c['health']:.0f}% health"
                for c in degraded_components[:5]
            )

            insights.append(AIInsight(
                id=f"rule-degraded-components-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ANOMALY_FORECAST,
                severity="warning" if len(degraded_components) > 20 else "info",
                title=f"Degraded Equipment Components: {len(degraded_components)}",
                description=f"{len(degraded_components)} components showing degraded performance across {len(affected_tower_ids)} towers. Average health: {avg_health:.1f}%.\n\nSample:\n{sample}",
                recommendation="Schedule preventive maintenance for degraded components before they reach critical state. Order replacement parts.",
                confidence=0.85,
                affected_tower_ids=affected_tower_ids,
                metadata={"degradedComponents": degraded_components[:20]},
                expires_at=now + timedelta(hours=6),
            ))

        # Predictive: Components with low remaining life
        if low_remaining_life:
            affected_tower_ids = list(set(c["tower_id"] for c in low_remaining_life))
            urgent_count = len([c for c in low_remaining_life if c["remaining_days"] < 7])
            week_count = len([c for c in low_remaining_life if 7 <= c["remaining_days"] < 14])
            month_count = len([c for c in low_remaining_life if c["remaining_days"] >= 14])

            urgent_list = "\n".join(
                f"• {c['tower_id']}: {c['component']} - {c['remaining_days']} days remaining"
                for c in low_remaining_life if c["remaining_days"] < 7
            )[:500]  # Limit description length

            insights.append(AIInsight(
                id=f"rule-predictive-failures-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ANOMALY_FORECAST,
                severity="critical" if urgent_count > 0 else "warning",
                title=f"Predicted Equipment Failures: {len(low_remaining_life)} Components",
                description=f"Predictive analysis indicates {len(low_remaining_life)} components approaching end-of-life across {len(affected_tower_ids)} towers.\n\nTimeline:\n• <7 days (URGENT): {urgent_count} components\n• 7-14 days: {week_count} components\n• 14-30 days: {month_count} components\n\nMost urgent:\n{urgent_list}",
                recommendation="Order replacement parts immediately for urgent components. Schedule maintenance windows. Pre-position spares at regional depots.",
                confidence=0.82,
                affected_tower_ids=affected_tower_ids,
                metadata={
                    "predictedFailures": low_remaining_life,
                    "urgentCount": urgent_count,
                    "weekCount": week_count,
                    "monthCount": month_count,
                },
                expires_at=now + timedelta(hours=4),
            ))

        # Equipment Error Log Analysis
        high_error_towers = [s for s in equipment_sensors if s.get("error_log_count", 0) > 50]
        if high_error_towers:
            top_errors = "\n".join(
                f"• {s['tower_id']}: {s['error_log_count']} errors, {s['warning_log_count']} warnings"
                for s in sorted(high_error_towers, key=lambda x: x.get("error_log_count", 0), reverse=True)[:5]
            )
            avg_errors = sum(s.get("error_log_count", 0) for s in high_error_towers) / len(high_error_towers)

            insights.append(AIInsight(
                id=f"rule-error-logs-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.PATTERN_DETECTED,
                severity="warning" if len(high_error_towers) > 10 else "info",
                title=f"High Error Log Count: {len(high_error_towers)} Towers",
                description=f"{len(high_error_towers)} towers have >50 errors in the last 24 hours.\n\nTop error producers:\n{top_errors}\n\nAverage errors: {avg_errors:.0f}",
                recommendation="Review error logs for patterns. Check for firmware issues or environmental factors causing repeated errors.",
                confidence=0.78,
                affected_tower_ids=[s["tower_id"] for s in high_error_towers],
                expires_at=now + timedelta(hours=2),
            ))

        # Firmware Version Analysis
        firmware_versions: Dict[str, List[str]] = defaultdict(list)
        for s in equipment_sensors:
            if s.get("firmware_version"):
                firmware_versions[s["firmware_version"]].append(s["tower_id"])

        if len(firmware_versions) > 1:
            sorted_versions = sorted(firmware_versions.items(), key=lambda x: len(x[1]), reverse=True)
            latest_version = sorted_versions[0][0]
            outdated_towers = [tid for v, tids in sorted_versions[1:] for tid in tids]

            version_dist = "\n".join(
                f"• {v}: {len(ids)} towers ({(len(ids) / len(equipment_sensors)) * 100:.1f}%)"
                for v, ids in sorted_versions
            )

            if outdated_towers:
                insights.append(AIInsight(
                    id=f"rule-firmware-versions-{int(now.timestamp())}",
                    timestamp=now,
                    insight_type=InsightType.PATTERN_DETECTED,
                    severity="warning" if len(outdated_towers) > len(equipment_sensors) * 0.3 else "info",
                    title=f"Firmware Version Inconsistency: {len(firmware_versions)} Versions",
                    description=f"{len(firmware_versions)} different firmware versions detected across {len(equipment_sensors)} towers.\n\nVersion distribution:\n{version_dist}\n\n{len(outdated_towers)} towers not on latest version ({latest_version}).",
                    recommendation=f"Plan firmware upgrade for towers not on {latest_version}. Test in staging environment first. Schedule during maintenance windows.",
                    confidence=0.75,
                    affected_tower_ids=outdated_towers,
                    metadata={
                        "firmwareVersions": {v: ids for v, ids in firmware_versions.items()},
                        "latestVersion": latest_version,
                    },
                    expires_at=now + timedelta(days=1),
                ))

    # ============================================
    # 9. ANTENNA SENSOR ANALYSIS
    # ============================================
    if antenna_sensors:
        drift_issues = [s for s in antenna_sensors if s.get("azimuth_drift", 0) > 3 or s.get("tilt_drift", 0) > 2]
        if drift_issues:
            worst_cases = "\n".join(
                f"• {s['tower_id']}: Azimuth drift {s['azimuth_drift']:.1f}°, Tilt drift {s['tilt_drift']:.1f}°"
                for s in sorted(drift_issues, key=lambda x: x.get("azimuth_drift", 0) + x.get("tilt_drift", 0), reverse=True)[:5]
            )

            insights.append(AIInsight(
                id=f"rule-antenna-drift-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ANOMALY_FORECAST,
                severity="warning" if len(drift_issues) > 10 else "info",
                title=f"Antenna Alignment Issues: {len(drift_issues)} Towers",
                description=f"{len(drift_issues)} towers showing significant antenna drift (azimuth >3° or tilt >2°).\n\nWorst cases:\n{worst_cases}\n\nThis can cause coverage gaps and interference.",
                recommendation="Schedule antenna realignment. Check for mechanical issues or weather damage. Consider remote-adjustable antennas for repeat offenders.",
                confidence=0.88,
                affected_tower_ids=[s["tower_id"] for s in drift_issues],
                expires_at=now + timedelta(hours=6),
            ))

        # Mechanical health issues
        mechanical_issues = [s for s in antenna_sensors if s.get("mechanical_health", 100) < 70]
        if mechanical_issues:
            critical_cases = [s for s in mechanical_issues if s.get("mechanical_health", 100) < 50]
            critical_list = "\n".join(
                f"• {s['tower_id']}: {s['mechanical_health']:.0f}% mechanical health"
                for s in critical_cases[:5]
            ) if critical_cases else "None <50%"
            avg_health = sum(s.get("mechanical_health", 0) for s in mechanical_issues) / len(mechanical_issues)

            insights.append(AIInsight(
                id=f"rule-mechanical-health-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ROOT_CAUSE,
                severity="warning" if critical_cases else "info",
                title=f"Antenna Mechanical Issues: {len(mechanical_issues)} Towers",
                description=f"{len(mechanical_issues)} antennas showing mechanical health issues (<70%).\n\nCritical cases:\n{critical_list}\n\nAverage mechanical health: {avg_health:.1f}%",
                recommendation="Inspect antenna mounting hardware and connectors. Check for corrosion or physical damage. Schedule replacement for units <50% health.",
                confidence=0.85,
                affected_tower_ids=[s["tower_id"] for s in mechanical_issues],
                expires_at=now + timedelta(hours=6),
            ))

    # ============================================
    # 10. ENVIRONMENTAL SENSOR ANALYSIS
    # ============================================
    if environmental_sensors:
        # Power quality issues
        power_issues = [s for s in environmental_sensors if s.get("power_quality", 100) < 90 or s.get("power_fluctuations", 0) > 10]
        if power_issues:
            details = "\n".join(
                f"• {s['tower_id']}: Quality {s['power_quality']:.0f}%, Fluctuations: {s['power_fluctuations']}/hr"
                for s in power_issues[:5]
            )

            insights.append(AIInsight(
                id=f"rule-power-quality-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ANOMALY_FORECAST,
                severity="warning" if len(power_issues) > 15 else "info",
                title=f"Power Quality Issues: {len(power_issues)} Towers",
                description=f"{len(power_issues)} towers experiencing power quality issues.\n\nDetails:\n{details}\n\nPoor power quality can cause equipment damage and service interruptions.",
                recommendation="Install UPS or power conditioning equipment. Review utility supply agreements. Consider backup power upgrades.",
                confidence=0.80,
                affected_tower_ids=[s["tower_id"] for s in power_issues],
                expires_at=now + timedelta(hours=4),
            ))

        # RF interference issues
        interference_issues = [s for s in environmental_sensors if s.get("interference_level", 0) > 30]
        if interference_issues:
            high_interference = [s for s in interference_issues if s.get("interference_level", 0) > 50]
            high_list = "\n".join(
                f"• {s['tower_id']}: {s['interference_level']:.0f}% interference level"
                for s in high_interference[:5]
            ) if high_interference else "None >50%"

            insights.append(AIInsight(
                id=f"rule-interference-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ROOT_CAUSE,
                severity="warning" if len(high_interference) > 5 else "info",
                title=f"RF Interference Detected: {len(interference_issues)} Towers",
                description=f"{len(interference_issues)} towers detecting significant RF interference (>30%).\n\nHigh interference sites:\n{high_list}\n\nInterference can degrade call quality and throughput.",
                recommendation="Investigate interference sources (new construction, unauthorized transmitters). Consider frequency planning adjustments. Install interference filters if needed.",
                confidence=0.75,
                affected_tower_ids=[s["tower_id"] for s in interference_issues],
                expires_at=now + timedelta(hours=4),
            ))

        # Cabinet temperature issues
        temp_issues = [s for s in environmental_sensors if s.get("cabinet_temperature", 0) > 40]
        if temp_issues:
            critical_temp = [s for s in temp_issues if s.get("cabinet_temperature", 0) > 50]
            critical_list = "\n".join(
                f"• {s['tower_id']}: {s['cabinet_temperature']:.1f}°C"
                for s in critical_temp[:5]
            ) if critical_temp else "None >50°C"

            insights.append(AIInsight(
                id=f"rule-cabinet-temp-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ANOMALY_FORECAST,
                severity="warning" if critical_temp else "info",
                title=f"Cabinet Overheating: {len(temp_issues)} Towers",
                description=f"{len(temp_issues)} equipment cabinets running hot (>40°C).\n\nCritical temperatures:\n{critical_list}\n\nOverheating accelerates equipment degradation and can cause failures.",
                recommendation="Check cooling systems and air filters. Consider additional cooling capacity. Ensure proper ventilation around cabinets.",
                confidence=0.85,
                affected_tower_ids=[s["tower_id"] for s in temp_issues],
                expires_at=now + timedelta(hours=2),
            ))

    # ============================================
    # 11. REGIONAL CASCADE RISK ANALYSIS
    # ============================================
    alerts_by_region: Dict[str, List[Alert]] = defaultdict(list)
    for alert in alerts:
        tower = next((t for t in towers if t.tower_id == alert.tower_id), None)
        if tower:
            alerts_by_region[tower.region].append(alert)

    for region, region_alerts in alerts_by_region.items():
        region_towers = [t for t in towers if t.region == region]
        if not region_towers:
            continue
        alert_rate = (len(region_alerts) / len(region_towers)) * 100
        critical_count = len([a for a in region_alerts if a.severity == "critical"])

        if len(region_alerts) >= 3 or alert_rate > 10:
            insights.append(AIInsight(
                id=f"rule-cascade-{region}-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ANOMALY_FORECAST,
                severity="critical" if critical_count >= 2 else "warning",
                title=f"Cascade Risk Alert: {region}",
                description=f"High alert concentration detected in {region}. {len(region_alerts)} active alerts affecting {alert_rate:.1f}% of towers ({len(region_alerts)}/{len(region_towers)}). {critical_count} critical, {len(region_alerts) - critical_count} warning. Adjacent tower failures may cause traffic overflow and further degradation.",
                recommendation=f"Prioritize {region} region. Consider proactive load balancing to neighboring regions. Monitor backhaul capacity. Have field crews on standby for {region}.",
                confidence=0.85,
                affected_tower_ids=[a.tower_id for a in region_alerts],
                related_alert_ids=[a.alert_id for a in region_alerts],
                expires_at=now + timedelta(hours=1),
            ))

    # ============================================
    # 12. MANUFACTURER PATTERN ANALYSIS
    # ============================================
    alerts_by_manufacturer: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"alerts": [], "towers": set()})
    for alert in alerts:
        tower = next((t for t in towers if t.tower_id == alert.tower_id), None)
        if tower:
            alerts_by_manufacturer[tower.manufacturer]["alerts"].append(alert)
            alerts_by_manufacturer[tower.manufacturer]["towers"].add(tower.tower_id)

    for manufacturer, data in alerts_by_manufacturer.items():
        manufacturer_towers = [t for t in towers if t.manufacturer == manufacturer]
        if not manufacturer_towers:
            continue
        alert_rate = (len(data["alerts"]) / len(manufacturer_towers)) * 100

        if len(data["alerts"]) >= 3 and alert_rate > 5:
            models = set()
            for a in data["alerts"]:
                tower = next((t for t in towers if t.tower_id == a.tower_id), None)
                if tower and tower.hardware_model:
                    models.add(tower.hardware_model)

            insights.append(AIInsight(
                id=f"rule-manufacturer-{manufacturer.replace(' ', '_')}-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.PATTERN_DETECTED,
                severity="critical" if alert_rate > 15 else "warning",
                title=f"{manufacturer} Equipment Pattern",
                description=f"Pattern detected across {manufacturer} equipment: {len(data['alerts'])} alerts on {len(data['towers'])} towers ({alert_rate:.1f}% of {manufacturer} fleet). Models affected: {', '.join(models)}. This may indicate a firmware issue, batch defect, or shared vulnerability.",
                recommendation=f"Review {manufacturer} firmware versions. Check for vendor advisories. Consider scheduling preventive maintenance for {manufacturer} equipment in affected regions.",
                confidence=0.80,
                affected_tower_ids=list(data["towers"]),
                related_alert_ids=[a.alert_id for a in data["alerts"]],
                expires_at=now + timedelta(hours=2),
            ))

    # ============================================
    # 13. ALERT TYPE CONCENTRATION
    # ============================================
    alerts_by_type: Dict[str, List[Alert]] = defaultdict(list)
    for alert in alerts:
        alerts_by_type[alert.type].append(alert)

    for alert_type, type_alerts in alerts_by_type.items():
        if len(type_alerts) >= 3:
            regions: Set[str] = set()
            for a in type_alerts:
                tower = next((t for t in towers if t.tower_id == a.tower_id), None)
                if tower:
                    regions.add(tower.region)

            insights.append(AIInsight(
                id=f"rule-type-{alert_type.replace(' ', '_')}-{int(now.timestamp())}",
                timestamp=now,
                insight_type=InsightType.ROOT_CAUSE,
                severity="critical" if len([a for a in type_alerts if a.severity == "critical"]) >= 2 else "warning",
                title=f"{alert_type.replace('_', ' ')} Pattern",
                description=f"Multiple {alert_type.replace('_', ' ').lower()} incidents: {len(type_alerts)} occurrences across {len(regions)} regions ({', '.join(regions)}). This suggests a systemic issue requiring coordinated response rather than individual tower remediation.",
                recommendation="Investigate common root cause. Check for network-wide configuration changes, weather events, or external interference affecting this alert type.",
                confidence=0.75,
                affected_tower_ids=[a.tower_id for a in type_alerts],
                related_alert_ids=[a.alert_id for a in type_alerts],
                expires_at=now + timedelta(hours=2),
            ))

    # ============================================
    # 14. SELF-HEALING EFFECTIVENESS ANALYSIS
    # ============================================
    completed_actions = [a for a in actions if a.status == "COMPLETED"]
    failed_actions = [a for a in actions if a.status == "FAILED"]
    total_processed = len(completed_actions) + len(failed_actions)
    success_rate = (len(completed_actions) / total_processed) * 100 if total_processed > 0 else 0

    # Build self-healing effectiveness chart
    effectiveness_chart = InsightChartData(
        type="line",
        title="30-Day Self-Healing Effectiveness",
        x_axis_label="Date",
        y_axis_label="Success Rate %",
        data=[
            ChartDataPoint(
                date=d["date"],
                value=(d["completed"] / d["total"]) * 100 if d["total"] > 0 else 100,
                label=f"{(d['completed'] / d['total']) * 100:.1f}%" if d["total"] > 0 else "100%"
            )
            for d in daily_actions
        ],
        series=[
            ChartSeries(name="Completed", data=[ChartDataPoint(date=d["date"], value=d["completed"], label=str(d["completed"])) for d in daily_actions]),
            ChartSeries(name="Failed", data=[ChartDataPoint(date=d["date"], value=d["failed"], label=str(d["failed"])) for d in daily_actions]),
        ]
    )

    # Average effectiveness
    avg_effectiveness = sum(d["avgEffectiveness"] for d in daily_actions) / len(daily_actions) if daily_actions else 0

    insights.append(AIInsight(
        id=f"rule-healing-effectiveness-{int(now.timestamp())}",
        timestamp=now,
        insight_type=InsightType.PATTERN_DETECTED,
        severity="critical" if success_rate < 70 else "warning" if success_rate < 85 else "info",
        title=f"Self-Healing Effectiveness: {success_rate:.1f}%",
        description=f"30-day self-healing performance:\n• Completed: {len(completed_actions)} actions\n• Failed: {len(failed_actions)} actions\n• Success Rate: {success_rate:.1f}%\n• Total Actions: {total_processed}\n\nAvg Effectiveness Score: {avg_effectiveness:.1f}%",
        recommendation=(
            "Self-healing system is performing well. Continue monitoring for edge cases."
            if success_rate >= 85 else
            "Some remediation actions are failing. Review failed action types and root causes."
            if success_rate >= 70 else
            "Self-healing effectiveness is below target. Investigate systematic issues in automated remediation."
        ),
        confidence=0.92,
        affected_tower_ids=list(set(a.tower_id for a in actions)),
        related_alert_ids=list(set(a.alert_id for a in actions if a.alert_id)),
        metadata={
            "charts": [effectiveness_chart.to_dict()],
            "thirtyDayStats": {
                "successRate": success_rate,
                "completedActions": len(completed_actions),
                "failedActions": len(failed_actions),
                "totalActions": total_processed,
                "dailyBreakdown": daily_actions,
            },
        },
        expires_at=now + timedelta(hours=1),
    ))

    # Additional insight for failed actions if significant
    if len(failed_actions) >= 2:
        affected_tower_ids = list(set(a.tower_id for a in failed_actions))
        action_types = set(a.action_type for a in failed_actions if a.action_type)

        insights.append(AIInsight(
            id=f"rule-failed-actions-{int(now.timestamp())}",
            timestamp=now,
            insight_type=InsightType.ROOT_CAUSE,
            severity="warning",
            title="Automated Remediation Failures",
            description=f"{len(failed_actions)} self-healing actions have failed on {len(affected_tower_ids)} towers. Action types: {', '.join(action_types)}. Automated remediation may be insufficient for these issues.",
            recommendation="Manual intervention required. Dispatch field crews to affected sites. Review action logs to determine why automated remediation failed.",
            confidence=0.90,
            affected_tower_ids=affected_tower_ids,
            related_alert_ids=[a.alert_id for a in failed_actions if a.alert_id],
            expires_at=now + timedelta(hours=2),
        ))

    # ============================================
    # 15. CRITICAL ALERTS SUMMARY
    # ============================================
    critical_alerts = [a for a in alerts if a.severity == "critical"]
    if critical_alerts:
        alert_types = set(a.type for a in critical_alerts if a.type)
        insights.append(AIInsight(
            id=f"rule-critical-alerts-{int(now.timestamp())}",
            timestamp=now,
            insight_type=InsightType.ROOT_CAUSE,
            severity="critical" if len(critical_alerts) >= 3 else "warning",
            title=f"Critical Alerts Active: {len(critical_alerts)}",
            description=f"{len(critical_alerts)} critical alerts require immediate attention. Alert types: {', '.join(alert_types)}.",
            recommendation="Prioritize resolution of critical alerts. Escalate to on-call engineers if automated remediation fails.",
            confidence=0.95,
            affected_tower_ids=[a.tower_id for a in critical_alerts],
            related_alert_ids=[a.alert_id for a in critical_alerts],
            expires_at=now + timedelta(minutes=30),
        ))

    print(f"📊 Generated {len(insights)} rule-based insights")
    return insights


def get_cached_insights(
    db: Session,
    max_age_minutes: int = 60,
) -> List[AIInsight]:
    """
    Get cached insights from database if available and not expired.
    Returns empty list if no valid cache exists.
    """
    # This will be implemented when we add the AIInsight model
    # For now, return empty list to regenerate insights
    return []


def cache_insights(db: Session, insights: List[AIInsight]) -> None:
    """
    Cache insights to database for future retrieval.
    """
    # This will be implemented when we add the AIInsight model
    pass
