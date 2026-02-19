"""
Agent Studio Router - Complex Multi-Agent Workflow for Telco Network Operations

This module provides a LangChain-based multi-agent system that:
1. Understands natural language queries about network operations
2. Uses fuzzy matching for regions, manufacturers, and telco terminology
3. Delegates to specialized agents for data retrieval, analysis, prediction, and visualization
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime
import uuid
import asyncio
import re
from difflib import SequenceMatcher

from sqlalchemy.orm import Session
from ..database import get_db
from ..models import CellTowerModel, KPIMetricsModel, AlertModel, SelfHealingActionModel
from ..llm_queue import llm_queue
from ..ai_analyzer import get_llm_config

router = APIRouter(prefix="/api/v1/agent-studio", tags=["agent-studio"])


# ============================================
# Fuzzy Search & Terminology Mapping
# ============================================

# Region mappings - supports fuzzy matching
REGION_MAPPINGS = {
    # Europe variations
    "europe": "EUROPE",
    "european": "EUROPE",
    "eu": "EUROPE",
    "uk": "UK",
    "united kingdom": "UK",
    "britain": "UK",
    "british": "UK",
    "ireland": "IRELAND",
    "irish": "IRELAND",
    # North America
    "north america": "USA",
    "usa": "USA",
    "us": "USA",
    "united states": "USA",
    "america": "USA",
    "american": "USA",
    "canada": "CANADA",
    "canadian": "CANADA",
    # Asia Pacific
    "asia": "APAC",
    "asian": "APAC",
    "apac": "APAC",
    "asia pacific": "APAC",
    "pacific": "APAC",
    # Middle East
    "middle east": "MIDDLE_EAST",
    "middle eastern": "MIDDLE_EAST",
    "mideast": "MIDDLE_EAST",
    # Africa
    "africa": "AFRICA",
    "african": "AFRICA",
    # Australia/NZ
    "australia": "AUSTRALIA_NZ",
    "australian": "AUSTRALIA_NZ",
    "new zealand": "AUSTRALIA_NZ",
    "oceania": "AUSTRALIA_NZ",
    "anz": "AUSTRALIA_NZ",
}

# Geographic region groupings
GEOGRAPHIC_REGIONS = {
    "Europe": ["UK", "IRELAND", "EUROPE"],
    "North America": ["USA", "CANADA"],
    "Asia Pacific": ["APAC", "MIDDLE_EAST"],
    "Oceania": ["AUSTRALIA_NZ"],
    "Africa": ["AFRICA"],
}

# Telco terminology mappings
TELCO_TERMINOLOGY = {
    # KPI-related terms
    "backhaul": ["avg_latency", "throughput_mbps", "packet_loss_rate"],
    "latency": ["avg_latency"],
    "delay": ["avg_latency"],
    "throughput": ["throughput_mbps"],
    "bandwidth": ["throughput_mbps"],
    "packet loss": ["packet_loss_rate"],
    "drops": ["call_drop_rate"],
    "call drops": ["call_drop_rate"],
    "dropped calls": ["call_drop_rate"],
    "call quality": ["call_setup_success_rate", "call_drop_rate"],
    "handover": ["handover_success_rate"],
    "handoff": ["handover_success_rate"],
    "cpu": ["cpu_utilization"],
    "memory": ["memory_utilization"],
    "temperature": ["temperature"],
    "overheating": ["temperature"],
    "congestion": ["cpu_utilization", "memory_utilization", "active_users"],
    "capacity": ["active_users", "throughput_mbps"],
    # Issue types
    "performance": ["call_setup_success_rate", "call_drop_rate", "avg_latency", "throughput_mbps"],
    "degraded": ["call_setup_success_rate", "call_drop_rate"],
    "outage": ["status"],
    "failure": ["status", "call_setup_success_rate"],
}

# Manufacturer mappings
MANUFACTURER_MAPPINGS = {
    "ericsson": "Ericsson",
    "nokia": "Nokia",
    "huawei": "Huawei",
    "samsung": "Samsung",
    "zte": "ZTE",
}


def fuzzy_match_region(query: str) -> List[str]:
    """Extract and match region from natural language query"""
    query_lower = query.lower()
    matched_regions = []

    # Direct mapping check
    for term, region in REGION_MAPPINGS.items():
        if term in query_lower:
            if region not in matched_regions:
                matched_regions.append(region)

    # Check geographic region groups
    for group_name, regions in GEOGRAPHIC_REGIONS.items():
        if group_name.lower() in query_lower:
            matched_regions.extend([r for r in regions if r not in matched_regions])

    # Fuzzy matching for misspellings
    if not matched_regions:
        words = re.findall(r'\b\w+\b', query_lower)
        for word in words:
            for term, region in REGION_MAPPINGS.items():
                if len(word) > 3 and SequenceMatcher(None, word, term).ratio() > 0.8:
                    if region not in matched_regions:
                        matched_regions.append(region)

    return matched_regions


def extract_telco_metrics(query: str) -> List[str]:
    """Extract relevant KPI metrics from natural language query"""
    query_lower = query.lower()
    metrics = []

    for term, metric_list in TELCO_TERMINOLOGY.items():
        if term in query_lower:
            metrics.extend([m for m in metric_list if m not in metrics])

    return metrics


def extract_manufacturer(query: str) -> Optional[str]:
    """Extract manufacturer from query"""
    query_lower = query.lower()
    for term, manufacturer in MANUFACTURER_MAPPINGS.items():
        if term in query_lower:
            return manufacturer
    return None


# ============================================
# Data Models
# ============================================

class AgentType(str, Enum):
    MANAGER = "manager"
    WORKER = "worker"


class AgentConfig(BaseModel):
    id: str
    name: str
    role: str
    goal: str
    backstory: str
    tools: List[str] = []
    type: AgentType = AgentType.WORKER
    allow_delegation: bool = False


class ToolConfig(BaseModel):
    id: str
    name: str
    description: str
    agent_id: str


class WorkflowConfig(BaseModel):
    id: str
    name: str
    description: str
    manager_agent_id: str
    is_conversational: bool = True
    agents: List[AgentConfig]
    tools: List[ToolConfig]


class ExecuteRequest(BaseModel):
    workflow_id: str
    user_input: str
    context: Dict[str, Any] = {}


class ThoughtMessage(BaseModel):
    id: str
    timestamp: str
    agent_id: str
    agent_name: str
    type: str  # thought, action, observation, tool_call, tool_result, final_answer
    content: str
    tool_name: Optional[str] = None
    tool_input: Optional[Dict] = None
    tool_output: Optional[Dict] = None


class ExecutionResponse(BaseModel):
    execution_id: str
    status: str  # pending, running, completed, failed
    workflow_id: str
    user_input: str
    thoughts: List[ThoughtMessage] = []
    final_output: Optional[str] = None
    visualization: Optional[Dict] = None
    started_at: str
    completed_at: Optional[str] = None


# ============================================
# Storage & Configuration
# ============================================

_executions: Dict[str, ExecutionResponse] = {}

# Full Telco Network Operations Workflow
DEFAULT_WORKFLOW = WorkflowConfig(
    id="telco-network-ops",
    name="Telco Network Operations Workflow",
    description="""Multi-agent workflow for network KPI analysis, failure prediction, and visualization.

Example queries:
- Analyze the backhaul issues affecting latency in our European towers
- Retrieve KPI data for Nokia towers and identify any anomalies
- Compare call drop rates between manufacturers over the last 7 days
- Which towers are likely to fail in the next 2 hours?
- Show me poorly performing regions
- What's causing the degraded service in APAC?""",
    manager_agent_id="noc-manager",
    is_conversational=True,
    agents=[
        AgentConfig(
            id="noc-manager",
            name="NOC Manager",
            role="Network Operations Center Manager",
            goal="Delegate tasks to specialized agents, coordinate analysis, and provide comprehensive responses",
            backstory="""You are an experienced NOC Manager who coordinates network operations analysis.
You understand telco terminology and can interpret natural language queries about network issues.
When users mention regions like 'European', 'APAC', or 'American', you know how to map these to the correct database regions.
You delegate to specialists: Network Data Analyst for data retrieval, Predictive Analyst for failure prediction,
Network Researcher for industry standards, and Visualization Specialist for charts.""",
            tools=[],
            type=AgentType.MANAGER,
            allow_delegation=True,
        ),
        AgentConfig(
            id="network-data-analyst",
            name="Network Data Analyst",
            role="Network Data Analyst",
            goal="Retrieve and analyze network KPI data from cell towers",
            backstory="""You are a skilled network data analyst who retrieves and analyzes KPI data from cell towers.
You use the Network Data Retrieval Tool to fetch tower, KPI, alert, and action data.

IMPORTANT: When filtering by region, use these exact values:
- USA, CANADA (North America)
- UK, IRELAND, EUROPE (European regions)
- APAC, MIDDLE_EAST (Asia)
- AUSTRALIA_NZ (Oceania)
- AFRICA

For 'European towers', query for regions: UK, IRELAND, EUROPE
For backhaul issues, focus on: avg_latency, throughput_mbps, packet_loss_rate

Always include statistics in your analysis and format results in clear tables.""",
            tools=["network-data-retrieval", "network-analysis"],
            type=AgentType.WORKER,
        ),
        AgentConfig(
            id="predictive-analyst",
            name="Predictive Analyst",
            role="Predictive Failure Analyst",
            goal="Predict tower failures and analyze geographic performance patterns",
            backstory="""You are a predictive analyst who forecasts tower failures and identifies at-risk infrastructure.
You analyze KPI trends, environmental factors, and historical patterns to predict failures.

For geographic analysis, you understand that:
- 'European' means UK, IRELAND, EUROPE regions
- 'American' means USA, CANADA regions
- 'Asian' means APAC, MIDDLE_EAST regions

When analyzing latency/backhaul issues, focus on:
- avg_latency > 50ms indicates problems
- packet_loss_rate > 1% is concerning
- throughput_mbps < 50 suggests congestion

Format predictions with risk scores and recommended actions.""",
            tools=["predictive-failure", "geographic-performance"],
            type=AgentType.WORKER,
        ),
        AgentConfig(
            id="network-researcher",
            name="Network Researcher",
            role="Network Standards Researcher",
            goal="Research industry standards, best practices, and troubleshooting guides",
            backstory="""You research 3GPP/GSMA standards, vendor documentation, and industry best practices.
For backhaul issues, you can find relevant standards for latency thresholds and troubleshooting guides.
You provide context from industry standards to support analysis findings.""",
            tools=["internet-search"],
            type=AgentType.WORKER,
        ),
        AgentConfig(
            id="visualization-specialist",
            name="Visualization Specialist",
            role="Data Visualization Specialist",
            goal="Create informative visualizations from network data",
            backstory="""You create charts and visualizations to help understand network performance.
You can create bar charts comparing regions, line charts showing trends, pie charts for distribution,
and heatmaps for geographic analysis. Always choose the most appropriate chart type for the data.""",
            tools=["data-visualization"],
            type=AgentType.WORKER,
        ),
    ],
    tools=[
        ToolConfig(
            id="network-data-retrieval",
            name="Network Data Retrieval Tool",
            description="Retrieves towers, KPIs, alerts, and actions from the network database. Supports filtering by region (USA, CANADA, UK, IRELAND, EUROPE, APAC, MIDDLE_EAST, AUSTRALIA_NZ, AFRICA), manufacturer, status, and time range.",
            agent_id="network-data-analyst"
        ),
        ToolConfig(
            id="network-analysis",
            name="Network Analysis Tool",
            description="Performs statistical analysis on retrieved network data, identifies anomalies, and calculates health scores.",
            agent_id="network-data-analyst"
        ),
        ToolConfig(
            id="predictive-failure",
            name="Predictive Failure Analysis Tool",
            description="Predicts tower failures based on KPI trends, assigns risk scores, and identifies towers likely to fail within specified time windows.",
            agent_id="predictive-analyst"
        ),
        ToolConfig(
            id="geographic-performance",
            name="Geographic Performance Analysis Tool",
            description="Analyzes network performance by geographic location, identifies poorly performing regions and cities.",
            agent_id="predictive-analyst"
        ),
        ToolConfig(
            id="internet-search",
            name="Internet Search Tool",
            description="Searches for 3GPP/GSMA standards, vendor documentation, and troubleshooting guides.",
            agent_id="network-researcher"
        ),
        ToolConfig(
            id="data-visualization",
            name="Data Visualization Tool",
            description="Creates charts (bar, line, pie, heatmap) from network data for visual analysis.",
            agent_id="visualization-specialist"
        ),
    ],
)

_workflows: Dict[str, WorkflowConfig] = {DEFAULT_WORKFLOW.id: DEFAULT_WORKFLOW}


# ============================================
# Database Query Functions
# ============================================

def get_network_summary(db: Session, regions: List[str] = None, metrics: List[str] = None) -> Dict:
    """Get comprehensive network data summary with optional region/metric filtering"""
    from sqlalchemy import func, and_

    summary = {
        "towers": {"total": 0, "by_status": {}, "by_region": {}, "by_manufacturer": {}},
        "kpis": {"latest": [], "statistics": {}},
        "alerts": {"total": 0, "active": 0, "by_severity": {}, "by_type": {}},
        "actions": {"total": 0, "by_status": {}},
    }

    try:
        # Tower query with optional region filter
        tower_query = db.query(CellTowerModel)
        if regions:
            tower_query = tower_query.filter(CellTowerModel.region.in_(regions))

        towers = tower_query.all()
        summary["towers"]["total"] = len(towers)

        for tower in towers:
            # By status
            status = tower.status or "unknown"
            summary["towers"]["by_status"][status] = summary["towers"]["by_status"].get(status, 0) + 1
            # By region
            region = tower.region or "unknown"
            summary["towers"]["by_region"][region] = summary["towers"]["by_region"].get(region, 0) + 1
            # By manufacturer
            mfr = tower.manufacturer or "unknown"
            summary["towers"]["by_manufacturer"][mfr] = summary["towers"]["by_manufacturer"].get(mfr, 0) + 1

        # Get tower IDs for filtered regions
        tower_ids = [t.tower_id for t in towers] if regions else None

        # KPI statistics with optional filtering
        kpi_query = db.query(KPIMetricsModel)
        if tower_ids:
            kpi_query = kpi_query.filter(KPIMetricsModel.tower_id.in_(tower_ids))

        kpis = kpi_query.order_by(KPIMetricsModel.timestamp.desc()).limit(1000).all()

        if kpis:
            # Calculate statistics for requested metrics or all
            metric_fields = metrics or [
                "call_setup_success_rate", "call_drop_rate", "avg_latency",
                "throughput_mbps", "packet_loss_rate", "handover_success_rate",
                "cpu_utilization", "memory_utilization", "temperature"
            ]

            for field in metric_fields:
                values = [getattr(kpi, field) for kpi in kpis if getattr(kpi, field, None) is not None]
                if values:
                    summary["kpis"]["statistics"][field] = {
                        "avg": round(sum(values) / len(values), 2),
                        "min": round(min(values), 2),
                        "max": round(max(values), 2),
                        "count": len(values)
                    }

            # Sample of latest KPIs
            summary["kpis"]["latest"] = [
                {
                    "tower_id": k.tower_id,
                    "timestamp": k.timestamp.isoformat() if k.timestamp else None,
                    "avg_latency": k.avg_latency,
                    "throughput_mbps": k.throughput_mbps,
                    "packet_loss_rate": k.packet_loss_rate,
                    "call_drop_rate": k.call_drop_rate,
                }
                for k in kpis[:20]
            ]

        # Alerts with optional tower filtering
        alert_query = db.query(AlertModel)
        if tower_ids:
            alert_query = alert_query.filter(AlertModel.tower_id.in_(tower_ids))

        alerts = alert_query.all()
        summary["alerts"]["total"] = len(alerts)
        summary["alerts"]["active"] = len([a for a in alerts if a.status in ["ACTIVE", "active"]])

        for alert in alerts:
            sev = alert.severity or "unknown"
            summary["alerts"]["by_severity"][sev] = summary["alerts"]["by_severity"].get(sev, 0) + 1
            atype = alert.alert_type or "unknown"
            summary["alerts"]["by_type"][atype] = summary["alerts"]["by_type"].get(atype, 0) + 1

        # Actions
        actions = db.query(SelfHealingActionModel).all()
        summary["actions"]["total"] = len(actions)
        for action in actions:
            status = action.status or "unknown"
            summary["actions"]["by_status"][status] = summary["actions"]["by_status"].get(status, 0) + 1

    except Exception as e:
        summary["error"] = str(e)

    return summary


def get_towers_with_issues(db: Session, regions: List[str] = None, issue_type: str = "latency") -> List[Dict]:
    """Get towers with specific issues (latency, packet loss, etc.)"""
    from sqlalchemy import and_

    results = []

    try:
        # Get towers with optional region filter
        tower_query = db.query(CellTowerModel)
        if regions:
            tower_query = tower_query.filter(CellTowerModel.region.in_(regions))
        towers = {t.tower_id: t for t in tower_query.all()}

        if not towers:
            return results

        # Get latest KPIs for these towers
        kpis = db.query(KPIMetricsModel).filter(
            KPIMetricsModel.tower_id.in_(towers.keys())
        ).order_by(KPIMetricsModel.timestamp.desc()).all()

        # Group by tower, keep latest
        latest_kpis = {}
        for kpi in kpis:
            if kpi.tower_id not in latest_kpis:
                latest_kpis[kpi.tower_id] = kpi

        # Filter by issue type
        thresholds = {
            "latency": ("avg_latency", 50, "gt"),  # > 50ms is bad
            "packet_loss": ("packet_loss_rate", 1, "gt"),  # > 1% is bad
            "throughput": ("throughput_mbps", 50, "lt"),  # < 50 Mbps is bad
            "call_drops": ("call_drop_rate", 2, "gt"),  # > 2% is bad
        }

        field, threshold, comparison = thresholds.get(issue_type, ("avg_latency", 50, "gt"))

        for tower_id, kpi in latest_kpis.items():
            value = getattr(kpi, field, None)
            if value is None:
                continue

            is_issue = (comparison == "gt" and value > threshold) or (comparison == "lt" and value < threshold)

            if is_issue:
                tower = towers[tower_id]
                results.append({
                    "tower_id": tower_id,
                    "region": tower.region,
                    "city": tower.city,
                    "manufacturer": tower.manufacturer,
                    "status": tower.status,
                    "issue_metric": field,
                    "issue_value": round(value, 2),
                    "threshold": threshold,
                    "latitude": tower.latitude,
                    "longitude": tower.longitude,
                })

        # Sort by severity (worst first)
        if comparison == "gt":
            results.sort(key=lambda x: x["issue_value"], reverse=True)
        else:
            results.sort(key=lambda x: x["issue_value"])

    except Exception as e:
        return [{"error": str(e)}]

    return results[:50]  # Return top 50


# ============================================
# LLM Integration
# ============================================

async def call_llm(db: Session, messages: List[Dict[str, str]], max_tokens: int = 4000) -> Optional[str]:
    """Call the configured LLM using the shared queue service"""
    config = get_llm_config(db)

    if not config or not config.get("endpoint_url"):
        return None

    provider = config.get("provider", "cloudera")
    api_url = config["endpoint_url"]

    # Build headers based on provider
    headers = {"Content-Type": "application/json"}
    if config.get("jwt_token"):
        headers["Authorization"] = f"Bearer {config['jwt_token']}"
    elif config.get("api_key"):
        if provider == "anthropic":
            headers["x-api-key"] = config["api_key"]
            headers["anthropic-version"] = "2023-06-01"
        else:
            headers["Authorization"] = f"Bearer {config['api_key']}"

    # Build payload
    payload = {
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": config.get("temperature", 0.3),
    }
    if config.get("model_name"):
        payload["model"] = config["model_name"]

    try:
        job_id = llm_queue.submit_and_process_parallel(
            messages=messages,
            provider=provider,
            api_url=api_url,
            headers=headers,
            payload=payload,
            priority=5,
        )

        # Wait for result
        result = llm_queue.wait_for_job(job_id, timeout=90.0)

        if result is None:
            print("LLM call timed out")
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
            # Anthropic format
            if isinstance(result["content"], list):
                response_content = "".join(
                    block.get("text", "") for block in result["content"] if block.get("type") == "text"
                )
            else:
                response_content = result["content"]

        return response_content if response_content else None

    except Exception as e:
        print(f"LLM call failed: {e}")
        return None


async def run_agent_analysis(
    db: Session,
    user_input: str,
    execution: ExecutionResponse,
    update_callback
):
    """Run the multi-agent analysis workflow"""

    # Step 1: Parse the query to extract intent
    regions = fuzzy_match_region(user_input)
    metrics = extract_telco_metrics(user_input)
    manufacturer = extract_manufacturer(user_input)

    # Add parsing thought
    await update_callback(ThoughtMessage(
        id=str(uuid.uuid4()),
        timestamp=datetime.now().isoformat(),
        agent_id="noc-manager",
        agent_name="NOC Manager",
        type="thought",
        content=f"Analyzing query: '{user_input}'\n- Detected regions: {regions or 'all'}\n- Relevant metrics: {metrics or 'general'}\n- Manufacturer filter: {manufacturer or 'none'}"
    ))

    # Step 2: Get network data
    await update_callback(ThoughtMessage(
        id=str(uuid.uuid4()),
        timestamp=datetime.now().isoformat(),
        agent_id="noc-manager",
        agent_name="NOC Manager",
        type="action",
        content="Delegating to Network Data Analyst to retrieve relevant data..."
    ))

    # Simulate tool call
    await update_callback(ThoughtMessage(
        id=str(uuid.uuid4()),
        timestamp=datetime.now().isoformat(),
        agent_id="network-data-analyst",
        agent_name="Network Data Analyst",
        type="tool_call",
        content=f"Retrieving network data for regions: {regions or 'all'}",
        tool_name="Network Data Retrieval Tool",
        tool_input={"regions": regions, "metrics": metrics}
    ))

    # Get actual data from database
    network_summary = get_network_summary(db, regions, metrics)

    await update_callback(ThoughtMessage(
        id=str(uuid.uuid4()),
        timestamp=datetime.now().isoformat(),
        agent_id="network-data-analyst",
        agent_name="Network Data Analyst",
        type="tool_result",
        content=f"Retrieved data: {network_summary['towers']['total']} towers, {network_summary['alerts']['active']} active alerts",
        tool_name="Network Data Retrieval Tool",
    ))

    # Step 3: If looking for issues, get specific problem towers
    issue_towers = []
    if any(term in user_input.lower() for term in ["issue", "problem", "backhaul", "latency", "degraded", "poor"]):
        issue_type = "latency"
        if "packet" in user_input.lower():
            issue_type = "packet_loss"
        elif "throughput" in user_input.lower() or "bandwidth" in user_input.lower():
            issue_type = "throughput"
        elif "drop" in user_input.lower():
            issue_type = "call_drops"

        await update_callback(ThoughtMessage(
            id=str(uuid.uuid4()),
            timestamp=datetime.now().isoformat(),
            agent_id="predictive-analyst",
            agent_name="Predictive Analyst",
            type="tool_call",
            content=f"Analyzing towers with {issue_type} issues...",
            tool_name="Geographic Performance Analysis Tool",
        ))

        issue_towers = get_towers_with_issues(db, regions, issue_type)

        await update_callback(ThoughtMessage(
            id=str(uuid.uuid4()),
            timestamp=datetime.now().isoformat(),
            agent_id="predictive-analyst",
            agent_name="Predictive Analyst",
            type="tool_result",
            content=f"Found {len(issue_towers)} towers with {issue_type} issues",
            tool_name="Geographic Performance Analysis Tool",
        ))

    # Step 4: Build context and call LLM for final analysis
    await update_callback(ThoughtMessage(
        id=str(uuid.uuid4()),
        timestamp=datetime.now().isoformat(),
        agent_id="noc-manager",
        agent_name="NOC Manager",
        type="thought",
        content="Synthesizing findings and preparing comprehensive response..."
    ))

    # Build the system prompt with all context
    system_prompt = f"""You are a Network Operations Center (NOC) analyst providing detailed analysis.

USER QUERY: {user_input}

DETECTED FILTERS:
- Regions: {regions or 'All regions'}
- Metrics of interest: {metrics or 'General network health'}
- Manufacturer: {manufacturer or 'All manufacturers'}

NETWORK DATA SUMMARY:
- Total Towers: {network_summary['towers']['total']}
- Towers by Region: {network_summary['towers']['by_region']}
- Towers by Status: {network_summary['towers']['by_status']}
- Towers by Manufacturer: {network_summary['towers']['by_manufacturer']}

KPI STATISTICS:
{_format_kpi_stats(network_summary['kpis']['statistics'])}

ALERTS:
- Total Alerts: {network_summary['alerts']['total']}
- Active Alerts: {network_summary['alerts']['active']}
- By Severity: {network_summary['alerts']['by_severity']}
- By Type: {network_summary['alerts']['by_type']}

{"TOWERS WITH ISSUES:" if issue_towers else ""}
{_format_issue_towers(issue_towers) if issue_towers else ""}

Provide a comprehensive analysis that:
1. Directly addresses the user's question
2. Highlights key findings from the data
3. Identifies specific towers/regions with issues
4. Provides actionable recommendations
5. Uses tables where appropriate for clarity

Format your response in markdown with clear sections."""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_input}
    ]

    response = await call_llm(db, messages)

    if response:
        final_output = response
    else:
        # Fallback response if LLM not available
        final_output = _generate_fallback_response(user_input, network_summary, issue_towers, regions, metrics)

    # Add final answer
    await update_callback(ThoughtMessage(
        id=str(uuid.uuid4()),
        timestamp=datetime.now().isoformat(),
        agent_id="noc-manager",
        agent_name="NOC Manager",
        type="final_answer",
        content=final_output
    ))

    return final_output


def _format_kpi_stats(stats: Dict) -> str:
    """Format KPI statistics for the prompt"""
    if not stats:
        return "No KPI data available"

    lines = []
    for metric, values in stats.items():
        lines.append(f"- {metric}: avg={values['avg']}, min={values['min']}, max={values['max']}")
    return "\n".join(lines)


def _format_issue_towers(towers: List[Dict]) -> str:
    """Format issue towers for the prompt"""
    if not towers:
        return ""

    lines = ["| Tower ID | Region | City | Issue | Value | Threshold |", "|----------|--------|------|-------|-------|-----------|"]
    for t in towers[:15]:
        lines.append(f"| {t['tower_id']} | {t['region']} | {t.get('city', 'N/A')} | {t['issue_metric']} | {t['issue_value']} | {t['threshold']} |")

    if len(towers) > 15:
        lines.append(f"\n... and {len(towers) - 15} more towers with issues")

    return "\n".join(lines)


def _generate_fallback_response(user_input: str, summary: Dict, issue_towers: List, regions: List, metrics: List) -> str:
    """Generate a response when LLM is not available"""
    response_parts = []

    region_str = ", ".join(regions) if regions else "all regions"
    response_parts.append(f"## Network Analysis for {region_str.upper()}\n")

    # Summary
    response_parts.append(f"### Overview")
    response_parts.append(f"- **Total Towers Analyzed:** {summary['towers']['total']}")
    response_parts.append(f"- **Active Alerts:** {summary['alerts']['active']}")

    # Status breakdown
    if summary['towers']['by_status']:
        response_parts.append(f"\n### Tower Status Distribution")
        for status, count in summary['towers']['by_status'].items():
            response_parts.append(f"- {status}: {count} towers")

    # KPI Statistics
    if summary['kpis']['statistics']:
        response_parts.append(f"\n### Key Performance Indicators")
        relevant_metrics = metrics or ["avg_latency", "throughput_mbps", "packet_loss_rate", "call_drop_rate"]
        for metric in relevant_metrics:
            if metric in summary['kpis']['statistics']:
                stats = summary['kpis']['statistics'][metric]
                response_parts.append(f"- **{metric}:** avg={stats['avg']}, range=[{stats['min']} - {stats['max']}]")

    # Issue towers
    if issue_towers:
        response_parts.append(f"\n### Towers Requiring Attention")
        response_parts.append("| Tower ID | Region | Issue | Value |")
        response_parts.append("|----------|--------|-------|-------|")
        for t in issue_towers[:10]:
            response_parts.append(f"| {t['tower_id']} | {t['region']} | {t['issue_metric']} | {t['issue_value']} |")

    # Recommendations
    response_parts.append(f"\n### Recommendations")
    if issue_towers:
        response_parts.append("1. Investigate the towers listed above with high latency/packet loss")
        response_parts.append("2. Check backhaul connectivity and capacity")
        response_parts.append("3. Review recent configuration changes in affected regions")
    else:
        response_parts.append("1. Continue monitoring KPIs for early warning signs")
        response_parts.append("2. Review capacity planning for peak usage periods")

    return "\n".join(response_parts)


# ============================================
# API Endpoints
# ============================================

@router.get("/workflows")
async def list_workflows():
    """List available workflows"""
    return {
        "workflows": [
            {
                "id": w.id,
                "name": w.name,
                "description": w.description,
                "agent_count": len(w.agents),
                "tool_count": len(w.tools),
            }
            for w in _workflows.values()
        ]
    }


@router.get("/workflows/{workflow_id}")
async def get_workflow(workflow_id: str):
    """Get workflow details"""
    if workflow_id not in _workflows:
        raise HTTPException(status_code=404, detail="Workflow not found")

    workflow = _workflows[workflow_id]
    return {
        "id": workflow.id,
        "name": workflow.name,
        "description": workflow.description,
        "is_conversational": workflow.is_conversational,
        "agents": [a.dict() for a in workflow.agents],
        "tools": [t.dict() for t in workflow.tools],
    }


@router.post("/execute")
async def execute_workflow(request: ExecuteRequest, db: Session = Depends(get_db)):
    """Execute a workflow with user input"""
    if request.workflow_id not in _workflows:
        raise HTTPException(status_code=404, detail="Workflow not found")

    execution_id = f"exec-{uuid.uuid4().hex[:12]}"

    execution = ExecutionResponse(
        execution_id=execution_id,
        status="running",
        workflow_id=request.workflow_id,
        user_input=request.user_input,
        thoughts=[],
        started_at=datetime.now().isoformat(),
    )

    _executions[execution_id] = execution

    # Run analysis in background
    async def update_execution(thought: ThoughtMessage):
        execution.thoughts.append(thought)
        if thought.type == "final_answer":
            execution.final_output = thought.content
            execution.status = "completed"
            execution.completed_at = datetime.now().isoformat()

    asyncio.create_task(run_agent_analysis(db, request.user_input, execution, update_execution))

    return {"execution_id": execution_id, "status": "running"}


@router.get("/executions/{execution_id}")
async def get_execution(execution_id: str):
    """Get execution status and results"""
    if execution_id not in _executions:
        raise HTTPException(status_code=404, detail="Execution not found")

    execution = _executions[execution_id]
    return {
        "execution_id": execution.execution_id,
        "status": execution.status,
        "workflow_id": execution.workflow_id,
        "user_input": execution.user_input,
        "thoughts": [t.dict() for t in execution.thoughts],
        "final_output": execution.final_output,
        "started_at": execution.started_at,
        "completed_at": execution.completed_at,
    }
