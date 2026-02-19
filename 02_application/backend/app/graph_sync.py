"""
Graph Sync Pipeline - Orchestrates initial bulk load from PostgreSQL to Neo4j.

This module reads all network topology, alerts, actions, and analyses from
PostgreSQL and materializes them into the Neo4j knowledge graph.

PostgreSQL remains the source of truth; Neo4j is a materialized relationship
view optimized for graph traversal queries.
"""

import logging
from datetime import datetime
from typing import Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import select

from .database import SessionLocal
from .models import (
    CellTowerModel, DataCenterModel,
    MSCModel, SGWModel, PGWModel, MMEModel, HLRModel, SMSCModel,
    AlertModel, SelfHealingActionModel, AIAlertAnalysisModel,
)
from .graph_service import graph_service

logger = logging.getLogger(__name__)


class GraphSyncPipeline:
    """Orchestrates bulk synchronization from PostgreSQL to Neo4j."""

    def __init__(self):
        self.stats: Dict[str, Any] = {}

    def run_full_sync(self) -> Dict[str, Any]:
        """Run the complete sync pipeline. Returns sync statistics."""
        start = datetime.utcnow()
        logger.info("Starting full graph sync from PostgreSQL to Neo4j...")

        if not graph_service.available:
            msg = "Graph service not available – skipping sync"
            logger.warning(msg)
            return {"status": "skipped", "reason": msg}

        db = SessionLocal()
        try:
            self.stats = {
                "started_at": start.isoformat(),
                "steps": {},
            }

            # Step 1: Load CellTower nodes + Region/City
            self._sync_towers(db)

            # Step 2: Load DataCenter nodes
            self._sync_datacenters(db)

            # Step 3: Load core network elements
            self._sync_core_elements(db)

            # Step 4: Create hosting edges (DC -> core elements)
            self._sync_hosting_edges(db)

            # Step 5: Create connectivity edges (core element -> core element / tower)
            self._sync_connectivity_edges(db)

            # Step 6: Load alerts
            self._sync_alerts(db)

            # Step 7: Load self-healing actions
            self._sync_actions(db)

            # Step 8: Load AI analyses
            self._sync_analyses(db)

            elapsed = (datetime.utcnow() - start).total_seconds()
            self.stats["elapsed_seconds"] = elapsed
            self.stats["status"] = "completed"
            logger.info(f"Graph sync completed in {elapsed:.1f}s")

        except Exception as e:
            elapsed = (datetime.utcnow() - start).total_seconds()
            self.stats["elapsed_seconds"] = elapsed
            self.stats["status"] = "error"
            self.stats["error"] = str(e)
            logger.error(f"Graph sync failed: {e}")
        finally:
            db.close()

        return self.stats

    # ------------------------------------------------------------------
    # Individual sync steps
    # ------------------------------------------------------------------

    def _sync_towers(self, db: Session):
        """Load all towers and create neighbor edges."""
        towers_query = select(CellTowerModel)
        towers = db.execute(towers_query).scalars().all()

        tower_dicts = []
        for t in towers:
            tower_dicts.append({
                "tower_id": t.tower_id,
                "site_id": t.site_id,
                "region": t.region or "Unknown",
                "city": t.city or "Unknown",
                "country": t.country or "Unknown",
                "latitude": t.latitude,
                "longitude": t.longitude,
                "status": t.status or "unknown",
                "sla_tier": t.sla_tier,
                "technology": t.technology or [],
                "manufacturer": t.manufacturer,
                "hardware_model": t.hardware_model,
                "capacity": t.capacity or 0,
                "backhaul_type": t.backhaul_type,
                "has_redundancy": t.has_redundancy or False,
                "site_type": t.site_type,
                "coverage_radius_km": t.coverage_radius_km,
                "elevation_m": t.elevation_m,
                "neighbor_towers": t.neighbor_towers or [],
            })

        node_count = graph_service.bulk_load_towers(tower_dicts)
        edge_count = graph_service.bulk_create_neighbor_edges(tower_dicts)
        self.stats["steps"]["towers"] = {
            "nodes": node_count,
            "neighbor_edges": edge_count,
        }
        logger.info(f"Synced {node_count} towers, {edge_count} neighbor edges")

    def _sync_datacenters(self, db: Session):
        """Load all data centers."""
        dc_query = select(DataCenterModel)
        dcs = db.execute(dc_query).scalars().all()

        dc_dicts = []
        for dc in dcs:
            dc_dicts.append({
                "dc_id": dc.dc_id,
                "name": dc.name,
                "region": dc.region or "Unknown",
                "city": dc.city or "Unknown",
                "country": dc.country or "Unknown",
                "tier": dc.tier,
                "status": dc.status or "operational",
                "latitude": dc.latitude,
                "longitude": dc.longitude,
                "hosted_mscs": dc.hosted_mscs or [],
                "hosted_sgws": dc.hosted_sgws or [],
                "hosted_pgws": dc.hosted_pgws or [],
                "hosted_mmes": dc.hosted_mmes or [],
                "hosted_hlrs": dc.hosted_hlrs or [],
                "hosted_smscs": dc.hosted_smscs or [],
            })

        count = graph_service.bulk_load_datacenters(dc_dicts)
        self.stats["steps"]["datacenters"] = {"nodes": count}

        # Store dc_dicts for hosting edge creation
        self._dc_dicts = dc_dicts

    def _sync_core_elements(self, db: Session):
        """Load all core network elements."""
        mscs = [{"msc_id": m.msc_id, "name": m.name, "region": m.region or "Unknown",
                  "status": m.status, "location": m.location,
                  "connected_bscs": m.connected_bscs or [],
                  "connected_hlrs": m.connected_hlrs or [],
                  "connected_smscs": m.connected_smscs or []}
                 for m in db.execute(select(MSCModel)).scalars().all()]

        sgws = [{"sgw_id": s.sgw_id, "name": s.name, "region": s.region or "Unknown",
                  "status": s.status, "location": s.location,
                  "connected_mmes": s.connected_mmes or [],
                  "connected_pgws": s.connected_pgws or [],
                  "connected_enbs": s.connected_enbs or []}
                 for s in db.execute(select(SGWModel)).scalars().all()]

        pgws = [{"pgw_id": p.pgw_id, "name": p.name, "region": p.region or "Unknown",
                  "status": p.status, "location": p.location,
                  "connected_sgws": p.connected_sgws or []}
                 for p in db.execute(select(PGWModel)).scalars().all()]

        mmes = [{"mme_id": m.mme_id, "name": m.name, "region": m.region or "Unknown",
                  "status": m.status, "location": m.location,
                  "connected_enbs": m.connected_enbs or [],
                  "connected_sgws": m.connected_sgws or [],
                  "connected_pgws": m.connected_pgws or []}
                 for m in db.execute(select(MMEModel)).scalars().all()]

        hlrs = [{"hlr_id": h.hlr_id, "name": h.name, "region": h.region or "Unknown",
                  "status": h.status,
                  "connected_mscs": h.connected_mscs or []}
                 for h in db.execute(select(HLRModel)).scalars().all()]

        smscs = [{"smsc_id": s.smsc_id, "name": s.name, "region": s.region or "Unknown",
                   "status": s.status,
                   "connected_hlrs": s.connected_hlrs or []}
                  for s in db.execute(select(SMSCModel)).scalars().all()]

        counts = graph_service.bulk_load_core_elements(mscs, sgws, pgws, mmes, hlrs, smscs)
        self.stats["steps"]["core_elements"] = counts

        # Store for connectivity edge creation
        self._mscs = mscs
        self._sgws = sgws
        self._pgws = pgws
        self._mmes = mmes
        self._hlrs = hlrs
        self._smscs = smscs

    def _sync_hosting_edges(self, db: Session):
        """Create HOSTS edges from datacenter hosted_* arrays."""
        dc_dicts = getattr(self, "_dc_dicts", [])
        count = graph_service.bulk_create_hosting_edges(dc_dicts)
        self.stats["steps"]["hosting_edges"] = count

    def _sync_connectivity_edges(self, db: Session):
        """Create CONNECTED_TO_* edges."""
        count = graph_service.bulk_create_connectivity_edges(
            getattr(self, "_mscs", []),
            getattr(self, "_sgws", []),
            getattr(self, "_pgws", []),
            getattr(self, "_mmes", []),
            getattr(self, "_hlrs", []),
            getattr(self, "_smscs", []),
        )
        self.stats["steps"]["connectivity_edges"] = count

    def _sync_alerts(self, db: Session):
        """Load all alerts."""
        alerts_query = select(AlertModel).order_by(AlertModel.timestamp.desc()).limit(5000)
        alerts = db.execute(alerts_query).scalars().all()

        alert_dicts = []
        for a in alerts:
            alert_dicts.append({
                "alert_id": a.alert_id,
                "tower_id": a.tower_id,
                "type": a.type,
                "severity": a.severity,
                "status": a.status,
                "title": a.title,
                "description": a.description,
                "timestamp": a.timestamp.isoformat() if a.timestamp else "",
                "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
                "impacted_users": a.impacted_users or 0,
                "root_cause": a.root_cause,
            })

        count = graph_service.bulk_load_alerts(alert_dicts)
        self.stats["steps"]["alerts"] = count

    def _sync_actions(self, db: Session):
        """Load all self-healing actions."""
        actions_query = select(SelfHealingActionModel).order_by(
            SelfHealingActionModel.start_time.desc()
        ).limit(5000)
        actions = db.execute(actions_query).scalars().all()

        action_dicts = []
        for a in actions:
            action_dicts.append({
                "action_id": a.action_id,
                "tower_id": a.tower_id,
                "alert_id": a.alert_id,
                "action_type": a.action_type,
                "status": a.status,
                "description": a.description,
                "start_time": a.start_time.isoformat() if a.start_time else "",
                "end_time": a.end_time.isoformat() if a.end_time else None,
                "effectiveness_score": a.effectiveness_score,
                "automated": a.automated,
            })

        count = graph_service.bulk_load_actions(action_dicts)
        self.stats["steps"]["actions"] = count

    def _sync_analyses(self, db: Session):
        """Load AI alert analyses."""
        try:
            analyses_query = select(AIAlertAnalysisModel).order_by(
                AIAlertAnalysisModel.created_at.desc()
            ).limit(2000)
            analyses = db.execute(analyses_query).scalars().all()

            analysis_dicts = []
            for a in analyses:
                analysis_dicts.append({
                    "analysis_id": a.analysis_id,
                    "alert_id": a.alert_id,
                    "tower_id": a.tower_id,
                    "summary": a.summary,
                    "root_cause": a.root_cause,
                    "confidence": a.confidence,
                    "recommendations": a.recommendations if isinstance(a.recommendations, list) else [],
                    "timestamp": a.created_at.isoformat() if a.created_at else "",
                })

            count = graph_service.bulk_load_analyses(analysis_dicts)
            self.stats["steps"]["analyses"] = count
        except Exception as e:
            logger.warning(f"Analysis sync skipped (table may not exist): {e}")
            self.stats["steps"]["analyses"] = 0


# Module-level singleton
graph_sync_pipeline = GraphSyncPipeline()
