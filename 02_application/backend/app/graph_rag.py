"""
Graph RAG Pipeline - Retrieval-Augmented Generation using Neo4j knowledge graph.

Three core use cases:
1. Enhanced Alert Analysis  - adds graph context to LLM alert analysis
2. Network Impact Analysis  - blast radius and cascade failure analysis
3. Natural Language Q&A      - answer questions about the network using graph + vector search

All queries use parameterized Cypher templates (no raw LLM-generated Cypher)
to prevent injection and ensure predictable behavior.
"""

import re
import logging
from typing import Dict, Any, Optional, List

from .config import settings
from .graph_service import graph_service
from .embedding_service import embedding_service

logger = logging.getLogger(__name__)


class GraphRAGService:
    """Orchestrates Graph RAG retrieval for the three main use cases."""

    # ------------------------------------------------------------------
    # Use Case 1: Enhanced Alert Analysis
    # ------------------------------------------------------------------

    async def get_graph_context_for_alert(
        self, alert_id: str, tower_id: str = None, alert_type: str = None,
        llm_config: Dict[str, Any] = None,
    ) -> Optional[Dict[str, Any]]:
        """Build graph-enriched context for an alert analysis prompt.

        Returns structured data that can be injected into the LLM prompt:
        - Neighbor tower statuses (2-hop)
        - Similar past incidents with resolutions
        - Resolution patterns with effectiveness scores
        - Active alert correlation chain
        """
        if not graph_service.available:
            return None

        context = {}

        try:
            # 1. Tower neighborhood
            if tower_id:
                neighborhood = graph_service.get_tower_neighborhood(tower_id, hops=2)
                if neighborhood and not neighborhood.get("error"):
                    neighbors = neighborhood.get("neighbors", [])
                    degraded = [n for n in neighbors if n.get("status") in ("degraded", "outage")]
                    context["neighborhood"] = {
                        "total_neighbors": len(neighbors),
                        "degraded_neighbors": len(degraded),
                        "neighbor_statuses": neighbors[:10],  # Top 10
                    }

            # 2. Similar past incidents (via graph structure)
            similar = graph_service.find_similar_incidents(alert_id, limit=5)
            if similar:
                context["similar_incidents"] = similar

            # 3. Similar incidents via vector search
            if llm_config and alert_type:
                alert_text = f"Alert type: {alert_type} on tower {tower_id or 'unknown'}"
                embedding = await embedding_service.generate_embedding(alert_text, llm_config)
                if embedding:
                    vector_similar = graph_service.vector_search_alerts(embedding, top_k=5)
                    if vector_similar:
                        context["vector_similar_alerts"] = vector_similar

            # 4. Resolution patterns for this alert type
            if alert_type:
                patterns = graph_service.get_resolution_history(alert_type, limit=5)
                if patterns:
                    context["resolution_patterns"] = patterns

            # 5. Alert correlation chain
            if tower_id:
                chain = graph_service.get_alert_chain(tower_id)
                if chain:
                    context["alert_chain"] = chain

        except Exception as e:
            logger.error(f"Error building graph context for alert {alert_id}: {e}")
            context["error"] = str(e)

        return context if context else None

    def format_graph_context_for_prompt(self, graph_context: Dict[str, Any]) -> str:
        """Format graph context into a text block for the LLM prompt."""
        if not graph_context:
            return ""

        sections = []
        sections.append("KNOWLEDGE GRAPH CONTEXT:")

        # Neighborhood
        if "neighborhood" in graph_context:
            nb = graph_context["neighborhood"]
            sections.append(f"\nNeighbor Towers ({nb['total_neighbors']} total, {nb['degraded_neighbors']} degraded):")
            for n in nb.get("neighbor_statuses", [])[:5]:
                sections.append(
                    f"  - {n.get('tower_id', 'N/A')}: {n.get('status', 'unknown')} "
                    f"(SLA: {n.get('sla_tier', 'N/A')}, hop: {n.get('hop_distance', '?')})"
                )

        # Similar incidents
        if "similar_incidents" in graph_context:
            sections.append("\nSimilar Past Incidents:")
            for inc in graph_context["similar_incidents"][:5]:
                action = inc.get("resolution_action", "N/A")
                eff = inc.get("effectiveness")
                eff_str = f"{eff:.0f}%" if eff else "N/A"
                sections.append(
                    f"  - {inc.get('type', 'N/A')} ({inc.get('severity', 'N/A')}): "
                    f"resolved with {action} (effectiveness: {eff_str})"
                )
                if inc.get("root_cause"):
                    sections.append(f"    Root cause: {inc['root_cause']}")

        # Resolution patterns
        if "resolution_patterns" in graph_context:
            sections.append("\nHistorical Resolution Patterns:")
            for pat in graph_context["resolution_patterns"][:5]:
                avg_eff = pat.get("avg_effectiveness")
                eff_str = f"{avg_eff:.0f}%" if avg_eff else "N/A"
                sections.append(
                    f"  - {pat.get('action_type', 'N/A')}: used {pat.get('usage_count', 0)} times, "
                    f"avg effectiveness: {eff_str}"
                )

        # Alert chain
        if "alert_chain" in graph_context:
            chain = graph_context["alert_chain"]
            if chain:
                sections.append(f"\nActive Alert Chain ({len(chain)} alerts on this tower):")
                for a in chain[:5]:
                    correlated = a.get("correlated_alerts", [])
                    corr_str = f" (correlated with {len(correlated)} others)" if correlated else ""
                    sections.append(
                        f"  - {a.get('type', 'N/A')} ({a.get('severity', 'N/A')}){corr_str}"
                    )

        return "\n".join(sections) + "\n"

    # ------------------------------------------------------------------
    # Use Case 2: Network Impact Analysis
    # ------------------------------------------------------------------

    def analyze_blast_radius(self, tower_id: str) -> Dict[str, Any]:
        """Analyze the blast radius of a tower failure.

        Returns:
        - Direct neighbors (1-hop + 2-hop)
        - Shared core infrastructure
        - Active alerts on affected equipment
        - Estimated affected users and SLA risk level
        """
        if not graph_service.available:
            return {"tower_id": tower_id, "error": "Graph service unavailable"}

        return graph_service.get_tower_blast_radius(tower_id)

    def trace_cascade_failure(self, tower_id: str) -> Dict[str, Any]:
        """Trace cascade failure paths through core infrastructure."""
        if not graph_service.available:
            return {"tower_id": tower_id, "error": "Graph service unavailable"}

        return graph_service.get_cascade_failure_trace(tower_id)

    # ------------------------------------------------------------------
    # Use Case 3: Natural Language Q&A
    # ------------------------------------------------------------------

    # Intent classification patterns
    _INTENT_PATTERNS = {
        "topology": [
            r"neighbor", r"connected", r"adjacent", r"nearby", r"topology",
            r"coverage", r"infrastructure", r"data\s*center", r"core\s*network",
        ],
        "incident": [
            r"alert", r"incident", r"outage", r"failure", r"down", r"critical",
            r"warning", r"error", r"issue", r"problem",
        ],
        "performance": [
            r"kpi", r"latency", r"throughput", r"drop\s*rate", r"success\s*rate",
            r"performance", r"capacity", r"utilization",
        ],
        "impact": [
            r"impact", r"affect", r"blast\s*radius", r"cascade", r"risk",
            r"dependent", r"downstream",
        ],
        "resolution": [
            r"fix", r"resolve", r"solution", r"heal", r"remediat", r"action",
            r"pattern", r"effective", r"recommend",
        ],
    }

    def _classify_intent(self, question: str) -> str:
        """Classify the intent of a natural language question."""
        q_lower = question.lower()
        scores = {}
        for intent, patterns in self._INTENT_PATTERNS.items():
            scores[intent] = sum(1 for p in patterns if re.search(p, q_lower))
        if not any(scores.values()):
            return "topology"  # default
        return max(scores, key=scores.get)

    def _extract_entities(self, question: str) -> Dict[str, Any]:
        """Extract tower IDs, regions, alert types, and time ranges from a question."""
        entities = {}

        # Tower IDs (TWR-XX-XXXX pattern)
        tower_ids = re.findall(r'TWR-\d{2}-\d{4}', question, re.IGNORECASE)
        if tower_ids:
            entities["tower_ids"] = [t.upper() for t in tower_ids]

        # Region names
        common_regions = [
            "North America", "South America", "Europe", "Asia Pacific",
            "Middle East", "Africa", "APAC", "EMEA", "LATAM",
            "USA", "UK", "Germany", "Japan", "India", "Australia",
        ]
        for region in common_regions:
            if region.lower() in question.lower():
                entities.setdefault("regions", []).append(region)

        # Alert types
        alert_types = [
            "CELL_OUTAGE", "HIGH_LATENCY", "CALL_DROP", "THROUGHPUT_DEGRADATION",
            "HARDWARE_FAILURE", "INTERFERENCE", "CAPACITY_OVERFLOW",
            "BACKHAUL_FAILURE", "POWER_ISSUE", "TEMPERATURE_ALERT",
        ]
        for at in alert_types:
            if at.lower().replace("_", " ") in question.lower() or at.lower() in question.lower():
                entities.setdefault("alert_types", []).append(at)

        # Time references - combine days and hours into total hours
        total_hours = 0
        hours_match = re.search(r'(\d+)\s*hours?', question, re.IGNORECASE)
        if hours_match:
            total_hours += int(hours_match.group(1))
        days_match = re.search(r'(\d+)\s*days?', question, re.IGNORECASE)
        if days_match:
            total_hours += int(days_match.group(1)) * 24
        if total_hours > 0:
            entities["hours"] = total_hours

        return entities

    async def answer_network_question(
        self, question: str, llm_config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Answer a natural language question about the network.

        Steps:
        1. Classify intent
        2. Extract entities (tower IDs, regions, alert types)
        3. Route to parameterized Cypher templates
        4. Combine graph context + vector search results
        5. Call LLM for natural language answer
        """
        if not graph_service.available:
            return {
                "answer": "The knowledge graph is not currently available. Please try again later.",
                "intent": "unknown",
                "sources": [],
            }

        intent = self._classify_intent(question)
        entities = self._extract_entities(question)

        # Gather context from the graph
        graph_context = {}
        sources = []

        try:
            if intent == "topology":
                graph_context = await self._handle_topology_query(entities, sources)
            elif intent == "incident":
                graph_context = await self._handle_incident_query(entities, sources)
            elif intent == "performance":
                graph_context = await self._handle_performance_query(entities, sources)
            elif intent == "impact":
                graph_context = await self._handle_impact_query(entities, sources)
            elif intent == "resolution":
                graph_context = await self._handle_resolution_query(entities, sources)
        except Exception as e:
            logger.error(f"Error handling {intent} query: {e}")
            graph_context = {"error": str(e)}

        # Add vector search results
        if llm_config:
            embedding = await embedding_service.generate_embedding(question, llm_config)
            if embedding:
                vector_alerts = graph_service.vector_search_alerts(embedding, top_k=3)
                if vector_alerts:
                    graph_context["related_alerts_by_similarity"] = vector_alerts
                    sources.append("vector_search_alerts")

                vector_analyses = graph_service.vector_search_analyses(embedding, top_k=3)
                if vector_analyses:
                    graph_context["related_analyses_by_similarity"] = vector_analyses
                    sources.append("vector_search_analyses")

        # Build answer
        if llm_config:
            answer = await self._generate_llm_answer(question, intent, graph_context, llm_config)
        else:
            answer = self._generate_structured_answer(question, intent, graph_context)

        return {
            "answer": answer,
            "intent": intent,
            "entities": entities,
            "graph_context": graph_context,
            "sources": sources,
        }

    # ------------------------------------------------------------------
    # Intent handlers
    # ------------------------------------------------------------------

    async def _handle_topology_query(self, entities: Dict, sources: List) -> Dict:
        """Handle topology-related questions."""
        context = {}
        tower_ids = entities.get("tower_ids", [])

        if tower_ids:
            for tid in tower_ids[:3]:
                neighborhood = graph_service.get_tower_neighborhood(tid, hops=2)
                if neighborhood and not neighborhood.get("error"):
                    context[f"tower_{tid}_neighborhood"] = neighborhood
                    sources.append(f"tower_neighborhood:{tid}")

                topology = graph_service.get_topology_subgraph(tid, depth=2)
                if topology.get("nodes"):
                    context[f"tower_{tid}_topology"] = {
                        "node_count": len(topology["nodes"]),
                        "edge_count": len(topology["edges"]),
                    }
                    sources.append(f"topology_subgraph:{tid}")
        else:
            # General topology stats
            stats = graph_service.get_graph_stats()
            context["graph_stats"] = stats
            sources.append("graph_stats")

        return context

    async def _handle_incident_query(self, entities: Dict, sources: List) -> Dict:
        """Handle incident-related questions."""
        context = {}
        tower_ids = entities.get("tower_ids", [])

        if tower_ids:
            for tid in tower_ids[:3]:
                chain = graph_service.get_alert_chain(tid)
                if chain:
                    context[f"tower_{tid}_alert_chain"] = chain
                    sources.append(f"alert_chain:{tid}")
        else:
            # Get recent active alerts from graph
            try:
                with graph_service._driver.session(database=settings.NEO4J_DATABASE) as session:
                    result = session.run(
                        """MATCH (a:Alert {status: 'ACTIVE'})
                        RETURN a.alert_id AS alert_id, a.type AS type,
                               a.severity AS severity, a.tower_id AS tower_id,
                               a.title AS title
                        ORDER BY a.timestamp DESC LIMIT 10"""
                    )
                    active_alerts = [dict(r) for r in result]
                    if active_alerts:
                        context["active_alerts"] = active_alerts
                        sources.append("active_alerts")
            except Exception as e:
                logger.debug(f"Active alerts query failed: {e}")

        return context

    async def _handle_performance_query(self, entities: Dict, sources: List) -> Dict:
        """Handle performance-related questions."""
        context = {}
        tower_ids = entities.get("tower_ids", [])

        if tower_ids:
            for tid in tower_ids[:3]:
                # Get tower details and recent alerts
                neighborhood = graph_service.get_tower_neighborhood(tid, hops=1)
                if neighborhood and not neighborhood.get("error"):
                    context[f"tower_{tid}_info"] = neighborhood
                    sources.append(f"tower_info:{tid}")

                chain = graph_service.get_alert_chain(tid)
                if chain:
                    context[f"tower_{tid}_recent_alerts"] = chain
                    sources.append(f"alert_chain:{tid}")

        # Get graph-wide stats
        stats = graph_service.get_graph_stats()
        context["graph_stats"] = stats
        sources.append("graph_stats")
        return context

    async def _handle_impact_query(self, entities: Dict, sources: List) -> Dict:
        """Handle impact analysis questions."""
        context = {}
        tower_ids = entities.get("tower_ids", [])

        if tower_ids:
            for tid in tower_ids[:3]:
                blast = graph_service.get_tower_blast_radius(tid)
                if blast and not blast.get("error"):
                    context[f"tower_{tid}_blast_radius"] = blast
                    sources.append(f"blast_radius:{tid}")

                cascade = graph_service.get_cascade_failure_trace(tid)
                if cascade and not cascade.get("error"):
                    context[f"tower_{tid}_cascade"] = cascade
                    sources.append(f"cascade:{tid}")
        else:
            # Provide general impact overview
            stats = graph_service.get_graph_stats()
            context["graph_overview"] = stats
            sources.append("graph_stats")

        return context

    async def _handle_resolution_query(self, entities: Dict, sources: List) -> Dict:
        """Handle resolution pattern questions."""
        context = {}
        alert_types = entities.get("alert_types", [])

        if alert_types:
            for at in alert_types[:3]:
                patterns = graph_service.get_resolution_history(at, limit=10)
                if patterns:
                    context[f"resolution_patterns_{at}"] = patterns
                    sources.append(f"resolution_patterns:{at}")
        else:
            # Get top resolution patterns for all types
            common_types = ["CELL_OUTAGE", "HIGH_LATENCY", "CALL_DROP", "THROUGHPUT_DEGRADATION"]
            for at in common_types:
                patterns = graph_service.get_resolution_history(at, limit=3)
                if patterns:
                    context[f"resolution_patterns_{at}"] = patterns
                    sources.append(f"resolution_patterns:{at}")

        return context

    # ------------------------------------------------------------------
    # Answer generation
    # ------------------------------------------------------------------

    async def _generate_llm_answer(
        self, question: str, intent: str, graph_context: Dict, llm_config: Dict
    ) -> str:
        """Generate an LLM-powered answer using graph context."""
        try:
            from .llm_insights import call_llm

            prompt = f"""You are a telecommunications network operations expert. Answer the following question using the provided knowledge graph context.

QUESTION: {question}

DETECTED INTENT: {intent}

KNOWLEDGE GRAPH CONTEXT:
{self._format_context_for_llm(graph_context)}

Provide a clear, concise answer based on the graph data. If the data doesn't fully answer the question, say what you can determine and note what's missing. Reference specific tower IDs, regions, or patterns when available."""

            answer = await call_llm(prompt, llm_config)
            return answer
        except Exception as e:
            logger.error(f"LLM answer generation failed: {e}")
            return self._generate_structured_answer(question, intent, graph_context)

    def _generate_structured_answer(
        self, question: str, intent: str, graph_context: Dict
    ) -> str:
        """Generate a structured text answer without LLM."""
        parts = [f"Query intent: {intent}\n"]

        for key, value in graph_context.items():
            if key == "error":
                parts.append(f"Error: {value}")
                continue
            if isinstance(value, dict):
                parts.append(f"\n{key}:")
                for k, v in value.items():
                    if isinstance(v, list):
                        parts.append(f"  {k}: {len(v)} items")
                    else:
                        parts.append(f"  {k}: {v}")
            elif isinstance(value, list):
                parts.append(f"\n{key}: {len(value)} results")
                for item in value[:5]:
                    if isinstance(item, dict):
                        summary = ", ".join(f"{k}={v}" for k, v in list(item.items())[:4])
                        parts.append(f"  - {summary}")

        return "\n".join(parts)

    @staticmethod
    def _format_context_for_llm(context: Dict) -> str:
        """Format graph context dict for inclusion in an LLM prompt."""
        import json
        # Serialize with truncation for large values
        truncated = {}
        for key, value in context.items():
            if isinstance(value, list) and len(value) > 10:
                truncated[key] = value[:10]
                truncated[f"{key}_note"] = f"Showing 10 of {len(value)} results"
            else:
                truncated[key] = value
        try:
            return json.dumps(truncated, indent=2, default=str)[:5000]
        except Exception:
            return str(truncated)[:5000]


# Module-level singleton
graph_rag_service = GraphRAGService()
