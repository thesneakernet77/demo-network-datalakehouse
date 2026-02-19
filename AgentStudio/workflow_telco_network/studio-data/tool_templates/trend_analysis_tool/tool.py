"""
Analyze KPI trends and patterns across the network.
Detects degradation, improvements, and forecasts potential issues.
Returns:
    dict: Trend analysis with patterns and forecasts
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
    kpis_data: str = Field(description="JSON string or @session:ID/KEY reference of KPI data from Network Data Tool")
    towers_data: str = Field(default="[]", description="JSON string or @session:ID/KEY reference of tower data (optional)")
    analysis_type: str = Field(default="all", description="Type: degradation, improvement, stability, or all")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
    analysis_type = args.analysis_type.lower()
    api_base = config.api_base_url.rstrip('/')

    # Parse input data — supports both @session:ID/KEY references and raw JSON
    try:
        kpis = resolve_data(api_base, args.kpis_data)
        towers_list = resolve_data(api_base, args.towers_data)
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON input: {str(e)}"}

    # Handle nested structures
    if isinstance(kpis, dict):
        kpis = kpis.get('data', kpis.get('kpis', {}).get('data', []))
    if isinstance(towers_list, dict):
        towers_list = towers_list.get('data', towers_list.get('towers', {}).get('data', []))

    if not kpis:
        return {"error": "No KPI data provided"}

    # Build tower lookup
    towers = {t.get('tower_id'): t for t in towers_list}

    # Metrics and their optimal direction (higher_is_better or lower_is_better)
    metric_config = {
        'call_drop_rate': {'optimal': 'lower', 'threshold': 2.0, 'critical': 5.0},
        'call_setup_success_rate': {'optimal': 'higher', 'threshold': 95.0, 'critical': 90.0},
        'avg_latency': {'optimal': 'lower', 'threshold': 50.0, 'critical': 100.0},
        'cpu_utilization': {'optimal': 'lower', 'threshold': 80.0, 'critical': 95.0},
        'memory_utilization': {'optimal': 'lower', 'threshold': 80.0, 'critical': 95.0},
        'throughput_mbps': {'optimal': 'higher', 'threshold': 100.0, 'critical': 50.0}
    }

    # Group KPIs by tower
    tower_kpis = defaultdict(list)
    for kpi in kpis:
        tower_kpis[kpi.get('tower_id')].append(kpi)

    # Analyze trends per tower
    degrading = []
    improving = []
    stable = []
    at_risk = []

    for tower_id, tower_kpi_list in tower_kpis.items():
        tower_info = towers.get(tower_id, {})

        # Calculate current vs baseline for each metric
        tower_trends = []
        risk_factors = []

        for metric, cfg in metric_config.items():
            values = [k.get(metric) for k in tower_kpi_list if k.get(metric) is not None]
            if len(values) < 2:
                continue

            # Simple trend: compare recent vs older values
            midpoint = len(values) // 2
            older_avg = sum(values[:midpoint]) / midpoint if midpoint > 0 else values[0]
            recent_avg = sum(values[midpoint:]) / (len(values) - midpoint)
            current = values[-1]

            change_pct = ((recent_avg - older_avg) / older_avg * 100) if older_avg != 0 else 0

            # Determine if change is good or bad
            if cfg['optimal'] == 'lower':
                is_improving = change_pct < -5
                is_degrading = change_pct > 5
                at_threshold = current > cfg['threshold']
                at_critical = current > cfg['critical']
            else:
                is_improving = change_pct > 5
                is_degrading = change_pct < -5
                at_threshold = current < cfg['threshold']
                at_critical = current < cfg['critical']

            trend = 'improving' if is_improving else 'degrading' if is_degrading else 'stable'

            tower_trends.append({
                'metric': metric,
                'current': round(current, 2),
                'recent_avg': round(recent_avg, 2),
                'older_avg': round(older_avg, 2),
                'change_pct': round(change_pct, 1),
                'trend': trend
            })

            if at_critical:
                risk_factors.append({'metric': metric, 'value': current, 'level': 'critical'})
            elif at_threshold:
                risk_factors.append({'metric': metric, 'value': current, 'level': 'warning'})

        # Classify tower
        degrading_count = sum(1 for t in tower_trends if t['trend'] == 'degrading')
        improving_count = sum(1 for t in tower_trends if t['trend'] == 'improving')

        tower_summary = {
            'tower_id': tower_id,
            'tower_name': tower_info.get('site_id', tower_id),
            'city': tower_info.get('city', 'Unknown'),
            'region': tower_info.get('region', 'Unknown'),
            'trends': tower_trends,
            'degrading_metrics': degrading_count,
            'improving_metrics': improving_count,
            'risk_factors': risk_factors
        }

        if risk_factors:
            at_risk.append(tower_summary)
        if degrading_count > improving_count:
            degrading.append(tower_summary)
        elif improving_count > degrading_count:
            improving.append(tower_summary)
        else:
            stable.append(tower_summary)

    # Sort by severity
    degrading.sort(key=lambda x: x['degrading_metrics'], reverse=True)
    at_risk.sort(key=lambda x: len([r for r in x['risk_factors'] if r['level'] == 'critical']), reverse=True)

    summary = {
        'total_towers_analyzed': len(tower_kpis),
        'degrading_towers': len(degrading),
        'improving_towers': len(improving),
        'stable_towers': len(stable),
        'at_risk_towers': len(at_risk),
        'timestamp': datetime.now().isoformat()
    }

    result = {
        'status': 'success',
        'summary': summary
    }

    if analysis_type in ['all', 'degradation']:
        result['degrading'] = degrading[:20]
    if analysis_type in ['all', 'improvement']:
        result['improving'] = improving[:20]
    if analysis_type in ['all', 'stability']:
        result['stable'] = stable[:20]
    if analysis_type == 'all':
        result['at_risk'] = at_risk[:20]

    sid = extract_session_id(args.kpis_data, args.towers_data)
    if sid:
        store_in_session(api_base, sid, "trend_analysis", result)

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
