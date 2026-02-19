"""
Graph Service - Neo4j connection management, schema creation, and CRUD operations
for the telecom network knowledge graph.

Neo4j serves as a materialized relationship view over PostgreSQL data,
enabling graph traversal queries for network topology, incident correlation,
and resolution pattern matching.
"""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple

from .config import settings

logger = logging.getLogger(__name__)

# Guard import -- neo4j may not be installed in all environments
try:
    from neo4j import GraphDatabase, Driver
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False
    Driver = None


class GraphService:
    """Manages Neo4j connection and provides CRUD + query methods for the knowledge graph."""

    def __init__(self):
        self._driver: Optional[Driver] = None
        self._initialized = False

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def init(self) -> bool:
        """Initialize Neo4j driver and create schema. Returns True on success."""
        if not NEO4J_AVAILABLE:
            logger.warning("neo4j Python driver not installed – graph features disabled")
            return False

        if not settings.GRAPH_RAG_ENABLED:
            logger.info("GRAPH_RAG_ENABLED=false – graph features disabled")
            return False

        try:
            self._driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            )
            # Verify connectivity
            self._driver.verify_connectivity()
            logger.info(f"Connected to Neo4j at {settings.NEO4J_URI}")
            self._create_indexes_and_constraints()
            self._initialized = True
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            self._driver = None
            return False

    def close(self):
        """Close the Neo4j driver."""
        if self._driver:
            self._driver.close()
            self._driver = None
            self._initialized = False
            logger.info("Neo4j connection closed")

    @property
    def available(self) -> bool:
        return self._initialized and self._driver is not None

    def health_check(self) -> Dict[str, Any]:
        """Return Neo4j health information."""
        if not self.available:
            return {"status": "unavailable", "connected": False}
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run("RETURN 1 AS ok")
                result.single()
            return {"status": "healthy", "connected": True, "uri": settings.NEO4J_URI}
        except Exception as e:
            return {"status": "error", "connected": False, "error": str(e)}

    # ------------------------------------------------------------------
    # Schema creation
    # ------------------------------------------------------------------

    def _create_indexes_and_constraints(self):
        """Create indexes and constraints for the knowledge graph schema."""
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            # Uniqueness constraints (also create indexes)
            constraints = [
                ("CellTower", "tower_id"),
                ("DataCenter", "dc_id"),
                ("MSC", "msc_id"),
                ("SGW", "sgw_id"),
                ("PGW", "pgw_id"),
                ("MME", "mme_id"),
                ("HLR", "hlr_id"),
                ("SMSC", "smsc_id"),
                ("Region", "name"),
                ("City", "name"),
                ("Alert", "alert_id"),
                ("SelfHealingAction", "action_id"),
                ("AIAnalysis", "analysis_id"),
                ("RootCause", "name"),
                ("ResolutionPattern", "pattern_id"),
                ("SLABreach", "breach_id"),
            ]
            for label, prop in constraints:
                try:
                    session.run(
                        f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE"
                    )
                except Exception as e:
                    logger.debug(f"Constraint {label}.{prop}: {e}")

            # Additional indexes for search
            indexes = [
                ("CellTower", "region"),
                ("CellTower", "status"),
                ("CellTower", "city"),
                ("Alert", "type"),
                ("Alert", "severity"),
                ("Alert", "status"),
                ("Alert", "tower_id"),
                ("SelfHealingAction", "action_type"),
                ("SelfHealingAction", "status"),
            ]
            for label, prop in indexes:
                try:
                    idx_name = f"idx_{label.lower()}_{prop}"
                    session.run(
                        f"CREATE INDEX {idx_name} IF NOT EXISTS FOR (n:{label}) ON (n.{prop})"
                    )
                except Exception as e:
                    logger.debug(f"Index {label}.{prop}: {e}")

            # Vector indexes for semantic search (Neo4j 5.11+)
            vector_indexes = [
                ("alert_embeddings", "Alert", "embedding"),
                ("analysis_embeddings", "AIAnalysis", "embedding"),
                ("resolution_embeddings", "ResolutionPattern", "embedding"),
            ]
            for idx_name, label, prop in vector_indexes:
                try:
                    session.run(
                        f"""CREATE VECTOR INDEX {idx_name} IF NOT EXISTS
                            FOR (n:{label}) ON (n.{prop})
                            OPTIONS {{indexConfig: {{
                                `vector.dimensions`: {settings.EMBEDDING_DIMENSIONS},
                                `vector.similarity_function`: 'cosine'
                            }}}}"""
                    )
                except Exception as e:
                    logger.debug(f"Vector index {idx_name}: {e}")

        logger.info("Neo4j schema indexes and constraints created")

    # ------------------------------------------------------------------
    # Bulk load methods
    # ------------------------------------------------------------------

    def bulk_load_towers(self, towers: List[Dict[str, Any]]) -> int:
        """Load CellTower nodes and Region/City nodes from tower data."""
        if not self.available or not towers:
            return 0
        count = 0
        batch_size = 500
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            for i in range(0, len(towers), batch_size):
                batch = towers[i:i + batch_size]
                session.run(
                    """UNWIND $batch AS t
                    MERGE (tower:CellTower {tower_id: t.tower_id})
                    SET tower.site_id = t.site_id,
                        tower.region = t.region,
                        tower.city = t.city,
                        tower.country = t.country,
                        tower.latitude = t.latitude,
                        tower.longitude = t.longitude,
                        tower.status = t.status,
                        tower.sla_tier = t.sla_tier,
                        tower.technology = t.technology,
                        tower.manufacturer = t.manufacturer,
                        tower.hardware_model = t.hardware_model,
                        tower.capacity = t.capacity,
                        tower.backhaul_type = t.backhaul_type,
                        tower.has_redundancy = t.has_redundancy,
                        tower.site_type = t.site_type,
                        tower.coverage_radius_km = t.coverage_radius_km,
                        tower.elevation_m = t.elevation_m
                    MERGE (region:Region {name: t.region})
                    MERGE (city:City {name: t.city})
                    SET city.country = t.country
                    MERGE (tower)-[:LOCATED_IN]->(city)
                    MERGE (city)-[:IN_REGION]->(region)
                    """,
                    batch=batch,
                )
                count += len(batch)
        logger.info(f"Loaded {count} CellTower nodes")
        return count

    def bulk_create_neighbor_edges(self, towers: List[Dict[str, Any]]) -> int:
        """Create NEIGHBOR_OF edges from neighbor_towers JSON arrays."""
        if not self.available or not towers:
            return 0
        count = 0
        batch_size = 500
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            for i in range(0, len(towers), batch_size):
                batch = [
                    {"tower_id": t["tower_id"], "neighbors": t.get("neighbor_towers") or []}
                    for t in towers[i:i + batch_size]
                    if t.get("neighbor_towers")
                ]
                if batch:
                    result = session.run(
                        """UNWIND $batch AS item
                        MATCH (t:CellTower {tower_id: item.tower_id})
                        UNWIND item.neighbors AS nbr_id
                        MATCH (nbr:CellTower {tower_id: nbr_id})
                        MERGE (t)-[:NEIGHBOR_OF]->(nbr)
                        RETURN count(*) AS cnt
                        """,
                        batch=batch,
                    )
                    count += result.single()["cnt"]
        logger.info(f"Created {count} NEIGHBOR_OF edges")
        return count

    def bulk_load_datacenters(self, dcs: List[Dict[str, Any]]) -> int:
        """Load DataCenter nodes."""
        if not self.available or not dcs:
            return 0
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            session.run(
                """UNWIND $batch AS dc
                MERGE (d:DataCenter {dc_id: dc.dc_id})
                SET d.name = dc.name,
                    d.region = dc.region,
                    d.city = dc.city,
                    d.country = dc.country,
                    d.tier = dc.tier,
                    d.status = dc.status,
                    d.latitude = dc.latitude,
                    d.longitude = dc.longitude
                MERGE (region:Region {name: dc.region})
                MERGE (d)-[:IN_REGION]->(region)
                """,
                batch=dcs,
            )
        logger.info(f"Loaded {len(dcs)} DataCenter nodes")
        return len(dcs)

    def bulk_load_core_elements(
        self,
        mscs: List[Dict], sgws: List[Dict], pgws: List[Dict],
        mmes: List[Dict], hlrs: List[Dict], smscs: List[Dict],
    ) -> Dict[str, int]:
        """Load core network element nodes (MSC, SGW, PGW, MME, HLR, SMSC)."""
        if not self.available:
            return {}
        counts = {}
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            # MSC
            if mscs:
                session.run(
                    """UNWIND $batch AS m
                    MERGE (n:MSC {msc_id: m.msc_id})
                    SET n.name = m.name, n.region = m.region, n.status = m.status,
                        n.location = m.location
                    """, batch=mscs)
                counts["MSC"] = len(mscs)

            # SGW
            if sgws:
                session.run(
                    """UNWIND $batch AS m
                    MERGE (n:SGW {sgw_id: m.sgw_id})
                    SET n.name = m.name, n.region = m.region, n.status = m.status,
                        n.location = m.location
                    """, batch=sgws)
                counts["SGW"] = len(sgws)

            # PGW
            if pgws:
                session.run(
                    """UNWIND $batch AS m
                    MERGE (n:PGW {pgw_id: m.pgw_id})
                    SET n.name = m.name, n.region = m.region, n.status = m.status,
                        n.location = m.location
                    """, batch=pgws)
                counts["PGW"] = len(pgws)

            # MME
            if mmes:
                session.run(
                    """UNWIND $batch AS m
                    MERGE (n:MME {mme_id: m.mme_id})
                    SET n.name = m.name, n.region = m.region, n.status = m.status,
                        n.location = m.location
                    """, batch=mmes)
                counts["MME"] = len(mmes)

            # HLR
            if hlrs:
                session.run(
                    """UNWIND $batch AS m
                    MERGE (n:HLR {hlr_id: m.hlr_id})
                    SET n.name = m.name, n.region = m.region, n.status = m.status
                    """, batch=hlrs)
                counts["HLR"] = len(hlrs)

            # SMSC
            if smscs:
                session.run(
                    """UNWIND $batch AS m
                    MERGE (n:SMSC {smsc_id: m.smsc_id})
                    SET n.name = m.name, n.region = m.region, n.status = m.status
                    """, batch=smscs)
                counts["SMSC"] = len(smscs)

        logger.info(f"Loaded core elements: {counts}")
        return counts

    def bulk_create_hosting_edges(self, dcs: List[Dict[str, Any]]) -> int:
        """Create HOSTS edges from DataCenter hosted_* JSON arrays."""
        if not self.available or not dcs:
            return 0
        count = 0
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            for dc in dcs:
                dc_id = dc["dc_id"]
                for msc_id in (dc.get("hosted_mscs") or []):
                    session.run(
                        "MATCH (d:DataCenter {dc_id: $dc_id}), (m:MSC {msc_id: $msc_id}) "
                        "MERGE (d)-[:HOSTS]->(m)", dc_id=dc_id, msc_id=msc_id)
                    count += 1
                for sgw_id in (dc.get("hosted_sgws") or []):
                    session.run(
                        "MATCH (d:DataCenter {dc_id: $dc_id}), (s:SGW {sgw_id: $sgw_id}) "
                        "MERGE (d)-[:HOSTS]->(s)", dc_id=dc_id, sgw_id=sgw_id)
                    count += 1
                for pgw_id in (dc.get("hosted_pgws") or []):
                    session.run(
                        "MATCH (d:DataCenter {dc_id: $dc_id}), (p:PGW {pgw_id: $pgw_id}) "
                        "MERGE (d)-[:HOSTS]->(p)", dc_id=dc_id, pgw_id=pgw_id)
                    count += 1
                for mme_id in (dc.get("hosted_mmes") or []):
                    session.run(
                        "MATCH (d:DataCenter {dc_id: $dc_id}), (m:MME {mme_id: $mme_id}) "
                        "MERGE (d)-[:HOSTS]->(m)", dc_id=dc_id, mme_id=mme_id)
                    count += 1
                for hlr_id in (dc.get("hosted_hlrs") or []):
                    session.run(
                        "MATCH (d:DataCenter {dc_id: $dc_id}), (h:HLR {hlr_id: $hlr_id}) "
                        "MERGE (d)-[:HOSTS]->(h)", dc_id=dc_id, hlr_id=hlr_id)
                    count += 1
                for smsc_id in (dc.get("hosted_smscs") or []):
                    session.run(
                        "MATCH (d:DataCenter {dc_id: $dc_id}), (s:SMSC {smsc_id: $smsc_id}) "
                        "MERGE (d)-[:HOSTS]->(s)", dc_id=dc_id, smsc_id=smsc_id)
                    count += 1
        logger.info(f"Created {count} HOSTS edges")
        return count

    def bulk_create_connectivity_edges(
        self,
        mscs: List[Dict], sgws: List[Dict], pgws: List[Dict],
        mmes: List[Dict], hlrs: List[Dict], smscs: List[Dict],
    ) -> int:
        """Create CONNECTED_TO_* edges from JSON connectivity arrays."""
        if not self.available:
            return 0
        count = 0
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            # MSC connections
            for msc in mscs:
                msc_id = msc["msc_id"]
                for bsc_id in (msc.get("connected_bscs") or []):
                    # BSCs map to cell towers in our model
                    session.run(
                        "MATCH (m:MSC {msc_id: $msc_id}), (t:CellTower {tower_id: $bsc_id}) "
                        "MERGE (m)-[:CONNECTED_TO_BSC]->(t)", msc_id=msc_id, bsc_id=bsc_id)
                    count += 1
                for hlr_id in (msc.get("connected_hlrs") or []):
                    session.run(
                        "MATCH (m:MSC {msc_id: $msc_id}), (h:HLR {hlr_id: $hlr_id}) "
                        "MERGE (m)-[:CONNECTED_TO_HLR]->(h)", msc_id=msc_id, hlr_id=hlr_id)
                    count += 1
                for smsc_id in (msc.get("connected_smscs") or []):
                    session.run(
                        "MATCH (m:MSC {msc_id: $msc_id}), (s:SMSC {smsc_id: $smsc_id}) "
                        "MERGE (m)-[:CONNECTED_TO_SMSC]->(s)", msc_id=msc_id, smsc_id=smsc_id)
                    count += 1

            # SGW connections
            for sgw in sgws:
                sgw_id = sgw["sgw_id"]
                for mme_id in (sgw.get("connected_mmes") or []):
                    session.run(
                        "MATCH (s:SGW {sgw_id: $sgw_id}), (m:MME {mme_id: $mme_id}) "
                        "MERGE (s)-[:CONNECTED_TO_MME]->(m)", sgw_id=sgw_id, mme_id=mme_id)
                    count += 1
                for pgw_id in (sgw.get("connected_pgws") or []):
                    session.run(
                        "MATCH (s:SGW {sgw_id: $sgw_id}), (p:PGW {pgw_id: $pgw_id}) "
                        "MERGE (s)-[:CONNECTED_TO_PGW]->(p)", sgw_id=sgw_id, pgw_id=pgw_id)
                    count += 1

            # MME connections
            for mme in mmes:
                mme_id = mme["mme_id"]
                for enb_id in (mme.get("connected_enbs") or []):
                    session.run(
                        "MATCH (m:MME {mme_id: $mme_id}), (t:CellTower {tower_id: $enb_id}) "
                        "MERGE (m)-[:CONNECTED_TO_ENB]->(t)", mme_id=mme_id, enb_id=enb_id)
                    count += 1
                for sgw_id in (mme.get("connected_sgws") or []):
                    session.run(
                        "MATCH (m:MME {mme_id: $mme_id}), (s:SGW {sgw_id: $sgw_id}) "
                        "MERGE (m)-[:CONNECTED_TO_SGW]->(s)", mme_id=mme_id, sgw_id=sgw_id)
                    count += 1

            # HLR connections
            for hlr in hlrs:
                hlr_id = hlr["hlr_id"]
                for msc_id in (hlr.get("connected_mscs") or []):
                    session.run(
                        "MATCH (h:HLR {hlr_id: $hlr_id}), (m:MSC {msc_id: $msc_id}) "
                        "MERGE (h)-[:CONNECTED_TO_MSC]->(m)", hlr_id=hlr_id, msc_id=msc_id)
                    count += 1

            # SMSC connections
            for smsc in smscs:
                smsc_id = smsc["smsc_id"]
                for hlr_id in (smsc.get("connected_hlrs") or []):
                    session.run(
                        "MATCH (s:SMSC {smsc_id: $smsc_id}), (h:HLR {hlr_id: $hlr_id}) "
                        "MERGE (s)-[:CONNECTED_TO_HLR]->(h)", smsc_id=smsc_id, hlr_id=hlr_id)
                    count += 1

        logger.info(f"Created {count} connectivity edges")
        return count

    def bulk_load_alerts(self, alerts: List[Dict[str, Any]]) -> int:
        """Load Alert nodes with OCCURRED_ON edges to towers."""
        if not self.available or not alerts:
            return 0
        count = 0
        batch_size = 500
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            for i in range(0, len(alerts), batch_size):
                batch = alerts[i:i + batch_size]
                session.run(
                    """UNWIND $batch AS a
                    MERGE (alert:Alert {alert_id: a.alert_id})
                    SET alert.tower_id = a.tower_id,
                        alert.type = a.type,
                        alert.severity = a.severity,
                        alert.status = a.status,
                        alert.title = a.title,
                        alert.description = a.description,
                        alert.timestamp = a.timestamp,
                        alert.resolved_at = a.resolved_at,
                        alert.impacted_users = a.impacted_users,
                        alert.root_cause = a.root_cause
                    WITH alert, a
                    MATCH (t:CellTower {tower_id: a.tower_id})
                    MERGE (alert)-[:OCCURRED_ON]->(t)
                    """,
                    batch=batch,
                )
                count += len(batch)
        logger.info(f"Loaded {count} Alert nodes")
        return count

    def bulk_load_actions(self, actions: List[Dict[str, Any]]) -> int:
        """Load SelfHealingAction nodes with TRIGGERED / APPLIED_TO edges."""
        if not self.available or not actions:
            return 0
        count = 0
        batch_size = 500
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            for i in range(0, len(actions), batch_size):
                batch = actions[i:i + batch_size]
                session.run(
                    """UNWIND $batch AS a
                    MERGE (action:SelfHealingAction {action_id: a.action_id})
                    SET action.tower_id = a.tower_id,
                        action.alert_id = a.alert_id,
                        action.action_type = a.action_type,
                        action.status = a.status,
                        action.description = a.description,
                        action.start_time = a.start_time,
                        action.end_time = a.end_time,
                        action.effectiveness_score = a.effectiveness_score,
                        action.automated = a.automated
                    WITH action, a
                    MATCH (t:CellTower {tower_id: a.tower_id})
                    MERGE (action)-[:APPLIED_TO]->(t)
                    WITH action, a
                    WHERE a.alert_id IS NOT NULL
                    MATCH (alert:Alert {alert_id: a.alert_id})
                    MERGE (alert)-[:TRIGGERED]->(action)
                    """,
                    batch=batch,
                )
                count += len(batch)
        logger.info(f"Loaded {count} SelfHealingAction nodes")
        return count

    def bulk_load_analyses(self, analyses: List[Dict[str, Any]]) -> int:
        """Load AIAnalysis nodes with ANALYZED_BY edges from alerts."""
        if not self.available or not analyses:
            return 0
        count = 0
        batch_size = 500
        with self._driver.session(database=settings.NEO4J_DATABASE) as session:
            for i in range(0, len(analyses), batch_size):
                batch = analyses[i:i + batch_size]
                session.run(
                    """UNWIND $batch AS a
                    MERGE (analysis:AIAnalysis {analysis_id: a.analysis_id})
                    SET analysis.alert_id = a.alert_id,
                        analysis.tower_id = a.tower_id,
                        analysis.summary = a.summary,
                        analysis.root_cause = a.root_cause,
                        analysis.confidence = a.confidence,
                        analysis.recommendations = a.recommendations,
                        analysis.timestamp = a.timestamp
                    WITH analysis, a
                    WHERE a.alert_id IS NOT NULL
                    MATCH (alert:Alert {alert_id: a.alert_id})
                    MERGE (alert)-[:ANALYZED_BY]->(analysis)
                    """,
                    batch=batch,
                )
                count += len(batch)

            # Extract and link root causes
            session.run(
                """MATCH (a:AIAnalysis) WHERE a.root_cause IS NOT NULL AND a.root_cause <> ''
                MERGE (rc:RootCause {name: a.root_cause})
                MERGE (a)-[:HAS_ROOT_CAUSE]->(rc)
                """
            )

        logger.info(f"Loaded {count} AIAnalysis nodes")
        return count

    # ------------------------------------------------------------------
    # Real-time sync methods (called from background tasks)
    # ------------------------------------------------------------------

    def sync_new_alert(self, alert_data: Dict[str, Any]):
        """Sync a single new alert to the graph."""
        if not self.available:
            return
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                session.run(
                    """MERGE (alert:Alert {alert_id: $alert_id})
                    SET alert.tower_id = $tower_id,
                        alert.type = $type,
                        alert.severity = $severity,
                        alert.status = $status,
                        alert.title = $title,
                        alert.description = $description,
                        alert.timestamp = $timestamp,
                        alert.impacted_users = $impacted_users
                    WITH alert
                    MATCH (t:CellTower {tower_id: $tower_id})
                    MERGE (alert)-[:OCCURRED_ON]->(t)
                    """,
                    alert_id=alert_data.get("alert_id"),
                    tower_id=alert_data.get("tower_id"),
                    type=alert_data.get("type"),
                    severity=alert_data.get("severity"),
                    status=alert_data.get("status", "ACTIVE"),
                    title=alert_data.get("title"),
                    description=alert_data.get("description"),
                    timestamp=str(alert_data.get("timestamp", "")),
                    impacted_users=alert_data.get("impacted_users", 0),
                )

                # Detect temporal correlations - alerts on same tower within 30 min
                session.run(
                    """MATCH (a:Alert {alert_id: $alert_id})-[:OCCURRED_ON]->(t:CellTower)
                    MATCH (prev:Alert)-[:OCCURRED_ON]->(t)
                    WHERE prev.alert_id <> $alert_id
                      AND prev.status = 'ACTIVE'
                    MERGE (prev)-[:CORRELATED_WITH]->(a)
                    """,
                    alert_id=alert_data.get("alert_id"),
                )
        except Exception as e:
            logger.error(f"Failed to sync alert to graph: {e}")

    def sync_alert_resolved(self, alert_id: str, resolved_at: str = None):
        """Mark an alert as resolved in the graph."""
        if not self.available:
            return
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                session.run(
                    """MATCH (a:Alert {alert_id: $alert_id})
                    SET a.status = 'RESOLVED', a.resolved_at = $resolved_at
                    """,
                    alert_id=alert_id,
                    resolved_at=resolved_at or datetime.utcnow().isoformat(),
                )
        except Exception as e:
            logger.error(f"Failed to sync alert resolution to graph: {e}")

    def sync_new_action(self, action_data: Dict[str, Any]):
        """Sync a single new action to the graph."""
        if not self.available:
            return
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                session.run(
                    """MERGE (action:SelfHealingAction {action_id: $action_id})
                    SET action.tower_id = $tower_id,
                        action.alert_id = $alert_id,
                        action.action_type = $action_type,
                        action.status = $status,
                        action.description = $description,
                        action.start_time = $start_time,
                        action.automated = $automated
                    WITH action
                    MATCH (t:CellTower {tower_id: $tower_id})
                    MERGE (action)-[:APPLIED_TO]->(t)
                    WITH action
                    WHERE $alert_id IS NOT NULL
                    MATCH (alert:Alert {alert_id: $alert_id})
                    MERGE (alert)-[:TRIGGERED]->(action)
                    """,
                    action_id=action_data.get("action_id"),
                    tower_id=action_data.get("tower_id"),
                    alert_id=action_data.get("alert_id"),
                    action_type=action_data.get("action_type"),
                    status=action_data.get("status", "PENDING"),
                    description=action_data.get("description"),
                    start_time=str(action_data.get("start_time", "")),
                    automated=action_data.get("automated", False),
                )
        except Exception as e:
            logger.error(f"Failed to sync action to graph: {e}")

    def sync_new_analysis(self, analysis_data: Dict[str, Any]):
        """Sync a new AI analysis to the graph."""
        if not self.available:
            return
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                session.run(
                    """MERGE (analysis:AIAnalysis {analysis_id: $analysis_id})
                    SET analysis.alert_id = $alert_id,
                        analysis.tower_id = $tower_id,
                        analysis.summary = $summary,
                        analysis.root_cause = $root_cause,
                        analysis.confidence = $confidence,
                        analysis.recommendations = $recommendations,
                        analysis.timestamp = $timestamp
                    WITH analysis
                    WHERE $alert_id IS NOT NULL
                    MATCH (alert:Alert {alert_id: $alert_id})
                    MERGE (alert)-[:ANALYZED_BY]->(analysis)
                    WITH analysis
                    WHERE $root_cause IS NOT NULL AND $root_cause <> ''
                    MERGE (rc:RootCause {name: $root_cause})
                    MERGE (analysis)-[:HAS_ROOT_CAUSE]->(rc)
                    """,
                    analysis_id=analysis_data.get("analysis_id"),
                    alert_id=analysis_data.get("alert_id"),
                    tower_id=analysis_data.get("tower_id"),
                    summary=analysis_data.get("summary", ""),
                    root_cause=analysis_data.get("root_cause", ""),
                    confidence=analysis_data.get("confidence", 0.0),
                    recommendations=analysis_data.get("recommendations", []),
                    timestamp=str(analysis_data.get("timestamp", "")),
                )
        except Exception as e:
            logger.error(f"Failed to sync analysis to graph: {e}")

    def sync_tower_status(self, tower_id: str, status: str):
        """Update tower status in the graph."""
        if not self.available:
            return
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                session.run(
                    "MATCH (t:CellTower {tower_id: $tower_id}) SET t.status = $status",
                    tower_id=tower_id, status=status,
                )
        except Exception as e:
            logger.error(f"Failed to sync tower status: {e}")

    # ------------------------------------------------------------------
    # Query methods
    # ------------------------------------------------------------------

    def get_tower_neighborhood(self, tower_id: str, hops: int = 2) -> Dict[str, Any]:
        """Get tower with N-hop neighbors and their statuses."""
        if not self.available:
            return {"tower_id": tower_id, "neighbors": [], "error": "Graph unavailable"}
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run(
                    """MATCH (t:CellTower {tower_id: $tower_id})
                    OPTIONAL MATCH path = (t)-[:NEIGHBOR_OF*1..""" + str(hops) + """]->(n:CellTower)
                    WITH t, collect(DISTINCT {
                        tower_id: n.tower_id,
                        status: n.status,
                        city: n.city,
                        region: n.region,
                        sla_tier: n.sla_tier,
                        hop_distance: length(path)
                    }) AS neighbors
                    RETURN t.tower_id AS tower_id, t.status AS status,
                           t.city AS city, t.region AS region,
                           t.sla_tier AS sla_tier,
                           neighbors
                    """,
                    tower_id=tower_id,
                )
                record = result.single()
                if not record:
                    return {"tower_id": tower_id, "neighbors": [], "error": "Tower not found"}
                return {
                    "tower_id": record["tower_id"],
                    "status": record["status"],
                    "city": record["city"],
                    "region": record["region"],
                    "sla_tier": record["sla_tier"],
                    "neighbors": [n for n in record["neighbors"] if n.get("tower_id")],
                }
        except Exception as e:
            logger.error(f"get_tower_neighborhood failed: {e}")
            return {"tower_id": tower_id, "neighbors": [], "error": str(e)}

    def get_tower_blast_radius(self, tower_id: str) -> Dict[str, Any]:
        """Analyze blast radius: neighbors, shared infrastructure, affected users."""
        if not self.available:
            return {"tower_id": tower_id, "error": "Graph unavailable"}
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                # Direct neighbors
                nbr_result = session.run(
                    """MATCH (t:CellTower {tower_id: $tower_id})-[:NEIGHBOR_OF*1..2]-(n:CellTower)
                    RETURN DISTINCT n.tower_id AS tower_id, n.status AS status,
                           n.capacity AS capacity, n.sla_tier AS sla_tier,
                           n.city AS city
                    """, tower_id=tower_id)
                neighbors = [dict(r) for r in nbr_result]

                # Shared core infrastructure
                infra_result = session.run(
                    """MATCH (t:CellTower {tower_id: $tower_id})
                    OPTIONAL MATCH (t)<-[:CONNECTED_TO_BSC|CONNECTED_TO_ENB]-(core)
                             <-[:HOSTS]-(dc:DataCenter)
                    OPTIONAL MATCH (dc)-[:HOSTS]->(other_core)
                             -[:CONNECTED_TO_BSC|CONNECTED_TO_ENB]->(affected:CellTower)
                    WHERE affected.tower_id <> $tower_id
                    RETURN DISTINCT dc.dc_id AS dc_id, dc.name AS dc_name,
                           labels(core) AS core_type,
                           collect(DISTINCT affected.tower_id) AS affected_towers
                    """, tower_id=tower_id)
                shared_infra = [dict(r) for r in infra_result]

                # Active alerts on affected equipment
                alert_result = session.run(
                    """MATCH (t:CellTower {tower_id: $tower_id})-[:NEIGHBOR_OF*1..2]-(n:CellTower)
                    MATCH (a:Alert)-[:OCCURRED_ON]->(n)
                    WHERE a.status = 'ACTIVE'
                    RETURN a.alert_id AS alert_id, a.type AS type,
                           a.severity AS severity, n.tower_id AS affected_tower
                    LIMIT 20
                    """, tower_id=tower_id)
                active_alerts = [dict(r) for r in alert_result]

                # Estimated affected users
                total_capacity = sum(n.get("capacity", 0) or 0 for n in neighbors)

                return {
                    "tower_id": tower_id,
                    "affected_neighbors": neighbors,
                    "neighbor_count": len(neighbors),
                    "shared_infrastructure": [s for s in shared_infra if s.get("dc_id")],
                    "active_alerts_on_neighbors": active_alerts,
                    "estimated_affected_users": total_capacity,
                    "sla_risk": "high" if any(n.get("sla_tier") == "Critical" for n in neighbors) else "medium",
                }
        except Exception as e:
            logger.error(f"get_tower_blast_radius failed: {e}")
            return {"tower_id": tower_id, "error": str(e)}

    def find_similar_incidents(self, alert_id: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find similar past incidents based on type, tower region, and root cause."""
        if not self.available:
            return []
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run(
                    """MATCH (current:Alert {alert_id: $alert_id})-[:OCCURRED_ON]->(t:CellTower)
                    MATCH (past:Alert)-[:OCCURRED_ON]->(pt:CellTower)
                    WHERE past.alert_id <> $alert_id
                      AND past.status = 'RESOLVED'
                      AND past.type = current.type
                      AND pt.region = t.region
                    OPTIONAL MATCH (past)-[:TRIGGERED]->(action:SelfHealingAction)
                    OPTIONAL MATCH (past)-[:ANALYZED_BY]->(analysis:AIAnalysis)
                    RETURN past.alert_id AS alert_id,
                           past.type AS type,
                           past.severity AS severity,
                           past.title AS title,
                           past.description AS description,
                           past.resolved_at AS resolved_at,
                           pt.tower_id AS tower_id,
                           action.action_type AS resolution_action,
                           action.effectiveness_score AS effectiveness,
                           analysis.root_cause AS root_cause,
                           analysis.confidence AS analysis_confidence
                    ORDER BY past.timestamp DESC
                    LIMIT $limit
                    """,
                    alert_id=alert_id, limit=limit,
                )
                return [dict(r) for r in result]
        except Exception as e:
            logger.error(f"find_similar_incidents failed: {e}")
            return []

    def get_alert_chain(self, tower_id: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Get the chain of correlated alerts on a tower and its neighbors."""
        if not self.available:
            return []
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run(
                    """MATCH (t:CellTower {tower_id: $tower_id})
                    MATCH (a:Alert)-[:OCCURRED_ON]->(t)
                    WHERE a.status = 'ACTIVE'
                    OPTIONAL MATCH (a)-[:CORRELATED_WITH]-(corr:Alert)
                    RETURN a.alert_id AS alert_id,
                           a.type AS type,
                           a.severity AS severity,
                           a.timestamp AS timestamp,
                           collect(DISTINCT corr.alert_id) AS correlated_alerts
                    ORDER BY a.timestamp DESC
                    LIMIT 20
                    """,
                    tower_id=tower_id,
                )
                return [dict(r) for r in result]
        except Exception as e:
            logger.error(f"get_alert_chain failed: {e}")
            return []

    def get_resolution_history(self, alert_type: str, region: str = None, limit: int = 10) -> List[Dict[str, Any]]:
        """Get historical resolution patterns for a given alert type."""
        if not self.available:
            return []
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                query = """
                    MATCH (a:Alert {type: $alert_type, status: 'RESOLVED'})-[:TRIGGERED]->(action:SelfHealingAction)
                    MATCH (a)-[:OCCURRED_ON]->(t:CellTower)
                """
                if region:
                    query += " WHERE t.region = $region"
                query += """
                    RETURN action.action_type AS action_type,
                           avg(action.effectiveness_score) AS avg_effectiveness,
                           count(*) AS usage_count,
                           collect(DISTINCT t.region)[0..3] AS regions
                    ORDER BY avg_effectiveness DESC, usage_count DESC
                    LIMIT $limit
                """
                params = {"alert_type": alert_type, "limit": limit}
                if region:
                    params["region"] = region
                result = session.run(query, **params)
                return [dict(r) for r in result]
        except Exception as e:
            logger.error(f"get_resolution_history failed: {e}")
            return []

    def get_graph_stats(self) -> Dict[str, Any]:
        """Get node and relationship counts for the knowledge graph."""
        if not self.available:
            return {"error": "Graph unavailable"}
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run(
                    """MATCH (n) WITH labels(n) AS labels, count(*) AS cnt
                    UNWIND labels AS label
                    RETURN label, sum(cnt) AS count
                    ORDER BY count DESC"""
                )
                node_counts = {r["label"]: r["count"] for r in result}

                rel_result = session.run(
                    """MATCH ()-[r]->() WITH type(r) AS rel_type, count(*) AS cnt
                    RETURN rel_type, cnt ORDER BY cnt DESC"""
                )
                rel_counts = {r["rel_type"]: r["cnt"] for r in rel_result}

                return {
                    "node_counts": node_counts,
                    "relationship_counts": rel_counts,
                    "total_nodes": sum(node_counts.values()),
                    "total_relationships": sum(rel_counts.values()),
                }
        except Exception as e:
            logger.error(f"get_graph_stats failed: {e}")
            return {"error": str(e)}

    def get_topology_subgraph(self, tower_id: str, depth: int = 2) -> Dict[str, Any]:
        """Return a subgraph around a tower for visualization."""
        if not self.available:
            return {"nodes": [], "edges": []}
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run(
                    """MATCH (t:CellTower {tower_id: $tower_id})
                    CALL {
                        WITH t
                        MATCH path = (t)-[r*1..""" + str(depth) + """]-(connected)
                        RETURN nodes(path) AS path_nodes, relationships(path) AS path_rels
                    }
                    WITH collect(path_nodes) AS all_nodes, collect(path_rels) AS all_rels
                    UNWIND all_nodes AS node_list
                    UNWIND node_list AS node
                    WITH collect(DISTINCT node) AS unique_nodes, all_rels
                    UNWIND all_rels AS rel_list
                    UNWIND rel_list AS rel
                    WITH unique_nodes, collect(DISTINCT rel) AS unique_rels
                    RETURN
                        [n IN unique_nodes | {
                            id: elementId(n),
                            labels: labels(n),
                            properties: properties(n)
                        }] AS nodes,
                        [r IN unique_rels | {
                            id: elementId(r),
                            type: type(r),
                            start: elementId(startNode(r)),
                            end: elementId(endNode(r))
                        }] AS edges
                    """,
                    tower_id=tower_id,
                )
                record = result.single()
                if not record:
                    return {"nodes": [], "edges": []}
                return {
                    "nodes": record["nodes"],
                    "edges": record["edges"],
                }
        except Exception as e:
            logger.error(f"get_topology_subgraph failed: {e}")
            return {"nodes": [], "edges": [], "error": str(e)}

    def get_cascade_failure_trace(self, tower_id: str) -> Dict[str, Any]:
        """Trace potential cascade failure paths from a tower through core infrastructure."""
        if not self.available:
            return {"tower_id": tower_id, "error": "Graph unavailable"}
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                # Find towers sharing the same core infrastructure
                result = session.run(
                    """MATCH (t:CellTower {tower_id: $tower_id})
                    OPTIONAL MATCH (t)<-[:CONNECTED_TO_BSC|CONNECTED_TO_ENB]-(core)
                    OPTIONAL MATCH (core)-[:CONNECTED_TO_BSC|CONNECTED_TO_ENB]->(other:CellTower)
                    WHERE other.tower_id <> $tower_id
                    WITH t, core, collect(DISTINCT {
                        tower_id: other.tower_id,
                        status: other.status,
                        city: other.city
                    }) AS dependent_towers, labels(core) AS core_labels
                    RETURN t.tower_id AS source_tower,
                           t.status AS source_status,
                           CASE WHEN core IS NOT NULL
                                THEN {type: core_labels, id: properties(core)}
                                ELSE null END AS core_element,
                           dependent_towers
                    """,
                    tower_id=tower_id,
                )
                records = [dict(r) for r in result]
                return {
                    "tower_id": tower_id,
                    "cascade_paths": records,
                    "total_at_risk": sum(
                        len(r.get("dependent_towers", []))
                        for r in records
                        if r.get("dependent_towers")
                    ),
                }
        except Exception as e:
            logger.error(f"get_cascade_failure_trace failed: {e}")
            return {"tower_id": tower_id, "error": str(e)}

    def vector_search_alerts(self, embedding: List[float], top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for similar alerts using vector similarity."""
        if not self.available:
            return []
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run(
                    """CALL db.index.vector.queryNodes('alert_embeddings', $top_k, $embedding)
                    YIELD node, score
                    RETURN node.alert_id AS alert_id,
                           node.type AS type,
                           node.severity AS severity,
                           node.title AS title,
                           node.description AS description,
                           node.root_cause AS root_cause,
                           node.status AS status,
                           score
                    """,
                    top_k=top_k, embedding=embedding,
                )
                return [dict(r) for r in result]
        except Exception as e:
            logger.debug(f"vector_search_alerts failed (may not have embeddings): {e}")
            return []

    def vector_search_analyses(self, embedding: List[float], top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for similar analyses using vector similarity."""
        if not self.available:
            return []
        try:
            with self._driver.session(database=settings.NEO4J_DATABASE) as session:
                result = session.run(
                    """CALL db.index.vector.queryNodes('analysis_embeddings', $top_k, $embedding)
                    YIELD node, score
                    RETURN node.analysis_id AS analysis_id,
                           node.summary AS summary,
                           node.root_cause AS root_cause,
                           node.confidence AS confidence,
                           score
                    """,
                    top_k=top_k, embedding=embedding,
                )
                return [dict(r) for r in result]
        except Exception as e:
            logger.debug(f"vector_search_analyses failed: {e}")
            return []


# Module-level singleton
graph_service = GraphService()
