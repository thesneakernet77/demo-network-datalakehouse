"""
Seed script for datacenter and core network element data.
Run this to populate the database with sample datacenters and their components.
"""
import random
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import (
    DataCenterModel, MSCModel, SGWModel, PGWModel, MMEModel, HLRModel, SMSCModel
)

DATABASE_URL = "postgresql://telco_user:telco_secure_pass_2024@localhost:5432/telco_network"

# Sample datacenter configurations
DATACENTER_CONFIGS = [
    {"name": "NYC-DC-01", "city": "New York", "country": "USA", "region": "USA", "tier": "Tier-3"},
    {"name": "LAX-DC-01", "city": "Los Angeles", "country": "USA", "region": "USA", "tier": "Tier-3"},
    {"name": "CHI-DC-01", "city": "Chicago", "country": "USA", "region": "USA", "tier": "Tier-2"},
    {"name": "LON-DC-01", "city": "London", "country": "UK", "region": "UK", "tier": "Tier-4"},
    {"name": "FRA-DC-01", "city": "Frankfurt", "country": "Germany", "region": "EUROPE", "tier": "Tier-3"},
    {"name": "SIN-DC-01", "city": "Singapore", "country": "Singapore", "region": "APAC", "tier": "Tier-3"},
    {"name": "TOK-DC-01", "city": "Tokyo", "country": "Japan", "region": "APAC", "tier": "Tier-4"},
    {"name": "SYD-DC-01", "city": "Sydney", "country": "Australia", "region": "AUSTRALIA_NZ", "tier": "Tier-3"},
]

STATUSES = ["operational", "operational", "operational", "degraded"]  # Mostly operational
PROVIDERS = ["TelcoNet", "GlobalComm", "NetCore", "DataLink"]


def get_next_id(session, model_class):
    """Get the next available ID for a model."""
    max_id = session.query(model_class).count()
    return max_id + 1


def create_msc(session, dc_config, index):
    """Create an MSC node."""
    msc_id = f"MSC-{dc_config['city'][:3].upper()}-{index:02d}"

    # Vary utilization - some high, some normal
    utilization = random.choice([45, 55, 65, 72, 78, 85, 92])
    max_calls = random.randint(50000, 200000)
    active_calls = int(max_calls * utilization / 100)

    msc = MSCModel(
        id=get_next_id(session, MSCModel),
        msc_id=msc_id,
        region=dc_config['region'],
        provider=random.choice(PROVIDERS),
        name=f"{dc_config['city']} MSC {index}",
        location=dc_config['city'],
        status=random.choice(STATUSES),
        max_call_capacity=max_calls,
        active_calls=active_calls,
        call_utilization_percent=utilization,
        max_subscribers=max_calls * 10,
        registered_subscribers=int(max_calls * 10 * random.uniform(0.6, 0.9)),
        call_setup_success_rate=random.uniform(97, 99.9),
        call_completion_rate=random.uniform(96, 99.5),
        handover_success_rate=random.uniform(95, 99),
        avg_call_duration_seconds=random.uniform(120, 300),
        failed_calls_24h=random.randint(10, 500),
        connected_bscs=[],
        connected_hlrs=[],
        connected_smscs=[],
        connected_mgws=[],
        cpu_utilization=random.uniform(40, 85),
        memory_utilization=random.uniform(50, 88),
        disk_utilization=random.uniform(30, 70),
        last_restart=datetime.utcnow() - timedelta(days=random.randint(1, 90)),
        last_health_check=datetime.utcnow() - timedelta(minutes=random.randint(1, 30)),
    )
    session.add(msc)
    return msc_id


def create_sgw(session, dc_config, index):
    """Create an SGW node."""
    sgw_id = f"SGW-{dc_config['city'][:3].upper()}-{index:02d}"

    utilization = random.choice([40, 50, 60, 68, 75, 82, 88])
    max_bearers = random.randint(100000, 500000)
    active_bearers = int(max_bearers * utilization / 100)

    sgw = SGWModel(
        id=get_next_id(session, SGWModel),
        sgw_id=sgw_id,
        region=dc_config['region'],
        provider=random.choice(PROVIDERS),
        name=f"{dc_config['city']} SGW {index}",
        location=dc_config['city'],
        status=random.choice(STATUSES),
        max_bearers=max_bearers,
        active_bearers=active_bearers,
        bearer_utilization_percent=utilization,
        max_throughput_gbps=random.uniform(10, 100),
        current_throughput_gbps=random.uniform(5, 80),
        gtp_tunnel_setup_success_rate=random.uniform(98, 99.9),
        avg_latency_ms=random.uniform(2, 15),
        packet_loss_rate=random.uniform(0.001, 0.1),
        failed_bearer_setups_24h=random.randint(5, 200),
        connected_enbs=[],
        connected_mmes=[],
        connected_pgws=[],
        cpu_utilization=random.uniform(35, 80),
        memory_utilization=random.uniform(45, 85),
        network_utilization_percent=random.uniform(40, 90),
        last_restart=datetime.utcnow() - timedelta(days=random.randint(1, 60)),
        last_health_check=datetime.utcnow() - timedelta(minutes=random.randint(1, 15)),
    )
    session.add(sgw)
    return sgw_id


def create_pgw(session, dc_config, index):
    """Create a PGW node."""
    pgw_id = f"PGW-{dc_config['city'][:3].upper()}-{index:02d}"

    utilization = random.choice([42, 55, 63, 70, 77, 84, 90])
    max_sessions = random.randint(200000, 1000000)
    active_sessions = int(max_sessions * utilization / 100)

    pgw = PGWModel(
        id=get_next_id(session, PGWModel),
        pgw_id=pgw_id,
        region=dc_config['region'],
        provider=random.choice(PROVIDERS),
        name=f"{dc_config['city']} PGW {index}",
        location=dc_config['city'],
        status=random.choice(STATUSES),
        max_sessions=max_sessions,
        active_sessions=active_sessions,
        session_utilization_percent=utilization,
        max_throughput_gbps=random.uniform(20, 200),
        current_throughput_gbps=random.uniform(10, 150),
        session_setup_success_rate=random.uniform(97, 99.8),
        avg_latency_ms=random.uniform(3, 20),
        packet_loss_rate=random.uniform(0.001, 0.08),
        failed_sessions_24h=random.randint(10, 300),
        total_ip_pool=random.randint(100000, 500000),
        assigned_ips=random.randint(50000, 400000),
        ip_utilization_percent=random.uniform(50, 90),
        connected_sgws=[],
        cpu_utilization=random.uniform(40, 82),
        memory_utilization=random.uniform(50, 87),
        network_utilization_percent=random.uniform(45, 88),
        last_restart=datetime.utcnow() - timedelta(days=random.randint(1, 45)),
        last_health_check=datetime.utcnow() - timedelta(minutes=random.randint(1, 20)),
    )
    session.add(pgw)
    return pgw_id


def create_mme(session, dc_config, index):
    """Create an MME node."""
    mme_id = f"MME-{dc_config['city'][:3].upper()}-{index:02d}"

    utilization = random.choice([38, 48, 58, 66, 73, 80, 87])
    max_ues = random.randint(50000, 300000)
    connected_ues = int(max_ues * utilization / 100)

    mme = MMEModel(
        id=get_next_id(session, MMEModel),
        mme_id=mme_id,
        region=dc_config['region'],
        provider=random.choice(PROVIDERS),
        name=f"{dc_config['city']} MME {index}",
        location=dc_config['city'],
        status=random.choice(STATUSES),
        max_ue_capacity=max_ues,
        connected_ues=connected_ues,
        ue_utilization_percent=utilization,
        max_enbs=random.randint(100, 500),
        connected_enbs_count=random.randint(50, 400),
        attach_success_rate=random.uniform(97, 99.9),
        handover_success_rate=random.uniform(96, 99.5),
        paging_success_rate=random.uniform(98, 99.9),
        avg_attach_latency_ms=random.uniform(50, 200),
        failed_attaches_24h=random.randint(20, 500),
        connected_enbs=[],
        connected_sgws=[],
        connected_pgws=[],
        cpu_utilization=random.uniform(35, 78),
        memory_utilization=random.uniform(40, 82),
        last_restart=datetime.utcnow() - timedelta(days=random.randint(1, 30)),
        last_health_check=datetime.utcnow() - timedelta(minutes=random.randint(1, 10)),
    )
    session.add(mme)
    return mme_id


def create_hlr(session, dc_config, index):
    """Create an HLR node."""
    hlr_id = f"HLR-{dc_config['city'][:3].upper()}-{index:02d}"

    utilization = random.choice([50, 60, 68, 74, 80, 86])
    max_subs = random.randint(1000000, 5000000)
    active_subs = int(max_subs * utilization / 100)

    hlr = HLRModel(
        id=get_next_id(session, HLRModel),
        hlr_id=hlr_id,
        region=dc_config['region'],
        provider=random.choice(PROVIDERS),
        name=f"{dc_config['city']} HLR {index}",
        status=random.choice(STATUSES),
        max_subscribers=max_subs,
        active_subscribers=active_subs,
        subscriber_utilization=utilization,
        query_rate_per_second=random.randint(1000, 10000),
        avg_response_time_ms=random.uniform(5, 50),
        failed_queries_24h=random.randint(5, 100),
        location_update_rate=random.randint(500, 5000),
        connected_mscs=[],
        connected_sgsns=[],
        connected_mmes=[],
        replication_status=random.choice(["synced", "synced", "synced", "syncing"]),
        replica_lag_ms=random.randint(0, 100),
        cpu_utilization=random.uniform(30, 75),
        memory_utilization=random.uniform(45, 80),
        disk_utilization=random.uniform(40, 85),
        last_backup=datetime.utcnow() - timedelta(hours=random.randint(1, 24)),
        last_sync=datetime.utcnow() - timedelta(minutes=random.randint(1, 60)),
    )
    session.add(hlr)
    return hlr_id


def create_smsc(session, dc_config, index):
    """Create an SMSC node."""
    smsc_id = f"SMSC-{dc_config['city'][:3].upper()}-{index:02d}"

    max_tps = random.randint(5000, 50000)
    current_tps = int(max_tps * random.uniform(0.3, 0.85))

    smsc = SMSCModel(
        id=get_next_id(session, SMSCModel),
        smsc_id=smsc_id,
        region=dc_config['region'],
        provider=random.choice(PROVIDERS),
        name=f"{dc_config['city']} SMSC {index}",
        status=random.choice(STATUSES),
        max_tps=max_tps,
        current_tps=current_tps,
        queue_depth=random.randint(100, 10000),
        max_queue_depth=random.randint(50000, 200000),
        delivery_success_rate=random.uniform(96, 99.9),
        avg_delivery_time_ms=random.uniform(100, 2000),
        pending_messages=random.randint(1000, 50000),
        failed_messages_24h=random.randint(10, 500),
        connected_hlrs=[],
        connected_gateways=[],
        cpu_utilization=random.uniform(25, 70),
        memory_utilization=random.uniform(35, 75),
        storage_utilization=random.uniform(30, 80),
        last_restart=datetime.utcnow() - timedelta(days=random.randint(1, 60)),
        last_health_check=datetime.utcnow() - timedelta(minutes=random.randint(1, 15)),
    )
    session.add(smsc)
    return smsc_id


def seed_datacenters_with_session(session):
    """Seed datacenters using an existing database session.

    Can be called from the app startup event or standalone.
    Returns True if seeding was performed, False if skipped.
    """
    existing = session.query(DataCenterModel).count()
    if existing > 0:
        print(f"Found {existing} existing datacenters. Skipping seed.")
        return False

    print("Seeding datacenters and core network elements...")

    for i, dc_config in enumerate(DATACENTER_CONFIGS, 1):
        dc_id = f"DC-{dc_config['city'][:3].upper()}-{i:02d}"
        print(f"  Creating {dc_config['name']} ({dc_id})...")

        # Create components for this datacenter
        msc_ids = [create_msc(session, dc_config, j) for j in range(1, random.randint(2, 4))]
        sgw_ids = [create_sgw(session, dc_config, j) for j in range(1, random.randint(2, 4))]
        pgw_ids = [create_pgw(session, dc_config, j) for j in range(1, random.randint(2, 3))]
        mme_ids = [create_mme(session, dc_config, j) for j in range(1, random.randint(2, 5))]
        hlr_ids = [create_hlr(session, dc_config, j) for j in range(1, random.randint(1, 3))]
        smsc_ids = [create_smsc(session, dc_config, j) for j in range(1, random.randint(1, 3))]

        # Calculate DC metrics
        total_racks = random.randint(50, 200)
        used_racks = int(total_racks * random.uniform(0.5, 0.85))
        power_cap = random.uniform(2, 10)
        current_power = power_cap * random.uniform(0.5, 0.85)

        dc = DataCenterModel(
            id=i,
            dc_id=dc_id,
            region=dc_config['region'],
            provider=random.choice(PROVIDERS),
            name=dc_config['name'],
            location=f"{dc_config['city']}, {dc_config['country']}",
            city=dc_config['city'],
            country=dc_config['country'],
            latitude=random.uniform(-60, 60),
            longitude=random.uniform(-180, 180),
            tier=dc_config['tier'],
            status=random.choice(["operational", "operational", "operational", "maintenance"]),
            total_rack_units=total_racks * 42,  # 42U per rack
            used_rack_units=used_racks * 42,
            power_capacity_mw=power_cap,
            current_power_mw=current_power,
            cooling_capacity_mw=power_cap * 1.2,
            pue=random.uniform(1.2, 1.8),
            hosted_mscs=msc_ids,
            hosted_sgws=sgw_ids,
            hosted_pgws=pgw_ids,
            hosted_mmes=mme_ids,
            hosted_hlrs=hlr_ids,
            hosted_smscs=smsc_ids,
            network_uplinks_gbps=random.uniform(100, 800),
            current_network_utilization_percent=random.uniform(30, 75),
            connected_regions=[r['region'] for r in random.sample(DATACENTER_CONFIGS, min(3, len(DATACENTER_CONFIGS)))],
            total_servers=random.randint(500, 2000),
            active_servers=random.randint(400, 1800),
            avg_cpu_utilization=random.uniform(40, 70),
            avg_memory_utilization=random.uniform(50, 80),
            avg_storage_utilization=random.uniform(40, 75),
            avg_temperature_celsius=random.uniform(18, 24),
            avg_humidity_percent=random.uniform(40, 60),
            ups_status=random.choice(["normal", "normal", "normal", "on_battery"]),
            generator_status=random.choice(["standby", "standby", "standby", "testing"]),
            commissioned_date=datetime.utcnow() - timedelta(days=random.randint(365, 3650)),
            last_maintenance=datetime.utcnow() - timedelta(days=random.randint(7, 90)),
        )
        session.add(dc)

        print(f"    - {len(msc_ids)} MSCs, {len(sgw_ids)} SGWs, {len(pgw_ids)} PGWs")
        print(f"    - {len(mme_ids)} MMEs, {len(hlr_ids)} HLRs, {len(smsc_ids)} SMSCs")

    session.commit()
    print(f"\nSuccessfully seeded {len(DATACENTER_CONFIGS)} datacenters with components!")
    return True


def seed_datacenters():
    """Seed the database with datacenters and their components (standalone mode)."""
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        seed_datacenters_with_session(session)
    except Exception as e:
        session.rollback()
        print(f"Error seeding data: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed_datacenters()
