"""
Generate actionable recommendations based on analysis results.
Suggests remediation actions prioritized by impact and urgency.
Returns:
    dict: Prioritized recommendations with action plans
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
    analysis_data: str = Field(description="JSON string or @session:ID/KEY reference from Risk, Anomaly, Trend, or Correlator tools")
    analysis_type: str = Field(description="Source type: risk, anomaly, trend, correlation, or combined")
    priority_filter: str = Field(default="all", description="Filter: critical, high, medium, or all")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
    analysis_type = args.analysis_type.lower()
    priority_filter = args.priority_filter.lower()
    api_base = config.api_base_url.rstrip('/')

    # Parse input data — supports both @session:ID/KEY references and raw JSON
    try:
        data = resolve_data(api_base, args.analysis_data)
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON input: {str(e)}"}

    recommendations = []

    if analysis_type == 'risk':
        recommendations = generate_risk_recommendations(data)
    elif analysis_type == 'anomaly':
        recommendations = generate_anomaly_recommendations(data)
    elif analysis_type == 'trend':
        recommendations = generate_trend_recommendations(data)
    elif analysis_type == 'correlation':
        recommendations = generate_correlation_recommendations(data)
    elif analysis_type == 'combined':
        # Handle combined analysis from multiple sources
        if 'risk' in data:
            recommendations.extend(generate_risk_recommendations(data['risk']))
        if 'anomaly' in data:
            recommendations.extend(generate_anomaly_recommendations(data['anomaly']))
        if 'trend' in data:
            recommendations.extend(generate_trend_recommendations(data['trend']))
        if 'correlation' in data:
            recommendations.extend(generate_correlation_recommendations(data['correlation']))
    else:
        return {"error": "Use analysis_type: risk, anomaly, trend, correlation, or combined"}

    # Assign priority scores and sort
    for rec in recommendations:
        rec['priority_score'] = calculate_priority_score(rec)

    recommendations.sort(key=lambda x: x['priority_score'], reverse=True)

    # Filter by priority
    if priority_filter != 'all':
        priority_map = {'critical': 80, 'high': 60, 'medium': 40}
        threshold = priority_map.get(priority_filter, 0)
        recommendations = [r for r in recommendations if r['priority_score'] >= threshold]

    # Group by category
    immediate_actions = [r for r in recommendations if r['priority_score'] >= 80]
    short_term_actions = [r for r in recommendations if 60 <= r['priority_score'] < 80]
    planned_actions = [r for r in recommendations if r['priority_score'] < 60]

    summary = {
        'total_recommendations': len(recommendations),
        'immediate_actions': len(immediate_actions),
        'short_term_actions': len(short_term_actions),
        'planned_actions': len(planned_actions),
        'analysis_type': analysis_type,
        'timestamp': datetime.now().isoformat()
    }

    result = {
        'status': 'success',
        'summary': summary,
        'immediate_actions': immediate_actions[:10],
        'short_term_actions': short_term_actions[:10],
        'planned_actions': planned_actions[:10],
        'all_recommendations': recommendations
    }

    sid = extract_session_id(args.analysis_data)
    if sid:
        store_in_session(api_base, sid, "recommendations", result)

    return result


def generate_risk_recommendations(data):
    """Generate recommendations from risk analysis"""
    recommendations = []
    towers = data.get('top_risk_towers', data.get('all_risk_data', []))

    for tower in towers:
        if tower.get('probability') == 'HIGH' or tower.get('risk_score', 0) >= 70:
            recommendations.append({
                'target': tower.get('tower_id'),
                'location': f"{tower.get('city')}, {tower.get('region')}",
                'category': 'preventive_maintenance',
                'urgency': 'critical',
                'action': 'Schedule immediate maintenance inspection',
                'details': f"Risk score: {tower.get('risk_score')}. High failure probability detected.",
                'steps': [
                    'Dispatch field technician for inspection',
                    'Check hardware components',
                    'Review recent KPI trends',
                    'Prepare backup equipment if needed'
                ]
            })
        elif tower.get('probability') == 'MEDIUM' or tower.get('risk_score', 0) >= 40:
            recommendations.append({
                'target': tower.get('tower_id'),
                'location': f"{tower.get('city')}, {tower.get('region')}",
                'category': 'monitoring',
                'urgency': 'high',
                'action': 'Increase monitoring frequency',
                'details': f"Risk score: {tower.get('risk_score')}. Elevated risk detected.",
                'steps': [
                    'Enable enhanced monitoring alerts',
                    'Schedule preventive check within 48 hours',
                    'Review maintenance history'
                ]
            })

    return recommendations


def generate_anomaly_recommendations(data):
    """Generate recommendations from anomaly detection"""
    recommendations = []
    anomalies = data.get('anomalies', data.get('all_anomalies', []))

    for tower in anomalies:
        if tower.get('max_severity') == 'critical':
            anomaly_details = tower.get('anomalies', [])
            metrics = [a['metric'] for a in anomaly_details]

            recommendations.append({
                'target': tower.get('tower_id'),
                'location': f"{tower.get('city')}, {tower.get('region')}",
                'category': 'anomaly_investigation',
                'urgency': 'critical',
                'action': 'Investigate critical anomalies immediately',
                'details': f"Critical deviations in: {', '.join(metrics)}",
                'steps': [
                    'Review anomaly metrics in detail',
                    'Check for recent configuration changes',
                    'Compare with neighboring towers',
                    'Escalate if hardware failure suspected'
                ]
            })
        elif tower.get('anomaly_count', 0) > 2:
            recommendations.append({
                'target': tower.get('tower_id'),
                'location': f"{tower.get('city')}, {tower.get('region')}",
                'category': 'anomaly_investigation',
                'urgency': 'high',
                'action': 'Review multiple anomalies',
                'details': f"{tower.get('anomaly_count')} anomalies detected",
                'steps': [
                    'Analyze metric correlations',
                    'Check for environmental factors',
                    'Review traffic patterns'
                ]
            })

    return recommendations


def generate_trend_recommendations(data):
    """Generate recommendations from trend analysis"""
    recommendations = []

    # Degrading towers
    for tower in data.get('degrading', []):
        if tower.get('degrading_metrics', 0) >= 3:
            recommendations.append({
                'target': tower.get('tower_id'),
                'location': f"{tower.get('city')}, {tower.get('region')}",
                'category': 'performance_degradation',
                'urgency': 'high',
                'action': 'Address multi-metric degradation',
                'details': f"{tower.get('degrading_metrics')} metrics showing degradation",
                'steps': [
                    'Identify root cause of degradation',
                    'Check equipment age and maintenance history',
                    'Consider capacity upgrade or replacement',
                    'Implement performance optimization'
                ]
            })

    # At-risk towers
    for tower in data.get('at_risk', []):
        critical_risks = [r for r in tower.get('risk_factors', []) if r.get('level') == 'critical']
        if critical_risks:
            recommendations.append({
                'target': tower.get('tower_id'),
                'location': f"{tower.get('city')}, {tower.get('region')}",
                'category': 'threshold_breach',
                'urgency': 'critical',
                'action': 'Address critical threshold breaches',
                'details': f"Critical levels in: {', '.join(r['metric'] for r in critical_risks)}",
                'steps': [
                    'Immediate intervention required',
                    'Activate backup systems if available',
                    'Prepare for potential failover',
                    'Notify stakeholders'
                ]
            })

    return recommendations


def generate_correlation_recommendations(data):
    """Generate recommendations from alert correlation"""
    recommendations = []

    # Root cause recommendations
    for cause in data.get('root_cause_analysis', []):
        recommendations.append({
            'target': cause.get('location', cause.get('alert_type', 'Network-wide')),
            'location': cause.get('location', 'Multiple locations'),
            'category': 'root_cause_resolution',
            'urgency': 'critical' if cause.get('severity') == 'high' else 'high',
            'action': cause.get('recommended_action', 'Investigate correlated alerts'),
            'details': cause.get('hypothesis', 'Pattern detected'),
            'steps': [
                f"Investigate {cause.get('pattern', 'alert pattern')}",
                'Check shared infrastructure components',
                'Review recent changes in affected area',
                'Coordinate response across affected sites'
            ]
        })

    # Geographic cluster recommendations
    for geo in data.get('correlations', {}).get('geographic', [])[:5]:
        if geo.get('alert_count', 0) > 3:
            recommendations.append({
                'target': geo.get('location'),
                'location': geo.get('location'),
                'category': 'geographic_cluster',
                'urgency': 'high',
                'action': 'Investigate regional alert cluster',
                'details': f"{geo.get('alert_count')} correlated alerts in area",
                'steps': [
                    'Check regional power supply',
                    'Review backhaul connectivity',
                    'Inspect shared infrastructure',
                    'Coordinate with local teams'
                ]
            })

    return recommendations


def calculate_priority_score(rec):
    """Calculate priority score (0-100) based on urgency and category"""
    urgency_scores = {'critical': 40, 'high': 25, 'medium': 15, 'low': 5}
    category_scores = {
        'threshold_breach': 30,
        'root_cause_resolution': 25,
        'anomaly_investigation': 20,
        'preventive_maintenance': 20,
        'performance_degradation': 15,
        'geographic_cluster': 15,
        'monitoring': 10
    }

    score = urgency_scores.get(rec.get('urgency', 'medium'), 15)
    score += category_scores.get(rec.get('category', ''), 10)

    # Bonus for critical urgency
    if rec.get('urgency') == 'critical':
        score += 20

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
