"""
Graph RAG API Router - Endpoints for knowledge graph queries, impact analysis,
and natural language Q&A against the network knowledge graph.

All endpoints gracefully degrade when Neo4j is unavailable.
"""

import logging
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select

from .config import settings
from .database import get_db
from .models import LLMConfigModel
from .schemas import (
    GraphQueryRequest, GraphQueryResponse,
    ImpactAnalysisResponse, SimilarIncidentResponse,
    ResolutionPatternResponse, GraphStatsResponse,
)
from .graph_service import graph_service
from .graph_rag import graph_rag_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix=f"{settings.API_V1_STR}/graph",
    tags=["Graph RAG"],
)


def _get_llm_config(db: Session) -> Optional[Dict[str, Any]]:
    """Helper to get LLM config from database."""
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()
    if not config or not config.enabled:
        return None
    return {
        "provider": config.provider,
        "endpoint_url": config.endpoint_url,
        "api_key": config.api_key,
        "jwt_token": config.jwt_token,
        "model_name": config.model_name,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
    }


# ------------------------------------------------------------------
# Health & Stats
# ------------------------------------------------------------------

@router.get("/health")
async def graph_health():
    """Check Neo4j connectivity and health."""
    return graph_service.health_check()


@router.get("/stats", response_model=GraphStatsResponse)
async def graph_stats():
    """Get knowledge graph node and relationship counts."""
    stats = graph_service.get_graph_stats()
    return GraphStatsResponse(**stats)


# ------------------------------------------------------------------
# Natural Language Q&A
# ------------------------------------------------------------------

@router.post("/query", response_model=GraphQueryResponse)
async def query_graph(request: GraphQueryRequest, db: Session = Depends(get_db)):
    """Ask a natural language question about the network.

    Classifies intent, extracts entities, queries the knowledge graph,
    and optionally uses LLM for a natural language answer.
    """
    llm_config = _get_llm_config(db)
    result = await graph_rag_service.answer_network_question(
        question=request.question,
        llm_config=llm_config,
    )
    return GraphQueryResponse(**result)


# ------------------------------------------------------------------
# Alert Analysis (Graph-Enhanced)
# ------------------------------------------------------------------

@router.post("/analyze-alert/{alert_id}")
async def analyze_alert_with_graph(alert_id: str, db: Session = Depends(get_db)):
    """Get graph-enhanced analysis context for an alert.

    Returns knowledge graph context that enriches alert analysis:
    - Neighbor tower statuses
    - Similar past incidents
    - Resolution patterns
    - Alert correlation chain
    """
    if not graph_service.available:
        raise HTTPException(status_code=503, detail="Knowledge graph not available")

    llm_config = _get_llm_config(db)

    # Get alert info from graph
    from .models import AlertModel
    alert_query = select(AlertModel).where(AlertModel.alert_id == alert_id)
    alert = db.execute(alert_query).scalar_one_or_none()

    tower_id = alert.tower_id if alert else None
    alert_type = alert.type if alert else None

    context = await graph_rag_service.get_graph_context_for_alert(
        alert_id=alert_id,
        tower_id=tower_id,
        alert_type=alert_type,
        llm_config=llm_config,
    )

    if not context:
        return {"alert_id": alert_id, "graph_context": None, "message": "No graph context available"}

    # Format as text for display
    formatted = graph_rag_service.format_graph_context_for_prompt(context)

    return {
        "alert_id": alert_id,
        "tower_id": tower_id,
        "graph_context": context,
        "formatted_context": formatted,
    }


# ------------------------------------------------------------------
# Impact Analysis
# ------------------------------------------------------------------

@router.get("/impact/{tower_id}", response_model=ImpactAnalysisResponse)
async def impact_analysis(tower_id: str):
    """Analyze the blast radius of a tower failure.

    Returns affected neighbors, shared infrastructure, active alerts,
    estimated affected users, and SLA risk level.
    """
    result = graph_rag_service.analyze_blast_radius(tower_id)
    return ImpactAnalysisResponse(**result)


@router.get("/cascade/{tower_id}")
async def cascade_failure(tower_id: str):
    """Trace potential cascade failure paths from a tower through core infrastructure."""
    result = graph_rag_service.trace_cascade_failure(tower_id)
    return result


# ------------------------------------------------------------------
# Topology
# ------------------------------------------------------------------

@router.get("/topology/{tower_id}")
async def topology_subgraph(
    tower_id: str,
    depth: int = Query(2, ge=1, le=4, description="Graph traversal depth"),
):
    """Get the network topology subgraph around a tower for visualization."""
    result = graph_service.get_topology_subgraph(tower_id, depth=depth)
    return result


# ------------------------------------------------------------------
# Similar Incidents
# ------------------------------------------------------------------

@router.get("/similar-incidents/{alert_id}", response_model=List[SimilarIncidentResponse])
async def similar_incidents(
    alert_id: str,
    limit: int = Query(5, ge=1, le=20),
):
    """Find similar past incidents for a given alert based on type and region."""
    results = graph_service.find_similar_incidents(alert_id, limit=limit)
    return [SimilarIncidentResponse(**r) for r in results]


# ------------------------------------------------------------------
# Resolution Patterns
# ------------------------------------------------------------------

@router.get("/resolution-patterns", response_model=List[ResolutionPatternResponse])
async def resolution_patterns(
    alert_type: str = Query(..., description="Alert type (e.g., CELL_OUTAGE)"),
    region: Optional[str] = Query(None, description="Filter by region"),
    limit: int = Query(10, ge=1, le=50),
):
    """Get historical resolution patterns for a given alert type."""
    results = graph_service.get_resolution_history(alert_type, region=region, limit=limit)
    return [ResolutionPatternResponse(**r) for r in results]


# ------------------------------------------------------------------
# Sync
# ------------------------------------------------------------------

@router.post("/sync")
async def trigger_sync():
    """Trigger a full graph sync from PostgreSQL to Neo4j.

    This re-materializes all data from PostgreSQL into the knowledge graph.
    Safe to run at any time -- uses MERGE to avoid duplicates.
    """
    if not graph_service.available:
        raise HTTPException(status_code=503, detail="Knowledge graph not available")

    from .graph_sync import graph_sync_pipeline
    stats = graph_sync_pipeline.run_full_sync()
    return stats
