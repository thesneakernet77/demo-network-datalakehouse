"""
Seed script for component metrics history data.
Creates 30 days of historical data for all datacenter components.
"""
import random
from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models import (
    ComponentMetricsHistoryModel,
    MSCModel, SGWModel, PGWModel, MMEModel, HLRModel, SMSCModel
)

DATABASE_URL = "postgresql://telco_user:telco_secure_pass_2024@localhost:5432/telco_network"


def generate_trend_data(
    base_value: float,
    trend: str = "stable",  # "increasing", "decreasing", "stable", "volatile"
    days: int = 30,
    points_per_day: int = 24,  # hourly data
) -> list:
    """Generate historical data points with a specific trend."""
    values = []
    current = base_value

    # Determine growth parameters based on trend
    if trend == "increasing":
        daily_growth = random.uniform(0.3, 1.0)  # 0.3-1% daily growth
        noise = 3
    elif trend == "decreasing":
        daily_growth = random.uniform(-0.8, -0.2)
        noise = 3
    elif trend == "volatile":
        daily_growth = random.uniform(-0.2, 0.2)
        noise = 8
    else:  # stable
        daily_growth = random.uniform(-0.1, 0.1)
        noise = 2

    for day in range(days):
        for hour in range(points_per_day):
            # Add daily trend
            current = current * (1 + daily_growth / 100)

            # Add noise
            noisy_value = current + random.uniform(-noise, noise)

            # Clamp between 5 and 95
            noisy_value = max(5, min(95, noisy_value))

            values.append(noisy_value)

    return values


def seed_component_history():
    """Seed historical metrics for all components."""
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        # Check if history already exists
        existing = session.query(ComponentMetricsHistoryModel).count()
        if existing > 0:
            print(f"Found {existing} existing history records. Clearing and re-seeding...")
            session.query(ComponentMetricsHistoryModel).delete()
            session.commit()

        print("Seeding component metrics history (30 days)...")

        now = datetime.now(timezone.utc)
        days = 30
        points_per_day = 24  # hourly data
        total_points = days * points_per_day

        component_queries = [
            ("MSC", MSCModel, "msc_id", "call_utilization_percent"),
            ("SGW", SGWModel, "sgw_id", "bearer_utilization_percent"),
            ("PGW", PGWModel, "pgw_id", "session_utilization_percent"),
            ("MME", MMEModel, "mme_id", "ue_utilization_percent"),
            ("HLR", HLRModel, "hlr_id", "subscriber_utilization"),
            ("SMSC", SMSCModel, "smsc_id", None),
        ]

        records_created = 0

        for comp_type, model_class, id_field, util_field in component_queries:
            components = session.execute(select(model_class)).scalars().all()
            print(f"  Processing {len(components)} {comp_type}s...")

            for comp in components:
                comp_id = getattr(comp, id_field, None)
                if not comp_id:
                    continue

                # Get current utilization
                if comp_type == "SMSC":
                    max_tps = getattr(comp, 'max_tps', 1) or 1
                    current_tps = getattr(comp, 'current_tps', 0) or 0
                    current_util = (current_tps / max_tps) * 100
                else:
                    current_util = getattr(comp, util_field, 50) or 50

                # Randomly assign a trend pattern to make data interesting
                trend_choices = ["stable", "stable", "stable", "increasing", "increasing", "decreasing", "volatile"]
                trend = random.choice(trend_choices)

                # Calculate what the utilization was 30 days ago based on trend
                if trend == "increasing":
                    base_util = current_util * random.uniform(0.7, 0.85)
                elif trend == "decreasing":
                    base_util = current_util * random.uniform(1.1, 1.25)
                else:
                    base_util = current_util * random.uniform(0.95, 1.05)

                base_util = max(10, min(90, base_util))

                # Generate historical values
                util_values = generate_trend_data(base_util, trend, days, points_per_day)

                # Get current performance metrics
                if comp_type == "MSC":
                    base_perf = (
                        (getattr(comp, 'call_setup_success_rate', 99) or 99) +
                        (getattr(comp, 'call_completion_rate', 99) or 99)
                    ) / 2
                elif comp_type in ["SGW", "PGW"]:
                    loss_rate = getattr(comp, 'packet_loss_rate', 0.01) or 0.01
                    base_perf = 100 - (loss_rate * 100)
                elif comp_type == "MME":
                    base_perf = (
                        (getattr(comp, 'attach_success_rate', 99) or 99) +
                        (getattr(comp, 'handover_success_rate', 99) or 99)
                    ) / 2
                elif comp_type == "HLR":
                    repl = getattr(comp, 'replication_status', 'synced')
                    base_perf = 100 if repl == 'synced' else 75
                else:  # SMSC
                    base_perf = getattr(comp, 'delivery_success_rate', 99) or 99

                # Generate performance values (mostly stable with occasional dips)
                perf_values = []
                for i in range(total_points):
                    perf = base_perf + random.uniform(-2, 1)
                    if random.random() < 0.05:  # 5% chance of performance dip
                        perf -= random.uniform(3, 8)
                    perf_values.append(max(85, min(100, perf)))

                # Create history records
                for i in range(total_points):
                    timestamp = now - timedelta(hours=(total_points - i))

                    record = ComponentMetricsHistoryModel(
                        component_type=comp_type,
                        component_id=comp_id,
                        utilization_percent=util_values[i],
                        cpu_utilization=getattr(comp, 'cpu_utilization', 50) + random.uniform(-10, 10),
                        memory_utilization=getattr(comp, 'memory_utilization', 60) + random.uniform(-8, 8),
                        capacity_current=None,  # Not tracking absolute values historically
                        capacity_max=None,
                        performance_score=perf_values[i],
                        status=getattr(comp, 'status', 'operational'),
                        recorded_at=timestamp,
                    )
                    session.add(record)
                    records_created += 1

                # Commit every component to avoid memory issues
                if records_created % 1000 == 0:
                    session.commit()
                    print(f"    Created {records_created} records...")

        session.commit()
        print(f"\nSuccessfully seeded {records_created} historical metrics records!")
        print(f"  - {days} days of data")
        print(f"  - {points_per_day} data points per day per component")

    except Exception as e:
        session.rollback()
        print(f"Error seeding data: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed_component_history()
