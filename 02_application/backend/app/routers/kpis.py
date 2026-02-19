"""KPI metrics endpoints."""
import logging
import time
from datetime import datetime, timedelta
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func, text

from ..config import settings
from ..database import get_db
from ..models import CellTowerModel, KPIMetricsModel
from ..schemas import (
    KPIMetrics, KPIMetricsCreate, KPIMetricsListResponse,
    GenerateKPIsRequest,
)
from ..generator import generate_kpi_metrics
from .deps import safe_error_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=["KPIs"])


@router.post(f"{settings.API_V1_STR}/generate/kpis", response_model=dict)
def generate_kpis(
    request: GenerateKPIsRequest,
    regenerate: bool = Query(False, description="Clear existing KPIs before generating new ones"),
    db: Session = Depends(get_db),
):
    """Generate KPI metrics for towers (can be triggered by NiFi scheduler)"""
    try:
        start_time = time.time()

        # Clear existing KPIs if regenerate is True
        if regenerate:
            db.execute(KPIMetricsModel.__table__.delete())
            db.commit()

        # Get tower IDs
        if request.tower_ids:
            tower_ids = request.tower_ids
        else:
            query = select(CellTowerModel.tower_id)
            result = db.execute(query)
            tower_ids = [row[0] for row in result.all()]

        if not tower_ids:
            raise HTTPException(status_code=400, detail="No towers found. Generate towers first.")

        # Generate KPIs for each tower using bulk insert
        kpi_batch = []
        for tower_id in tower_ids:
            for i in range(request.count):
                timestamp = datetime.now() - timedelta(minutes=i * 5)
                kpi_data = generate_kpi_metrics(tower_id, timestamp)
                kpi_batch.append(kpi_data)

        # Bulk insert all KPIs at once
        if kpi_batch:
            # Assign IDs manually for bulk insert performance
            for idx, kpi in enumerate(kpi_batch, start=1):
                kpi['id'] = idx

            db.execute(
                KPIMetricsModel.__table__.insert(),
                kpi_batch
            )
            db.commit()

        elapsed = time.time() - start_time
        total_generated = len(kpi_batch)

        return {
            "status": "success",
            "message": f"Generated {total_generated} KPI records in {elapsed:.2f}s",
            "count": total_generated,
            "towers": len(tower_ids),
            "elapsed_seconds": round(elapsed, 2),
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "KPI generation"))


@router.post(f"{settings.API_V1_STR}/generate/historical-kpis", response_model=dict)
def generate_historical_kpis(
    days: int = Query(60, ge=1, le=90, description="Number of days of historical data"),
    interval_minutes: int = Query(60, ge=5, le=1440, description="Interval between KPI records in minutes"),
    tower_ids: Optional[List[str]] = Query(None, description="Specific tower IDs (default: all towers)"),
    db: Session = Depends(get_db),
):
    """Generate historical KPI metrics for 60 days (or custom period) with configurable intervals"""
    try:
        start_time = time.time()

        # Get tower IDs
        if tower_ids:
            target_tower_ids = tower_ids
        else:
            query = select(CellTowerModel.tower_id)
            result = db.execute(query)
            target_tower_ids = [row[0] for row in result.all()]

        if not target_tower_ids:
            raise HTTPException(status_code=400, detail="No towers found. Generate towers first.")

        # Calculate number of records per tower
        total_minutes = days * 24 * 60
        records_per_tower = total_minutes // interval_minutes
        total_records_estimate = len(target_tower_ids) * records_per_tower

        logger.info(f"Starting historical KPI generation...")
        logger.info(f"   Towers: {len(target_tower_ids)}")
        logger.info(f"   Days: {days}, Interval: {interval_minutes}m, Records/tower: {records_per_tower}")
        logger.info(f"   Total records to generate: {total_records_estimate:,}")

        # Generate historical KPIs using bulk insert for maximum performance
        total_generated = 0
        batch_size = 50000  # Large batch for performance
        current_batch = []
        id_counter = 1  # Counter for assigning IDs manually for bulk inserts

        for tower_idx, tower_id in enumerate(target_tower_ids):
            for i in range(records_per_tower):
                # Go backwards in time from now
                minutes_ago = i * interval_minutes
                timestamp = datetime.now() - timedelta(minutes=minutes_ago)

                kpi_data = generate_kpi_metrics(tower_id, timestamp)
                # Assign ID manually for bulk insert performance
                kpi_data['id'] = id_counter
                id_counter += 1
                # Store as dict for bulk_insert_mappings (faster than creating model instances)
                current_batch.append(kpi_data)
                total_generated += 1

                # Commit in large batches for performance
                if len(current_batch) >= batch_size:
                    db.execute(
                        KPIMetricsModel.__table__.insert(),
                        current_batch
                    )
                    db.commit()

                    elapsed = time.time() - start_time
                    progress_pct = (total_generated / total_records_estimate) * 100
                    records_per_sec = total_generated / elapsed if elapsed > 0 else 0
                    remaining_records = total_records_estimate - total_generated
                    eta_seconds = remaining_records / records_per_sec if records_per_sec > 0 else 0

                    logger.info(
                        f"   Progress: {progress_pct:.1f}% ({total_generated:,}/{total_records_estimate:,} records) "
                        f"| Speed: {records_per_sec:.0f} rec/s | ETA: {eta_seconds:.0f}s"
                    )
                    current_batch = []

            # Progress update per tower
            if (tower_idx + 1) % 50 == 0:
                elapsed = time.time() - start_time
                progress_pct = (total_generated / total_records_estimate) * 100
                logger.info(f"   Processed {tower_idx + 1}/{len(target_tower_ids)} towers ({progress_pct:.1f}% complete)")

        # Commit remaining records
        if current_batch:
            db.execute(
                KPIMetricsModel.__table__.insert(),
                current_batch
            )
            db.commit()

        elapsed = time.time() - start_time
        records_per_sec = total_generated / elapsed if elapsed > 0 else 0
        logger.info(f"Completed in {elapsed:.1f}s ({records_per_sec:.0f} records/sec)")

        return {
            "status": "success",
            "message": f"Generated {total_generated} historical KPI records in {elapsed:.1f}s",
            "count": total_generated,
            "towers": len(target_tower_ids),
            "days": days,
            "interval_minutes": interval_minutes,
            "records_per_tower": records_per_tower,
            "elapsed_seconds": round(elapsed, 2),
            "records_per_second": round(records_per_sec, 0),
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "historical KPI generation"))


@router.get(f"{settings.API_V1_STR}/kpis", response_model=KPIMetricsListResponse)
def get_kpis(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return (max 1000)"),
    tower_id: Optional[str] = Query(None, description="Filter by tower ID"),
    start_time: Optional[datetime] = Query(None, description="Start timestamp"),
    end_time: Optional[datetime] = Query(None, description="End timestamp"),
    db: Session = Depends(get_db),
):
    """Get KPI metrics with pagination and filtering (for NiFi ingestion)"""
    query = select(KPIMetricsModel)

    # Apply filters
    if tower_id:
        query = query.where(KPIMetricsModel.tower_id == tower_id)
    if start_time:
        query = query.where(KPIMetricsModel.timestamp >= start_time)
    if end_time:
        query = query.where(KPIMetricsModel.timestamp <= end_time)

    # Order by timestamp descending
    query = query.order_by(KPIMetricsModel.timestamp.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.alias())
    total_result = db.execute(count_query)
    total = total_result.scalar()

    # Get paginated results
    query = query.offset(skip).limit(limit)
    result = db.execute(query)
    kpis = result.scalars().all()

    return {
        "total": total,
        "page": skip // limit + 1,
        "page_size": limit,
        "items": kpis,
    }


@router.get(f"{settings.API_V1_STR}/kpis/aggregated")
def get_aggregated_kpis(
    days: int = Query(30, ge=1, le=90, description="Number of days to aggregate"),
    granularity: str = Query("daily", description="Aggregation granularity: hourly or daily"),
    tower_id: Optional[str] = Query(None, description="Filter by tower ID"),
    db: Session = Depends(get_db),
):
    """
    Get aggregated KPI data for charting.
    Returns daily/hourly summaries instead of raw records (much smaller payload).

    Example: 30 days of daily data = ~30 records vs 720,000 raw records
    """
    # Calculate time range
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days)

    # Build aggregation query based on granularity
    # SECURITY: Whitelist allowed granularity values to prevent SQL injection
    ALLOWED_GRANULARITIES = {
        "hourly": "date_trunc('hour', timestamp)",
        "daily": "date_trunc('day', timestamp)",
    }
    if granularity not in ALLOWED_GRANULARITIES:
        granularity = "daily"  # Default to safe value
    date_trunc = ALLOWED_GRANULARITIES[granularity]

    # Build the SQL query for aggregation - use parameterized query to prevent SQL injection
    base_query = f"""
        SELECT
            {date_trunc} as period,
            COUNT(*) as record_count,
            COUNT(DISTINCT tower_id) as tower_count,
            AVG(call_setup_success_rate) as avg_call_setup_success,
            AVG(call_drop_rate) as avg_call_drop_rate,
            AVG(handover_success_rate) as avg_handover_success,
            AVG(throughput_mbps) as avg_throughput,
            AVG(avg_latency) as avg_latency,
            AVG(packet_loss_rate) as avg_packet_loss,
            AVG(active_users) as avg_active_users,
            AVG(cpu_utilization) as avg_cpu,
            AVG(memory_utilization) as avg_memory,
            AVG(temperature) as avg_temperature
        FROM kpi_metrics
        WHERE timestamp >= :start_time
          AND timestamp <= :end_time
    """

    params = {"start_time": start_time, "end_time": end_time}

    if tower_id:
        base_query += " AND tower_id = :tower_id"
        params["tower_id"] = tower_id

    base_query += f" GROUP BY {date_trunc} ORDER BY period ASC"
    query = text(base_query)

    result = db.execute(query, params)
    rows = result.fetchall()

    # Convert to list of dicts
    aggregated_data = []
    for row in rows:
        aggregated_data.append({
            "period": row[0].isoformat() if row[0] else None,
            "record_count": row[1],
            "tower_count": row[2],
            "avg_call_setup_success": round(row[3], 2) if row[3] else 0,
            "avg_call_drop_rate": round(row[4], 2) if row[4] else 0,
            "avg_handover_success": round(row[5], 2) if row[5] else 0,
            "avg_throughput": round(row[6], 2) if row[6] else 0,
            "avg_latency": round(row[7], 2) if row[7] else 0,
            "avg_packet_loss": round(row[8], 2) if row[8] else 0,
            "avg_active_users": round(row[9], 0) if row[9] else 0,
            "avg_cpu": round(row[10], 2) if row[10] else 0,
            "avg_memory": round(row[11], 2) if row[11] else 0,
            "avg_temperature": round(row[12], 2) if row[12] else 0,
        })

    return {
        "days": days,
        "granularity": granularity,
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "data_points": len(aggregated_data),
        "items": aggregated_data,
    }
