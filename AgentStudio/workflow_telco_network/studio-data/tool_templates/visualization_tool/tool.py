"""
Generate text tables and markdown reports from network analysis data.
Returns:
    dict: Markdown formatted tables with analysis results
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
    report_type: str = Field(description="Type: risk_report, geographic_report, or summary_report")
    analysis_data: str = Field(description="JSON string or @session:ID/KEY reference of analysis data from Risk or Geographic Tool")
    top_n: int = Field(default=10, description="Number of items to include in tables")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
    report_type = args.report_type.lower()
    top_n = args.top_n
    api_base = config.api_base_url.rstrip('/')

    # Parse input data — supports both @session:ID/KEY references and raw JSON
    try:
        data = resolve_data(api_base, args.analysis_data)
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON input: {str(e)}"}

    if report_type == 'risk_report':
        return generate_risk_report(data, top_n)
    elif report_type == 'geographic_report':
        return generate_geo_report(data, top_n)
    elif report_type == 'summary_report':
        return generate_summary_report(data)
    else:
        return {"error": "Use risk_report, geographic_report, or summary_report"}


def generate_risk_report(data, top_n):
    summary = data.get('summary', {})
    towers = data.get('top_risk_towers', data.get('all_risk_data', []))[:top_n]

    lines = [
        "# Tower Risk Analysis Report",
        f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*",
        "",
        "## Summary",
        f"- **Total Analyzed:** {summary.get('total_analyzed', 'N/A')}",
        f"- **High Risk:** {summary.get('high_risk', 'N/A')}",
        f"- **Medium Risk:** {summary.get('medium_risk', 'N/A')}",
        f"- **Low Risk:** {summary.get('low_risk', 'N/A')}",
        "",
        "## Top Risk Towers",
        "",
        "| Rank | Tower ID | City | Region | Risk Score | Probability |",
        "|------|----------|------|--------|------------|-------------|"
    ]

    for i, t in enumerate(towers, 1):
        lines.append(f"| {i} | {t.get('tower_id', 'N/A')} | {t.get('city', 'N/A')} | {t.get('region', 'N/A')} | {t.get('risk_score', 'N/A')} | {t.get('probability', 'N/A')} |")

    markdown = "\n".join(lines)
    return {
        'status': 'success',
        'report_type': 'risk_report',
        'markdown': markdown,
        'summary': summary
    }


def generate_geo_report(data, top_n):
    summary = data.get('summary', {})
    worst = data.get('worst_performers', data.get('all_locations', []))[:top_n]

    lines = [
        "# Geographic Performance Report",
        f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*",
        "",
        "## Summary",
        f"- **Analysis Level:** {summary.get('analysis_level', 'N/A')}",
        f"- **Total Locations:** {summary.get('total_locations', 'N/A')}",
        f"- **Critical:** {summary.get('critical', 'N/A')}",
        f"- **Poor:** {summary.get('poor', 'N/A')}",
        f"- **Acceptable:** {summary.get('acceptable', 'N/A')}",
        "",
        "## Worst Performing Locations",
        "",
        "| Rank | Location | Towers | Score | CDR | Latency | Status |",
        "|------|----------|--------|-------|-----|---------|--------|"
    ]

    for i, loc in enumerate(worst, 1):
        lines.append(f"| {i} | {loc.get('location', 'N/A')} | {loc.get('tower_count', 'N/A')} | {loc.get('performance_score', 'N/A')} | {loc.get('avg_call_drop_rate', 'N/A')}% | {loc.get('avg_latency', 'N/A')}ms | {loc.get('status', 'N/A')} |")

    markdown = "\n".join(lines)
    return {
        'status': 'success',
        'report_type': 'geographic_report',
        'markdown': markdown,
        'summary': summary
    }


def generate_summary_report(data):
    """Generate a combined summary from any analysis data"""
    lines = [
        "# Network Analysis Summary",
        f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*",
        ""
    ]

    summary = data.get('summary', {})
    for key, value in summary.items():
        lines.append(f"- **{key.replace('_', ' ').title()}:** {value}")

    markdown = "\n".join(lines)
    return {
        'status': 'success',
        'report_type': 'summary_report',
        'markdown': markdown,
        'data': data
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
