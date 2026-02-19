"""
Detect anomalies and outliers in network KPI data.
Uses statistical methods to identify unusual patterns.
Returns:
    dict: Detected anomalies with severity and details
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
    sensitivity: str = Field(default="medium", description="Detection sensitivity: low, medium, or high")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
    sensitivity = args.sensitivity.lower()
    api_base = config.api_base_url.rstrip('/')

    # Threshold multipliers based on sensitivity
    thresholds = {
        'low': 3.0,      # Only flag extreme outliers
        'medium': 2.0,   # Flag significant deviations
        'high': 1.5      # Flag any notable deviation
    }
    threshold_mult = thresholds.get(sensitivity, 2.0)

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

    # Metrics to analyze
    metrics = ['call_drop_rate', 'call_setup_success_rate', 'avg_latency',
               'cpu_utilization', 'memory_utilization', 'throughput_mbps']

    # Calculate baseline statistics
    baselines = {}
    for metric in metrics:
        values = [k.get(metric) for k in kpis if k.get(metric) is not None]
        if values:
            avg = sum(values) / len(values)
            variance = sum((x - avg) ** 2 for x in values) / len(values)
            std_dev = variance ** 0.5
            baselines[metric] = {'avg': avg, 'std_dev': std_dev, 'min': min(values), 'max': max(values)}

    # Detect anomalies
    anomalies = []
    for kpi in kpis:
        tower_id = kpi.get('tower_id')
        tower_info = towers.get(tower_id, {})

        tower_anomalies = []
        for metric in metrics:
            value = kpi.get(metric)
            if value is None or metric not in baselines:
                continue

            baseline = baselines[metric]
            if baseline['std_dev'] == 0:
                continue

            z_score = abs(value - baseline['avg']) / baseline['std_dev']

            if z_score > threshold_mult:
                direction = 'high' if value > baseline['avg'] else 'low'
                severity = 'critical' if z_score > threshold_mult * 1.5 else 'warning'

                tower_anomalies.append({
                    'metric': metric,
                    'value': round(value, 2),
                    'baseline_avg': round(baseline['avg'], 2),
                    'deviation': round(z_score, 2),
                    'direction': direction,
                    'severity': severity
                })

        if tower_anomalies:
            anomalies.append({
                'tower_id': tower_id,
                'tower_name': tower_info.get('site_id', tower_id),
                'city': tower_info.get('city', 'Unknown'),
                'region': tower_info.get('region', 'Unknown'),
                'anomaly_count': len(tower_anomalies),
                'max_severity': 'critical' if any(a['severity'] == 'critical' for a in tower_anomalies) else 'warning',
                'anomalies': tower_anomalies
            })

    # Sort by anomaly count and severity
    anomalies.sort(key=lambda x: (x['max_severity'] == 'critical', x['anomaly_count']), reverse=True)

    summary = {
        'total_kpis_analyzed': len(kpis),
        'towers_with_anomalies': len(anomalies),
        'critical_anomalies': len([a for a in anomalies if a['max_severity'] == 'critical']),
        'warning_anomalies': len([a for a in anomalies if a['max_severity'] == 'warning']),
        'sensitivity': sensitivity,
        'timestamp': datetime.now().isoformat()
    }

    result = {
        'status': 'success',
        'summary': summary,
        'baselines': baselines,
        'anomalies': anomalies[:50],  # Top 50 anomalous towers
        'all_anomalies': anomalies
    }

    sid = extract_session_id(args.kpis_data, args.towers_data)
    if sid:
        store_in_session(api_base, sid, "anomaly_detection", result)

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
