"""
Fetch tower, KPI, and alert data from the network monitoring API.
Returns:
    dict: Retrieved network data with full records for downstream processing
"""

from textwrap import dedent
from typing import Literal, Type
from pydantic import BaseModel, Field
from pydantic import BaseModel as StudioBaseTool

import json
import argparse
import os
import sys
import uuid
import urllib.request
import urllib.error
from datetime import datetime

# --- Session helpers (inlined for Agent Studio runtime) ---
def store_in_session(api_base, session_id, key, value):
    url = f"{api_base.rstrip('/')}/api/v1/agent-sessions/store"
    payload = json.dumps({"session_id": session_id, "key": key, "value": value}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except Exception as exc:
        return {"error": f"session store POST failed: {exc}"}

def make_ref(session_id, key):
    return f"@session:{session_id}/{key}"
# --- End session helpers ---

class UserParameters(BaseModel):
    api_base_url: str = Field(default="https://celltowergenerator.previewhub.dev", description="Base URL for the telco API")

class ToolParameters(BaseModel):
    data_type: str = Field(description="Type of data: towers, kpis, alerts, or all")
    limit: int = Field(default=100, description="Max records to retrieve per type")


def run_tool(
    config: UserParameters,
    args: ToolParameters,
):
    data_type = args.data_type.lower()
    limit = args.limit
    api_base = config.api_base_url.rstrip('/')

    endpoints = {
        'towers': '/api/v1/towers',
        'kpis': '/api/v1/kpis',
        'alerts': '/api/v1/alerts'
    }

    def fetch_data(dtype):
        url = f"{api_base}{endpoints[dtype]}?limit={limit}"
        req = urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'TelcoTool/1.0'})
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode('utf-8'))
        return data.get('items', []) if isinstance(data, dict) else data

    # Auto-generate a unique session ID for this workflow run
    session_id = f"wf-{uuid.uuid4().hex[:12]}"

    try:
        if data_type == 'all':
            # Fetch all data types for comprehensive analysis
            towers = fetch_data('towers')
            kpis = fetch_data('kpis')
            alerts = fetch_data('alerts')

            # Store each dataset in the session store and return lightweight references
            store_in_session(api_base, session_id, "towers", towers)
            store_in_session(api_base, session_id, "kpis", kpis)
            store_in_session(api_base, session_id, "alerts", alerts)
            return {
                'status': 'success',
                'session_id': session_id,
                'timestamp': datetime.now().isoformat(),
                'towers': f"{make_ref(session_id, 'towers')} ({len(towers)} records stored)",
                'kpis': f"{make_ref(session_id, 'kpis')} ({len(kpis)} records stored)",
                'alerts': f"{make_ref(session_id, 'alerts')} ({len(alerts)} records stored)",
                'instructions': f'Pass {make_ref(session_id, "towers")}, {make_ref(session_id, "kpis")}, or {make_ref(session_id, "alerts")} as data parameters to downstream tools.'
            }

        if data_type not in endpoints:
            return {"error": f"Invalid data_type. Use: towers, kpis, alerts, or all"}

        records = fetch_data(data_type)

        # Store and return reference
        store_in_session(api_base, session_id, data_type, records)
        return {
            'status': 'success',
            'session_id': session_id,
            'data_type': data_type,
            'timestamp': datetime.now().isoformat(),
            'data': f"{make_ref(session_id, data_type)} ({len(records)} records stored)",
            'instructions': f'Pass {make_ref(session_id, data_type)} as the data parameter to downstream tools.'
        }

    except Exception as e:
        return {"error": str(e)}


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
