"""Core network element endpoints (data centers, MSCs, SGWs, PGWs, MMEs, HLRs, SMSCs)."""
import logging
import random
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from ..config import settings
from ..database import get_db
from .deps import safe_error_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Core Network"])


# ===== GEOGRAPHIC CONSTANTS =====

GEOGRAPHIC_REGIONS = ["USA", "CANADA", "IRELAND", "UK", "EUROPE", "AFRICA", "MIDDLE_EAST", "APAC", "AUSTRALIA_NZ"]

REGION_PROVIDERS = {
    "USA": ["StarLink Mobile", "Liberty Wireless", "Eagle Telecom", "Frontier Connect"],
    "CANADA": ["Maple Communications", "Northern Bell", "Aurora Wireless", "Pacific Link"],
    "IRELAND": ["Celtic Mobile", "Emerald Telecom", "Shannon Communications", "Dublin Connect"],
    "UK": ["Crown Mobile", "Thames Telecom", "Highland Communications", "London Link"],
    "EUROPE": ["EuroTel", "Continental Mobile", "Alpine Communications", "Nordic Connect"],
    "AFRICA": ["Savanna Mobile", "Sahara Telecom", "Victoria Communications", "Cairo Connect"],
    "MIDDLE_EAST": ["Desert Mobile", "Oasis Telecom", "Gulf Communications", "Emirates Connect"],
    "APAC": ["Pacific Mobile", "Dragon Telecom", "Lotus Communications", "Sakura Connect"],
    "AUSTRALIA_NZ": ["Outback Mobile", "Southern Cross Telecom", "Kiwi Communications", "Pacific Connect"],
}

REGION_DC_CITIES = {
    "USA": [("New York", "US", 40.7128, -74.0060), ("Los Angeles", "US", 34.0522, -118.2437), ("Chicago", "US", 41.8781, -87.6298), ("Dallas", "US", 32.7767, -96.7970)],
    "CANADA": [("Toronto", "CA", 43.6532, -79.3832), ("Vancouver", "CA", 49.2827, -123.1207), ("Montreal", "CA", 45.5017, -73.5673)],
    "IRELAND": [("Dublin", "IE", 53.3498, -6.2603), ("Cork", "IE", 51.8985, -8.4756)],
    "UK": [("London", "GB", 51.5074, -0.1278), ("Manchester", "GB", 53.4808, -2.2426), ("Edinburgh", "GB", 55.9533, -3.1883)],
    "EUROPE": [("Frankfurt", "DE", 50.1109, 8.6821), ("Paris", "FR", 48.8566, 2.3522), ("Amsterdam", "NL", 52.3676, 4.9041)],
    "AFRICA": [("Johannesburg", "ZA", -26.2041, 28.0473), ("Cairo", "EG", 30.0444, 31.2357), ("Lagos", "NG", 6.5244, 3.3792)],
    "MIDDLE_EAST": [("Dubai", "AE", 25.2048, 55.2708), ("Riyadh", "SA", 24.7136, 46.6753)],
    "APAC": [("Singapore", "SG", 1.3521, 103.8198), ("Tokyo", "JP", 35.6762, 139.6503), ("Hong Kong", "HK", 22.3193, 114.1694), ("Mumbai", "IN", 19.0760, 72.8777)],
    "AUSTRALIA_NZ": [("Sydney", "AU", -33.8688, 151.2093), ("Melbourne", "AU", -37.8136, 144.9631), ("Auckland", "NZ", -36.8485, 174.7633)],
}


# ===== CORE NETWORK ENDPOINTS =====

@router.get(f"{settings.API_V1_STR}/core-network/summary")
def get_core_network_summary(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get summary statistics for all core network elements"""

    # Generate deterministic data
    random.seed(42)

    # Filter regions and providers
    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    summary = {
        "total_data_centers": 0,
        "total_mscs": 0,
        "total_sgws": 0,
        "total_pgws": 0,
        "total_mmes": 0,
        "total_hlrs": 0,
        "total_smscs": 0,
        "health_summary": {
            "operational": 0,
            "degraded": 0,
            "maintenance": 0,
            "failed": 0,
        },
        "by_region": {},
    }

    for reg in regions:
        reg_providers = [provider] if provider and provider in REGION_PROVIDERS.get(reg, []) else REGION_PROVIDERS.get(reg, [])

        # Count elements per region
        dc_count = len(REGION_DC_CITIES.get(reg, []))
        msc_count = dc_count * 2
        sgw_count = dc_count * 3
        pgw_count = dc_count * 2
        mme_count = dc_count * 4
        hlr_count = dc_count * 2
        smsc_count = dc_count * 2

        summary["total_data_centers"] += dc_count
        summary["total_mscs"] += msc_count
        summary["total_sgws"] += sgw_count
        summary["total_pgws"] += pgw_count
        summary["total_mmes"] += mme_count
        summary["total_hlrs"] += hlr_count
        summary["total_smscs"] += smsc_count

        # Generate health statuses
        total_elements = dc_count + msc_count + sgw_count + pgw_count + mme_count + hlr_count + smsc_count
        random.seed(hash(reg) + 42)
        operational = int(total_elements * 0.85)
        degraded = int(total_elements * 0.08)
        maintenance = int(total_elements * 0.05)
        failed = total_elements - operational - degraded - maintenance

        summary["health_summary"]["operational"] += operational
        summary["health_summary"]["degraded"] += degraded
        summary["health_summary"]["maintenance"] += maintenance
        summary["health_summary"]["failed"] += max(0, failed)

        summary["by_region"][reg] = {
            "data_centers": dc_count,
            "mscs": msc_count,
            "sgws": sgw_count,
            "pgws": pgw_count,
            "mmes": mme_count,
            "hlrs": hlr_count,
            "smscs": smsc_count,
            "providers": reg_providers,
        }

    return summary


@router.get(f"{settings.API_V1_STR}/core-network/data-centers")
def get_data_centers(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all data centers (CHQs) with their hosted elements"""

    data_centers = []
    dc_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:  # 2 DCs per city per provider
                random.seed(hash(f"{city}-{prov}") + 42)

                # Determine status
                status_roll = random.random()
                if status_roll < 0.85:
                    status = "operational"
                elif status_roll < 0.93:
                    status = "degraded"
                elif status_roll < 0.98:
                    status = "maintenance"
                else:
                    status = "failed"

                dc = {
                    "dc_id": f"DC-{reg[:3]}-{dc_id_counter:04d}",
                    "region": reg,
                    "provider": prov,
                    "name": f"{city} {prov} Data Center",
                    "location": f"{city}, {country}",
                    "city": city,
                    "country": country,
                    "latitude": lat + random.uniform(-0.1, 0.1),
                    "longitude": lon + random.uniform(-0.1, 0.1),
                    "tier": random.choice(["Tier 3", "Tier 3", "Tier 4", "Tier 4"]),
                    "status": status,

                    # Infrastructure
                    "total_rack_units": random.randint(500, 2000),
                    "used_rack_units": random.randint(300, 1500),
                    "power_capacity_mw": round(random.uniform(5, 25), 1),
                    "current_power_mw": round(random.uniform(3, 20), 1),
                    "cooling_capacity_mw": round(random.uniform(3, 15), 1),
                    "pue": round(random.uniform(1.2, 1.8), 2),

                    # Network Elements Hosted
                    "hosted_elements": {
                        "mscs": random.randint(1, 4),
                        "sgws": random.randint(2, 6),
                        "pgws": random.randint(1, 4),
                        "mmes": random.randint(2, 8),
                        "hlrs": random.randint(1, 3),
                        "smscs": random.randint(1, 3),
                    },

                    # Connectivity
                    "network_uplinks_gbps": random.choice([100, 200, 400, 800]),
                    "current_network_utilization_percent": round(random.uniform(30, 80), 1),
                    "connected_regions": random.sample([r for r in GEOGRAPHIC_REGIONS if r != reg], min(3, len(GEOGRAPHIC_REGIONS) - 1)),

                    # Hardware
                    "total_servers": random.randint(200, 1000),
                    "active_servers": random.randint(180, 950),
                    "avg_cpu_utilization": round(random.uniform(35, 75), 1),
                    "avg_memory_utilization": round(random.uniform(40, 80), 1),
                    "avg_storage_utilization": round(random.uniform(50, 85), 1),

                    # Environmental
                    "avg_temperature_celsius": round(random.uniform(18, 24), 1),
                    "avg_humidity_percent": round(random.uniform(40, 55), 1),
                    "ups_status": random.choice(["online", "online", "online", "on_battery", "bypass"]),
                    "generator_status": random.choice(["standby", "standby", "standby", "running", "maintenance"]),

                    # Timestamps
                    "commissioned_date": (datetime.now() - timedelta(days=random.randint(365, 3650))).isoformat(),
                    "last_maintenance": (datetime.now() - timedelta(days=random.randint(7, 90))).isoformat(),
                }

                data_centers.append(dc)
                dc_id_counter += 1

    return {
        "total": len(data_centers),
        "data_centers": data_centers,
    }


@router.get(f"{settings.API_V1_STR}/core-network/mscs")
def get_mscs(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Mobile Switching Centers (MSCs)"""

    mscs = []
    msc_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 2 MSCs per data center location
                for i in range(2):
                    random.seed(hash(f"msc-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_calls = random.randint(50000, 200000)
                    active_calls = int(max_calls * random.uniform(0.3, 0.85))

                    msc = {
                        "msc_id": f"MSC-{reg[:3]}-{msc_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} MSC-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_call_capacity": max_calls,
                        "active_calls": active_calls,
                        "call_utilization_percent": round((active_calls / max_calls) * 100, 1),
                        "max_subscribers": max_calls * 10,
                        "registered_subscribers": int(max_calls * 10 * random.uniform(0.6, 0.9)),

                        # Performance
                        "call_setup_success_rate": round(random.uniform(97, 99.9), 2),
                        "call_completion_rate": round(random.uniform(95, 99.5), 2),
                        "avg_call_duration_seconds": round(random.uniform(120, 300), 0),
                        "handover_success_rate": round(random.uniform(96, 99.8), 2),
                        "failed_calls_24h": random.randint(50, 500),

                        # Hardware
                        "cpu_utilization": round(random.uniform(30, 75), 1),
                        "memory_utilization": round(random.uniform(40, 80), 1),
                        "disk_utilization": round(random.uniform(45, 75), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(30, 365))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 15))).isoformat(),
                    }

                    mscs.append(msc)
                    msc_id_counter += 1

    return {"total": len(mscs), "mscs": mscs}


@router.get(f"{settings.API_V1_STR}/core-network/sgws")
def get_sgws(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Serving Gateways (S-GWs)"""

    sgws = []
    sgw_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 3 SGWs per data center location
                for i in range(3):
                    random.seed(hash(f"sgw-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_bearers = random.randint(100000, 500000)
                    active_bearers = int(max_bearers * random.uniform(0.4, 0.85))
                    max_throughput = random.uniform(40, 100)

                    sgw = {
                        "sgw_id": f"SGW-{reg[:3]}-{sgw_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} S-GW-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_bearers": max_bearers,
                        "active_bearers": active_bearers,
                        "bearer_utilization_percent": round((active_bearers / max_bearers) * 100, 1),
                        "max_throughput_gbps": round(max_throughput, 1),
                        "current_throughput_gbps": round(max_throughput * random.uniform(0.3, 0.8), 2),

                        # Performance
                        "gtp_tunnel_setup_success_rate": round(random.uniform(98, 99.95), 2),
                        "avg_latency_ms": round(random.uniform(5, 25), 1),
                        "packet_loss_rate": round(random.uniform(0.01, 0.5), 3),
                        "failed_bearer_setups_24h": random.randint(20, 300),

                        # Hardware
                        "cpu_utilization": round(random.uniform(35, 80), 1),
                        "memory_utilization": round(random.uniform(40, 75), 1),
                        "network_utilization_percent": round(random.uniform(30, 70), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(30, 180))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    sgws.append(sgw)
                    sgw_id_counter += 1

    return {"total": len(sgws), "sgws": sgws}


@router.get(f"{settings.API_V1_STR}/core-network/pgws")
def get_pgws(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Packet Data Network Gateways (P-GWs)"""

    pgws = []
    pgw_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 2 PGWs per data center location
                for i in range(2):
                    random.seed(hash(f"pgw-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_sessions = random.randint(200000, 1000000)
                    active_sessions = int(max_sessions * random.uniform(0.35, 0.8))
                    max_throughput = random.uniform(100, 400)
                    total_ips = random.randint(500000, 2000000)

                    pgw = {
                        "pgw_id": f"PGW-{reg[:3]}-{pgw_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} P-GW-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_sessions": max_sessions,
                        "active_sessions": active_sessions,
                        "session_utilization_percent": round((active_sessions / max_sessions) * 100, 1),
                        "max_throughput_gbps": round(max_throughput, 1),
                        "current_throughput_gbps": round(max_throughput * random.uniform(0.25, 0.75), 2),

                        # Performance
                        "session_setup_success_rate": round(random.uniform(98, 99.9), 2),
                        "avg_latency_ms": round(random.uniform(8, 35), 1),
                        "packet_loss_rate": round(random.uniform(0.01, 0.3), 3),
                        "failed_sessions_24h": random.randint(50, 500),

                        # IP Pool
                        "total_ip_pool": total_ips,
                        "assigned_ips": int(total_ips * random.uniform(0.5, 0.85)),
                        "ip_utilization_percent": round(random.uniform(50, 85), 1),

                        # Hardware
                        "cpu_utilization": round(random.uniform(35, 75), 1),
                        "memory_utilization": round(random.uniform(40, 80), 1),
                        "network_utilization_percent": round(random.uniform(35, 75), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(30, 180))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    pgws.append(pgw)
                    pgw_id_counter += 1

    return {"total": len(pgws), "pgws": pgws}


@router.get(f"{settings.API_V1_STR}/core-network/mmes")
def get_mmes(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Mobility Management Entities (MMEs)"""

    mmes = []
    mme_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 4 MMEs per data center location
                for i in range(4):
                    random.seed(hash(f"mme-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_ues = random.randint(100000, 500000)
                    connected_ues = int(max_ues * random.uniform(0.4, 0.85))

                    mme = {
                        "mme_id": f"MME-{reg[:3]}-{mme_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} MME-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_ue_capacity": max_ues,
                        "connected_ues": connected_ues,
                        "ue_utilization_percent": round((connected_ues / max_ues) * 100, 1),
                        "max_enbs": random.randint(500, 2000),
                        "connected_enbs_count": random.randint(300, 1500),

                        # Performance
                        "attach_success_rate": round(random.uniform(97, 99.9), 2),
                        "handover_success_rate": round(random.uniform(96, 99.8), 2),
                        "paging_success_rate": round(random.uniform(98, 99.95), 2),
                        "avg_attach_latency_ms": round(random.uniform(50, 200), 1),
                        "failed_attaches_24h": random.randint(100, 1000),

                        # Hardware
                        "cpu_utilization": round(random.uniform(35, 75), 1),
                        "memory_utilization": round(random.uniform(40, 80), 1),
                        "signaling_load_percent": round(random.uniform(30, 70), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(30, 180))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    mmes.append(mme)
                    mme_id_counter += 1

    return {"total": len(mmes), "mmes": mmes}


@router.get(f"{settings.API_V1_STR}/core-network/hlrs")
def get_hlrs(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all Home Location Registers (HLRs)"""

    hlrs = []
    hlr_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 2 HLRs per data center location
                for i in range(2):
                    random.seed(hash(f"hlr-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.90 else "degraded" if status_roll < 0.96 else "maintenance" if status_roll < 0.99 else "failed"

                    max_subs = random.randint(1000000, 10000000)
                    active_subs = int(max_subs * random.uniform(0.6, 0.9))

                    hlr = {
                        "hlr_id": f"HLR-{reg[:3]}-{hlr_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} HLR-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_subscribers": max_subs,
                        "active_subscribers": active_subs,
                        "subscriber_utilization": round((active_subs / max_subs) * 100, 1),

                        # Performance
                        "query_rate_per_second": random.randint(5000, 50000),
                        "avg_response_time_ms": round(random.uniform(2, 15), 1),
                        "failed_queries_24h": random.randint(10, 200),
                        "location_update_rate": random.randint(1000, 10000),

                        # Replication
                        "replication_status": random.choice(["synced", "synced", "synced", "syncing", "out_of_sync"]),
                        "replica_lag_ms": random.randint(0, 100) if random.random() > 0.1 else random.randint(100, 500),

                        # Hardware
                        "cpu_utilization": round(random.uniform(30, 70), 1),
                        "memory_utilization": round(random.uniform(45, 85), 1),
                        "disk_utilization": round(random.uniform(50, 80), 1),

                        # Timestamps
                        "last_backup": (datetime.now() - timedelta(hours=random.randint(1, 24))).isoformat(),
                        "last_sync": (datetime.now() - timedelta(minutes=random.randint(1, 30))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    hlrs.append(hlr)
                    hlr_id_counter += 1

    return {"total": len(hlrs), "hlrs": hlrs}


@router.get(f"{settings.API_V1_STR}/core-network/smscs")
def get_smscs(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all SMS Centers (SMSCs)"""

    smscs = []
    smsc_id_counter = 1

    regions = [region] if region and region in GEOGRAPHIC_REGIONS else GEOGRAPHIC_REGIONS

    for reg in regions:
        cities = REGION_DC_CITIES.get(reg, [])
        reg_providers = REGION_PROVIDERS.get(reg, [])

        if provider and provider in reg_providers:
            reg_providers = [provider]

        for city, country, lat, lon in cities:
            for prov in reg_providers[:2]:
                # 2 SMSCs per data center location
                for i in range(2):
                    random.seed(hash(f"smsc-{city}-{prov}-{i}") + 42)

                    status_roll = random.random()
                    status = "operational" if status_roll < 0.88 else "degraded" if status_roll < 0.95 else "maintenance" if status_roll < 0.99 else "failed"

                    max_tps = random.randint(5000, 50000)
                    current_tps = int(max_tps * random.uniform(0.3, 0.8))
                    max_queue = random.randint(100000, 1000000)

                    smsc = {
                        "smsc_id": f"SMSC-{reg[:3]}-{smsc_id_counter:04d}",
                        "region": reg,
                        "provider": prov,
                        "name": f"{city} SMSC-{i+1}",
                        "location": f"{city}, {country}",
                        "status": status,

                        # Capacity
                        "max_tps": max_tps,
                        "current_tps": current_tps,
                        "tps_utilization_percent": round((current_tps / max_tps) * 100, 1),
                        "queue_depth": random.randint(100, 50000),
                        "max_queue_depth": max_queue,

                        # Performance
                        "delivery_success_rate": round(random.uniform(97, 99.9), 2),
                        "avg_delivery_time_ms": round(random.uniform(500, 5000), 0),
                        "pending_messages": random.randint(1000, 100000),
                        "failed_messages_24h": random.randint(100, 5000),

                        # Hardware
                        "cpu_utilization": round(random.uniform(30, 70), 1),
                        "memory_utilization": round(random.uniform(40, 75), 1),
                        "storage_utilization": round(random.uniform(35, 70), 1),

                        # Timestamps
                        "last_restart": (datetime.now() - timedelta(days=random.randint(7, 90))).isoformat(),
                        "last_health_check": (datetime.now() - timedelta(minutes=random.randint(1, 10))).isoformat(),
                    }

                    smscs.append(smsc)
                    smsc_id_counter += 1

    return {"total": len(smscs), "smscs": smscs}


@router.get(f"{settings.API_V1_STR}/core-network/all")
def get_all_core_network_elements(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    db: Session = Depends(get_db)
):
    """Get all core network elements in one call"""
    return {
        "summary": get_core_network_summary(region, provider, db),
        "data_centers": get_data_centers(region, provider, db),
        "mscs": get_mscs(region, provider, db),
        "sgws": get_sgws(region, provider, db),
        "pgws": get_pgws(region, provider, db),
        "mmes": get_mmes(region, provider, db),
        "hlrs": get_hlrs(region, provider, db),
        "smscs": get_smscs(region, provider, db),
    }
