"""
Shared helpers for storing / retrieving data via the backend session store.

Usage in any tool:
    from session_helpers import resolve_data, store_in_session

Uses only stdlib (urllib + json) — no extra dependencies required.

Reference format: @session:SESSION_ID/KEY
    e.g. @session:wf-abc123/towers
"""

import json
import urllib.request
import urllib.error


def store_in_session(api_base: str, session_id: str, key: str, value) -> dict:
    """POST a value to the session store. Returns the API response dict."""
    url = f"{api_base.rstrip('/')}/api/v1/agent-sessions/store"
    payload = json.dumps({"session_id": session_id, "key": key, "value": value}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except Exception as exc:
        return {"error": f"session store POST failed: {exc}"}


def retrieve_from_session(api_base: str, session_id: str, key: str):
    """GET a value from the session store. Returns the raw value (any JSON type)."""
    url = f"{api_base.rstrip('/')}/api/v1/agent-sessions/retrieve/{session_id}/{key}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
            return body.get("value", body)
    except Exception as exc:
        return {"error": f"session store GET failed: {exc}"}


def resolve_data(api_base: str, raw_str: str):
    """
    Smart resolver — handles both @session:ID/KEY references and raw JSON strings.

    * If raw_str matches ``@session:SESSION_ID/KEY``, fetch from the session store.
    * Otherwise, attempt ``json.loads(raw_str)`` (backward compatible).
    """
    if isinstance(raw_str, str):
        stripped = raw_str.strip()
        if stripped.startswith("@session:"):
            ref = stripped.split("@session:", 1)[1]
            # Format: SESSION_ID/KEY
            if "/" in ref:
                session_id, key = ref.split("/", 1)
                return retrieve_from_session(api_base, session_id, key)

    # Backward compatible: parse as raw JSON
    if isinstance(raw_str, str):
        return json.loads(raw_str)
    return raw_str


def make_ref(session_id: str, key: str) -> str:
    """Build a @session:ID/KEY reference string."""
    return f"@session:{session_id}/{key}"


def extract_session_id(*raw_strs: str) -> str:
    """Extract session_id from the first @session:ID/KEY reference found, or return ''."""
    for s in raw_strs:
        if isinstance(s, str) and s.strip().startswith("@session:"):
            ref = s.strip().split("@session:", 1)[1]
            if "/" in ref:
                return ref.split("/", 1)[0]
    return ""
