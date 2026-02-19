"""
Correlate alerts across towers to identify patterns and root causes.
Groups related alerts and detects cascading failures.
Returns:
    dict: Correlated alert groups with root cause analysis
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
    alerts_data: str = Field(description="JSON string or @session:ID/KEY reference of alert data from Network Data Tool")
    towers_data: str = Field(default="[]", description="JSON string or @session:ID/KEY reference of tower data for location correlation")
    kpis_data: str = Field(default="[]", description="JSON string or @session:ID/KEY reference of KPI data for context (optional)")
    correlation_type: str = Field(default="all", description="Type: geographic, temporal, type_based, or all")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
    correlation_type = args.correlation_type.lower()
    api_base = config.api_base_url.rstrip('/')

    # Parse input data — supports both @session:ID/KEY references and raw JSON
    try:
        alerts = resolve_data(api_base, args.alerts_data)
        towers_list = resolve_data(api_base, args.towers_data)
        kpis = resolve_data(api_base, args.kpis_data)
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON input: {str(e)}"}

    # Handle nested structures
    if isinstance(alerts, dict):
        alerts = alerts.get('data', alerts.get('alerts', {}).get('data', []))
    if isinstance(towers_list, dict):
        towers_list = towers_list.get('data', towers_list.get('towers', {}).get('data', []))
    if isinstance(kpis, dict):
        kpis = kpis.get('data', kpis.get('kpis', {}).get('data', []))

    if not alerts:
        return {"error": "No alert data provided"}

    # Build tower lookup
    towers = {t.get('tower_id'): t for t in towers_list}

    # Enrich alerts with tower info
    for alert in alerts:
        tower_id = alert.get('tower_id')
        if tower_id and tower_id in towers:
            tower = towers[tower_id]
            alert['city'] = tower.get('city', 'Unknown')
            alert['region'] = tower.get('region', 'Unknown')
            alert['lat'] = tower.get('latitude')
            alert['lon'] = tower.get('longitude')

    correlations = {}

    # Geographic correlation - alerts in same city/region
    if correlation_type in ['all', 'geographic']:
        geo_groups = defaultdict(list)
        for alert in alerts:
            key = f"{alert.get('city', 'Unknown')}, {alert.get('region', 'Unknown')}"
            geo_groups[key].append(alert)

        geo_correlations = []
        for location, location_alerts in geo_groups.items():
            if len(location_alerts) > 1:
                alert_types = defaultdict(int)
                severities = defaultdict(int)
                for a in location_alerts:
                    alert_types[a.get('alert_type', 'Unknown')] += 1
                    severities[a.get('severity', 'Unknown')] += 1

                geo_correlations.append({
                    'location': location,
                    'alert_count': len(location_alerts),
                    'alert_types': dict(alert_types),
                    'severities': dict(severities),
                    'possible_cause': infer_geographic_cause(location_alerts),
                    'affected_towers': list(set(a.get('tower_id') for a in location_alerts))
                })

        geo_correlations.sort(key=lambda x: x['alert_count'], reverse=True)
        correlations['geographic'] = geo_correlations[:15]

    # Type-based correlation - same alert type across network
    if correlation_type in ['all', 'type_based']:
        type_groups = defaultdict(list)
        for alert in alerts:
            type_groups[alert.get('alert_type', 'Unknown')].append(alert)

        type_correlations = []
        for alert_type, type_alerts in type_groups.items():
            if len(type_alerts) > 1:
                regions_affected = list(set(a.get('region', 'Unknown') for a in type_alerts))
                cities_affected = list(set(a.get('city', 'Unknown') for a in type_alerts))

                type_correlations.append({
                    'alert_type': alert_type,
                    'occurrence_count': len(type_alerts),
                    'regions_affected': regions_affected,
                    'cities_affected': cities_affected[:10],
                    'spread': 'widespread' if len(regions_affected) > 2 else 'localized',
                    'possible_cause': infer_type_cause(alert_type, len(type_alerts), len(regions_affected))
                })

        type_correlations.sort(key=lambda x: x['occurrence_count'], reverse=True)
        correlations['type_based'] = type_correlations[:10]

    # Severity correlation - group by severity for prioritization
    if correlation_type in ['all', 'temporal']:
        severity_groups = defaultdict(list)
        for alert in alerts:
            severity_groups[alert.get('severity', 'Unknown')].append(alert)

        severity_analysis = []
        for severity, sev_alerts in severity_groups.items():
            types = defaultdict(int)
            for a in sev_alerts:
                types[a.get('alert_type', 'Unknown')] += 1

            severity_analysis.append({
                'severity': severity,
                'count': len(sev_alerts),
                'alert_types': dict(types),
                'towers_affected': len(set(a.get('tower_id') for a in sev_alerts))
            })

        severity_analysis.sort(key=lambda x: {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3}.get(x['severity'], 4))
        correlations['by_severity'] = severity_analysis

    # Root cause analysis
    root_causes = analyze_root_causes(alerts, correlations)

    summary = {
        'total_alerts': len(alerts),
        'unique_towers': len(set(a.get('tower_id') for a in alerts)),
        'unique_regions': len(set(a.get('region', 'Unknown') for a in alerts)),
        'alert_types': len(set(a.get('alert_type', 'Unknown') for a in alerts)),
        'identified_patterns': len(root_causes),
        'timestamp': datetime.now().isoformat()
    }

    result = {
        'status': 'success',
        'summary': summary,
        'correlations': correlations,
        'root_cause_analysis': root_causes
    }

    sid = extract_session_id(args.alerts_data, args.towers_data, args.kpis_data)
    if sid:
        store_in_session(api_base, sid, "alert_correlation", result)

    return result


def infer_geographic_cause(alerts):
    """Infer possible cause based on geographic clustering"""
    types = [a.get('alert_type', '') for a in alerts]
    if 'POWER_FAILURE' in types or 'EQUIPMENT_FAILURE' in types:
        return "Possible regional power or infrastructure issue"
    if 'HIGH_CALL_DROP' in types and 'CELL_OUTAGE' in types:
        return "Possible cascading failure from cell outage"
    if len(set(types)) == 1:
        return f"Systematic {types[0]} issue in the area"
    return "Multiple correlated issues - investigate regional infrastructure"


def infer_type_cause(alert_type, count, region_count):
    """Infer cause based on alert type spread"""
    if region_count > 3:
        return f"Network-wide {alert_type} issue - check central systems"
    if count > 10:
        return f"High volume of {alert_type} - possible systematic problem"
    return f"Localized {alert_type} pattern"


def analyze_root_causes(alerts, correlations):
    """Analyze patterns to suggest root causes"""
    root_causes = []

    # Check for cascading failures
    geo_corr = correlations.get('geographic', [])
    for gc in geo_corr:
        if gc['alert_count'] > 5:
            root_causes.append({
                'pattern': 'Geographic Cluster',
                'location': gc['location'],
                'severity': 'high' if gc['alert_count'] > 10 else 'medium',
                'hypothesis': gc['possible_cause'],
                'recommended_action': 'Investigate regional infrastructure'
            })

    # Check for type-based patterns
    type_corr = correlations.get('type_based', [])
    for tc in type_corr:
        if tc['spread'] == 'widespread':
            root_causes.append({
                'pattern': 'Widespread Alert Type',
                'alert_type': tc['alert_type'],
                'severity': 'high',
                'hypothesis': tc['possible_cause'],
                'recommended_action': 'Check network-wide systems and configurations'
            })

    return root_causes[:10]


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
