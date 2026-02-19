"""Data generator for telco network simulation"""
import math
import random
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from . import constants as const


def random_int(min_val: int, max_val: int) -> int:
    """Generate random integer in range"""
    return random.randint(min_val, max_val)


def random_float(min_val: float, max_val: float, decimals: int = 2) -> float:
    """Generate random float in range"""
    return round(random.uniform(min_val, max_val), decimals)


def random_choice(choices: list):
    """Select random choice from list"""
    return random.choice(choices)


def weighted_choice(choices: Dict[str, float]) -> str:
    """Select weighted random choice"""
    population = list(choices.keys())
    weights = list(choices.values())
    return random.choices(population, weights=weights, k=1)[0]


def generate_tower_id(region_index: int, tower_index: int) -> str:
    """Generate unique tower ID"""
    return f"TWR-{region_index:02d}-{tower_index:04d}"


def generate_sector_id(tower_id: str, sector_index: int) -> str:
    """Generate sector ID"""
    return f"{tower_id}-S{sector_index:02d}"


def generate_sectors(tower_id: str, site_type: str, technology: List[str]) -> List[Dict]:
    """Generate sector configurations"""
    sectors = []

    # Determine number of sectors based on site type
    if site_type == "Macro":
        azimuths = [0, 120, 240]  # 3-sector standard
    elif site_type in ["Small Cell", "Femtocell"]:
        azimuths = [0]  # Omnidirectional
    else:
        azimuths = [0, 180]  # 2-sector

    for idx, azimuth in enumerate(azimuths):
        # Select frequency band based on technology
        tech = random_choice(technology)
        frequency_band = random_choice(const.FREQUENCY_BANDS.get(tech, ["2100 MHz"]))

        sector = {
            "azimuth": azimuth,
            "frequency_band": frequency_band,
            "tx_power": random_float(20.0, 60.0, 1),  # dBm
            "antenna_gain": random_float(14.0, 21.0, 1),  # dBi
            "cell_id": generate_sector_id(tower_id, idx),
        }
        sectors.append(sector)

    return sectors


def generate_technology_stack() -> List[str]:
    """Generate technology stack for a tower"""
    tech_stack = []

    # Most towers have 4G
    if random.random() < 0.95:
        tech_stack.append("4G")

    # 20% have 5G
    if random.random() < 0.20:
        tech_stack.append("5G")

    # 15% still have 3G
    if random.random() < 0.15:
        tech_stack.append("3G")

    # Very few have 2G
    if random.random() < 0.05:
        tech_stack.append("2G")

    # Ensure at least one technology
    if not tech_stack:
        tech_stack.append("4G")

    return sorted(tech_stack, reverse=True)  # Sort newest first


def generate_cell_tower(region: str, region_index: int, tower_index: int) -> Dict:
    """Generate a single cell tower with all properties"""

    # Basic identification
    tower_id = generate_tower_id(region_index, tower_index)
    site_id = f"SITE-{random_int(10000, 99999)}"

    # City and country - all towers placed near cities to avoid ocean placement
    city = random_choice(const.CITIES_BY_REGION[region])
    country = region.replace("_", " ").title()

    # Determine geographic region based on city (for dashboard filtering)
    geographic_region = const.CITY_TO_GEOGRAPHIC_REGION.get(
        city,
        const.REGION_TO_GEOGRAPHIC_REGION.get(region, "USA")
    )

    # Assign provider based on geographic region (4 providers per region)
    providers = const.PROVIDERS_BY_REGION.get(geographic_region, ["Unknown Provider"])
    provider = random_choice(providers)

    # Location generation - place near the selected city
    city_coords = const.CITY_COORDINATES.get(city)

    if city_coords:
        base_lat, base_lng = city_coords

        # Check if this is an island/coastal city - needs limited offset
        is_island = city in const.ISLAND_CITIES
        is_coastal = city in const.COASTAL_CITIES

        if is_island:
            # Island cities: very limited dispersion (< 10km / 0.1 degrees)
            offset = random.uniform(0.01, 0.08)
        elif is_coastal:
            # Coastal cities: moderate dispersion (< 50km / 0.5 degrees)
            dispersion_roll = random.random()
            if dispersion_roll < 0.3:
                offset = random.uniform(0.02, 0.10)  # Urban: ~2-10km
            elif dispersion_roll < 0.6:
                offset = random.uniform(0.10, 0.25)  # Suburban: ~10-25km
            else:
                offset = random.uniform(0.25, 0.45)  # Rural: ~25-50km
        else:
            # Inland cities: larger dispersion for rural coverage
            # 20% urban (5-15km), 25% suburban (15-50km), 55% rural (50-150km)
            dispersion_roll = random.random()
            if dispersion_roll < 0.20:
                # Urban: ~5-15km (0.05-0.15 degrees)
                offset = random.uniform(0.05, 0.15)
            elif dispersion_roll < 0.45:
                # Suburban: ~15-50km (0.15-0.50 degrees)
                offset = random.uniform(0.15, 0.50)
            else:
                # Rural: ~50-150km (0.50-1.5 degrees) - reduced from 4.0 to avoid ocean
                offset = random.uniform(0.50, 1.5)

        # Get coastal direction info - specifies which directions are INLAND (safe)
        # Format: (min_angle, max_angle) in radians where 0=East, PI/2=North, PI=West, 3PI/2=South
        coastal_angles = const.COASTAL_CITY_ANGLES.get(city)

        # Use polar coordinates for distribution
        radius = offset * random.uniform(0.5, 1.0)  # Vary within the offset range

        if coastal_angles:
            # Coastal city - restrict angle to inland directions only
            min_angle, max_angle = coastal_angles
            if min_angle < max_angle:
                angle = random.uniform(min_angle, max_angle)
            else:
                # Handle wrap-around (e.g., 5.5 to 0.8 radians)
                if random.random() < 0.5:
                    angle = random.uniform(min_angle, 2 * math.pi)
                else:
                    angle = random.uniform(0, max_angle)
        else:
            # Inland city - full 360 degree distribution
            angle = random.uniform(0, 2 * math.pi)

        lat_offset = radius * math.cos(angle)
        lng_offset = radius * math.sin(angle)

        latitude = round(base_lat + lat_offset, 6)
        longitude = round(base_lng + lng_offset, 6)
    else:
        # Fallback for cities without coordinates (shouldn't happen)
        lat_range = const.REGION_COORDINATES[region]["lat"]
        lng_range = const.REGION_COORDINATES[region]["lng"]
        latitude = random_float(lat_range[0], lat_range[1], 6)
        longitude = random_float(lng_range[0], lng_range[1], 6)

    elevation_m = random_float(0, 2000, 1)

    # Equipment
    manufacturer = random_choice(const.MANUFACTURERS)
    hardware_model = random_choice(const.HARDWARE_MODELS[manufacturer])
    firmware_version = f"{random_int(1, 5)}.{random_int(0, 20)}.{random_int(0, 99)}"
    baseband_version = f"BB-{random_int(1, 10)}.{random_int(0, 15)}"
    software_version = f"SW-{random_int(1, 5)}.{random_int(0, 15)}.{random_int(0, 99)}"

    # Site & infrastructure
    site_type = weighted_choice(const.SITE_TYPE_DISTRIBUTION)
    site_access_type = random_choice(const.SITE_ACCESS_TYPES)
    tower_height_range = const.TOWER_HEIGHT_RANGES[site_type]
    tower_height_m = random_float(tower_height_range[0], tower_height_range[1], 1)
    antenna_height_m = tower_height_m - random_float(2, 5, 1)

    # Determine if urban based on site type
    is_urban = site_type in ["Macro", "Small Cell", "Indoor DAS"]
    terrain_type = "Urban" if is_urban and random.random() < 0.7 else random_choice(const.TERRAIN_TYPES)

    # Technology & capacity
    technology = generate_technology_stack()
    if site_type == "Macro":
        capacity = random_int(1000, 5000)
    elif site_type == "Micro":
        capacity = random_int(200, 1000)
    else:
        capacity = random_int(50, 200)

    # Sectors
    sectors = generate_sectors(tower_id, site_type, technology)

    # Coverage
    coverage_range = const.COVERAGE_RADIUS_RANGES[site_type]
    coverage_radius_km = random_float(coverage_range[0], coverage_range[1], 2)

    # Backhaul
    backhaul_type = weighted_choice({"Fiber": 0.70, "Microwave": 0.20, "Satellite": 0.05, "Copper": 0.05})
    backhaul_capacity_range = const.BACKHAUL_CAPACITY_RANGES[backhaul_type]
    backhaul_capacity_mbps = random_int(backhaul_capacity_range[0], backhaul_capacity_range[1])
    core_network_node = f"CORE-{random_choice(['MME', 'SGW', 'AMF', 'UPF', 'SMF'])}-{random_int(1, 20):02d}"
    has_redundancy = random.random() < 0.80

    # Power
    power_source = weighted_choice({"Grid": 0.70, "Solar": 0.15, "Hybrid": 0.10, "Generator": 0.05})
    battery_backup_hours = random_float(4, 24, 1)
    power_consumption_range = const.POWER_CONSUMPTION_RANGES[site_type]
    avg_power_consumption_kw = random_float(power_consumption_range[0], power_consumption_range[1], 2)
    has_generator = random.random() < 0.60
    generator_type = random_choice(["Diesel", "Natural Gas", "Propane", "Hybrid Diesel-Solar"]) if has_generator else None

    # Operational
    site_owner = random_choice(const.SITE_OWNERS)
    is_shared_site = random.random() < 0.30
    maintenance_schedule = random_choice(["Monthly", "Quarterly", "Semi-Annual", "Annual"])
    sla_tier = weighted_choice({"Critical": 0.30, "Standard": 0.50, "Basic": 0.20})
    license_number = f"LIC-{random_int(100000, 999999)}"
    site_accessibility = weighted_choice({"Easy": 0.40, "Moderate": 0.35, "Difficult": 0.20, "Remote": 0.05})
    climate_zone = random_choice(const.CLIMATE_ZONES)

    # Status & dates
    status = weighted_choice({"HEALTHY": 0.85, "DEGRADED": 0.10, "MAINTENANCE": 0.04, "OUTAGE": 0.01})
    commissioned_date = datetime.now() - timedelta(days=random_int(365, 3650))
    last_maintenance = datetime.now() - timedelta(days=random_int(1, 90))
    last_inspection = datetime.now() - timedelta(days=random_int(1, 180))
    next_maintenance_due = datetime.now() + timedelta(days=random_int(1, 90))

    # Neighbor towers (will be populated after all towers are generated)
    neighbor_towers = []

    return {
        "tower_id": tower_id,
        "site_id": site_id,
        "region": region,
        "geographic_region": geographic_region,
        "provider": provider,
        "city": city,
        "country": country,
        "latitude": latitude,
        "longitude": longitude,
        "elevation_m": elevation_m,
        "manufacturer": manufacturer,
        "hardware_model": hardware_model,
        "firmware_version": firmware_version,
        "baseband_version": baseband_version,
        "software_version": software_version,
        "site_type": site_type,
        "site_access_type": site_access_type,
        "tower_height_m": tower_height_m,
        "antenna_height_m": antenna_height_m,
        "sectors": sectors,
        "coverage_radius_km": coverage_radius_km,
        "terrain_type": terrain_type,
        "technology": technology,
        "capacity": capacity,
        "backhaul_type": backhaul_type,
        "backhaul_capacity_mbps": backhaul_capacity_mbps,
        "core_network_node": core_network_node,
        "has_redundancy": has_redundancy,
        "power_source": power_source,
        "battery_backup_hours": battery_backup_hours,
        "avg_power_consumption_kw": avg_power_consumption_kw,
        "has_generator": has_generator,
        "generator_type": generator_type,
        "site_owner": site_owner,
        "is_shared_site": is_shared_site,
        "maintenance_schedule": maintenance_schedule,
        "sla_tier": sla_tier,
        "license_number": license_number,
        "site_accessibility": site_accessibility,
        "climate_zone": climate_zone,
        "status": status,
        "commissioned_date": commissioned_date,
        "last_maintenance": last_maintenance,
        "last_inspection": last_inspection,
        "next_maintenance_due": next_maintenance_due,
        "neighbor_towers": neighbor_towers,
    }


def generate_all_cell_towers() -> List[Dict]:
    """Generate all cell towers across all regions"""
    all_towers = []

    for region_index, (region, count) in enumerate(const.TOWERS_PER_REGION.items()):
        for tower_index in range(count):
            tower = generate_cell_tower(region, region_index, tower_index)
            all_towers.append(tower)

    # Assign neighbor towers (3-5 random neighbors) - O(n) algorithm
    # Pre-extract tower IDs once to avoid O(n²) list creation
    tower_ids = [t["tower_id"] for t in all_towers]
    n = len(all_towers)

    for i, tower in enumerate(all_towers):
        num_neighbors = random_int(3, 5)
        # Sample random neighbors by index, avoiding self
        neighbor_ids = set()
        attempts = 0
        max_attempts = num_neighbors * 3  # Prevent infinite loop edge case
        while len(neighbor_ids) < num_neighbors and attempts < max_attempts:
            idx = random.randint(0, n - 1)
            if idx != i:
                neighbor_ids.add(tower_ids[idx])
            attempts += 1
        tower["neighbor_towers"] = list(neighbor_ids)

    return all_towers


def generate_kpi_metrics(
    tower_id: str,
    timestamp: Optional[datetime] = None,
    weather_conditions: Optional[Dict] = None
) -> Dict:
    """
    Generate KPI metrics for a tower at a specific time.

    Args:
        tower_id: The tower identifier
        timestamp: Optional timestamp (defaults to now)
        weather_conditions: Optional dict with weather data to apply to KPIs:
            - weather_desc: Description string (e.g., "Heavy rain")
            - weather_impact: Overall impact factor 0.0-1.0
            - temperature_outdoor: Outdoor temp in Celsius
            - precipitation_mm: Rain/snow in mm
            - wind_speed_kmh: Wind speed in km/h
            - rain_impact: Rain impact factor 0.0-1.0
            - temp_impact: Temperature impact factor 0.0-1.0
            - wind_impact: Wind impact factor 0.0-1.0
    """
    if timestamp is None:
        timestamp = datetime.now()

    metric_id = f"KPI-{tower_id}-{int(timestamp.timestamp())}"

    # Base metrics with realistic values
    call_setup_success_rate = random_float(92, 99.5, 2)
    call_drop_rate = random_float(0.1, 5.0, 2)
    handover_success_rate = random_float(85, 98, 2)
    rrc_success_rate = random_float(90, 99, 2)
    avg_latency = random_float(10, 100, 1)
    packet_loss_rate = random_float(0.1, 3.0, 2)
    throughput_mbps = random_float(50, 500, 1)
    avg_throughput_dl = random_float(50, 500, 1)  # Downlink throughput in Mbps
    avg_throughput_ul = random_float(10, 100, 1)  # Uplink throughput in Mbps
    active_users = random_int(10, 500)
    resource_block_utilization = random_float(30, 95, 1)
    cqi_average = random_float(8, 15, 1)
    sinr_average = random_float(5, 25, 1)
    rsrp_average = random_float(-110, -60, 1)
    rsrq_average = random_float(-15, -5, 1)
    cpu_utilization = random_float(20, 90, 1)
    memory_utilization = random_float(30, 85, 1)
    temperature = random_float(20, 75, 1)
    tx_power = random_float(20, 60, 1)
    rx_power = random_float(-100, -40, 1)

    kpi_data = {
        "metric_id": metric_id,
        "tower_id": tower_id,
        "timestamp": timestamp,
        "call_setup_success_rate": call_setup_success_rate,
        "call_drop_rate": call_drop_rate,
        "handover_success_rate": handover_success_rate,
        "rrc_success_rate": rrc_success_rate,
        "avg_latency": avg_latency,
        "packet_loss_rate": packet_loss_rate,
        "throughput_mbps": throughput_mbps,
        "avg_throughput_dl": avg_throughput_dl,
        "avg_throughput_ul": avg_throughput_ul,
        "active_users": active_users,
        "resource_block_utilization": resource_block_utilization,
        "cqi_average": cqi_average,
        "sinr_average": sinr_average,
        "rsrp_average": rsrp_average,
        "rsrq_average": rsrq_average,
        "cpu_utilization": cpu_utilization,
        "memory_utilization": memory_utilization,
        "temperature": temperature,
        "tx_power": tx_power,
        "rx_power": rx_power,
        # Weather fields (will be populated if weather data provided)
        "weather_conditions": None,
        "weather_impact": None,
        "temperature_outdoor": None,
        "precipitation_mm": None,
        "wind_speed_kmh": None,
    }

    # Apply weather effects if provided
    if weather_conditions:
        rain = weather_conditions.get("rain_impact", 0)
        temp_impact = weather_conditions.get("temp_impact", 0)
        wind = weather_conditions.get("wind_impact", 0)
        overall = weather_conditions.get("weather_impact", 0)

        # Signal quality degradation from rain
        if rain > 0:
            kpi_data["rsrp_average"] = round(rsrp_average - (rain * 15), 1)  # Up to -15 dBm
            kpi_data["rsrq_average"] = round(rsrq_average - (rain * 5), 1)   # Up to -5 dB
            kpi_data["sinr_average"] = round(sinr_average - (rain * 8), 1)   # Up to -8 dB
            kpi_data["packet_loss_rate"] = round(min(10, packet_loss_rate + (rain * 4)), 2)
            kpi_data["throughput_mbps"] = round(max(10, throughput_mbps * (1 - rain * 0.4)), 1)
            kpi_data["avg_throughput_dl"] = round(max(10, avg_throughput_dl * (1 - rain * 0.4)), 1)

        # Temperature effects on equipment
        if temp_impact > 0:
            kpi_data["cpu_utilization"] = round(min(100, cpu_utilization + (temp_impact * 25)), 1)
            kpi_data["temperature"] = round(temperature + (temp_impact * 20), 1)
            # Thermal throttling reduces throughput
            if kpi_data["temperature"] > 70:
                kpi_data["throughput_mbps"] = round(kpi_data["throughput_mbps"] * 0.8, 1)

        # Wind effects on handover
        if wind > 0:
            kpi_data["handover_success_rate"] = round(max(70, handover_success_rate - (wind * 15)), 2)
            kpi_data["call_drop_rate"] = round(min(10, call_drop_rate + (wind * 3)), 2)

        # Overall weather impact on call setup
        if overall > 0:
            kpi_data["call_setup_success_rate"] = round(max(80, call_setup_success_rate - (overall * 10)), 2)
            kpi_data["rrc_success_rate"] = round(max(80, rrc_success_rate - (overall * 8)), 2)
            kpi_data["avg_latency"] = round(avg_latency * (1 + overall * 0.5), 1)

        # Store weather metadata
        kpi_data["weather_conditions"] = weather_conditions.get("weather_desc")
        kpi_data["weather_impact"] = round(overall, 3) if overall else None
        kpi_data["temperature_outdoor"] = weather_conditions.get("temperature_outdoor")
        kpi_data["precipitation_mm"] = weather_conditions.get("precipitation_mm")
        kpi_data["wind_speed_kmh"] = weather_conditions.get("wind_speed_kmh")

    return kpi_data


def generate_alert(tower_id: str) -> Dict:
    """Generate a random alert for a tower"""
    alert_id = f"ALT-{uuid.uuid4().hex[:12].upper()}"
    alert_type = random_choice(const.ALERT_TYPES)
    severity = weighted_choice({"CRITICAL": 0.20, "WARNING": 0.50, "INFO": 0.30})
    status = weighted_choice({"ACTIVE": 0.70, "ACKNOWLEDGED": 0.20, "RESOLVED": 0.10})

    # Generate title and description based on type
    descriptions = {
        "CELL_OUTAGE": ("Cell Site Outage", "Complete loss of service at cell site"),
        "DEGRADED_SERVICE": ("Degraded Service Quality", "Service quality below acceptable thresholds"),
        "HIGH_CALL_DROP": ("High Call Drop Rate", "Call drop rate exceeds threshold"),
        "CONGESTION": ("Network Congestion", "High resource utilization detected"),
        "EQUIPMENT_FAILURE": ("Equipment Failure", "Hardware or software malfunction detected"),
        "HANDOVER_ISSUES": ("Handover Problems", "High handover failure rate"),
        "HIGH_LATENCY": ("High Latency Detected", "Average latency exceeds acceptable limits"),
        "PACKET_LOSS": ("Packet Loss", "Packet loss rate above threshold"),
        "HIGH_CPU_USAGE": ("High CPU Utilization", "CPU usage critical"),
        "HIGH_MEMORY_USAGE": ("High Memory Usage", "Memory utilization critical"),
        "HIGH_TEMPERATURE": ("High Temperature Alert", "Equipment temperature exceeds safe limits"),
    }

    title, description = descriptions.get(alert_type, ("Alert", "Network issue detected"))

    timestamp = datetime.now() - timedelta(minutes=random_int(0, 1440))
    resolved_at = timestamp + timedelta(minutes=random_int(30, 180)) if status == "RESOLVED" else None
    impacted_users = random_int(10, 5000)
    root_cause = f"Analysis pending for {alert_type}" if status == "ACTIVE" else None

    return {
        "alert_id": alert_id,
        "tower_id": tower_id,
        "type": alert_type,
        "severity": severity,
        "status": status,
        "title": title,
        "description": description,
        "timestamp": timestamp,
        "resolved_at": resolved_at,
        "impacted_users": impacted_users,
        "root_cause": root_cause,
    }


def generate_self_healing_action(tower_id: str, alert_id: Optional[str] = None) -> Dict:
    """Generate a self-healing action"""
    action_id = f"ACT-{uuid.uuid4().hex[:12].upper()}"
    action_type = random_choice(const.ACTION_TYPES)
    status = weighted_choice({"PENDING": 0.20, "IN_PROGRESS": 0.30, "COMPLETED": 0.40, "FAILED": 0.10})

    descriptions = {
        "LOAD_BALANCE": "Redistribute traffic load across sectors",
        "PARAMETER_OPTIMIZATION": "Optimize RF parameters for better performance",
        "CELL_REBOOT": "Perform controlled cell restart",
        "TRAFFIC_REROUTING": "Reroute traffic to neighboring cells",
        "ANTENNA_ADJUSTMENT": "Adjust antenna tilt/azimuth",
        "TICKET_CREATION": "Create maintenance ticket for manual intervention",
        "NEIGHBOR_CELL_EXPANSION": "Expand neighbor cell capacity",
    }

    description = descriptions.get(action_type, "Automated remediation action")
    start_time = datetime.now() - timedelta(minutes=random_int(0, 60))
    end_time = start_time + timedelta(minutes=random_int(5, 30)) if status in ["COMPLETED", "FAILED"] else None
    effectiveness_score = random_float(50, 100, 1) if status == "COMPLETED" else None
    automated = True
    executed_by = "Self-Healing Engine"

    return {
        "action_id": action_id,
        "alert_id": alert_id,
        "tower_id": tower_id,
        "action_type": action_type,
        "status": status,
        "description": description,
        "start_time": start_time,
        "end_time": end_time,
        "effectiveness_score": effectiveness_score,
        "automated": automated,
        "executed_by": executed_by,
    }
