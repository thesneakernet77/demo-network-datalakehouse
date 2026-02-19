"""SQLAlchemy database models"""
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, JSON, Index
from sqlalchemy.sql import func
from .database import Base


class CellTowerModel(Base):
    __tablename__ = "cell_towers"

    # Primary key with explicit ID assignment for bulk inserts
    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    tower_id = Column(String, unique=True, index=True, nullable=False)
    site_id = Column(String, index=True)
    region = Column(String, index=True)
    geographic_region = Column(String, index=True)  # For dashboard filtering (USA, UK, APAC, etc.)
    provider = Column(String, index=True)  # Carrier/operator name
    city = Column(String)
    country = Column(String)
    latitude = Column(Float)
    longitude = Column(Float)
    elevation_m = Column(Float)
    manufacturer = Column(String, index=True)
    hardware_model = Column(String)
    firmware_version = Column(String)
    baseband_version = Column(String)
    software_version = Column(String)
    site_type = Column(String, index=True)
    site_access_type = Column(String)
    tower_height_m = Column(Float)
    antenna_height_m = Column(Float)
    sectors = Column(JSON)  # Store as JSON array
    coverage_radius_km = Column(Float)
    terrain_type = Column(String)
    technology = Column(JSON)  # Store as JSON array
    capacity = Column(Integer)
    backhaul_type = Column(String)
    backhaul_capacity_mbps = Column(Integer)
    core_network_node = Column(String)
    has_redundancy = Column(Boolean)
    power_source = Column(String)
    battery_backup_hours = Column(Float)
    avg_power_consumption_kw = Column(Float)
    has_generator = Column(Boolean)
    generator_type = Column(String, nullable=True)
    site_owner = Column(String)
    is_shared_site = Column(Boolean)
    maintenance_schedule = Column(String)
    sla_tier = Column(String)
    license_number = Column(String)
    site_accessibility = Column(String)
    climate_zone = Column(String)
    status = Column(String, index=True)
    commissioned_date = Column(DateTime)
    last_maintenance = Column(DateTime)
    last_inspection = Column(DateTime)
    next_maintenance_due = Column(DateTime)
    neighbor_towers = Column(JSON)  # Store as JSON array
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class KPIMetricsModel(Base):
    __tablename__ = "kpi_metrics"

    # Composite indexes for faster queries
    __table_args__ = (
        Index('idx_kpi_tower_timestamp', 'tower_id', 'timestamp'),
        Index('idx_kpi_timestamp_desc', 'timestamp'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    metric_id = Column(String, unique=True, index=True, nullable=False)
    tower_id = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)
    call_setup_success_rate = Column(Float)
    call_drop_rate = Column(Float)
    handover_success_rate = Column(Float)
    rrc_success_rate = Column(Float)
    avg_latency = Column(Float)
    packet_loss_rate = Column(Float)
    throughput_mbps = Column(Float)
    avg_throughput_dl = Column(Float)  # Downlink throughput in Mbps
    avg_throughput_ul = Column(Float)  # Uplink throughput in Mbps
    active_users = Column(Integer)
    resource_block_utilization = Column(Float)
    cqi_average = Column(Float)
    sinr_average = Column(Float)
    rsrp_average = Column(Float)
    rsrq_average = Column(Float)
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    temperature = Column(Float)
    tx_power = Column(Float)
    rx_power = Column(Float)

    # Weather data (from live weather API)
    weather_conditions = Column(String, nullable=True)  # e.g., "Heavy rain", "Clear sky"
    weather_impact = Column(Float, nullable=True)       # Overall impact factor 0.0-1.0
    temperature_outdoor = Column(Float, nullable=True)  # Outdoor temperature in Celsius
    precipitation_mm = Column(Float, nullable=True)     # Rain/snow in mm
    wind_speed_kmh = Column(Float, nullable=True)       # Wind speed in km/h


# ============================================
# Aggregated KPI Tables for Tiered Retention
# ============================================

class KPIMetrics1MinModel(Base):
    """1-minute aggregated KPIs - retained for 6 hours"""
    __tablename__ = "kpi_metrics_1min"

    __table_args__ = (
        Index('idx_kpi_1min_tower_timestamp', 'tower_id', 'timestamp'),
        Index('idx_kpi_1min_timestamp', 'timestamp'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    tower_id = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)  # Start of 1-min bucket
    sample_count = Column(Integer)  # Number of raw samples aggregated
    # Averaged metrics
    call_setup_success_rate = Column(Float)
    call_drop_rate = Column(Float)
    handover_success_rate = Column(Float)
    rrc_success_rate = Column(Float)
    avg_latency = Column(Float)
    packet_loss_rate = Column(Float)
    throughput_mbps = Column(Float)
    active_users = Column(Float)  # Average
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    temperature = Column(Float)
    # Min/Max for anomaly detection
    latency_max = Column(Float)
    cpu_max = Column(Float)
    temperature_max = Column(Float)


class KPIMetrics5MinModel(Base):
    """5-minute aggregated KPIs - retained for 24 hours"""
    __tablename__ = "kpi_metrics_5min"

    __table_args__ = (
        Index('idx_kpi_5min_tower_timestamp', 'tower_id', 'timestamp'),
        Index('idx_kpi_5min_timestamp', 'timestamp'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    tower_id = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)  # Start of 5-min bucket
    sample_count = Column(Integer)
    call_setup_success_rate = Column(Float)
    call_drop_rate = Column(Float)
    handover_success_rate = Column(Float)
    rrc_success_rate = Column(Float)
    avg_latency = Column(Float)
    packet_loss_rate = Column(Float)
    throughput_mbps = Column(Float)
    active_users = Column(Float)
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    temperature = Column(Float)
    latency_max = Column(Float)
    cpu_max = Column(Float)
    temperature_max = Column(Float)


class KPIMetricsHourlyModel(Base):
    """Hourly aggregated KPIs - retained for 7 days"""
    __tablename__ = "kpi_metrics_hourly"

    __table_args__ = (
        Index('idx_kpi_hourly_tower_timestamp', 'tower_id', 'timestamp'),
        Index('idx_kpi_hourly_timestamp', 'timestamp'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    tower_id = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)  # Start of hour
    sample_count = Column(Integer)
    call_setup_success_rate = Column(Float)
    call_drop_rate = Column(Float)
    handover_success_rate = Column(Float)
    rrc_success_rate = Column(Float)
    avg_latency = Column(Float)
    packet_loss_rate = Column(Float)
    throughput_mbps = Column(Float)
    active_users = Column(Float)
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    temperature = Column(Float)
    latency_max = Column(Float)
    cpu_max = Column(Float)
    temperature_max = Column(Float)


class KPIMetricsDailyModel(Base):
    """Daily aggregated KPIs - retained for 30 days"""
    __tablename__ = "kpi_metrics_daily"

    __table_args__ = (
        Index('idx_kpi_daily_tower_timestamp', 'tower_id', 'timestamp'),
        Index('idx_kpi_daily_timestamp', 'timestamp'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    tower_id = Column(String, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)  # Start of day (midnight)
    sample_count = Column(Integer)
    call_setup_success_rate = Column(Float)
    call_drop_rate = Column(Float)
    handover_success_rate = Column(Float)
    rrc_success_rate = Column(Float)
    avg_latency = Column(Float)
    packet_loss_rate = Column(Float)
    throughput_mbps = Column(Float)
    active_users = Column(Float)
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    temperature = Column(Float)
    latency_max = Column(Float)
    cpu_max = Column(Float)
    temperature_max = Column(Float)


class AlertModel(Base):
    __tablename__ = "alerts"

    # Composite indexes for faster queries
    __table_args__ = (
        Index('idx_alert_tower_timestamp', 'tower_id', 'timestamp'),
        Index('idx_alert_status_severity', 'status', 'severity'),
        Index('idx_alert_timestamp_status', 'timestamp', 'status'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    alert_id = Column(String, unique=True, index=True, nullable=False)
    tower_id = Column(String, index=True, nullable=False)
    type = Column(String, index=True)
    severity = Column(String, index=True)
    status = Column(String, index=True)
    title = Column(String)
    description = Column(Text)
    timestamp = Column(DateTime, index=True, nullable=False)
    resolved_at = Column(DateTime, nullable=True)
    impacted_users = Column(Integer)
    root_cause = Column(Text, nullable=True)


class SelfHealingActionModel(Base):
    __tablename__ = "self_healing_actions"

    # Composite indexes for faster queries
    __table_args__ = (
        Index('idx_action_tower_status', 'tower_id', 'status'),
        Index('idx_action_status_time', 'status', 'start_time'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    action_id = Column(String, unique=True, index=True, nullable=False)
    alert_id = Column(String, index=True, nullable=True)
    tower_id = Column(String, index=True, nullable=False)
    action_type = Column(String, index=True)
    status = Column(String, index=True)
    description = Column(Text)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=True)
    effectiveness_score = Column(Float, nullable=True)
    automated = Column(Boolean)
    executed_by = Column(String)


class LLMConfigModel(Base):
    __tablename__ = "llm_config"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    config_key = Column(String, unique=True, index=True, nullable=False, default="default")
    provider = Column(String)  # openai, anthropic, cloudera, custom
    endpoint_url = Column(String, nullable=True)
    api_key = Column(String, nullable=True)
    jwt_token = Column(Text, nullable=True)
    jwt_token_expires = Column(DateTime, nullable=True)
    model_name = Column(String, nullable=True)
    temperature = Column(Float, default=0.7)
    max_tokens = Column(Integer, default=2000)
    enabled = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SystemSettingsModel(Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    setting_key = Column(String, unique=True, index=True, nullable=False, default="default")
    backend_api_url = Column(String, nullable=True)  # Frontend config: which backend to use

    # Slack Integration Settings
    slack_enabled = Column(Boolean, default=False)
    slack_webhook_url = Column(String, nullable=True)
    slack_channel = Column(String, default="#network-alerts")
    slack_notify_alerts = Column(Boolean, default=True)  # Notify on new alerts
    slack_notify_actions = Column(Boolean, default=True)  # Notify on self-healing actions
    slack_notify_critical_only = Column(Boolean, default=False)  # Only critical severity

    # Serper API Settings (for web search)
    serper_api_key = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class ClouderaServicesModel(Base):
    """Configuration for all Cloudera Data Platform services"""
    __tablename__ = "cloudera_services"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    config_key = Column(String, unique=True, index=True, nullable=False, default="default")

    # Apache NiFi - Data ingestion
    nifi_enabled = Column(Boolean, default=False)
    nifi_url = Column(String, nullable=True)
    nifi_username = Column(String, nullable=True)
    nifi_password = Column(String, nullable=True)
    nifi_status = Column(String, default="disconnected")  # connected, disconnected, error

    # Apache Kafka - Message streaming
    kafka_enabled = Column(Boolean, default=False)
    kafka_bootstrap_servers = Column(String, nullable=True)  # comma-separated list
    kafka_topics = Column(JSON, nullable=True)  # array of topic names
    kafka_security_protocol = Column(String, default="PLAINTEXT")  # PLAINTEXT, SSL, SASL_SSL
    kafka_sasl_mechanism = Column(String, nullable=True)  # PLAIN, SCRAM-SHA-256, GSSAPI
    kafka_username = Column(String, nullable=True)
    kafka_password = Column(String, nullable=True)
    kafka_status = Column(String, default="disconnected")

    # Apache Spark - Stream processing
    spark_enabled = Column(Boolean, default=False)
    spark_master_url = Column(String, nullable=True)  # spark://host:port or yarn
    spark_app_name = Column(String, default="TelcoSelfHealing")
    spark_executor_memory = Column(String, default="2g")
    spark_executor_cores = Column(Integer, default=2)
    spark_status = Column(String, default="disconnected")

    # Apache Kudu - Real-time storage
    kudu_enabled = Column(Boolean, default=False)
    kudu_master_addresses = Column(String, nullable=True)  # comma-separated list
    kudu_table_prefix = Column(String, default="telco_")
    kudu_status = Column(String, default="disconnected")

    # Apache Iceberg - Data lakehouse
    iceberg_enabled = Column(Boolean, default=False)
    iceberg_catalog_url = Column(String, nullable=True)
    iceberg_catalog_type = Column(String, default="hive")  # hive, hadoop, rest
    iceberg_warehouse = Column(String, nullable=True)
    iceberg_namespace = Column(String, default="telco_data")
    iceberg_status = Column(String, default="disconnected")

    # Apache Atlas - Data governance
    atlas_enabled = Column(Boolean, default=False)
    atlas_url = Column(String, nullable=True)
    atlas_username = Column(String, nullable=True)
    atlas_password = Column(String, nullable=True)
    atlas_status = Column(String, default="disconnected")

    # Apache Airflow - Workflow orchestration
    airflow_enabled = Column(Boolean, default=False)
    airflow_url = Column(String, nullable=True)
    airflow_username = Column(String, nullable=True)
    airflow_password = Column(String, nullable=True)
    airflow_status = Column(String, default="disconnected")

    # Cloudera ML - Machine Learning
    cml_enabled = Column(Boolean, default=False)
    cml_workspace_url = Column(String, nullable=True)
    cml_api_key = Column(String, nullable=True)
    cml_project_name = Column(String, nullable=True)
    cml_status = Column(String, default="disconnected")

    # Cloudera Data Warehouse (CDW) - Analytics
    cdw_enabled = Column(Boolean, default=False)
    cdw_jdbc_url = Column(String, nullable=True)
    cdw_username = Column(String, nullable=True)
    cdw_password = Column(String, nullable=True)
    cdw_status = Column(String, default="disconnected")

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# ============================================
# Network Elements (AAU, HVAC, SMSC, HLR)
# ============================================

class AAUModel(Base):
    """Active Antenna Unit - main network component in tower"""
    __tablename__ = "aau_units"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    aau_id = Column(String, unique=True, index=True, nullable=False)
    tower_id = Column(String, index=True, nullable=False)
    sector_id = Column(String, index=True)
    manufacturer = Column(String, index=True)
    model = Column(String)
    serial_number = Column(String)
    firmware_version = Column(String)
    status = Column(String, index=True)  # operational, degraded, failed, maintenance, offline

    # RF characteristics
    frequency_bands = Column(JSON)  # Array of frequency bands
    max_tx_power_watts = Column(Float)
    current_tx_power_watts = Column(Float)
    antenna_ports = Column(Integer)
    mimo_config = Column(String)  # e.g., "64T64R", "32T32R"
    beamforming_enabled = Column(Boolean)

    # Performance metrics
    temperature_celsius = Column(Float)
    power_consumption_watts = Column(Float)
    vswr = Column(Float)  # Voltage Standing Wave Ratio
    efficiency_percent = Column(Float)

    # Timestamps
    installed_date = Column(DateTime)
    last_maintenance = Column(DateTime)
    last_calibration = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class HVACUnitModel(Base):
    """HVAC Unit for tower climate control"""
    __tablename__ = "hvac_units"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    hvac_id = Column(String, unique=True, index=True, nullable=False)
    tower_id = Column(String, index=True, nullable=False)
    manufacturer = Column(String, index=True)
    model = Column(String)
    serial_number = Column(String)
    status = Column(String, index=True)

    # Operational parameters
    cooling_capacity_kw = Column(Float)
    heating_capacity_kw = Column(Float)
    current_mode = Column(String)  # cooling, heating, fan_only, off, auto
    setpoint_celsius = Column(Float)
    current_temp_celsius = Column(Float)
    humidity_percent = Column(Float)

    # Performance
    power_consumption_watts = Column(Float)
    compressor_status = Column(String)  # running, idle, fault
    filter_condition = Column(String)  # good, replace_soon, replace_now
    refrigerant_level_percent = Column(Float)

    # Alarms
    high_temp_alarm = Column(Boolean)
    low_temp_alarm = Column(Boolean)
    compressor_fault = Column(Boolean)

    # Timestamps
    installed_date = Column(DateTime)
    last_maintenance = Column(DateTime)
    last_filter_change = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SMSCModel(Base):
    """SMS Center for messaging services"""
    __tablename__ = "smsc_nodes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    smsc_id = Column(String, unique=True, index=True, nullable=False)
    region = Column(String, index=True)  # Geographic region
    provider = Column(String, index=True)
    name = Column(String)
    status = Column(String, index=True)

    # Capacity and load
    max_tps = Column(Integer)  # Transactions per second
    current_tps = Column(Integer)
    queue_depth = Column(Integer)
    max_queue_depth = Column(Integer)

    # Performance metrics
    delivery_success_rate = Column(Float)
    avg_delivery_time_ms = Column(Float)
    pending_messages = Column(Integer)
    failed_messages_24h = Column(Integer)

    # Connectivity
    connected_hlrs = Column(JSON)  # Array of HLR IDs
    connected_gateways = Column(JSON)  # Array of gateway IDs
    primary_ip = Column(String)
    backup_ip = Column(String)

    # Hardware
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    storage_utilization = Column(Float)

    # Timestamps
    last_restart = Column(DateTime)
    last_health_check = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class HLRModel(Base):
    """Home Location Register for subscriber/location tracking"""
    __tablename__ = "hlr_nodes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    hlr_id = Column(String, unique=True, index=True, nullable=False)
    region = Column(String, index=True)
    provider = Column(String, index=True)
    name = Column(String)
    status = Column(String, index=True)

    # Capacity
    max_subscribers = Column(Integer)
    active_subscribers = Column(Integer)
    subscriber_utilization = Column(Float)

    # Performance
    query_rate_per_second = Column(Integer)
    avg_response_time_ms = Column(Float)
    failed_queries_24h = Column(Integer)
    location_update_rate = Column(Integer)

    # Connectivity
    connected_mscs = Column(JSON)  # Mobile Switching Centers
    connected_sgsns = Column(JSON)  # SGSN nodes
    connected_mmes = Column(JSON)  # MME nodes (4G)

    # Replication
    replication_status = Column(String)  # synced, syncing, out_of_sync, error
    replica_lag_ms = Column(Integer)
    backup_hlr_id = Column(String, nullable=True)

    # Hardware
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    disk_utilization = Column(Float)

    # Timestamps
    last_backup = Column(DateTime)
    last_sync = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class MSCModel(Base):
    """Mobile Switching Center - Core voice/circuit switching"""
    __tablename__ = "msc_nodes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    msc_id = Column(String, unique=True, index=True, nullable=False)
    region = Column(String, index=True)
    provider = Column(String, index=True)
    name = Column(String)
    location = Column(String)
    status = Column(String, index=True)  # operational, degraded, maintenance, failed

    # Capacity
    max_call_capacity = Column(Integer)
    active_calls = Column(Integer)
    call_utilization_percent = Column(Float)
    max_subscribers = Column(Integer)
    registered_subscribers = Column(Integer)

    # Performance
    call_setup_success_rate = Column(Float)
    call_completion_rate = Column(Float)
    avg_call_duration_seconds = Column(Float)
    handover_success_rate = Column(Float)
    failed_calls_24h = Column(Integer)

    # Connectivity
    connected_bscs = Column(JSON)  # Base Station Controllers
    connected_hlrs = Column(JSON)
    connected_smscs = Column(JSON)
    connected_mgws = Column(JSON)  # Media Gateways
    primary_ip = Column(String)
    backup_ip = Column(String)

    # Hardware
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    disk_utilization = Column(Float)

    # Timestamps
    last_restart = Column(DateTime)
    last_health_check = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SGWModel(Base):
    """Serving Gateway - LTE user plane handler"""
    __tablename__ = "sgw_nodes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    sgw_id = Column(String, unique=True, index=True, nullable=False)
    region = Column(String, index=True)
    provider = Column(String, index=True)
    name = Column(String)
    location = Column(String)
    status = Column(String, index=True)

    # Capacity
    max_bearers = Column(Integer)
    active_bearers = Column(Integer)
    bearer_utilization_percent = Column(Float)
    max_throughput_gbps = Column(Float)
    current_throughput_gbps = Column(Float)

    # Performance
    gtp_tunnel_setup_success_rate = Column(Float)
    avg_latency_ms = Column(Float)
    packet_loss_rate = Column(Float)
    failed_bearer_setups_24h = Column(Integer)

    # Connectivity
    connected_enbs = Column(JSON)  # eNodeBs
    connected_mmes = Column(JSON)
    connected_pgws = Column(JSON)
    primary_ip = Column(String)
    backup_ip = Column(String)

    # Hardware
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    network_utilization_percent = Column(Float)

    # Timestamps
    last_restart = Column(DateTime)
    last_health_check = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class PGWModel(Base):
    """Packet Data Network Gateway - Internet/external connectivity"""
    __tablename__ = "pgw_nodes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    pgw_id = Column(String, unique=True, index=True, nullable=False)
    region = Column(String, index=True)
    provider = Column(String, index=True)
    name = Column(String)
    location = Column(String)
    status = Column(String, index=True)

    # Capacity
    max_sessions = Column(Integer)
    active_sessions = Column(Integer)
    session_utilization_percent = Column(Float)
    max_throughput_gbps = Column(Float)
    current_throughput_gbps = Column(Float)

    # Performance
    session_setup_success_rate = Column(Float)
    avg_latency_ms = Column(Float)
    packet_loss_rate = Column(Float)
    failed_sessions_24h = Column(Integer)

    # IP Pool Management
    total_ip_pool = Column(Integer)
    assigned_ips = Column(Integer)
    ip_utilization_percent = Column(Float)

    # Connectivity
    connected_sgws = Column(JSON)
    connected_pcrf = Column(String)  # Policy server
    connected_ocs = Column(String)  # Online Charging System
    primary_ip = Column(String)
    backup_ip = Column(String)

    # Hardware
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    network_utilization_percent = Column(Float)

    # Timestamps
    last_restart = Column(DateTime)
    last_health_check = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class MMEModel(Base):
    """Mobility Management Entity - LTE control plane"""
    __tablename__ = "mme_nodes"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    mme_id = Column(String, unique=True, index=True, nullable=False)
    region = Column(String, index=True)
    provider = Column(String, index=True)
    name = Column(String)
    location = Column(String)
    status = Column(String, index=True)

    # Capacity
    max_ue_capacity = Column(Integer)  # User Equipment
    connected_ues = Column(Integer)
    ue_utilization_percent = Column(Float)
    max_enbs = Column(Integer)
    connected_enbs_count = Column(Integer)

    # Performance
    attach_success_rate = Column(Float)
    handover_success_rate = Column(Float)
    paging_success_rate = Column(Float)
    avg_attach_latency_ms = Column(Float)
    failed_attaches_24h = Column(Integer)

    # Connectivity
    connected_enbs = Column(JSON)  # eNodeBs
    connected_sgws = Column(JSON)
    connected_pgws = Column(JSON)
    connected_hss = Column(String)  # Home Subscriber Server
    primary_ip = Column(String)
    backup_ip = Column(String)

    # Hardware
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)
    signaling_load_percent = Column(Float)

    # Timestamps
    last_restart = Column(DateTime)
    last_health_check = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class DataCenterModel(Base):
    """Core Data Center / CHQ - Houses core network elements"""
    __tablename__ = "data_centers"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    dc_id = Column(String, unique=True, index=True, nullable=False)
    region = Column(String, index=True)
    provider = Column(String, index=True)
    name = Column(String)
    location = Column(String)
    city = Column(String)
    country = Column(String)
    latitude = Column(Float)
    longitude = Column(Float)
    tier = Column(String)  # Tier 1-4
    status = Column(String, index=True)

    # Infrastructure
    total_rack_units = Column(Integer)
    used_rack_units = Column(Integer)
    power_capacity_mw = Column(Float)
    current_power_mw = Column(Float)
    cooling_capacity_mw = Column(Float)
    pue = Column(Float)  # Power Usage Effectiveness

    # Network Elements Hosted
    hosted_mscs = Column(JSON)
    hosted_sgws = Column(JSON)
    hosted_pgws = Column(JSON)
    hosted_mmes = Column(JSON)
    hosted_hlrs = Column(JSON)
    hosted_smscs = Column(JSON)

    # Connectivity
    network_uplinks_gbps = Column(Float)
    current_network_utilization_percent = Column(Float)
    connected_regions = Column(JSON)

    # Hardware
    total_servers = Column(Integer)
    active_servers = Column(Integer)
    avg_cpu_utilization = Column(Float)
    avg_memory_utilization = Column(Float)
    avg_storage_utilization = Column(Float)

    # Environmental
    avg_temperature_celsius = Column(Float)
    avg_humidity_percent = Column(Float)
    ups_status = Column(String)
    generator_status = Column(String)

    # Timestamps
    commissioned_date = Column(DateTime)
    last_maintenance = Column(DateTime)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class ComponentMetricsHistoryModel(Base):
    """Historical metrics for datacenter components (MSC, SGW, PGW, MME, HLR, SMSC)"""
    __tablename__ = "component_metrics_history"

    __table_args__ = (
        Index('idx_component_metrics_type_id', 'component_type', 'component_id'),
        Index('idx_component_metrics_timestamp', 'recorded_at'),
    )

    id = Column(Integer, primary_key=True, index=True)
    component_type = Column(String, index=True, nullable=False)  # MSC, SGW, PGW, MME, HLR, SMSC
    component_id = Column(String, index=True, nullable=False)
    datacenter_id = Column(String, index=True, nullable=True)

    # Utilization metrics
    utilization_percent = Column(Float)
    cpu_utilization = Column(Float)
    memory_utilization = Column(Float)

    # Capacity metrics
    capacity_current = Column(Float)
    capacity_max = Column(Float)

    # Performance metrics
    performance_score = Column(Float)  # Calculated from success rates
    latency_ms = Column(Float)
    error_count = Column(Integer)

    # Status
    status = Column(String)

    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class CapacityPlanningExecutionModel(Base):
    """Store capacity planning execution state for multi-worker persistence"""
    __tablename__ = "capacity_planning_executions"

    __table_args__ = (
        Index('idx_capacity_exec_status', 'status'),
        Index('idx_capacity_exec_created', 'created_at'),
    )

    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(String, unique=True, index=True, nullable=False)
    status = Column(String, index=True, nullable=False)  # pending, running, completed, failed

    # Timestamps
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))

    # Current state
    current_agent = Column(String)
    current_agent_name = Column(String)
    progress_percent = Column(Float, default=0.0)

    # Request parameters
    analysis_mode = Column(String, default="current_state")
    target_backhaul_type = Column(String)
    current_backhaul_filter = Column(JSON)  # List of strings
    region = Column(String)
    city = Column(String)
    datacenter_ids = Column(JSON)  # List of strings
    tower_ids = Column(JSON)  # List of strings
    include_towers = Column(Boolean, default=True)
    include_datacenters = Column(Boolean, default=True)
    include_cost_estimate = Column(Boolean, default=True)

    # Agent outputs (stored as JSON)
    thoughts = Column(JSON)  # List of thought dicts
    data_collector_output = Column(JSON)
    upgrade_analysis = Column(JSON)
    hardware_compatibility = Column(JSON)
    datacenter_analysis = Column(JSON)

    # Final result
    result = Column(JSON)
    error = Column(Text)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# ============================================
# AI Analysis Models
# ============================================

class AIInsightModel(Base):
    """AI-generated insights for network analysis"""
    __tablename__ = "ai_insights"

    __table_args__ = (
        Index('idx_insight_type_severity', 'insight_type', 'severity'),
        Index('idx_insight_timestamp', 'created_at'),
        Index('idx_insight_expires', 'expires_at'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    insight_id = Column(String, unique=True, index=True, nullable=False)
    insight_type = Column(String, index=True, nullable=False)  # pattern_detected, anomaly_forecast, root_cause, etc.
    severity = Column(String, index=True, nullable=False)  # info, warning, critical
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=False)
    confidence = Column(Float, nullable=False)
    affected_tower_ids = Column(JSON)  # Array of tower IDs
    related_alert_ids = Column(JSON)  # Array of alert IDs
    insight_metadata = Column(JSON)  # Charts, stats, additional data
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime, nullable=True)  # When insight is no longer relevant


class AIAlertAnalysisModel(Base):
    """LLM-powered analysis of individual alerts"""
    __tablename__ = "ai_alert_analyses"

    __table_args__ = (
        Index('idx_analysis_alert', 'alert_id'),
        Index('idx_analysis_tower', 'tower_id'),
        Index('idx_analysis_timestamp', 'created_at'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    analysis_id = Column(String, unique=True, index=True, nullable=False)
    alert_id = Column(String, index=True, nullable=False)
    tower_id = Column(String, index=True, nullable=False)

    # Analysis results
    summary = Column(Text, nullable=False)
    root_cause = Column(Text, nullable=False)
    recommendations = Column(JSON, nullable=False)  # Array of recommendations
    confidence = Column(Float, nullable=False)
    reasoning = Column(Text)  # AI reasoning for the analysis

    # Autonomous decision
    should_execute_autonomously = Column(Boolean, default=False)
    urgency_score = Column(Integer, default=5)  # 1-10 scale

    # Sensor context used
    sensor_data_used = Column(JSON)  # Summary of sensor data analyzed

    created_at = Column(DateTime(timezone=True), server_default=func.now())


class AIActionPlanModel(Base):
    """Autonomous action plans generated by AI"""
    __tablename__ = "ai_action_plans"

    __table_args__ = (
        Index('idx_plan_alert', 'alert_id'),
        Index('idx_plan_tower', 'tower_id'),
        Index('idx_plan_status', 'status'),
        Index('idx_plan_timestamp', 'created_at'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    plan_id = Column(String, unique=True, index=True, nullable=False)
    alert_id = Column(String, index=True, nullable=False)
    tower_id = Column(String, index=True, nullable=False)
    analysis_id = Column(String, index=True, nullable=True)  # Link to AIAlertAnalysis

    # Plan details
    root_cause = Column(Text, nullable=False)
    priority = Column(String, index=True, nullable=False)  # low, medium, high, critical
    status = Column(String, index=True, nullable=False)  # pending, executing, completed, failed, cancelled
    steps = Column(JSON, nullable=False)  # Array of action steps

    # Execution tracking
    current_step_index = Column(Integer, default=0)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    execution_log = Column(JSON)  # Array of execution log entries
    failure_reason = Column(Text, nullable=True)

    # Results
    success = Column(Boolean, nullable=True)
    created_actions = Column(JSON)  # Array of SelfHealingAction IDs created

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# ============================================
# SLA Configuration & Monitoring
# ============================================

class SLAConfigModel(Base):
    """SLA targets and thresholds for network performance"""
    __tablename__ = "sla_config"

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    config_key = Column(String, unique=True, index=True, nullable=False, default="default")

    # Availability SLAs
    uptime_target_percent = Column(Float, default=99.9)  # Target uptime %
    max_outage_duration_minutes = Column(Integer, default=30)  # Max single outage duration
    max_monthly_downtime_minutes = Column(Integer, default=43)  # ~99.9% monthly

    # Latency SLAs
    max_latency_ms = Column(Float, default=50.0)  # Max acceptable latency
    latency_p95_target_ms = Column(Float, default=30.0)  # 95th percentile target
    latency_p99_target_ms = Column(Float, default=100.0)  # 99th percentile target

    # Quality SLAs
    min_call_success_rate = Column(Float, default=99.0)  # Minimum call setup success
    max_call_drop_rate = Column(Float, default=1.0)  # Maximum call drop rate
    max_packet_loss_percent = Column(Float, default=0.5)  # Maximum packet loss
    min_throughput_mbps = Column(Float, default=10.0)  # Minimum throughput

    # Response SLAs
    critical_response_minutes = Column(Integer, default=15)  # Response time for critical
    warning_response_minutes = Column(Integer, default=60)  # Response time for warnings
    resolution_target_hours = Column(Integer, default=4)  # Target resolution time

    # Financial Parameters
    revenue_per_user_per_hour = Column(Float, default=0.50)  # Revenue impact per user-hour
    cost_per_outage_minute = Column(Float, default=1000.0)  # Fixed cost per minute of outage
    sla_breach_penalty_percent = Column(Float, default=10.0)  # Penalty as % of monthly bill

    # Alerting Thresholds (when to warn before breach)
    warning_threshold_percent = Column(Float, default=90.0)  # Warn at 90% of limit
    critical_threshold_percent = Column(Float, default=95.0)  # Critical at 95% of limit

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SLABreachModel(Base):
    """Track SLA breaches for reporting and penalties"""
    __tablename__ = "sla_breaches"

    __table_args__ = (
        Index('idx_breach_tower', 'tower_id'),
        Index('idx_breach_type', 'breach_type'),
        Index('idx_breach_timestamp', 'breach_start'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    breach_id = Column(String, unique=True, index=True, nullable=False)
    tower_id = Column(String, index=True, nullable=True)  # Null for network-wide
    region = Column(String, index=True, nullable=True)

    # Breach details
    breach_type = Column(String, index=True, nullable=False)  # uptime, latency, quality, response
    metric_name = Column(String, nullable=False)  # Specific metric breached
    sla_target = Column(Float, nullable=False)  # What was the target
    actual_value = Column(Float, nullable=False)  # What was achieved
    severity = Column(String, index=True, nullable=False)  # warning, breach

    # Timing
    breach_start = Column(DateTime, nullable=False)
    breach_end = Column(DateTime, nullable=True)
    duration_minutes = Column(Integer, nullable=True)

    # Impact
    affected_users = Column(Integer, default=0)
    affected_towers = Column(Integer, default=1)
    financial_impact = Column(Float, default=0.0)  # Calculated $ impact

    # Resolution
    resolved = Column(Boolean, default=False)
    resolution_notes = Column(Text, nullable=True)
    related_alert_ids = Column(JSON, nullable=True)  # Linked alerts
    related_action_ids = Column(JSON, nullable=True)  # Linked remediation actions

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# ============================================
# Financial Impact Tracking
# ============================================

class FinancialImpactModel(Base):
    """Track financial impact of network events"""
    __tablename__ = "financial_impacts"

    __table_args__ = (
        Index('idx_fin_tower', 'tower_id'),
        Index('idx_fin_type', 'impact_type'),
        Index('idx_fin_timestamp', 'event_timestamp'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    impact_id = Column(String, unique=True, index=True, nullable=False)

    # Event reference
    event_type = Column(String, nullable=False)  # alert, outage, degradation, maintenance
    event_id = Column(String, index=True, nullable=True)  # alert_id or action_id
    tower_id = Column(String, index=True, nullable=True)
    region = Column(String, index=True, nullable=True)

    # Impact classification
    impact_type = Column(String, index=True, nullable=False)  # revenue_loss, cost_avoidance, penalty, savings
    category = Column(String, nullable=False)  # outage, degradation, sla_breach, self_healing

    # Financial values
    gross_impact = Column(Float, nullable=False)  # Total potential impact
    mitigated_amount = Column(Float, default=0.0)  # Amount saved by remediation
    net_impact = Column(Float, nullable=False)  # Actual impact after mitigation

    # Calculation details
    affected_users = Column(Integer, default=0)
    duration_minutes = Column(Integer, default=0)
    calculation_method = Column(String, nullable=True)  # How was this calculated
    calculation_details = Column(JSON, nullable=True)  # Detailed breakdown

    # Timing
    event_timestamp = Column(DateTime, nullable=False)
    resolved_timestamp = Column(DateTime, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())


class FinancialSummaryModel(Base):
    """Daily/monthly financial summaries for executive reporting"""
    __tablename__ = "financial_summaries"

    __table_args__ = (
        Index('idx_finsummary_period', 'period_type', 'period_start'),
        Index('idx_finsummary_region', 'region'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    summary_id = Column(String, unique=True, index=True, nullable=False)

    # Period
    period_type = Column(String, nullable=False)  # daily, weekly, monthly
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    region = Column(String, index=True, nullable=True)  # Null for global

    # Revenue metrics
    total_revenue_at_risk = Column(Float, default=0.0)  # Potential revenue loss
    actual_revenue_loss = Column(Float, default=0.0)  # Actual loss after mitigation
    revenue_protected = Column(Float, default=0.0)  # Saved by self-healing

    # Cost metrics
    operational_costs = Column(Float, default=0.0)  # Maintenance, repairs
    sla_penalties = Column(Float, default=0.0)  # Penalty payments
    ai_savings = Column(Float, default=0.0)  # Savings from AI automation

    # Performance metrics
    total_incidents = Column(Integer, default=0)
    auto_resolved_incidents = Column(Integer, default=0)
    manual_interventions = Column(Integer, default=0)
    avg_resolution_time_minutes = Column(Float, default=0.0)

    # SLA metrics
    uptime_percent = Column(Float, default=100.0)
    sla_breaches = Column(Integer, default=0)
    near_breaches = Column(Integer, default=0)  # Warning-level

    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ============================================
# Digital Twin / Simulation
# ============================================

class SimulationScenarioModel(Base):
    """Store simulation scenarios for Digital Twin"""
    __tablename__ = "simulation_scenarios"

    __table_args__ = (
        Index('idx_sim_type', 'scenario_type'),
        Index('idx_sim_created', 'created_at'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    scenario_id = Column(String, unique=True, index=True, nullable=False)

    # Scenario definition
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    scenario_type = Column(String, index=True, nullable=False)  # failure, capacity, maintenance, disaster

    # Scope
    target_towers = Column(JSON, nullable=True)  # List of tower_ids, null for auto-select
    target_regions = Column(JSON, nullable=True)  # List of regions
    target_percentage = Column(Float, nullable=True)  # % of towers to affect

    # Simulation parameters
    parameters = Column(JSON, nullable=False)  # Type-specific parameters
    # For failure: {"failure_type": "outage|degraded", "duration_minutes": 60}
    # For capacity: {"traffic_multiplier": 1.5, "duration_hours": 4}
    # For maintenance: {"maintenance_type": "scheduled|emergency", "towers_offline": 5}
    # For disaster: {"disaster_type": "weather|power|fiber", "severity": "moderate|severe"}

    duration_minutes = Column(Integer, default=60)  # Simulation duration

    # Status
    status = Column(String, default="draft")  # draft, ready, running, completed, cancelled

    created_by = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SimulationResultModel(Base):
    """Store results from Digital Twin simulations"""
    __tablename__ = "simulation_results"

    __table_args__ = (
        Index('idx_simresult_scenario', 'scenario_id'),
        Index('idx_simresult_timestamp', 'simulation_start'),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=False)
    result_id = Column(String, unique=True, index=True, nullable=False)
    scenario_id = Column(String, index=True, nullable=False)

    # Timing
    simulation_start = Column(DateTime, nullable=False)
    simulation_end = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)

    # Baseline (before simulation)
    baseline_metrics = Column(JSON, nullable=False)
    # {"healthy_towers": 1950, "uptime_percent": 99.7, "avg_latency": 25, ...}

    # Impact assessment
    simulated_metrics = Column(JSON, nullable=False)
    # {"healthy_towers": 1890, "uptime_percent": 94.5, "avg_latency": 85, ...}

    # Affected resources
    affected_towers = Column(JSON, nullable=False)  # List of affected tower_ids
    affected_tower_count = Column(Integer, default=0)
    affected_users_estimated = Column(Integer, default=0)
    affected_regions = Column(JSON, nullable=True)

    # Cascading effects
    cascading_failures = Column(JSON, nullable=True)  # Towers that failed due to cascade
    neighbor_overload = Column(JSON, nullable=True)  # Neighbors that became overloaded

    # Financial projection
    projected_revenue_loss = Column(Float, default=0.0)
    projected_sla_breaches = Column(Integer, default=0)
    projected_penalty_cost = Column(Float, default=0.0)

    # Recovery analysis
    estimated_recovery_time_minutes = Column(Integer, nullable=True)
    recommended_actions = Column(JSON, nullable=True)  # AI-recommended responses

    # Summary
    risk_score = Column(Integer, default=0)  # 0-100 overall risk
    executive_summary = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
