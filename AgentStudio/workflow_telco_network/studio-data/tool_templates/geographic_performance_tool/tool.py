"""
Analyze network performance by geographic location.
Returns:
    dict: Geographic performance analysis with city/region rankings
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
from collections import defaultdict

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

def store_in_session(api_base, session_id, key, value):
    url = f"{api_base.rstrip('/')}/api/v1/agent-sessions/store"
    payload = json.dumps({"session_id": session_id, "key": key, "value": value}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except Exception as exc:
        return {"error": f"session store POST failed: {exc}"}

def extract_session_id(*raw_strs):
    for s in raw_strs:
        if isinstance(s, str) and s.strip().startswith("@session:"):
            ref = s.strip().split("@session:", 1)[1]
            if "/" in ref:
                return ref.split("/", 1)[0]
    return ""
# --- End session helpers ---

class UserParameters(BaseModel):
    api_base_url: str = Field(default="https://celltowergenerator.previewhub.dev", description="Base URL for the telco API")

class ToolParameters(BaseModel):
    analysis_level: str = Field(default="city", description="Level: city or region")
    top_n: int = Field(default=10, description="Number of worst locations to return")
    kpis_data: str = Field(description="JSON string or @session:ID/KEY reference of KPI data from Network Data Tool")
    towers_data: str = Field(default="[]", description="JSON string or @session:ID/KEY reference of tower data (optional)")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
    analysis_level = args.analysis_level.lower()
    top_n = args.top_n
    api_base = config.api_base_url.rstrip('/')

    # Parse input data — supports both @session:ID/KEY references and raw JSON
    try:
        kpis = resolve_data(api_base, args.kpis_data)
        towers_list = resolve_data(api_base, args.towers_data)
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON input: {str(e)}"}

    # Handle nested data structure from network tool
    if isinstance(kpis, dict):
        kpis = kpis.get('data', kpis.get('kpis', {}).get('data', []))
    if isinstance(towers_list, dict):
        towers_list = towers_list.get('data', towers_list.get('towers', {}).get('data', []))

    if not kpis:
        return {"error": "No KPI data provided. Pass kpis_data from Network Data Tool."}

    # Build tower lookup
    towers = {}
    for t in towers_list:
        towers[t.get('tower_id')] = t

    location_data = defaultdict(list)
    for kpi in kpis:
        tower = towers.get(kpi.get('tower_id'), {})
        if analysis_level == 'city':
            key = f"{tower.get('city', 'Unknown')}, {tower.get('region', 'Unknown')}"
        else:
            key = tower.get('region', 'Unknown')
        location_data[key].append(kpi)

    results = []
    for location, kpi_list in location_data.items():
        avg_cdr = sum(k.get('call_drop_rate', 0) for k in kpi_list) / len(kpi_list)
        avg_latency = sum(k.get('avg_latency', 0) for k in kpi_list) / len(kpi_list)
        avg_cssr = sum(k.get('call_setup_success_rate', 100) for k in kpi_list) / len(kpi_list)
        score = 100 - (avg_cdr * 10) - (avg_latency * 0.3)
        score = max(0, min(100, score))

        results.append({
            'location': location,
            'tower_count': len(kpi_list),
            'performance_score': round(score, 1),
            'avg_call_drop_rate': round(avg_cdr, 2),
            'avg_call_setup_success_rate': round(avg_cssr, 2),
            'avg_latency': round(avg_latency, 1),
            'status': 'CRITICAL' if score < 50 else 'POOR' if score < 70 else 'ACCEPTABLE'
        })

    results.sort(key=lambda x: x['performance_score'])
    worst = results[:top_n]
    best = sorted(results, key=lambda x: x['performance_score'], reverse=True)[:top_n]

    summary = {
        'analysis_level': analysis_level,
        'total_locations': len(results),
        'critical': len([r for r in results if r['status'] == 'CRITICAL']),
        'poor': len([r for r in results if r['status'] == 'POOR']),
        'acceptable': len([r for r in results if r['status'] == 'ACCEPTABLE']),
        'timestamp': datetime.now().isoformat()
    }

    result = {
        'status': 'success',
        'summary': summary,
        'worst_performers': worst,
        'best_performers': best,
        'all_locations': results  # Full data for downstream tools
    }

    sid = extract_session_id(args.kpis_data, args.towers_data)
    if sid:
        store_in_session(api_base, sid, "geographic_analysis", result)

    return result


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
