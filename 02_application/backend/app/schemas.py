"""Pydantic schemas for API request/response models"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


# Cell Tower Schemas
class SectorConfig(BaseModel):
    azimuth: int
    frequency_band: str
    tx_power: float
    antenna_gain: float
    cell_id: str


class CellTowerBase(BaseModel):
    tower_id: str
    site_id: str
    region: str
    geographic_region: Optional[str] = None  # For dashboard filtering (USA, UK, APAC, etc.)
    provider: Optional[str] = None  # Carrier/operator name
    city: str
    country: str
    latitude: float
    longitude: float
    elevation_m: float
    manufacturer: str
    hardware_model: str
    firmware_version: str
    baseband_version: str
    software_version: str
    site_type: str
    site_access_type: str
    tower_height_m: float
    antenna_height_m: float
    sectors: List[SectorConfig]
    coverage_radius_km: float
    terrain_type: str
    technology: List[str]
    capacity: int
    backhaul_type: str
    backhaul_capacity_mbps: int
    core_network_node: str
    has_redundancy: bool
    power_source: str
    battery_backup_hours: float
    avg_power_consumption_kw: float
    has_generator: bool
    generator_type: Optional[str] = None
    site_owner: str
    is_shared_site: bool
    maintenance_schedule: str
    sla_tier: str
    license_number: str
    site_accessibility: str
    climate_zone: str
    status: str
    commissioned_date: datetime
    last_maintenance: datetime
    last_inspection: datetime
    next_maintenance_due: datetime
    neighbor_towers: List[str]


class CellTowerCreate(CellTowerBase):
    pass


class CellTower(CellTowerBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# KPI Metrics Schemas
class KPIMetricsBase(BaseModel):
    metric_id: str
    tower_id: str
    timestamp: datetime
    call_setup_success_rate: float
    call_drop_rate: float
    handover_success_rate: float
    rrc_success_rate: float
    avg_latency: float
    packet_loss_rate: float
    throughput_mbps: float
    avg_throughput_dl: Optional[float] = None
    avg_throughput_ul: Optional[float] = None
    active_users: int
    resource_block_utilization: float
    cqi_average: float
    sinr_average: float
    rsrp_average: float
    rsrq_average: float
    cpu_utilization: float
    memory_utilization: float
    temperature: float
    tx_power: float
    rx_power: float
    # Weather data (from live weather API)
    weather_conditions: Optional[str] = None
    weather_impact: Optional[float] = None
    temperature_outdoor: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_kmh: Optional[float] = None


class KPIMetricsCreate(KPIMetricsBase):
    pass


class KPIMetrics(KPIMetricsBase):
    id: int

    class Config:
        from_attributes = True


# Alert Schemas
class AlertBase(BaseModel):
    alert_id: str
    tower_id: str
    type: str
    severity: str
    status: str
    title: str
    description: str
    timestamp: datetime
    resolved_at: Optional[datetime] = None
    impacted_users: int
    root_cause: Optional[str] = None


class AlertCreate(AlertBase):
    pass


class Alert(AlertBase):
    id: int

    class Config:
        from_attributes = True


# Self-Healing Action Schemas
class SelfHealingActionBase(BaseModel):
    action_id: str
    alert_id: Optional[str] = None
    tower_id: str
    action_type: str
    status: str
    description: str
    start_time: datetime
    end_time: Optional[datetime] = None
    effectiveness_score: Optional[float] = None
    automated: Optional[bool] = True
    executed_by: Optional[str] = "system"


class SelfHealingActionCreate(SelfHealingActionBase):
    pass


class SelfHealingAction(SelfHealingActionBase):
    id: int

    class Config:
        from_attributes = True


# Pagination
class PaginationParams(BaseModel):
    skip: int = Field(0, ge=0, description="Number of records to skip")
    limit: int = Field(100, ge=1, le=1000, description="Number of records to return")


# Response schemas with pagination
class PaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List


class CellTowerListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[CellTower]


class KPIMetricsListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[KPIMetrics]


class AlertListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[Alert]


class ActionListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[SelfHealingAction]


# Generation request schemas
class GenerateTowersRequest(BaseModel):
    count: int = Field(2000, ge=1, le=10000, description="Number of towers to generate")
    region: Optional[str] = Field(None, description="Specific region to generate towers for")


class GenerateKPIsRequest(BaseModel):
    tower_ids: Optional[List[str]] = Field(None, description="Specific tower IDs to generate KPIs for")
    count: int = Field(100, ge=1, le=10000, description="Number of KPI records to generate per tower")


class GenerateAlertsRequest(BaseModel):
    tower_ids: Optional[List[str]] = Field(None, description="Specific tower IDs to generate alerts for")
    count: int = Field(10, ge=1, le=1000, description="Number of alerts to generate")


class GenerateActionsRequest(BaseModel):
    alert_ids: Optional[List[str]] = Field(None, description="Specific alert IDs to generate actions for")
    count: int = Field(10, ge=1, le=1000, description="Number of actions to generate")


# LLM Configuration Schemas
class LLMConfigBase(BaseModel):
    provider: str = Field(..., description="LLM provider: openai, anthropic, cloudera, custom")
    endpoint_url: Optional[str] = Field(None, description="Custom endpoint URL")
    api_key: Optional[str] = Field(None, description="API key for the provider")
    jwt_token: Optional[str] = Field(None, description="JWT token for authentication")
    jwt_token_expires: Optional[datetime] = Field(None, description="JWT token expiration time")
    model_name: Optional[str] = Field(None, description="Model name to use")
    temperature: float = Field(0.7, ge=0, le=2, description="Temperature for generation")
    max_tokens: int = Field(2000, ge=1, le=100000, description="Maximum tokens to generate")
    enabled: bool = Field(False, description="Whether LLM is enabled")


class LLMConfigCreate(LLMConfigBase):
    pass


class LLMConfigUpdate(BaseModel):
    provider: Optional[str] = None
    endpoint_url: Optional[str] = None
    api_key: Optional[str] = None
    jwt_token: Optional[str] = None
    jwt_token_expires: Optional[datetime] = None
    model_name: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    enabled: Optional[bool] = None


class LLMConfig(LLMConfigBase):
    id: int
    config_key: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===== SYSTEM SETTINGS SCHEMAS =====

class SystemSettingsBase(BaseModel):
    backend_api_url: Optional[str] = None

    # Slack Integration Settings
    slack_enabled: bool = False
    slack_webhook_url: Optional[str] = None
    slack_channel: str = "#network-alerts"
    slack_notify_alerts: bool = True
    slack_notify_actions: bool = True
    slack_notify_critical_only: bool = False

    # Serper API Settings (for web search)
    serper_api_key: Optional[str] = None


class SystemSettingsCreate(SystemSettingsBase):
    pass


class SystemSettings(SystemSettingsBase):
    id: int
    setting_key: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===== CLOUDERA SERVICES SCHEMAS =====

class ClouderaServicesBase(BaseModel):
    # Apache NiFi - Data ingestion
    nifi_enabled: bool = False
    nifi_url: Optional[str] = None
    nifi_username: Optional[str] = None
    nifi_password: Optional[str] = None

    # Apache Kafka - Message streaming
    kafka_enabled: bool = False
    kafka_bootstrap_servers: Optional[str] = None
    kafka_topics: Optional[List[str]] = None
    kafka_security_protocol: str = "PLAINTEXT"
    kafka_sasl_mechanism: Optional[str] = None
    kafka_username: Optional[str] = None
    kafka_password: Optional[str] = None

    # Apache Spark - Stream processing
    spark_enabled: bool = False
    spark_master_url: Optional[str] = None
    spark_app_name: str = "TelcoSelfHealing"
    spark_executor_memory: str = "2g"
    spark_executor_cores: int = 2

    # Apache Kudu - Real-time storage
    kudu_enabled: bool = False
    kudu_master_addresses: Optional[str] = None
    kudu_table_prefix: str = "telco_"

    # Apache Iceberg - Data lakehouse
    iceberg_enabled: bool = False
    iceberg_catalog_url: Optional[str] = None
    iceberg_catalog_type: str = "hive"
    iceberg_warehouse: Optional[str] = None
    iceberg_namespace: str = "telco_data"

    # Apache Atlas - Data governance
    atlas_enabled: bool = False
    atlas_url: Optional[str] = None
    atlas_username: Optional[str] = None
    atlas_password: Optional[str] = None

    # Apache Airflow - Workflow orchestration
    airflow_enabled: bool = False
    airflow_url: Optional[str] = None
    airflow_username: Optional[str] = None
    airflow_password: Optional[str] = None

    # Cloudera ML - Machine Learning
    cml_enabled: bool = False
    cml_workspace_url: Optional[str] = None
    cml_api_key: Optional[str] = None
    cml_project_name: Optional[str] = None

    # Cloudera Data Warehouse (CDW) - Analytics
    cdw_enabled: bool = False
    cdw_jdbc_url: Optional[str] = None
    cdw_username: Optional[str] = None
    cdw_password: Optional[str] = None


class ClouderaServicesCreate(ClouderaServicesBase):
    pass


class ClouderaServicesUpdate(BaseModel):
    # All fields are optional for partial updates
    nifi_enabled: Optional[bool] = None
    nifi_url: Optional[str] = None
    nifi_username: Optional[str] = None
    nifi_password: Optional[str] = None
    kafka_enabled: Optional[bool] = None
    kafka_bootstrap_servers: Optional[str] = None
    kafka_topics: Optional[List[str]] = None
    kafka_security_protocol: Optional[str] = None
    kafka_sasl_mechanism: Optional[str] = None
    kafka_username: Optional[str] = None
    kafka_password: Optional[str] = None
    spark_enabled: Optional[bool] = None
    spark_master_url: Optional[str] = None
    spark_app_name: Optional[str] = None
    spark_executor_memory: Optional[str] = None
    spark_executor_cores: Optional[int] = None
    kudu_enabled: Optional[bool] = None
    kudu_master_addresses: Optional[str] = None
    kudu_table_prefix: Optional[str] = None
    iceberg_enabled: Optional[bool] = None
    iceberg_catalog_url: Optional[str] = None
    iceberg_catalog_type: Optional[str] = None
    iceberg_warehouse: Optional[str] = None
    iceberg_namespace: Optional[str] = None
    atlas_enabled: Optional[bool] = None
    atlas_url: Optional[str] = None
    atlas_username: Optional[str] = None
    atlas_password: Optional[str] = None
    airflow_enabled: Optional[bool] = None
    airflow_url: Optional[str] = None
    airflow_username: Optional[str] = None
    airflow_password: Optional[str] = None
    cml_enabled: Optional[bool] = None
    cml_workspace_url: Optional[str] = None
    cml_api_key: Optional[str] = None
    cml_project_name: Optional[str] = None
    cdw_enabled: Optional[bool] = None
    cdw_jdbc_url: Optional[str] = None
    cdw_username: Optional[str] = None
    cdw_password: Optional[str] = None


class ClouderaServices(ClouderaServicesBase):
    id: int
    config_key: str
    # Status fields (read-only from API response)
    nifi_status: str = "disconnected"
    kafka_status: str = "disconnected"
    spark_status: str = "disconnected"
    kudu_status: str = "disconnected"
    iceberg_status: str = "disconnected"
    atlas_status: str = "disconnected"
    airflow_status: str = "disconnected"
    cml_status: str = "disconnected"
    cdw_status: str = "disconnected"
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ClouderaServiceStatus(BaseModel):
    """Status response for a single Cloudera service"""
    service: str
    enabled: bool
    status: str  # connected, disconnected, error
    message: Optional[str] = None
    last_check: Optional[datetime] = None


# ===== SECURE RESPONSE SCHEMAS (mask sensitive data) =====

def mask_secret(value: Optional[str]) -> Optional[str]:
    """Mask a secret value, showing only last 4 chars"""
    if not value:
        return None
    if len(value) <= 4:
        return "****"
    return "*" * (len(value) - 4) + value[-4:]


class LLMConfigResponse(BaseModel):
    """Secure response schema for LLM config - masks sensitive fields"""
    id: int
    config_key: str
    provider: str
    endpoint_url: Optional[str] = None
    api_key_set: bool = False  # Indicates if API key is configured (not the actual value)
    jwt_token_set: bool = False  # Indicates if JWT token is configured
    jwt_token_expires: Optional[datetime] = None
    model_name: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 2000
    enabled: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_model(cls, model) -> "LLMConfigResponse":
        """Create response from database model, masking sensitive fields"""
        return cls(
            id=model.id,
            config_key=model.config_key,
            provider=model.provider,
            endpoint_url=model.endpoint_url,
            api_key_set=bool(model.api_key),
            jwt_token_set=bool(model.jwt_token),
            jwt_token_expires=model.jwt_token_expires,
            model_name=model.model_name,
            temperature=model.temperature,
            max_tokens=model.max_tokens,
            enabled=model.enabled,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class SystemSettingsResponse(BaseModel):
    """Secure response schema for system settings - masks sensitive fields"""
    id: int
    setting_key: str
    backend_api_url: Optional[str] = None
    slack_enabled: bool = False
    slack_webhook_configured: bool = False  # Indicates if webhook is set (not the actual URL)
    slack_channel: str = "#network-alerts"
    slack_notify_alerts: bool = True
    slack_notify_actions: bool = True
    slack_notify_critical_only: bool = False
    serper_api_key_set: bool = False  # Indicates if Serper key is configured
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_model(cls, model) -> "SystemSettingsResponse":
        """Create response from database model, masking sensitive fields"""
        return cls(
            id=model.id,
            setting_key=model.setting_key,
            backend_api_url=model.backend_api_url,
            slack_enabled=model.slack_enabled,
            slack_webhook_configured=bool(model.slack_webhook_url),
            slack_channel=model.slack_channel,
            slack_notify_alerts=model.slack_notify_alerts,
            slack_notify_actions=model.slack_notify_actions,
            slack_notify_critical_only=model.slack_notify_critical_only,
            serper_api_key_set=bool(model.serper_api_key),
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class ClouderaServicesResponse(BaseModel):
    """Secure response schema for Cloudera services - masks all passwords/keys"""
    id: int
    config_key: str
    # NiFi
    nifi_enabled: bool = False
    nifi_url: Optional[str] = None
    nifi_username: Optional[str] = None
    nifi_password_set: bool = False
    nifi_status: str = "disconnected"
    # Kafka
    kafka_enabled: bool = False
    kafka_bootstrap_servers: Optional[str] = None
    kafka_topics: Optional[List[str]] = None
    kafka_security_protocol: str = "PLAINTEXT"
    kafka_sasl_mechanism: Optional[str] = None
    kafka_username: Optional[str] = None
    kafka_password_set: bool = False
    kafka_status: str = "disconnected"
    # Spark
    spark_enabled: bool = False
    spark_master_url: Optional[str] = None
    spark_app_name: str = "TelcoSelfHealing"
    spark_executor_memory: str = "2g"
    spark_executor_cores: int = 2
    spark_status: str = "disconnected"
    # Kudu
    kudu_enabled: bool = False
    kudu_master_addresses: Optional[str] = None
    kudu_table_prefix: str = "telco_"
    kudu_status: str = "disconnected"
    # Iceberg
    iceberg_enabled: bool = False
    iceberg_catalog_url: Optional[str] = None
    iceberg_catalog_type: str = "hive"
    iceberg_warehouse: Optional[str] = None
    iceberg_namespace: str = "telco_data"
    iceberg_status: str = "disconnected"
    # Atlas
    atlas_enabled: bool = False
    atlas_url: Optional[str] = None
    atlas_username: Optional[str] = None
    atlas_password_set: bool = False
    atlas_status: str = "disconnected"
    # Airflow
    airflow_enabled: bool = False
    airflow_url: Optional[str] = None
    airflow_username: Optional[str] = None
    airflow_password_set: bool = False
    airflow_status: str = "disconnected"
    # CML
    cml_enabled: bool = False
    cml_workspace_url: Optional[str] = None
    cml_api_key_set: bool = False
    cml_project_name: Optional[str] = None
    cml_status: str = "disconnected"
    # CDW
    cdw_enabled: bool = False
    cdw_jdbc_url: Optional[str] = None
    cdw_username: Optional[str] = None
    cdw_password_set: bool = False
    cdw_status: str = "disconnected"
    # Timestamps
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_model(cls, model) -> "ClouderaServicesResponse":
        """Create response from database model, masking sensitive fields"""
        return cls(
            id=model.id,
            config_key=model.config_key,
            nifi_enabled=model.nifi_enabled,
            nifi_url=model.nifi_url,
            nifi_username=model.nifi_username,
            nifi_password_set=bool(model.nifi_password),
            nifi_status=model.nifi_status,
            kafka_enabled=model.kafka_enabled,
            kafka_bootstrap_servers=model.kafka_bootstrap_servers,
            kafka_topics=model.kafka_topics,
            kafka_security_protocol=model.kafka_security_protocol,
            kafka_sasl_mechanism=model.kafka_sasl_mechanism,
            kafka_username=model.kafka_username,
            kafka_password_set=bool(model.kafka_password),
            kafka_status=model.kafka_status,
            spark_enabled=model.spark_enabled,
            spark_master_url=model.spark_master_url,
            spark_app_name=model.spark_app_name,
            spark_executor_memory=model.spark_executor_memory,
            spark_executor_cores=model.spark_executor_cores,
            spark_status=model.spark_status,
            kudu_enabled=model.kudu_enabled,
            kudu_master_addresses=model.kudu_master_addresses,
            kudu_table_prefix=model.kudu_table_prefix,
            kudu_status=model.kudu_status,
            iceberg_enabled=model.iceberg_enabled,
            iceberg_catalog_url=model.iceberg_catalog_url,
            iceberg_catalog_type=model.iceberg_catalog_type,
            iceberg_warehouse=model.iceberg_warehouse,
            iceberg_namespace=model.iceberg_namespace,
            iceberg_status=model.iceberg_status,
            atlas_enabled=model.atlas_enabled,
            atlas_url=model.atlas_url,
            atlas_username=model.atlas_username,
            atlas_password_set=bool(model.atlas_password),
            atlas_status=model.atlas_status,
            airflow_enabled=model.airflow_enabled,
            airflow_url=model.airflow_url,
            airflow_username=model.airflow_username,
            airflow_password_set=bool(model.airflow_password),
            airflow_status=model.airflow_status,
            cml_enabled=model.cml_enabled,
            cml_workspace_url=model.cml_workspace_url,
            cml_api_key_set=bool(model.cml_api_key),
            cml_project_name=model.cml_project_name,
            cml_status=model.cml_status,
            cdw_enabled=model.cdw_enabled,
            cdw_jdbc_url=model.cdw_jdbc_url,
            cdw_username=model.cdw_username,
            cdw_password_set=bool(model.cdw_password),
            cdw_status=model.cdw_status,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


# ===== AI ANALYSIS SCHEMAS =====

class AIInsightBase(BaseModel):
    """Base schema for AI insights"""
    insight_id: str
    insight_type: str  # pattern_detected, anomaly_forecast, root_cause, optimization, capacity_warning, degradation_trend
    severity: str  # info, warning, critical
    title: str
    description: str
    recommendation: str
    confidence: float = Field(ge=0, le=1)
    affected_tower_ids: List[str] = []
    related_alert_ids: List[str] = []
    metadata: Optional[dict] = None
    expires_at: Optional[datetime] = None


class AIInsightCreate(AIInsightBase):
    pass


class AIInsight(AIInsightBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class AIInsightListResponse(BaseModel):
    total: int
    items: List[AIInsight]
    generated_at: datetime


class AIAlertAnalysisBase(BaseModel):
    """Base schema for AI alert analysis"""
    analysis_id: str
    alert_id: str
    tower_id: str
    summary: str
    root_cause: str
    recommendations: List[str]
    confidence: float = Field(ge=0, le=1)
    reasoning: Optional[str] = None
    should_execute_autonomously: bool = False
    urgency_score: int = Field(default=5, ge=1, le=10)
    sensor_data_used: Optional[dict] = None


class AIAlertAnalysisCreate(AIAlertAnalysisBase):
    pass


class AIAlertAnalysis(AIAlertAnalysisBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class AIAlertAnalysisListResponse(BaseModel):
    total: int
    items: List[AIAlertAnalysis]


class AIActionStepSchema(BaseModel):
    """Single step in an action plan"""
    step_number: int
    action_type: str
    description: str
    parameters: Optional[dict] = None
    estimated_duration_seconds: int = 30
    status: str = "pending"  # pending, executing, completed, failed, skipped
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[str] = None


class AIActionPlanBase(BaseModel):
    """Base schema for AI action plans"""
    plan_id: str
    alert_id: str
    tower_id: str
    analysis_id: Optional[str] = None
    root_cause: str
    priority: str  # low, medium, high, critical
    status: str  # pending, executing, completed, failed, cancelled
    steps: List[AIActionStepSchema]
    current_step_index: int = 0
    execution_log: Optional[List[dict]] = None
    failure_reason: Optional[str] = None
    success: Optional[bool] = None
    created_actions: Optional[List[str]] = None


class AIActionPlanCreate(AIActionPlanBase):
    pass


class AIActionPlan(AIActionPlanBase):
    id: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AIActionPlanListResponse(BaseModel):
    total: int
    items: List[AIActionPlan]


class AIStatusResponse(BaseModel):
    """Status of the autonomous AI system"""
    enabled: bool
    insights_count: int
    active_analyses: int
    pending_plans: int
    executing_plans: int
    completed_plans_24h: int
    failed_plans_24h: int
    last_insight_generation: Optional[datetime] = None
    last_analysis: Optional[datetime] = None


# ===== WEATHER SCHEMAS =====

class WeatherRegionSummary(BaseModel):
    """Weather summary for a geographic region"""
    region: str
    tower_count: int
    conditions: dict  # condition -> count mapping
    avg_temperature: Optional[float] = None
    avg_wind_speed: Optional[float] = None
    avg_precipitation: Optional[float] = None
    avg_weather_impact: float = 0.0
    towers_with_impact: int = 0  # Towers with weather_impact > 0.1


class WeatherSummaryResponse(BaseModel):
    """Global weather summary for the dashboard"""
    timestamp: datetime
    total_towers_with_weather: int
    towers_with_significant_impact: int  # weather_impact > 0.3
    weather_conditions_summary: dict  # condition -> count mapping
    regions: List[WeatherRegionSummary]
    extreme_weather_towers: List[str] = []  # tower_ids with impact > 0.5
    avg_global_impact: float = 0.0


class TowerWeatherResponse(BaseModel):
    """Weather data for a specific tower"""
    tower_id: str
    weather_conditions: Optional[str] = None
    weather_impact: Optional[float] = None
    temperature_outdoor: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    last_updated: Optional[datetime] = None


# ===== SLA CONFIGURATION SCHEMAS =====

class SLAConfigBase(BaseModel):
    """SLA configuration and targets"""
    # Availability SLAs
    uptime_target_percent: float = 99.9
    max_outage_duration_minutes: int = 30
    max_monthly_downtime_minutes: int = 43

    # Latency SLAs
    max_latency_ms: float = 50.0
    latency_p95_target_ms: float = 30.0
    latency_p99_target_ms: float = 100.0

    # Quality SLAs
    min_call_success_rate: float = 99.0
    max_call_drop_rate: float = 1.0
    max_packet_loss_percent: float = 0.5
    min_throughput_mbps: float = 10.0

    # Response SLAs
    critical_response_minutes: int = 15
    warning_response_minutes: int = 60
    resolution_target_hours: int = 4

    # Financial Parameters
    revenue_per_user_per_hour: float = 0.50
    cost_per_outage_minute: float = 1000.0
    sla_breach_penalty_percent: float = 10.0

    # Alerting Thresholds
    warning_threshold_percent: float = 90.0
    critical_threshold_percent: float = 95.0


class SLAConfigCreate(SLAConfigBase):
    pass


class SLAConfigUpdate(BaseModel):
    """All fields optional for partial updates"""
    uptime_target_percent: Optional[float] = None
    max_outage_duration_minutes: Optional[int] = None
    max_monthly_downtime_minutes: Optional[int] = None
    max_latency_ms: Optional[float] = None
    latency_p95_target_ms: Optional[float] = None
    latency_p99_target_ms: Optional[float] = None
    min_call_success_rate: Optional[float] = None
    max_call_drop_rate: Optional[float] = None
    max_packet_loss_percent: Optional[float] = None
    min_throughput_mbps: Optional[float] = None
    critical_response_minutes: Optional[int] = None
    warning_response_minutes: Optional[int] = None
    resolution_target_hours: Optional[int] = None
    revenue_per_user_per_hour: Optional[float] = None
    cost_per_outage_minute: Optional[float] = None
    sla_breach_penalty_percent: Optional[float] = None
    warning_threshold_percent: Optional[float] = None
    critical_threshold_percent: Optional[float] = None


class SLAConfig(SLAConfigBase):
    id: int
    config_key: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SLABreachBase(BaseModel):
    """SLA breach record"""
    tower_id: Optional[str] = None
    region: Optional[str] = None
    breach_type: str  # uptime, latency, quality, response
    metric_name: str
    sla_target: float
    actual_value: float
    severity: str  # warning, breach
    breach_start: datetime
    breach_end: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    affected_users: int = 0
    affected_towers: int = 1
    financial_impact: float = 0.0
    resolved: bool = False
    resolution_notes: Optional[str] = None
    related_alert_ids: Optional[List[str]] = None
    related_action_ids: Optional[List[str]] = None


class SLABreach(SLABreachBase):
    id: int
    breach_id: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SLABreachListResponse(BaseModel):
    total: int
    items: List[SLABreach]


class SLAStatusResponse(BaseModel):
    """Current SLA status dashboard"""
    config: SLAConfig
    current_uptime_percent: float
    monthly_downtime_minutes: float
    current_latency_avg_ms: float
    current_call_success_rate: float
    current_call_drop_rate: float
    active_breaches: int
    warning_alerts: int  # Near-breach warnings
    breaches_this_month: int
    total_penalty_exposure: float
    status: str  # healthy, warning, breach


# ===== FINANCIAL IMPACT SCHEMAS =====

class FinancialImpactBase(BaseModel):
    """Financial impact record"""
    event_type: str  # alert, outage, degradation, maintenance
    event_id: Optional[str] = None
    tower_id: Optional[str] = None
    region: Optional[str] = None
    impact_type: str  # revenue_loss, cost_avoidance, penalty, savings
    category: str  # outage, degradation, sla_breach, self_healing
    gross_impact: float
    mitigated_amount: float = 0.0
    net_impact: float
    affected_users: int = 0
    duration_minutes: int = 0
    calculation_method: Optional[str] = None
    calculation_details: Optional[dict] = None
    event_timestamp: datetime
    resolved_timestamp: Optional[datetime] = None


class FinancialImpact(FinancialImpactBase):
    id: int
    impact_id: str
    created_at: datetime

    class Config:
        from_attributes = True


class FinancialImpactListResponse(BaseModel):
    total: int
    items: List[FinancialImpact]


class FinancialSummaryBase(BaseModel):
    """Financial summary for a period"""
    period_type: str  # daily, weekly, monthly
    period_start: datetime
    period_end: datetime
    region: Optional[str] = None
    total_revenue_at_risk: float = 0.0
    actual_revenue_loss: float = 0.0
    revenue_protected: float = 0.0
    operational_costs: float = 0.0
    sla_penalties: float = 0.0
    ai_savings: float = 0.0
    total_incidents: int = 0
    auto_resolved_incidents: int = 0
    manual_interventions: int = 0
    avg_resolution_time_minutes: float = 0.0
    uptime_percent: float = 100.0
    sla_breaches: int = 0
    near_breaches: int = 0


class FinancialSummary(FinancialSummaryBase):
    id: int
    summary_id: str
    created_at: datetime

    class Config:
        from_attributes = True


# ===== DIGITAL TWIN / SIMULATION SCHEMAS =====

class SimulationScenarioBase(BaseModel):
    """Simulation scenario definition"""
    name: str
    description: Optional[str] = None
    scenario_type: str  # failure, capacity, maintenance, disaster
    target_towers: Optional[List[str]] = None
    target_regions: Optional[List[str]] = None
    target_percentage: Optional[float] = None
    parameters: dict
    duration_minutes: int = 60


class SimulationScenarioCreate(SimulationScenarioBase):
    pass


class SimulationScenario(SimulationScenarioBase):
    id: int
    scenario_id: str
    status: str
    created_by: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SimulationScenarioListResponse(BaseModel):
    total: int
    items: List[SimulationScenario]


class SimulationResultBase(BaseModel):
    """Simulation result"""
    scenario_id: str
    simulation_start: datetime
    simulation_end: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    baseline_metrics: dict
    simulated_metrics: dict
    affected_towers: List[str]
    affected_tower_count: int = 0
    affected_users_estimated: int = 0
    affected_regions: Optional[List[str]] = None
    cascading_failures: Optional[List[str]] = None
    neighbor_overload: Optional[List[str]] = None
    projected_revenue_loss: float = 0.0
    projected_sla_breaches: int = 0
    projected_penalty_cost: float = 0.0
    estimated_recovery_time_minutes: Optional[int] = None
    recommended_actions: Optional[List[dict]] = None
    risk_score: int = 0
    executive_summary: Optional[str] = None


class SimulationResult(SimulationResultBase):
    id: int
    result_id: str
    created_at: datetime

    class Config:
        from_attributes = True


class SimulationResultListResponse(BaseModel):
    total: int
    items: List[SimulationResult]


class RunSimulationRequest(BaseModel):
    """Request to run a simulation"""
    scenario_id: Optional[str] = None  # Use existing scenario
    # Or define ad-hoc simulation:
    scenario_type: Optional[str] = None
    target_towers: Optional[List[str]] = None
    target_regions: Optional[List[str]] = None
    target_count: Optional[int] = None
    parameters: Optional[dict] = None

    # Extended simulation parameters
    region: Optional[str] = None  # Filter by region
    time_of_day: Optional[str] = "normal"  # peak, normal, off_peak
    tower_types: Optional[List[str]] = None  # ["5G", "LTE", "3G"]
    cascading_failure: bool = False  # Enable cascading failure modeling
    recovery_strategy: Optional[str] = "manual"  # manual, ai_assisted
    custom_sla_uptime: Optional[float] = 99.9  # Custom SLA threshold
    custom_sla_latency: Optional[float] = 50.0  # Max latency threshold

    # Network connectivity parameters
    backhaul_capacity_percent: Optional[float] = 100.0  # Backhaul link capacity
    datacenter_latency_ms: Optional[float] = 0.0  # Additional DC latency
    network_congestion_factor: Optional[float] = 1.0  # Congestion multiplier
    packet_loss_percent: Optional[float] = 0.0  # Simulated packet loss


class SimulationComparisonResponse(BaseModel):
    """Side-by-side comparison of baseline vs simulated"""
    scenario: SimulationScenario
    result: SimulationResult
    comparison: dict  # metric -> {baseline, simulated, change_percent}
    impact_summary: dict


class HistoricalBaselines(BaseModel):
    """Historical baselines for simulation comparisons"""
    kpi_baselines: dict  # avg KPI values from historical data
    incident_baselines: dict  # avg incident stats
    network_baselines: dict  # tower health stats
    period_hours: int
    calculated_at: str


class SimilarHistoricalIncident(BaseModel):
    """A similar past incident for comparison"""
    action_id: str
    action_type: str
    tower_id: str
    duration_minutes: float
    effectiveness_score: Optional[float] = None
    timestamp: Optional[str] = None
    outcome: str  # success, failed


class SimulationHistoricalContext(BaseModel):
    """Historical context for Digital Twin simulations"""
    baselines: HistoricalBaselines
    similar_incidents: List[SimilarHistoricalIncident]
    alert_patterns: dict  # Historical alert patterns
    data_availability: dict  # Info about which aggregation tables have data
    confidence_score: float  # Confidence based on data availability


# ===== EXECUTIVE DASHBOARD SCHEMAS =====

class KPITrendPoint(BaseModel):
    """Single KPI data point for trend charts"""
    timestamp: str
    call_setup_success_rate: float
    call_drop_rate: float
    handover_success_rate: float
    avg_latency: float
    throughput_mbps: float
    packet_loss_rate: float
    active_users: float
    cpu_utilization: float
    memory_utilization: float
    temperature: float
    sample_count: int


class PeriodComparisonMetric(BaseModel):
    """Comparison of a metric between current and previous period"""
    metric_name: str
    current_value: float
    previous_value: float
    change_percent: float
    trend: str  # improving, stable, declining


class ExecutiveInsight(BaseModel):
    """Rule-based or LLM-generated insight for executive dashboard"""
    id: str
    type: str
    severity: str
    title: str
    description: str
    recommendation: str
    details: Optional[dict] = None


class ExecutiveSummaryResponse(BaseModel):
    """Executive dashboard summary data"""
    timestamp: datetime
    period: str  # realtime, daily, weekly, monthly
    period_hours: Optional[int] = None  # Actual period in hours

    # Network Health
    total_towers: int
    healthy_towers: int
    degraded_towers: int
    outage_towers: int
    maintenance_towers: int
    network_uptime_percent: float

    # SLA Status
    sla_compliance_percent: float
    active_sla_breaches: int
    near_breach_warnings: int
    breaches_this_period: int

    # Financial Summary
    revenue_at_risk: float
    revenue_protected: float
    actual_revenue_loss: float
    ai_cost_savings: float
    sla_penalty_exposure: float
    net_financial_impact: float
    historical_revenue_loss: Optional[float] = None  # Actual calculated from historical data

    # Incident Summary
    total_alerts: int
    critical_alerts: int
    warning_alerts: int
    auto_resolved: int
    manual_interventions: int
    avg_resolution_time_minutes: float
    mttr_minutes: Optional[float] = None  # Mean Time To Repair from historical data

    # Performance Metrics
    avg_latency_ms: float
    call_success_rate: float
    throughput_mbps: float
    affected_users_current: int

    # Regional Breakdown
    regions: List[dict]  # [{region, towers, uptime, revenue_impact, alerts}]

    # Top Issues
    top_issues: List[dict]  # [{tower_id, issue_type, duration, impact}]

    # Trends
    trend_uptime: str  # improving, stable, declining
    trend_incidents: str
    trend_revenue_impact: str

    # NEW: Historical Trend Data for Charts
    kpi_trend_data: Optional[List[KPITrendPoint]] = None  # Time-series for sparkline charts
    period_comparison: Optional[List[PeriodComparisonMetric]] = None  # vs previous period

    # NEW: AI-generated insights
    ai_insights: Optional[List[ExecutiveInsight]] = None  # Rule-based insights
    llm_analysis: Optional[dict] = None  # LLM-generated deep analysis (if available)
    data_source: Optional[str] = None  # Which aggregation table was used


class ExecutiveKPIResponse(BaseModel):
    """Key executive KPIs"""
    network_availability: float
    mean_time_to_repair_minutes: float
    self_healing_success_rate: float
    customer_impact_score: float
    financial_efficiency: float
    sla_compliance: float


# ===== AGENTIC CAPACITY PLANNING SCHEMAS =====

class AgentThought(BaseModel):
    """A single thought/action from an agent during execution"""
    id: str
    timestamp: str
    agent_id: str
    agent_name: str
    type: str  # thought, action, tool_call, tool_result, data, analysis, error
    content: str
    progress_percent: Optional[float] = None
    data_summary: Optional[dict] = None


class UpgradeImpactAnalysis(BaseModel):
    """Results from the Upgrade Analyzer Agent"""
    towers_analyzed: int
    current_total_bandwidth_gbps: float
    projected_total_bandwidth_gbps: float
    bandwidth_improvement_percent: float
    current_avg_latency_ms: float
    projected_avg_latency_ms: float
    latency_improvement_percent: float
    towers_by_current_backhaul: dict
    upgrade_target: str
    users_to_benefit: int


class HardwareCompatibilityReport(BaseModel):
    """Results from the Hardware Checker Agent"""
    total_towers_checked: int
    compatible_count: int
    partial_upgrade_count: int
    replacement_count: int
    compatibility_by_manufacturer: dict
    estimated_total_cost: float
    estimated_upgrade_cost: float
    estimated_replacement_cost: float
    cost_breakdown_by_manufacturer: dict
    installation_timeline_days: int


class ComponentStatus(BaseModel):
    """Status of a single datacenter component with trend analysis"""
    component_id: str
    component_type: str  # MSC, SGW, PGW, MME, HLR, SMSC
    name: str
    status: str
    utilization_percent: float
    capacity_current: float
    capacity_max: float
    performance_score: float  # 0-100
    issues: List[str]
    upgrade_priority: str  # low, medium, high, critical
    recommended_action: str
    estimated_cost: float
    # Historical trend data
    trend_direction: str = "unknown"  # increasing, decreasing, stable, unknown
    growth_rate_per_week: float = 0.0
    growth_rate_per_month: float = 0.0
    avg_utilization_7d: float = 0.0
    avg_utilization_30d: float = 0.0
    peak_utilization_7d: float = 0.0
    projected_days_to_threshold: Optional[int] = None
    performance_trend: str = "stable"  # degrading, stable, improving


class DatacenterComponentAnalysis(BaseModel):
    """Results from the Datacenter Component Analyzer Agent"""
    datacenter_id: str
    datacenter_name: str
    total_components: int
    components_by_type: dict
    components: List[dict]  # List of ComponentStatus as dicts
    overall_health_score: float  # 0-100
    critical_issues: List[str]
    upgrade_recommendations: List[dict]
    estimated_total_upgrade_cost: float
    priority_upgrades: List[str]
    # Site-level breakdown
    sites: List[dict] = []
    # Regional breakdown
    issues_by_location: dict = {}
    components_by_location: dict = {}
    health_by_location: dict = {}
    growth_by_location: dict = {}


class AgenticCapacityPlanningRequest(BaseModel):
    """Request to start an agentic capacity planning analysis"""
    analysis_mode: str = Field(
        default="current_state",
        description="Analysis mode: current_state, upgrade_scenario, or add_redundancy"
    )
    target_backhaul_type: Optional[str] = Field(
        default=None,
        description="Target backhaul type for upgrade: Fiber, Starlink, Microwave"
    )
    current_backhaul_filter: Optional[List[str]] = Field(
        default=None,
        description="Filter towers by current backhaul types: Copper, Satellite, Microwave"
    )
    region: Optional[str] = Field(
        default=None,
        description="Filter by geographic region (e.g., USA, APAC)"
    )
    city: Optional[str] = Field(
        default=None,
        description="Filter by city (e.g., New York, Los Angeles)"
    )
    datacenter_ids: Optional[List[str]] = Field(
        default=None,
        description="List of specific datacenter IDs to analyze"
    )
    tower_ids: Optional[List[str]] = Field(
        default=None,
        description="List of specific tower IDs to analyze"
    )
    include_towers: bool = Field(
        default=True,
        description="Include towers in the analysis"
    )
    include_datacenters: bool = Field(
        default=True,
        description="Include datacenters in the analysis"
    )
    include_cost_estimate: bool = Field(
        default=True,
        description="Include hardware compatibility and cost estimates"
    )
    forecast_periods: Optional[List[int]] = Field(
        default=None,
        description="Custom forecast periods in days (e.g., [30, 60, 90, 180]). Defaults to [30, 60, 90] if not specified."
    )


class AgenticCapacityPlanningStartResponse(BaseModel):
    """Response when starting an agentic analysis"""
    execution_id: str
    status: str


class AgenticCapacityPlanningStatus(BaseModel):
    """Status of an agentic capacity planning execution"""
    execution_id: str
    status: str  # pending, running, completed, failed
    started_at: str
    completed_at: Optional[str] = None
    current_agent: Optional[str] = None
    current_agent_name: Optional[str] = None
    progress_percent: float = 0.0
    thoughts: List[AgentThought] = []
    analysis_mode: str = "current_state"
    target_backhaul_type: Optional[str] = None
    upgrade_analysis: Optional[UpgradeImpactAnalysis] = None
    hardware_compatibility: Optional[HardwareCompatibilityReport] = None
    datacenter_analysis: Optional[DatacenterComponentAnalysis] = None
    result: Optional[dict] = None
    error: Optional[str] = None


# ===== DC/EQUIPMENT CAPACITY SUMMARY =====

class ComponentCapacitySummary(BaseModel):
    """Summary of a single component type across all DCs"""
    component_type: str  # MSC, SGW, PGW, MME, HLR, SMSC
    total_count: int
    avg_utilization_percent: float
    max_utilization_percent: float
    critical_count: int  # components above critical threshold
    high_count: int  # components above upgrade threshold
    avg_cpu_utilization: float
    avg_memory_utilization: float
    trend_direction: str  # increasing, stable, decreasing
    avg_growth_rate_per_month: float
    projected_days_to_threshold: Optional[int] = None  # days until avg hits 80%

class DCCapacitySummary(BaseModel):
    """Capacity summary for a single data center"""
    dc_id: str
    name: str
    city: str
    region: str
    status: str
    tier: str
    # Power
    power_capacity_mw: float
    current_power_mw: float
    power_utilization_percent: float
    # Cooling
    cooling_capacity_mw: float
    pue: float
    # Rack
    total_rack_units: int
    used_rack_units: int
    rack_utilization_percent: float
    # Network
    network_uplinks_gbps: float
    network_utilization_percent: float
    # Hardware
    avg_cpu_utilization: float
    avg_memory_utilization: float
    avg_storage_utilization: float
    # Components hosted
    total_components: int
    components_by_type: dict  # e.g. {"MSC": 2, "SGW": 3}
    # Growth
    growth_rate_per_month: float
    upgrade_priority: str  # critical, high, medium, low

class DCEquipmentCapacitySummaryResponse(BaseModel):
    """Full DC + Equipment capacity summary response"""
    timestamp: str
    total_datacenters: int
    total_components: int
    # Aggregate DC metrics
    avg_power_utilization: float
    avg_rack_utilization: float
    avg_network_utilization: float
    # Per-DC summaries
    datacenters: List[DCCapacitySummary]
    # Per-component-type summaries
    component_summaries: List[ComponentCapacitySummary]
    # Overall health
    overall_health_score: float
    critical_issues: List[str]
    upgrade_priorities: List[dict]  # top items needing attention


# ============================================
# Graph RAG Schemas
# ============================================

class GraphQueryRequest(BaseModel):
    """Request for natural language graph Q&A"""
    question: str = Field(..., description="Natural language question about the network")

class GraphQueryResponse(BaseModel):
    """Response from graph Q&A"""
    answer: str
    intent: str
    entities: Optional[dict] = None
    graph_context: Optional[dict] = None
    sources: List[str] = []

class ImpactAnalysisResponse(BaseModel):
    """Response from blast radius / impact analysis"""
    tower_id: str
    affected_neighbors: Optional[List[dict]] = []
    neighbor_count: int = 0
    shared_infrastructure: Optional[List[dict]] = []
    active_alerts_on_neighbors: Optional[List[dict]] = []
    estimated_affected_users: int = 0
    sla_risk: str = "unknown"
    error: Optional[str] = None

class SimilarIncidentResponse(BaseModel):
    """A similar past incident"""
    alert_id: Optional[str] = None
    type: Optional[str] = None
    severity: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    resolved_at: Optional[str] = None
    tower_id: Optional[str] = None
    resolution_action: Optional[str] = None
    effectiveness: Optional[float] = None
    root_cause: Optional[str] = None
    analysis_confidence: Optional[float] = None

class ResolutionPatternResponse(BaseModel):
    """A resolution pattern with effectiveness metrics"""
    action_type: Optional[str] = None
    avg_effectiveness: Optional[float] = None
    usage_count: Optional[int] = None
    regions: Optional[List[str]] = []

class GraphStatsResponse(BaseModel):
    """Graph health and statistics"""
    node_counts: Optional[dict] = {}
    relationship_counts: Optional[dict] = {}
    total_nodes: int = 0
    total_relationships: int = 0
    error: Optional[str] = None
