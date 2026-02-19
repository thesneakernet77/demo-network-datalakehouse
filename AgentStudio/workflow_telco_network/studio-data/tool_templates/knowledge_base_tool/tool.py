"""
Search and filter network data for pattern matching and insights.
Works entirely in-memory - no filesystem required.
Returns:
    dict: Filtered/searched data results
"""

from textwrap import dedent
from typing import Literal, Type
from pydantic import BaseModel, Field
from pydantic import BaseModel as StudioBaseTool

import json
import argparse
import os
import sys
from datetime import datetime

import urllib.request

# --- Session helpers (inlined for Agent Studio runtime) ---
def _retrieve_from_session(api_base, session_id, key):
    url = f"{api_base.rstrip('/')}/api/v1/agent-sessions/retrieve/{session_id}/{key}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
            return body.get("value", body)
    except Exception as exc:
        return {"error": f"session store GET failed: {exc}"}

def resolve_data(api_base, raw_str):
    if isinstance(raw_str, str):
        stripped = raw_str.strip()
        if stripped.startswith("@session:"):
            ref = stripped.split("@session:", 1)[1]
            if "/" in ref:
                session_id, key = ref.split("/", 1)
                return _retrieve_from_session(api_base, session_id, key)
    if isinstance(raw_str, str):
        return json.loads(raw_str)
    return raw_str
# --- End session helpers ---

class UserParameters(BaseModel):
    api_base_url: str = Field(default="https://celltowergenerator.previewhub.dev", description="Base URL for the telco API")

class ToolParameters(BaseModel):
    operation: str = Field(description="Operation: search_towers, search_alerts, filter_by_status, or compare_metrics")
    data: str = Field(description="JSON string or @session:ID/KEY reference of data to search/filter (from Network Data Tool)")
    search_term: str = Field(default="", description="Term to search for (city, region, tower_id, etc.)")
    filter_value: str = Field(default="", description="Value to filter by (e.g., status='HIGH', region='West')")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
    operation = args.operation.lower()
    api_base = config.api_base_url.rstrip('/')

    # Parse input data — supports both @session:ID/KEY references and raw JSON
    try:
        data = resolve_data(api_base, args.data)
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON input: {str(e)}"}

    if operation == 'search_towers':
        return search_towers(data, args.search_term)
    elif operation == 'search_alerts':
        return search_alerts(data, args.search_term)
    elif operation == 'filter_by_status':
        return filter_by_status(data, args.filter_value)
    elif operation == 'compare_metrics':
        return compare_metrics(data)
    else:
        return {"error": "Use search_towers, search_alerts, filter_by_status, or compare_metrics"}


def search_towers(data, search_term):
    """Search tower data by city, region, or tower_id"""
    # Handle nested structures — data may be a list (from session) or dict
    if isinstance(data, list):
        towers = data
    else:
        towers = data.get('data', data.get('towers', {}).get('data', []))
        if isinstance(towers, dict):
            towers = towers.get('data', [])

    if not towers:
        return {"error": "No tower data provided"}

    term = search_term.lower()
    matches = []
    for t in towers:
        searchable = f"{t.get('tower_id', '')} {t.get('city', '')} {t.get('region', '')} {t.get('site_id', '')}".lower()
        if term in searchable:
            matches.append(t)

    return {
        'status': 'success',
        'operation': 'search_towers',
        'search_term': search_term,
        'match_count': len(matches),
        'matches': matches[:50]  # Limit results
    }


def search_alerts(data, search_term):
    """Search alerts by type, severity, or description"""
    if isinstance(data, list):
        alerts = data
    else:
        alerts = data.get('data', data.get('alerts', {}).get('data', []))
        if isinstance(alerts, dict):
            alerts = alerts.get('data', [])

    if not alerts:
        return {"error": "No alert data provided"}

    term = search_term.lower()
    matches = []
    for a in alerts:
        searchable = f"{a.get('alert_type', '')} {a.get('severity', '')} {a.get('description', '')}".lower()
        if term in searchable:
            matches.append(a)

    return {
        'status': 'success',
        'operation': 'search_alerts',
        'search_term': search_term,
        'match_count': len(matches),
        'matches': matches[:50]
    }


def filter_by_status(data, filter_value):
    """Filter risk or geographic analysis by status (HIGH/MEDIUM/LOW or CRITICAL/POOR/ACCEPTABLE)"""
    # Try to get analysis data
    items = data.get('top_risk_towers', data.get('all_risk_data',
             data.get('worst_performers', data.get('all_locations', []))))

    if not items:
        return {"error": "No analysis data provided. Use output from Risk or Geographic Tool."}

    matches = [item for item in items if item.get('probability', item.get('status', '')).upper() == filter_value.upper()]

    return {
        'status': 'success',
        'operation': 'filter_by_status',
        'filter_value': filter_value,
        'match_count': len(matches),
        'matches': matches
    }


def compare_metrics(data):
    """Generate comparative statistics from KPI data"""
    if isinstance(data, list):
        kpis = data
    else:
        kpis = data.get('data', data.get('kpis', {}).get('data', []))
        if isinstance(kpis, dict):
            kpis = kpis.get('data', [])

    if not kpis:
        return {"error": "No KPI data provided"}

    # Calculate statistics
    metrics = {
        'call_drop_rate': [],
        'call_setup_success_rate': [],
        'avg_latency': [],
        'cpu_utilization': []
    }

    for kpi in kpis:
        for key in metrics:
            if kpi.get(key) is not None:
                metrics[key].append(kpi.get(key))

    stats = {}
    for key, values in metrics.items():
        if values:
            stats[key] = {
                'min': round(min(values), 2),
                'max': round(max(values), 2),
                'avg': round(sum(values) / len(values), 2),
                'count': len(values)
            }

    return {
        'status': 'success',
        'operation': 'compare_metrics',
        'statistics': stats,
        'timestamp': datetime.now().isoformat()
    }


OUTPUT_KEY = "tool_output"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-params", required=True, help="JSON string for tool configuration")
    parser.add_argument("--tool-params", required=True, help="JSON string for tool arguments")
    args = parser.parse_args()

    config_dict = json.loads(args.user_params)
    params_dict = json.loads(args.tool_params)

    config = UserParameters(**config_dict)
    params = ToolParameters(**params_dict)

    output = run_tool(
        config,
        params
    )
    print(OUTPUT_KEY, output)
