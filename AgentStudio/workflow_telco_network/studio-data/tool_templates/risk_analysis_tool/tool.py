"""
Analyze tower failure risk based on KPI data.
Returns:
    dict: Risk analysis with ranked towers by failure probability
"""

from textwrap import dedent
from typing import Literal, Type, List, Optional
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
    top_n: int = Field(default=10, description="Number of highest-risk towers to return")
    kpis_data: str = Field(description="JSON string or @session:ID/KEY reference of KPI data from Network Data Tool")
    towers_data: str = Field(default="[]", description="JSON string or @session:ID/KEY reference of tower data (optional)")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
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

    risk_analysis = []
    for kpi in kpis:
        tower_id = kpi.get('tower_id')
        tower_info = towers.get(tower_id, {})

        risk_score = calculate_risk(kpi)

        risk_analysis.append({
            'tower_id': tower_id,
            'tower_name': tower_info.get('site_id', tower_id),
            'city': tower_info.get('city', 'Unknown'),
            'region': tower_info.get('region', 'Unknown'),
            'status': tower_info.get('status', 'Unknown'),
            'risk_score': round(risk_score, 1),
            'probability': 'HIGH' if risk_score >= 70 else 'MEDIUM' if risk_score >= 40 else 'LOW',
            'kpi_snapshot': {
                'call_drop_rate': kpi.get('call_drop_rate'),
                'call_setup_success_rate': kpi.get('call_setup_success_rate'),
                'avg_latency': kpi.get('avg_latency'),
                'cpu_utilization': kpi.get('cpu_utilization')
            }
        })

    risk_analysis.sort(key=lambda x: x['risk_score'], reverse=True)
    top_risks = risk_analysis[:top_n]

    summary = {
        'total_analyzed': len(risk_analysis),
        'high_risk': len([r for r in risk_analysis if r['risk_score'] >= 70]),
        'medium_risk': len([r for r in risk_analysis if 40 <= r['risk_score'] < 70]),
        'low_risk': len([r for r in risk_analysis if r['risk_score'] < 40]),
        'timestamp': datetime.now().isoformat()
    }

    result = {
        'status': 'success',
        'summary': summary,
        'top_risk_towers': top_risks,
        'all_risk_data': risk_analysis  # Full data for downstream tools
    }

    # Store result in session for downstream tools (extract session_id from input ref)
    sid = extract_session_id(args.kpis_data, args.towers_data)
    if sid:
        store_in_session(api_base, sid, "risk_analysis", result)

    return result


def calculate_risk(kpi):
    score = 0
    cdr = kpi.get('call_drop_rate', 0)
    if cdr > 5: score += 30
    elif cdr > 2: score += 15

    cssr = kpi.get('call_setup_success_rate', 100)
    if cssr < 90: score += 30
    elif cssr < 95: score += 15

    latency = kpi.get('avg_latency', 0)
    if latency > 100: score += 20
    elif latency > 50: score += 10

    cpu = kpi.get('cpu_utilization', 0)
    if cpu > 90: score += 20
    elif cpu > 80: score += 10

    return min(100, score)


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
