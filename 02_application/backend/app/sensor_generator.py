"""
Sensor Data Generator - Creates realistic environmental and sensor data
Ported from TypeScript sensorDataGenerator.ts for backend autonomous AI analysis
"""

import random
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from enum import Enum


class TowerStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    OUTAGE = "outage"
    MAINTENANCE = "maintenance"


class NetworkElementStatus(str, Enum):
    OPERATIONAL = "operational"
    DEGRADED = "degraded"
    FAILED = "failed"
    MAINTENANCE = "maintenance"


# Helper functions
def generate_id(prefix: str) -> str:
    """Generate a unique ID with prefix"""
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def random_in_range(min_val: float, max_val: float) -> float:
    """Generate random float in range"""
    return random.uniform(min_val, max_val)


def random_int(min_val: int, max_val: int) -> int:
    """Generate random integer in range (inclusive)"""
    return random.randint(min_val, max_val)


def random_choice(options: List[Any]) -> Any:
    """Random choice from list"""
    return random.choice(options)


def generate_antenna_sensor_data(
    tower: Dict[str, Any],
    timestamp: Optional[datetime] = None
) -> Dict[str, Any]:
    """Generate antenna sensor data for a tower"""
    if timestamp is None:
        timestamp = datetime.now()

    tower_status = tower.get('status', 'healthy')

    # Determine if antenna has drift issues (more likely for degraded/outage towers)
    if tower_status == TowerStatus.OUTAGE or tower_status == 'outage':
        has_drift_issue = random.random() < 0.7  # 70% chance if outage
    elif tower_status == TowerStatus.DEGRADED or tower_status == 'degraded':
        has_drift_issue = random.random() < 0.4  # 40% chance if degraded
    else:
        has_drift_issue = random.random() < 0.05  # 5% chance if healthy

    # Normal antenna angles (most common configurations)
    base_azimuth = random_int(0, 359)
    base_tilt = random_in_range(-12, -2)  # Most antennas have downtilt

    # Calculate calibration date
    days_since_calibration = random_int(30, 365)
    last_calibration = timestamp - timedelta(days=days_since_calibration)

    return {
        'sensor_id': generate_id('antenna-sensor'),
        'tower_id': tower.get('tower_id', ''),
        'timestamp': timestamp.isoformat(),
        'azimuth_angle': base_azimuth + (random_in_range(-15, 15) if has_drift_issue else random_in_range(-2, 2)),
        'tilt_angle': base_tilt + (random_in_range(-5, 5) if has_drift_issue else random_in_range(-0.5, 0.5)),
        'azimuth_drift': random_in_range(3, 20) if has_drift_issue else random_in_range(0, 2),
        'tilt_drift': random_in_range(2, 8) if has_drift_issue else random_in_range(0, 1),
        'last_calibration': last_calibration.isoformat(),
        'mechanical_health': random_in_range(40, 75) if has_drift_issue else random_in_range(85, 100),
        'motor_status': random_choice(['degraded', 'degraded', 'failed']) if has_drift_issue else 'operational',
        'vibration_level': random_in_range(40, 80) if has_drift_issue else random_in_range(5, 25),
    }


def generate_weather_data(
    tower: Dict[str, Any],
    timestamp: Optional[datetime] = None
) -> Dict[str, Any]:
    """Generate weather data for a tower's location"""
    if timestamp is None:
        timestamp = datetime.now()

    latitude = tower.get('latitude', 40.0)

    # Simulate regional weather patterns
    is_winter_hemisphere = (
        (latitude > 0 and (timestamp.month >= 10 or timestamp.month <= 2)) or
        (latitude <= 0 and (4 <= timestamp.month <= 8))
    )

    # Determine weather conditions
    weather_roll = random.random()
    precipitation = 0
    visibility = random_in_range(8, 15)

    if weather_roll < 0.6:
        conditions = 'clear'
        precipitation = 0
    elif weather_roll < 0.8:
        conditions = 'cloudy'
        precipitation = 0
    elif weather_roll < 0.92:
        conditions = 'snow' if (is_winter_hemisphere and latitude > 40) else 'rain'
        precipitation = random_in_range(1, 15)
        visibility = random_in_range(2, 8)
    elif weather_roll < 0.97:
        conditions = 'fog'
        precipitation = 0
        visibility = random_in_range(0.5, 3)
    elif weather_roll < 0.99:
        conditions = 'storm'
        precipitation = random_in_range(10, 40)
        visibility = random_in_range(1, 5)
    else:
        conditions = 'extreme'
        precipitation = random_in_range(30, 80)
        visibility = random_in_range(0.2, 2)

    # Temperature based on region and season
    base_temp = 20  # Default moderate
    if latitude > 50 or latitude < -40:
        base_temp = random_in_range(-15, 5) if is_winter_hemisphere else random_in_range(10, 25)
    elif abs(latitude) < 30:
        base_temp = random_in_range(22, 35)  # Tropical
    else:
        base_temp = random_in_range(-5, 15) if is_winter_hemisphere else random_in_range(15, 30)

    # Weather affects tower performance
    extreme_weather = conditions in ['storm', 'extreme']
    lightning_detected = extreme_weather and random.random() < 0.3

    return {
        'weather_id': generate_id('weather'),
        'tower_id': tower.get('tower_id', ''),
        'timestamp': timestamp.isoformat(),
        'temperature_celsius': base_temp + random_in_range(-5, 5),
        'humidity_percent': random_in_range(70, 95) if conditions in ['rain', 'fog'] else random_in_range(30, 70),
        'wind_speed_kmh': random_in_range(40, 120) if extreme_weather else random_in_range(5, 30),
        'wind_direction': random_int(0, 359),
        'precipitation_mm': precipitation,
        'atmospheric_pressure_hpa': random_in_range(980, 1030),
        'visibility_km': visibility,
        'conditions': conditions,
        'lightning_detected': lightning_detected,
    }


def generate_environmental_sensor(
    tower: Dict[str, Any],
    timestamp: Optional[datetime] = None
) -> Dict[str, Any]:
    """Generate environmental sensor data"""
    if timestamp is None:
        timestamp = datetime.now()

    tower_status = tower.get('status', 'healthy')
    has_power_issue = (tower_status in [TowerStatus.OUTAGE, 'outage']) and random.random() < 0.3
    has_interference_issue = (tower_status in [TowerStatus.DEGRADED, 'degraded']) and random.random() < 0.4

    # Door status - usually closed
    door_roll = random.random()
    if door_roll < 0.99:
        door_status = 'closed'
    elif door_roll < 0.995:
        door_status = 'open'
    else:
        door_status = 'tampered'

    return {
        'sensor_id': generate_id('env-sensor'),
        'tower_id': tower.get('tower_id', ''),
        'timestamp': timestamp.isoformat(),
        'power_quality': random_in_range(40, 75) if has_power_issue else random_in_range(90, 100),
        'power_fluctuations': random_int(10, 50) if has_power_issue else random_int(0, 3),
        'backup_battery_level': random_in_range(20, 60) if has_power_issue else random_in_range(80, 100),
        'interference_level': random_in_range(-70, -50) if has_interference_issue else random_in_range(-110, -85),
        'noise_floor': random_in_range(-95, -80) if has_interference_issue else random_in_range(-120, -100),
        'ground_resistance': random_in_range(5, 25),
        'cabinet_temperature': random_in_range(20, 45),
        'cabinet_humidity': random_in_range(20, 60),
        'equipment_vibration': random_in_range(5, 30),
        'door_status': door_status,
    }


def generate_equipment_sensor_data(
    tower: Dict[str, Any],
    timestamp: Optional[datetime] = None
) -> Dict[str, Any]:
    """Generate equipment sensor data with component health"""
    if timestamp is None:
        timestamp = datetime.now()

    tower_status = tower.get('status', 'healthy')
    has_equipment_issue = tower_status in [TowerStatus.OUTAGE, 'outage', TowerStatus.DEGRADED, 'degraded']

    # Generate component health for all major components
    component_health = []

    # Component definitions
    components = [
        {
            'component_name': 'Baseband Unit',
            'component_type': 'baseband',
            'degraded_chance': 0.3,
            'manufacturers': ['Ericsson', 'Nokia', 'Huawei', 'Samsung'],
            'serial_prefix': 'BBU',
            'life_range': (365, 1825),
        },
        {
            'component_name': 'RF Unit',
            'component_type': 'rf_unit',
            'degraded_chance': 0.4,
            'manufacturers': ['Ericsson', 'Nokia', 'Huawei', 'Samsung'],
            'serial_prefix': 'RFU',
            'life_range': (365, 1825),
        },
        {
            'component_name': 'Antenna Array',
            'component_type': 'antenna',
            'degraded_chance': 0.2,
            'manufacturers': ['Kathrein', 'CommScope', 'RFS'],
            'serial_prefix': 'ANT',
            'life_range': (730, 3650),
        },
        {
            'component_name': 'Power Supply',
            'component_type': 'power_supply',
            'degraded_chance': 0.25,
            'manufacturers': ['Emerson', 'Eltek', 'Delta'],
            'serial_prefix': 'PSU',
            'life_range': (365, 2190),
        },
        {
            'component_name': 'Cooling System',
            'component_type': 'cooling',
            'degraded_chance': 0.1,
            'manufacturers': ['Pfannenberg', 'Rittal'],
            'serial_prefix': 'COOL',
            'life_range': (365, 1825),
        },
    ]

    for comp in components:
        is_degraded = has_equipment_issue and random.random() < comp['degraded_chance']

        # Calculate maintenance date
        days_since_maintenance = random_int(60, 365) if comp['component_type'] != 'cooling' else random_int(30, 180)
        last_maintenance = timestamp - timedelta(days=days_since_maintenance)

        component_health.append({
            'component_name': comp['component_name'],
            'component_type': comp['component_type'],
            'health_score': random_in_range(50, 80) if is_degraded else random_in_range(85, 100),
            'status': 'degraded' if is_degraded else 'healthy',
            'last_maintenance': last_maintenance.isoformat(),
            'estimated_remaining_life_days': random_int(*comp['life_range']),
            'manufacturer': random_choice(comp['manufacturers']),
            'serial_number': f"{comp['serial_prefix']}-{random_int(100000, 999999)}",
        })

    # Mark components as failed if tower is in outage
    if tower_status in [TowerStatus.OUTAGE, 'outage'] and random.random() < 0.5:
        failed_idx = random_int(0, len(component_health) - 1)
        component_health[failed_idx]['status'] = 'failed'
        component_health[failed_idx]['health_score'] = random_in_range(0, 30)

    # Calculate last reboot
    hours_since_reboot = random_int(1, 72)
    last_reboot = timestamp - timedelta(hours=hours_since_reboot)

    return {
        'sensor_id': generate_id('equipment-sensor'),
        'tower_id': tower.get('tower_id', ''),
        'timestamp': timestamp.isoformat(),
        'component_health': component_health,
        'firmware_version': f"v{random_int(2, 5)}.{random_int(0, 20)}.{random_int(0, 100)}",
        'last_reboot': last_reboot.isoformat(),
        'uptime_hours': random_in_range(1, 720),
        'error_log_count': random_int(10, 100) if has_equipment_issue else random_int(0, 5),
        'warning_log_count': random_int(20, 150) if has_equipment_issue else random_int(0, 15),
        'fan_speed_rpm': random_int(2000, 4500),
        'power_consumption_watts': random_in_range(800, 2500),
        'signal_quality_db': random_in_range(-15, -8) if has_equipment_issue else random_in_range(-8, -3),
    }


def generate_all_sensor_data(
    tower: Dict[str, Any],
    timestamp: Optional[datetime] = None
) -> Dict[str, Any]:
    """Generate all sensor data for a tower"""
    if timestamp is None:
        timestamp = datetime.now()

    return {
        'antenna': generate_antenna_sensor_data(tower, timestamp),
        'weather': generate_weather_data(tower, timestamp),
        'environmental': generate_environmental_sensor(tower, timestamp),
        'equipment': generate_equipment_sensor_data(tower, timestamp),
    }


def generate_sensor_data_batch(
    towers: List[Dict[str, Any]],
    timestamp: Optional[datetime] = None
) -> Dict[str, List[Dict[str, Any]]]:
    """Batch generate sensor data for multiple towers"""
    if timestamp is None:
        timestamp = datetime.now()

    return {
        'antenna_sensors': [generate_antenna_sensor_data(tower, timestamp) for tower in towers],
        'weather_data': [generate_weather_data(tower, timestamp) for tower in towers],
        'environmental_sensors': [generate_environmental_sensor(tower, timestamp) for tower in towers],
        'equipment_sensors': [generate_equipment_sensor_data(tower, timestamp) for tower in towers],
    }


# ============================================
# Network Element Generators (AAU, HVAC)
# ============================================

AAU_MANUFACTURERS = ['Ericsson', 'Nokia', 'Huawei', 'Samsung', 'ZTE']
AAU_MODELS = {
    'Ericsson': ['AIR 6449', 'AIR 3246', 'AIR 6419', 'AIR 1281'],
    'Nokia': ['AirScale AWHQA', 'AirScale AWHQB', 'AAKAA', 'AAKAB'],
    'Huawei': ['AAU5613', 'AAU5614', 'AAU5639', 'AAU5640'],
    'Samsung': ['MT6401', 'MT6405', 'MT6410'],
    'ZTE': ['AAU6620', 'AAU6625', 'AAU6630'],
}
FREQUENCY_BANDS = ['700 MHz', '800 MHz', '1800 MHz', '1900 MHz', '2100 MHz', '2600 MHz', '3500 MHz', '3700 MHz']
MIMO_CONFIGS = ['2T2R', '4T4R', '8T8R', '32T32R', '64T64R', '128T128R']

HVAC_MANUFACTURERS = ['Emerson', 'Vertiv', 'Schneider', 'Delta', 'Stulz']
HVAC_MODELS = {
    'Emerson': ['NetSure 7100', 'NetSure 5100', 'Liebert CRV'],
    'Vertiv': ['Smartcool DSE', 'Smartcool ACU', 'Liebert HPM'],
    'Schneider': ['InRow RD', 'InRow RC', 'Uniflair LE'],
    'Delta': ['DPH Series', 'DPH Ultra', 'RT Series'],
    'Stulz': ['CyberAir 3', 'MiniSpace', 'Compact DX'],
}


def generate_aau(
    tower: Dict[str, Any],
    sector_index: int = 0
) -> Dict[str, Any]:
    """Generate AAU (Active Antenna Unit) for a tower sector"""
    manufacturer = random_choice(AAU_MANUFACTURERS)
    models = AAU_MODELS[manufacturer]
    tower_status = tower.get('status', 'healthy')
    has_tower_issue = tower_status in [TowerStatus.OUTAGE, 'outage', TowerStatus.DEGRADED, 'degraded']

    # Determine AAU status based on tower status
    status = NetworkElementStatus.OPERATIONAL
    if tower_status in [TowerStatus.OUTAGE, 'outage'] and random.random() < 0.5:
        status = random_choice([NetworkElementStatus.FAILED, NetworkElementStatus.DEGRADED])
    elif tower_status in [TowerStatus.DEGRADED, 'degraded'] and random.random() < 0.3:
        status = NetworkElementStatus.DEGRADED
    elif tower_status in [TowerStatus.MAINTENANCE, 'maintenance']:
        status = NetworkElementStatus.MAINTENANCE

    # Select 2-4 frequency bands based on tower technology
    technology = tower.get('technology', [])
    num_bands = random_int(2, 4) if len(technology) >= 3 else random_int(1, 3)
    selected_bands = list(set([random_choice(FREQUENCY_BANDS) for _ in range(num_bands)]))

    sectors = tower.get('sectors', [])
    sector = sectors[sector_index] if sector_index < len(sectors) else (sectors[0] if sectors else None)

    max_tx_power = random_in_range(200, 400)
    current_tx_power = (
        max_tx_power * random_in_range(0.7, 0.95) if status == NetworkElementStatus.OPERATIONAL
        else max_tx_power * random_in_range(0.3, 0.7)
    )

    # Calculate dates
    installed_days_ago = random_int(180, 1825)
    maintenance_days_ago = random_int(30, 180)
    calibration_days_ago = random_int(7, 90)

    return {
        'aau_id': generate_id('AAU'),
        'tower_id': tower.get('tower_id', ''),
        'sector_id': sector.get('sector_id') if sector else f"{tower.get('tower_id', '')}-S{sector_index + 1}",
        'manufacturer': manufacturer,
        'model': random_choice(models),
        'serial_number': f"SN-{manufacturer[:3].upper()}-{random_int(100000, 999999)}",
        'firmware_version': f"v{random_int(2, 8)}.{random_int(0, 20)}.{random_int(0, 99)}",
        'status': status.value,

        # RF characteristics
        'frequency_bands': selected_bands,
        'max_tx_power_watts': max_tx_power,
        'current_tx_power_watts': current_tx_power,
        'antenna_ports': random_choice([4, 8, 32, 64, 128]),
        'mimo_config': random_choice(MIMO_CONFIGS),
        'beamforming_enabled': random.random() < 0.7,

        # Performance metrics
        'temperature_celsius': random_in_range(55, 75) if has_tower_issue else random_in_range(35, 55),
        'power_consumption_watts': random_in_range(800, 1500),
        'vswr': random_in_range(1.8, 3.0) if has_tower_issue else random_in_range(1.1, 1.5),
        'efficiency_percent': random_in_range(60, 80) if has_tower_issue else random_in_range(85, 95),

        # Timestamps
        'installed_date': (datetime.now() - timedelta(days=installed_days_ago)).isoformat(),
        'last_maintenance': (datetime.now() - timedelta(days=maintenance_days_ago)).isoformat(),
        'last_calibration': (datetime.now() - timedelta(days=calibration_days_ago)).isoformat(),
    }


def generate_hvac_unit(tower: Dict[str, Any]) -> Dict[str, Any]:
    """Generate HVAC Unit for a tower"""
    manufacturer = random_choice(HVAC_MANUFACTURERS)
    models = HVAC_MODELS[manufacturer]

    # HVAC status - usually operational unless there are environmental issues
    has_hvac_issue = random.random() < 0.05  # 5% chance of HVAC issue
    status = NetworkElementStatus.OPERATIONAL
    compressor_status = 'running' if random.random() < 0.7 else 'idle'
    filter_condition = 'good'

    if has_hvac_issue:
        status = random_choice([NetworkElementStatus.DEGRADED, NetworkElementStatus.FAILED])
        compressor_status = 'fault' if random.random() < 0.5 else 'running'
        filter_condition = random_choice(['replace_soon', 'replace_now'])
    elif random.random() < 0.2:
        filter_condition = 'replace_soon'

    # Temperature based on tower location
    latitude = tower.get('latitude', 40.0)
    ambient_temp = random_in_range(25, 40) if abs(latitude) < 30 else random_in_range(15, 30)
    setpoint = random_in_range(20, 25)
    current_temp = random_in_range(30, 45) if has_hvac_issue else random_in_range(setpoint - 2, setpoint + 2)

    # Determine mode
    if current_temp > setpoint:
        mode = 'cooling'
    elif ambient_temp < setpoint - 5:
        mode = 'heating'
    else:
        mode = 'auto'

    # Calculate dates
    installed_days_ago = random_int(365, 2555)
    maintenance_days_ago = random_int(30, 180)
    filter_change_days_ago = random_int(30, 365)

    return {
        'hvac_id': generate_id('HVAC'),
        'tower_id': tower.get('tower_id', ''),
        'manufacturer': manufacturer,
        'model': random_choice(models),
        'serial_number': f"HVAC-{random_int(100000, 999999)}",
        'status': status.value,

        # Operational parameters
        'cooling_capacity_kw': random_in_range(5, 20),
        'heating_capacity_kw': random_in_range(3, 10),
        'current_mode': mode,
        'setpoint_celsius': setpoint,
        'current_temp_celsius': current_temp,
        'humidity_percent': random_in_range(30, 60),

        # Performance
        'power_consumption_watts': random_in_range(500, 2000),
        'compressor_status': compressor_status,
        'filter_condition': filter_condition,
        'refrigerant_level_percent': random_in_range(60, 85) if has_hvac_issue else random_in_range(90, 100),

        # Alarms
        'high_temp_alarm': current_temp > 40,
        'low_temp_alarm': current_temp < 10,
        'compressor_fault': compressor_status == 'fault',

        # Timestamps
        'installed_date': (datetime.now() - timedelta(days=installed_days_ago)).isoformat(),
        'last_maintenance': (datetime.now() - timedelta(days=maintenance_days_ago)).isoformat(),
        'last_filter_change': (datetime.now() - timedelta(days=filter_change_days_ago)).isoformat(),
    }


def generate_network_elements(tower: Dict[str, Any]) -> Dict[str, Any]:
    """Generate all network elements for a tower"""
    sectors = tower.get('sectors', [])
    num_sectors = len(sectors) if sectors else 3

    return {
        'aaus': [generate_aau(tower, i) for i in range(num_sectors)],
        'hvac': generate_hvac_unit(tower),
    }
