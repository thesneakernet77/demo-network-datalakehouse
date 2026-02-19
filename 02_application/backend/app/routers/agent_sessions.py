"""
In-memory key-value session store for AgentStudio inter-agent data passing.

Tools POST their output here; downstream tools GET by session_id + key.
Only tiny @session:key references flow through the LLM delegation mechanism.
"""

import threading
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/agent-sessions", tags=["Agent Sessions"])

# ---------------------------------------------------------------------------
# In-memory store: { session_id: { key: { "value": ..., "ts": float } } }
# ---------------------------------------------------------------------------
_session_store: Dict[str, Dict[str, dict]] = {}
_lock = threading.Lock()

_DEFAULT_TTL = 3600  # 1 hour


# ---------------------------------------------------------------------------
# Pydantic models (self-contained — not in schemas.py)
# ---------------------------------------------------------------------------
class StoreRequest(BaseModel):
    session_id: str = Field(..., description="Workflow session identifier")
    key: str = Field(..., description="Data key (e.g. 'towers', 'kpis', 'risk_analysis')")
    value: Any = Field(..., description="Arbitrary JSON-serialisable payload")
    ttl: Optional[int] = Field(None, description="TTL in seconds (default 3600)")


class StoreResponse(BaseModel):
    status: str = "stored"
    session_id: str
    key: str
    size_bytes: int


class RetrieveResponse(BaseModel):
    session_id: str
    key: str
    value: Any


class KeysResponse(BaseModel):
    session_id: str
    keys: List[str]


class DeleteResponse(BaseModel):
    status: str = "deleted"
    session_id: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _is_expired(entry: dict) -> bool:
    ttl = entry.get("ttl", _DEFAULT_TTL)
    return (time.time() - entry["ts"]) > ttl


def _prune_session(session_id: str) -> None:
    """Remove expired keys from a session (caller holds _lock)."""
    bucket = _session_store.get(session_id)
    if bucket is None:
        return
    expired = [k for k, v in bucket.items() if _is_expired(v)]
    for k in expired:
        del bucket[k]
    if not bucket:
        del _session_store[session_id]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@router.post("/store", response_model=StoreResponse)
def store_data(req: StoreRequest):
    """Store a value under session_id / key."""
    import json as _json

    with _lock:
        bucket = _session_store.setdefault(req.session_id, {})
        bucket[req.key] = {
            "value": req.value,
            "ts": time.time(),
            "ttl": req.ttl or _DEFAULT_TTL,
        }

    size = len(_json.dumps(req.value).encode())
    return StoreResponse(session_id=req.session_id, key=req.key, size_bytes=size)


@router.get("/retrieve/{session_id}/{key}", response_model=RetrieveResponse)
def retrieve_data(session_id: str, key: str):
    """Retrieve a value by session_id and key."""
    with _lock:
        _prune_session(session_id)
        bucket = _session_store.get(session_id)
        if bucket is None or key not in bucket:
            raise HTTPException(status_code=404, detail=f"Key '{key}' not found in session '{session_id}'")
        entry = bucket[key]

    return RetrieveResponse(session_id=session_id, key=key, value=entry["value"])


@router.get("/keys/{session_id}", response_model=KeysResponse)
def list_keys(session_id: str):
    """List all non-expired keys in a session."""
    with _lock:
        _prune_session(session_id)
        bucket = _session_store.get(session_id, {})
        keys = list(bucket.keys())

    return KeysResponse(session_id=session_id, keys=keys)


@router.delete("/{session_id}", response_model=DeleteResponse)
def delete_session(session_id: str):
    """Delete an entire session."""
    with _lock:
        _session_store.pop(session_id, None)

    return DeleteResponse(session_id=session_id)
