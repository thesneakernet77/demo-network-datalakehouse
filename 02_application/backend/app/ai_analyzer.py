"""
AI Analyzer Module - LLM-powered alert analysis for autonomous network healing.

This module provides LLM-based analysis of individual alerts to determine:
- Root cause of issues
- Recommended actions
- Whether to execute autonomously
- Urgency scoring

Ported from src/services/aiAgentService.ts analyzeAlert()
"""

import json
import re
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field

from sqlalchemy.orm import Session
from sqlalchemy import select, func

from .models import CellTowerModel, KPIMetricsModel, AlertModel, SelfHealingActionModel, LLMConfigModel
from .sensor_generator import (
    generate_equipment_sensor_data,
    generate_antenna_sensor_data,
    generate_environmental_sensor,
    generate_all_sensor_data,
)
from .llm_queue import llm_queue


@dataclass
class AgentAnalysis:
    """Result of AI analysis of an alert"""
    alert_id: str
    tower_id: str
    summary: str
    root_cause: str
    recommendations: List[str]
    confidence: float
    reasoning: str
    should_execute_autonomously: bool
    urgency_score: int  # 1-10
    sensor_data_used: Dict[str, Any]
    raw_response: Optional[str] = None
    analysis_time_ms: int = 0


# Action type mapping for autonomous execution decisions
AUTONOMOUS_ACTION_TYPES = {
    "LOAD_BALANCE": {"autonomous": True, "risk": "low"},
    "PARAMETER_OPTIMIZATION": {"autonomous": True, "risk": "low"},
    "CELL_REBOOT": {"autonomous": True, "risk": "medium"},  # Causes brief outage
    "TRAFFIC_REROUTING": {"autonomous": True, "risk": "low"},
    "ANTENNA_ADJUSTMENT": {"autonomous": False, "risk": "high"},  # Needs field crew
    "TICKET_CREATION": {"autonomous": True, "risk": "low"},
    "NEIGHBOR_CELL_EXPANSION": {"autonomous": True, "risk": "low"},
    "EQUIPMENT_REPLACEMENT": {"autonomous": False, "risk": "high"},  # Field work required
    "CREW_DISPATCH": {"autonomous": False, "risk": "medium"},
}

# Alert severity to urgency mapping
SEVERITY_URGENCY = {
    "critical": 9,
    "warning": 6,
    "info": 3,
}


def get_llm_config(db: Session) -> Optional[Dict[str, Any]]:
    """Get the current LLM configuration from database"""
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config or not config.enabled:
        return None

    return {
        "provider": config.provider,
        "endpoint_url": config.endpoint_url,
        "api_key": config.api_key,
        "jwt_token": config.jwt_token,
        "model_name": config.model_name,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
    }


def build_analysis_context(
    db: Session,
    alert: AlertModel,
    tower: CellTowerModel,
) -> Dict[str, Any]:
    """
    Build comprehensive context for LLM analysis.

    Includes:
    - Alert details
    - Tower configuration
    - Recent KPIs (last hour)
    - Recent alerts on same tower
    - Recent actions on same tower
    - Sensor data
    """
    now = datetime.utcnow()
    one_hour_ago = now - timedelta(hours=1)
    one_day_ago = now - timedelta(days=1)

    # Get recent KPIs
    kpi_query = select(KPIMetricsModel).where(
        KPIMetricsModel.tower_id == tower.tower_id,
        KPIMetricsModel.timestamp >= one_hour_ago
    ).order_by(KPIMetricsModel.timestamp.desc()).limit(12)
    kpis = db.execute(kpi_query).scalars().all()

    # Calculate KPI trends
    kpi_summary = {}
    if kpis:
        kpi_summary = {
            "avg_call_setup_success": sum(k.call_setup_success_rate for k in kpis) / len(kpis),
            "avg_handover_success": sum(k.handover_success_rate for k in kpis) / len(kpis),
            "avg_call_drop_rate": sum(k.call_drop_rate for k in kpis) / len(kpis),
            "avg_latency": sum(k.avg_latency for k in kpis) / len(kpis),
            "avg_cpu": sum(k.cpu_utilization for k in kpis) / len(kpis),
            "avg_memory": sum(k.memory_utilization for k in kpis) / len(kpis),
            "avg_temperature": sum(k.temperature for k in kpis) / len(kpis),
            "sample_count": len(kpis),
        }

    # Get recent alerts on this tower
    recent_alerts_query = select(AlertModel).where(
        AlertModel.tower_id == tower.tower_id,
        AlertModel.timestamp >= one_day_ago,
        AlertModel.alert_id != alert.alert_id
    ).order_by(AlertModel.timestamp.desc()).limit(5)
    recent_alerts = db.execute(recent_alerts_query).scalars().all()

    # Get recent actions on this tower
    recent_actions_query = select(SelfHealingActionModel).where(
        SelfHealingActionModel.tower_id == tower.tower_id,
        SelfHealingActionModel.start_time >= one_day_ago
    ).order_by(SelfHealingActionModel.start_time.desc()).limit(5)
    recent_actions = db.execute(recent_actions_query).scalars().all()

    # Generate sensor data - convert tower model to dict for sensor generator
    tower_dict = {
        "tower_id": tower.tower_id,
        "status": tower.status,
        "latitude": tower.latitude,
        "longitude": tower.longitude,
        "region": tower.region,
        "climate_zone": tower.climate_zone,
        "manufacturer": tower.manufacturer,
        "hardware_model": tower.hardware_model,
    }
    sensor_data = generate_all_sensor_data(tower_dict)

    return {
        "alert": {
            "id": alert.alert_id,
            "type": alert.type,
            "severity": alert.severity,
            "title": alert.title,
            "description": alert.description,
            "timestamp": alert.timestamp.isoformat() if alert.timestamp else now.isoformat(),
            "impacted_users": alert.impacted_users,
        },
        "tower": {
            "id": tower.tower_id,
            "site_id": tower.site_id,
            "city": tower.city,
            "region": tower.region,
            "status": tower.status,
            "sla_tier": tower.sla_tier,
            "technology": tower.technology,
            "manufacturer": tower.manufacturer,
            "hardware_model": tower.hardware_model,
            "firmware_version": tower.firmware_version,
            "capacity": tower.capacity,
            "backhaul_type": tower.backhaul_type,
            "has_redundancy": tower.has_redundancy,
            "last_maintenance": tower.last_maintenance.isoformat() if tower.last_maintenance else None,
            "commissioned_date": tower.commissioned_date.isoformat() if tower.commissioned_date else None,
        },
        "kpi_summary": kpi_summary,
        "recent_alerts": [
            {
                "type": a.type,
                "severity": a.severity,
                "description": a.description[:100],
                "status": a.status,
                "timestamp": a.timestamp.isoformat() if a.timestamp else None,
            }
            for a in recent_alerts
        ],
        "recent_actions": [
            {
                "type": a.action_type,
                "status": a.status,
                "effectiveness": a.effectiveness_score,
                "description": a.description[:100] if a.description else None,
            }
            for a in recent_actions
        ],
        "sensor_data": {
            "equipment": sensor_data.get("equipment", {}),
            "antenna": sensor_data.get("antenna", {}),
            "environmental": sensor_data.get("environmental", {}),
        },
        "graph_context": None,  # Populated by graph RAG if available
    }


def build_analysis_prompt(context: Dict[str, Any]) -> List[Dict[str, str]]:
    """Build the LLM prompt for alert analysis"""
    alert = context["alert"]
    tower = context["tower"]
    kpi_summary = context.get("kpi_summary", {})
    recent_alerts = context.get("recent_alerts", [])
    recent_actions = context.get("recent_actions", [])
    sensor_data = context.get("sensor_data", {})

    system_prompt = """You are an expert telecommunications network engineer AI assistant specialized in self-healing networks. Your role is to analyze network alerts and provide actionable recommendations.

You must respond with a valid JSON object containing:
{
    "summary": "Brief 1-2 sentence summary of the issue",
    "root_cause": "Detailed explanation of the probable root cause",
    "recommendations": ["Array of specific action recommendations"],
    "confidence": 0.0-1.0,
    "reasoning": "Your reasoning process",
    "should_execute_autonomously": true/false,
    "urgency_score": 1-10,
    "recommended_action_type": "LOAD_BALANCE|PARAMETER_OPTIMIZATION|CELL_REBOOT|TRAFFIC_REROUTING|ANTENNA_ADJUSTMENT|TICKET_CREATION|NEIGHBOR_CELL_EXPANSION"
}

Guidelines for autonomous execution:
- ONLY recommend autonomous=true for low-risk, reversible actions
- NEVER recommend autonomous for actions requiring physical access
- Consider SLA tier - Critical SLA needs more careful consideration
- Consider time of day and impact on users

Action types and risk levels:
- LOAD_BALANCE: Low risk, can be automated
- PARAMETER_OPTIMIZATION: Low risk, can be automated
- CELL_REBOOT: Medium risk, brief outage - automate only for critical issues
- TRAFFIC_REROUTING: Low risk, can be automated
- ANTENNA_ADJUSTMENT: High risk, requires field crew - NEVER automate
- TICKET_CREATION: Low risk, always safe to automate
- NEIGHBOR_CELL_EXPANSION: Low risk, can be automated"""

    # Build detailed alert context
    alert_context = f"""
ALERT INFORMATION:
- Type: {alert['type']}
- Severity: {alert['severity']}
- Title: {alert['title']}
- Description: {alert['description']}
- Impacted Users: {alert['impacted_users']}
- Timestamp: {alert['timestamp']}

TOWER INFORMATION:
- Tower ID: {tower['id']}
- Location: {tower['city']}, {tower['region']}
- Status: {tower['status']}
- SLA Tier: {tower['sla_tier']}
- Technology: {', '.join(tower['technology']) if tower['technology'] else 'N/A'}
- Manufacturer: {tower['manufacturer']} - {tower['hardware_model']}
- Firmware: {tower['firmware_version']}
- Backhaul: {tower['backhaul_type']} (Redundancy: {'Yes' if tower['has_redundancy'] else 'No'})
- Last Maintenance: {tower['last_maintenance'] or 'Unknown'}
"""

    if kpi_summary:
        alert_context += f"""
RECENT KPI METRICS (Last Hour Average):
IMPORTANT - Metric interpretation:
  - HIGHER is better: Call Setup Success Rate, Handover Success Rate, Throughput
  - LOWER is better: Call Drop Rate (fewer drops = good), Latency (faster = good)

- Call Setup Success Rate: {kpi_summary.get('avg_call_setup_success', 'N/A'):.1f}% (higher is better)
- Handover Success Rate: {kpi_summary.get('avg_handover_success', 'N/A'):.1f}% (higher is better)
- Call Drop Rate: {kpi_summary.get('avg_call_drop_rate', 'N/A'):.2f}% (LOWER is better - decreasing trend is POSITIVE)
- Average Latency: {kpi_summary.get('avg_latency', 'N/A'):.1f}ms (LOWER is better - decreasing trend is POSITIVE)
- CPU Utilization: {kpi_summary.get('avg_cpu', 'N/A'):.1f}%
- Memory Utilization: {kpi_summary.get('avg_memory', 'N/A'):.1f}%
- Temperature: {kpi_summary.get('avg_temperature', 'N/A'):.1f}C
"""

    if recent_alerts:
        alert_context += "\nRECENT ALERTS ON THIS TOWER (Last 24h):\n"
        for i, a in enumerate(recent_alerts, 1):
            alert_context += f"  {i}. {a['type']} ({a['severity']}): {a['description']} - Status: {a['status']}\n"

    if recent_actions:
        alert_context += "\nRECENT SELF-HEALING ACTIONS:\n"
        for i, a in enumerate(recent_actions, 1):
            eff = f"{a['effectiveness']:.0f}%" if a['effectiveness'] else "N/A"
            alert_context += f"  {i}. {a['type']} - {a['status']} (Effectiveness: {eff})\n"

    # Add sensor data summary
    if sensor_data:
        equipment = sensor_data.get("equipment", {})
        antenna = sensor_data.get("antenna", {})
        environmental = sensor_data.get("environmental", {})

        if equipment:
            components = equipment.get("component_health", [])
            degraded = [c for c in components if c.get("status") in ("degraded", "critical", "failed")]
            if degraded:
                alert_context += "\nEQUIPMENT HEALTH ISSUES:\n"
                for c in degraded[:5]:
                    alert_context += f"  - {c.get('component_name')}: {c.get('status')} ({c.get('health_score', 0):.0f}% health)\n"

        if antenna:
            if antenna.get("azimuth_drift", 0) > 2 or antenna.get("tilt_drift", 0) > 1:
                alert_context += f"\nANTENNA ALIGNMENT: Azimuth drift {antenna.get('azimuth_drift', 0):.1f}°, Tilt drift {antenna.get('tilt_drift', 0):.1f}°\n"

        if environmental:
            if environmental.get("cabinet_temperature", 0) > 45:
                alert_context += f"\nENVIRONMENTAL ALERT: Cabinet temperature {environmental.get('cabinet_temperature', 0):.1f}°C (elevated)\n"
            if environmental.get("interference_level", 0) > 30:
                alert_context += f"\nRF INTERFERENCE: {environmental.get('interference_level', 0):.0f}% interference level detected\n"

    # Add knowledge graph context if available
    graph_context = context.get("graph_context")
    if graph_context:
        try:
            from .graph_rag import graph_rag_service
            graph_text = graph_rag_service.format_graph_context_for_prompt(graph_context)
            if graph_text:
                alert_context += f"\n{graph_text}"
        except Exception:
            pass  # Graph RAG not available - continue without it

    alert_context += "\nPlease analyze this alert and provide your recommendations in the specified JSON format."

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": alert_context},
    ]


def parse_analysis_response(response_content: str, alert_id: str, tower_id: str) -> AgentAnalysis:
    """Parse the LLM response into an AgentAnalysis object"""

    # Try to extract JSON from the response
    try:
        # Try direct JSON parse first
        data = json.loads(response_content)
    except json.JSONDecodeError:
        # Try to find JSON block in response
        json_match = re.search(r'\{[\s\S]*\}', response_content)
        if json_match:
            try:
                data = json.loads(json_match.group())
            except json.JSONDecodeError:
                # Fall back to default analysis
                data = None
        else:
            data = None

    if not data:
        # Return fallback analysis
        return AgentAnalysis(
            alert_id=alert_id,
            tower_id=tower_id,
            summary="Unable to parse LLM response. Manual review recommended.",
            root_cause="Analysis parsing failed. The alert requires manual investigation.",
            recommendations=["Review alert manually", "Check tower status", "Investigate sensor data"],
            confidence=0.3,
            reasoning="LLM response could not be parsed as valid JSON.",
            should_execute_autonomously=False,
            urgency_score=5,
            sensor_data_used={},
            raw_response=response_content,
        )

    # Extract fields with defaults
    return AgentAnalysis(
        alert_id=alert_id,
        tower_id=tower_id,
        summary=data.get("summary", "No summary provided"),
        root_cause=data.get("root_cause", "Root cause not determined"),
        recommendations=data.get("recommendations", ["Manual review required"]),
        confidence=float(data.get("confidence", 0.5)),
        reasoning=data.get("reasoning", "No reasoning provided"),
        should_execute_autonomously=bool(data.get("should_execute_autonomously", False)),
        urgency_score=int(data.get("urgency_score", 5)),
        sensor_data_used={},
        raw_response=response_content,
    )


async def analyze_alert_with_llm(
    db: Session,
    alert_id: str,
    timeout_seconds: float = 90.0,
) -> Optional[AgentAnalysis]:
    """
    Analyze an alert using the configured LLM.

    This is the main entry point for LLM-based alert analysis.
    Called automatically by the background task when new alerts are generated.

    Args:
        db: Database session
        alert_id: ID of the alert to analyze
        timeout_seconds: Maximum time to wait for LLM response

    Returns:
        AgentAnalysis object or None if analysis failed
    """
    import time
    start_time = time.time()

    # Get LLM config
    llm_config = get_llm_config(db)
    if not llm_config:
        print(f"❌ LLM not configured or disabled - skipping analysis for alert {alert_id[:8]}")
        return None

    # Get the alert
    alert_query = select(AlertModel).where(AlertModel.alert_id == alert_id)
    alert = db.execute(alert_query).scalar_one_or_none()
    if not alert:
        print(f"❌ Alert {alert_id} not found")
        return None

    # Get the tower
    tower_query = select(CellTowerModel).where(CellTowerModel.tower_id == alert.tower_id)
    tower = db.execute(tower_query).scalar_one_or_none()
    if not tower:
        print(f"❌ Tower {alert.tower_id} not found for alert {alert_id}")
        return None

    print(f"🔍 Analyzing alert {alert_id[:8]} on tower {tower.tower_id}")

    # Build context and prompt
    context = build_analysis_context(db, alert, tower)

    # Enrich with graph context if available (fire-and-forget; never blocks analysis)
    try:
        from .graph_rag import graph_rag_service
        from .graph_service import graph_service
        if graph_service.available:
            import asyncio
            graph_ctx = await graph_rag_service.get_graph_context_for_alert(
                alert_id=alert_id,
                tower_id=alert.tower_id,
                alert_type=alert.type,
                llm_config=llm_config,
            )
            if graph_ctx:
                context["graph_context"] = graph_ctx
    except Exception as e:
        # Graph enrichment is optional - log and continue
        print(f"⚠️ Graph context enrichment skipped: {e}")

    messages = build_analysis_prompt(context)

    # Build API request
    provider = llm_config["provider"]
    api_url = llm_config["endpoint_url"]

    # Add /v1/chat/completions suffix for OpenAI-compatible endpoints
    if provider in ['cloudera', 'custom']:
        if not api_url.endswith('/chat/completions'):
            if api_url.endswith('/v1'):
                api_url = f"{api_url}/chat/completions"
            elif '/v1' not in api_url:
                api_url = f"{api_url}/v1/chat/completions"
            else:
                api_url = f"{api_url}/chat/completions"

    headers = {"Content-Type": "application/json"}

    # Add authentication
    if llm_config.get("api_key"):
        headers["Authorization"] = f"Bearer {llm_config['api_key']}"
    elif llm_config.get("jwt_token"):
        headers["Authorization"] = f"Bearer {llm_config['jwt_token']}"

    # Build payload based on provider
    payload = {
        "messages": messages,
        "temperature": llm_config.get("temperature", 0.7),
        "max_tokens": llm_config.get("max_tokens", 2000),
    }

    if llm_config.get("model_name"):
        payload["model"] = llm_config["model_name"]

    # Submit job to LLM queue with priority 5 (automated analysis)
    try:
        job_id = llm_queue.submit_and_process_parallel(
            messages=messages,
            provider=provider,
            api_url=api_url,
            headers=headers,
            payload=payload,
            priority=5,  # Automated analysis priority
        )

        # Wait for result
        result = llm_queue.wait_for_job(job_id, timeout=timeout_seconds)

        if result is None:
            print(f"❌ LLM analysis timeout for alert {alert_id[:8]}")
            return None

        # Extract response content
        response_content = ""
        if "choices" in result and len(result["choices"]) > 0:
            choice = result["choices"][0]
            if "message" in choice:
                response_content = choice["message"].get("content", "")
            elif "text" in choice:
                response_content = choice["text"]
        elif "content" in result:
            response_content = result["content"]

        if not response_content:
            print(f"❌ Empty LLM response for alert {alert_id[:8]}")
            return None

        # Parse response
        analysis = parse_analysis_response(response_content, alert_id, tower.tower_id)
        analysis.sensor_data_used = {
            "equipment": bool(context["sensor_data"].get("equipment")),
            "antenna": bool(context["sensor_data"].get("antenna")),
            "environmental": bool(context["sensor_data"].get("environmental")),
        }
        analysis.analysis_time_ms = int((time.time() - start_time) * 1000)

        print(f"✅ Analysis complete for {alert_id[:8]}: confidence={analysis.confidence:.2f}, autonomous={analysis.should_execute_autonomously}, urgency={analysis.urgency_score}")

        return analysis

    except Exception as e:
        print(f"❌ LLM analysis error for alert {alert_id[:8]}: {e}")
        import traceback
        traceback.print_exc()
        return None


def analyze_alert_rule_based(
    db: Session,
    alert_id: str,
) -> AgentAnalysis:
    """
    Fallback rule-based analysis when LLM is not available.

    Uses simple heuristics based on alert type and severity.
    """
    # Get the alert
    alert_query = select(AlertModel).where(AlertModel.alert_id == alert_id)
    alert = db.execute(alert_query).scalar_one_or_none()
    if not alert:
        return None

    # Get the tower
    tower_query = select(CellTowerModel).where(CellTowerModel.tower_id == alert.tower_id)
    tower = db.execute(tower_query).scalar_one_or_none()
    if not tower:
        return None

    # Rule-based analysis
    alert_type = alert.type.upper()
    severity = alert.severity.lower()

    # Default recommendations based on alert type
    action_map = {
        "CELL_OUTAGE": ("CELL_REBOOT", ["Attempt cell restart", "Check power systems", "Verify backhaul connectivity"], "Cell is completely non-functional"),
        "DEGRADED_SERVICE": ("LOAD_BALANCE", ["Redistribute traffic", "Optimize parameters", "Monitor after adjustment"], "Service quality below threshold"),
        "HIGH_CALL_DROP": ("PARAMETER_OPTIMIZATION", ["Adjust handover parameters", "Check interference", "Verify coverage overlap"], "Excessive call drops detected"),
        "CONGESTION": ("TRAFFIC_REROUTING", ["Reroute traffic to neighbors", "Enable capacity features", "Consider load balancing"], "Cell capacity exceeded"),
        "EQUIPMENT_FAILURE": ("TICKET_CREATION", ["Create maintenance ticket", "Dispatch field crew", "Check spare parts inventory"], "Hardware component failure"),
        "HANDOVER_ISSUES": ("NEIGHBOR_CELL_EXPANSION", ["Verify neighbor relations", "Adjust handover parameters", "Check interference"], "Handover failures between cells"),
        "HIGH_LATENCY": ("PARAMETER_OPTIMIZATION", ["Check backhaul capacity", "Optimize QoS settings", "Verify traffic prioritization"], "Network latency above threshold"),
        "PACKET_LOSS": ("TRAFFIC_REROUTING", ["Investigate backhaul issues", "Check for congestion", "Verify routing"], "Excessive packet loss detected"),
        "HIGH_CPU_USAGE": ("LOAD_BALANCE", ["Redistribute processing load", "Check for runaway processes", "Consider capacity upgrade"], "CPU utilization critical"),
        "HIGH_MEMORY_USAGE": ("CELL_REBOOT", ["Clear memory caches", "Check for memory leaks", "Restart if necessary"], "Memory utilization critical"),
        "HIGH_TEMPERATURE": ("TICKET_CREATION", ["Check cooling systems", "Reduce power if safe", "Dispatch field crew"], "Equipment overheating"),
    }

    action_type, recommendations, root_cause = action_map.get(
        alert_type,
        ("TICKET_CREATION", ["Investigate manually", "Check related systems", "Monitor for recurrence"], "Unknown issue type")
    )

    # Determine autonomous execution
    action_info = AUTONOMOUS_ACTION_TYPES.get(action_type, {"autonomous": False, "risk": "high"})
    should_auto = action_info["autonomous"]

    # Don't auto-execute for critical SLA unless low risk
    if tower.sla_tier == "Critical" and action_info["risk"] != "low":
        should_auto = False

    # Calculate urgency
    urgency = SEVERITY_URGENCY.get(severity, 5)
    if tower.sla_tier == "Critical":
        urgency = min(10, urgency + 2)
    if alert.impacted_users and alert.impacted_users > 1000:
        urgency = min(10, urgency + 1)

    return AgentAnalysis(
        alert_id=alert_id,
        tower_id=tower.tower_id,
        summary=f"{alert_type.replace('_', ' ').title()} detected on tower {tower.tower_id}",
        root_cause=root_cause,
        recommendations=recommendations,
        confidence=0.7,  # Rule-based analysis has moderate confidence
        reasoning=f"Rule-based analysis for {alert_type} alert with {severity} severity on {tower.sla_tier} SLA tower.",
        should_execute_autonomously=should_auto,
        urgency_score=urgency,
        sensor_data_used={},
    )


async def analyze_new_alert(db: Session, alert_id: str) -> Optional[AgentAnalysis]:
    """
    Main entry point for analyzing a newly generated alert.

    Attempts LLM analysis first, falls back to rule-based if LLM unavailable.
    """
    # Try LLM analysis first
    llm_config = get_llm_config(db)

    if llm_config:
        analysis = await analyze_alert_with_llm(db, alert_id)
        if analysis:
            return analysis
        # Fall through to rule-based if LLM failed

    # Fall back to rule-based analysis
    print(f"📋 Using rule-based analysis for alert {alert_id[:8]}")
    return analyze_alert_rule_based(db, alert_id)
