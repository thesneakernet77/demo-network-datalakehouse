// Enums for type safety and efficiency
export enum TowerStatus {
  HEALTHY = 'healthy',
  DEGRADED = 'degraded',
  OUTAGE = 'outage',
  MAINTENANCE = 'maintenance',
}

export enum TechnologyType {
  TWO_G = '2G',
  THREE_G = '3G',
  FOUR_G = '4G',
  FIVE_G = '5G',
}

export enum AlertType {
  CELL_OUTAGE = 'cell_outage',
  DEGRADED_SERVICE = 'degraded_service',
  HIGH_CALL_DROP = 'high_call_drop',
  CONGESTION = 'congestion',
  EQUIPMENT_FAILURE = 'equipment_failure',
  HANDOVER_ISSUES = 'handover_issues',
}

export enum AlertSeverity {
  CRITICAL = 'critical',
  WARNING = 'warning',
  INFO = 'info',
}

export enum AlertStatus {
  ACTIVE = 'active',
  ACKNOWLEDGED = 'acknowledged',
  RESOLVED = 'resolved',
  FALSE_POSITIVE = 'false_positive',
}

export enum ActionType {
  LOAD_BALANCE = 'load_balance',
  PARAMETER_OPTIMIZATION = 'parameter_optimization',
  CELL_REBOOT = 'cell_reboot',
  TRAFFIC_REROUTING = 'traffic_rerouting',
  ANTENNA_ADJUSTMENT = 'antenna_adjustment',
  TICKET_CREATION = 'ticket_creation',
  NEIGHBOR_CELL_EXPANSION = 'neighbor_cell_expansion',
}

export enum ActionStatus {
  PENDING = 'pending',
  IN_PROGRESS = 'in_progress',
  COMPLETED = 'completed',
  FAILED = 'failed',
  ROLLED_BACK = 'rolled_back',
}

// Detailed remediation step for tracking workflow progress
export interface RemediationStep {
  step_id: string;
  order: number;
  name: string;
  description: string;
  status: 'pending' | 'in_progress' | 'completed' | 'failed' | 'skipped';
  started_at?: Date;
  completed_at?: Date;
  duration_ms?: number;
  result?: string;
  error?: string;
}

// Standard remediation workflow steps by action type
export const REMEDIATION_WORKFLOWS: Record<ActionType, { name: string; description: string }[]> = {
  [ActionType.CELL_REBOOT]: [
    { name: 'Analyzing System State', description: 'Collecting current system metrics and state' },
    { name: 'Notifying Connected Users', description: 'Sending handover signals to connected devices' },
    { name: 'Graceful Service Shutdown', description: 'Stopping active services and connections' },
    { name: 'Initiating Soft Reboot', description: 'Sending reboot command to baseband unit' },
    { name: 'Hardware Self-Test', description: 'Running POST diagnostics on equipment' },
    { name: 'Service Restoration', description: 'Bringing services back online' },
    { name: 'Verifying Connectivity', description: 'Testing backhaul and core network connections' },
    { name: 'KPI Validation', description: 'Confirming performance metrics are within thresholds' },
  ],
  [ActionType.LOAD_BALANCE]: [
    { name: 'Analyzing Traffic Distribution', description: 'Evaluating current load across cells' },
    { name: 'Identifying Target Cells', description: 'Finding neighbor cells with available capacity' },
    { name: 'Calculating Handover Parameters', description: 'Computing optimal handover thresholds' },
    { name: 'Updating Neighbor Lists', description: 'Modifying neighbor cell relationships' },
    { name: 'Adjusting Handover Margins', description: 'Fine-tuning handover trigger points' },
    { name: 'Initiating User Migration', description: 'Triggering controlled handovers' },
    { name: 'Monitoring Load Balance', description: 'Verifying traffic redistribution' },
  ],
  [ActionType.PARAMETER_OPTIMIZATION]: [
    { name: 'Baseline Measurement', description: 'Recording current RF parameters and KPIs' },
    { name: 'AI Parameter Analysis', description: 'Computing optimal parameter adjustments' },
    { name: 'Safety Validation', description: 'Ensuring changes are within safe limits' },
    { name: 'Applying TX Power Adjustments', description: 'Modifying transmit power settings' },
    { name: 'Updating Antenna Tilt', description: 'Adjusting electrical downtilt' },
    { name: 'Performance Monitoring', description: 'Observing KPI improvements' },
    { name: 'Rollback Check', description: 'Verifying no negative impact on coverage' },
  ],
  [ActionType.TRAFFIC_REROUTING]: [
    { name: 'Analyzing Routing Paths', description: 'Mapping current traffic flows' },
    { name: 'Identifying Alternate Routes', description: 'Finding available routing paths' },
    { name: 'Capacity Verification', description: 'Ensuring alternate paths can handle load' },
    { name: 'Updating Routing Tables', description: 'Modifying network routing configuration' },
    { name: 'Traffic Migration', description: 'Gradually shifting traffic to new paths' },
    { name: 'Latency Validation', description: 'Verifying QoS requirements are met' },
  ],
  [ActionType.ANTENNA_ADJUSTMENT]: [
    { name: 'Current Alignment Check', description: 'Reading current azimuth and tilt values' },
    { name: 'Coverage Analysis', description: 'Analyzing coverage footprint and gaps' },
    { name: 'Calculating Optimal Position', description: 'Computing target antenna orientation' },
    { name: 'Motor System Check', description: 'Verifying RET motor responsiveness' },
    { name: 'Applying Tilt Adjustment', description: 'Moving antenna to new tilt angle' },
    { name: 'VSWR Verification', description: 'Checking antenna impedance matching' },
    { name: 'Coverage Validation', description: 'Confirming improved signal coverage' },
  ],
  [ActionType.TICKET_CREATION]: [
    { name: 'Gathering Diagnostic Data', description: 'Collecting logs and telemetry' },
    { name: 'Root Cause Documentation', description: 'Documenting identified issues' },
    { name: 'Priority Assessment', description: 'Determining ticket priority level' },
    { name: 'Creating Work Order', description: 'Generating maintenance ticket' },
    { name: 'Crew Assignment', description: 'Assigning field technician team' },
    { name: 'Notification Dispatch', description: 'Sending alerts to assigned crew' },
  ],
  [ActionType.NEIGHBOR_CELL_EXPANSION]: [
    { name: 'Analyzing Handover Patterns', description: 'Reviewing handover success/failure data' },
    { name: 'Identifying Candidate Cells', description: 'Finding potential new neighbors' },
    { name: 'Interference Analysis', description: 'Checking for potential conflicts' },
    { name: 'Updating Neighbor Relations', description: 'Adding new cells to neighbor list' },
    { name: 'Configuring Handover Rules', description: 'Setting up handover parameters' },
    { name: 'Testing Handover Paths', description: 'Verifying handover functionality' },
  ],
};

export enum EventType {
  CALL_START = 'call_start',
  CALL_END = 'call_end',
  HANDOVER_ATTEMPT = 'handover_attempt',
  HANDOVER_SUCCESS = 'handover_success',
  HANDOVER_FAILURE = 'handover_failure',
  DATA_SESSION_START = 'data_session_start',
  DATA_SESSION_END = 'data_session_end',
  SMS = 'sms',
}

export enum IssueCategory {
  EQUIPMENT = 'equipment',
  CONFIGURATION = 'configuration',
  CAPACITY = 'capacity',
  EXTERNAL = 'external',
}

export enum Region {
  NORTH_AMERICA = 'North America',
  SOUTH_AMERICA = 'South America',
  EUROPE = 'Europe',
  AFRICA = 'Africa',
  ASIA = 'Asia',
  OCEANIA = 'Oceania',
}

// Geographic filter regions for dashboard filtering
// Values must match the API response (uppercase with underscores)
export enum GeographicRegion {
  USA = 'USA',
  CANADA = 'CANADA',
  SOUTH_AMERICA = 'SOUTH_AMERICA',
  IRELAND = 'IRELAND',
  UK = 'UK',
  EUROPE = 'EUROPE',
  AFRICA = 'AFRICA',
  MIDDLE_EAST = 'MIDDLE_EAST',
  APAC = 'APAC',
  AUSTRALIA_NZ = 'AUSTRALIA_NZ',
}

// Network element types beyond towers
export enum NetworkElementType {
  TOWER = 'tower',
  AAU = 'aau',           // Active Antenna Unit
  HVAC = 'hvac',         // HVAC climate control
  SMSC = 'smsc',         // SMS Center
  HLR = 'hlr',           // Home Location Register
}

// Network element status
export enum NetworkElementStatus {
  OPERATIONAL = 'operational',
  DEGRADED = 'degraded',
  FAILED = 'failed',
  MAINTENANCE = 'maintenance',
  OFFLINE = 'offline',
}

export enum SiteType {
  MACRO = 'Macro',
  MICRO = 'Micro',
  SMALL_CELL = 'Small Cell',
  INDOOR_DAS = 'Indoor DAS',
  FEMTOCELL = 'Femtocell',
}

export enum SiteAccessType {
  ROOFTOP = 'Rooftop',
  GROUND_TOWER = 'Ground Tower',
  MONOPOLE = 'Monopole',
  BUILDING_MOUNTED = 'Building Mounted',
}

export enum BackhaulType {
  FIBER = 'Fiber',
  MICROWAVE = 'Microwave',
  SATELLITE = 'Satellite',
  COPPER = 'Copper',
}

export enum PowerSource {
  GRID = 'Grid',
  SOLAR = 'Solar',
  HYBRID = 'Hybrid',
  GENERATOR = 'Generator',
}

export enum TerrainType {
  URBAN = 'Urban',
  SUBURBAN = 'Suburban',
  RURAL = 'Rural',
  DENSE_URBAN = 'Dense Urban',
}

export enum SLATier {
  CRITICAL = 'Critical',
  STANDARD = 'Standard',
  BASIC = 'Basic',
}

export enum SiteAccessibility {
  EASY = 'Easy',
  MODERATE = 'Moderate',
  DIFFICULT = 'Difficult',
  REMOTE = 'Remote',
}

// Sector configuration (most towers have 3 sectors)
export interface SectorConfig {
  sector_id: string;
  azimuth: number; // Direction in degrees (0-359)
  frequency_band: string; // e.g., "1800 MHz", "2600 MHz"
  max_tx_power_dbm: number; // Transmit power in dBm
  antenna_gain_dbi: number; // Antenna gain
  technology: TechnologyType[];
  cell_id: string; // Physical Cell ID
}

// Core data models
export interface CellTower {
  tower_id: string;
  site_id: string; // One site can have multiple towers
  latitude: number;
  longitude: number;
  elevation_m: number; // Meters above sea level
  country: string;
  region: Region;
  geographic_region: GeographicRegion; // For dashboard filtering
  provider: string; // Carrier/operator name
  city: string;

  // Equipment Info
  manufacturer: string;
  hardware_model: string;
  firmware_version: string;
  baseband_version: string;
  software_version: string;

  // Site & Physical Infrastructure
  site_type: SiteType;
  site_access_type: SiteAccessType;
  tower_height_m: number; // Height of tower structure
  antenna_height_m: number; // Height of antenna above ground
  sectors: SectorConfig[]; // Usually 3 sectors for 360° coverage

  // RF & Coverage
  coverage_radius_km: number;
  terrain_type: TerrainType;

  // Technology & Capacity
  technology: TechnologyType[];
  capacity: number; // Max users

  // Backhaul & Connectivity
  backhaul_type: BackhaulType;
  backhaul_capacity_mbps: number;
  core_network_node: string; // MME/SGW/AMF connection
  has_redundancy: boolean;

  // Power & Energy
  power_source: PowerSource;
  battery_backup_hours: number;
  avg_power_consumption_kw: number;
  has_generator: boolean;
  generator_type?: string;

  // Operational & Compliance
  site_owner: string; // Carrier name or "Shared Infrastructure"
  is_shared_site: boolean;
  maintenance_schedule: string; // "daily", "weekly", "monthly"
  sla_tier: SLATier;
  license_number: string;

  // Geographic & Environmental
  site_accessibility: SiteAccessibility;
  climate_zone: string;

  // Status & Maintenance
  status: TowerStatus;
  commissioned_date: Date;
  last_maintenance: Date;
  last_inspection: Date;
  next_maintenance_due: Date;

  // Relationships
  neighbor_towers: string[];
}

export interface KPIMetrics {
  metric_id: string;
  tower_id: string;
  timestamp: Date;
  call_setup_success_rate: number;
  call_drop_rate: number;
  handover_success_rate: number;
  handover_failure_rate: number;
  rrc_success_rate: number;
  avg_throughput_dl: number;
  avg_throughput_ul: number;
  avg_latency: number;
  packet_loss_rate: number;
  active_users: number;
  data_volume_gb: number;
  voice_erlang: number;
  cpu_utilization: number;
  memory_utilization: number;
  temperature: number;
}

export interface Alert {
  alert_id: string;
  tower_id: string;
  timestamp: Date;
  alert_type: AlertType;
  severity: AlertSeverity;
  description: string;
  affected_kpis: string[];
  ai_confidence: number;
  model_name: string;
  root_cause?: string;
  status: AlertStatus;
  acknowledged_by?: string;
  resolved_at?: Date;
}

export interface SelfHealingAction {
  action_id: string;
  alert_id: string;
  tower_id: string;
  timestamp: Date;
  action_type: ActionType;
  action_details: Record<string, unknown>;
  status: ActionStatus;
  effectiveness_score?: number;
  completion_time?: Date;
  rollback_available: boolean;
  automated: boolean;
  // Detailed remediation workflow tracking
  remediation_steps?: RemediationStep[];
  current_step_index?: number;
  step_started_at?: Date;
}

export interface NetworkEvent {
  event_id: string;
  tower_id: string;
  timestamp: Date;
  event_type: EventType;
  source_tower_id?: string;
  target_tower_id?: string;
  user_id_hash: string;
  duration_seconds?: number;
  data_volume_mb?: number;
  qos_class: string;
  success: boolean;
  failure_reason?: string;
}

export interface CommonIssue {
  issue_id: string;
  issue_category: IssueCategory;
  description: string;
  occurrence_count: number;
  first_seen: Date;
  last_seen: Date;
  affected_towers: number;
  common_factors: CommonFactors;
  avg_resolution_time: number;
  recommended_action: string;
  cost_impact: number;
}

export interface CommonFactors {
  time_of_day_pattern?: string;
  geographic_clustering?: string;
  technology_type?: TechnologyType[];
  equipment_vendor?: string;
  weather_conditions?: string;
  network_configuration?: string;
}

// Aggregated data models for efficiency
export interface NetworkHealthSummary {
  total_towers: number;
  healthy_towers: number;
  degraded_towers: number;
  outage_towers: number;
  maintenance_towers: number;
  active_alerts: number;
  critical_alerts: number;
  warning_alerts: number;
  info_alerts: number;
  self_healing_actions_last_hour: number;
  network_availability: number;
  avg_call_success_rate: number;
  total_active_users: number;
  last_updated: Date;
}

export interface KPITrend {
  timestamp: Date;
  value: number;
}

export interface KPITrendData {
  call_setup_success_rate: KPITrend[];
  avg_throughput: KPITrend[];
  call_drop_rate: KPITrend[];
  handover_success_rate: KPITrend[];
}

// UI State types
export interface TimeWindow {
  value: number;
  unit: 'hour' | 'day';
  label: string;
}

export interface FilterOptions {
  severity?: AlertSeverity[];
  alertType?: AlertType[];
  region?: Region[];
  status?: AlertStatus[];
}

// Cache types for performance optimization
export interface CachedQuery<T> {
  data: T;
  timestamp: number;
  ttl: number; // Time to live in milliseconds
}

export type QueryCache = Map<string, CachedQuery<unknown>>;

// Environmental and Sensor Data Types
export interface AntennaSensorData {
  sensor_id: string;
  tower_id: string;
  timestamp: Date;
  azimuth_angle: number; // 0-360 degrees
  tilt_angle: number; // -90 to 90 degrees (negative = downtilt)
  azimuth_drift: number; // degrees drifted from configured value
  tilt_drift: number; // degrees drifted from configured value
  last_calibration: Date;
  mechanical_health: number; // 0-100%
  motor_status: 'operational' | 'degraded' | 'failed';
  vibration_level: number; // 0-100 scale
}

export interface WeatherData {
  weather_id: string;
  tower_id: string;
  timestamp: Date;
  temperature_celsius: number;
  humidity_percent: number;
  wind_speed_kmh: number;
  wind_direction: number; // 0-360 degrees
  precipitation_mm: number; // mm/hour
  atmospheric_pressure_hpa: number;
  visibility_km: number;
  conditions: 'clear' | 'cloudy' | 'rain' | 'snow' | 'fog' | 'storm' | 'extreme';
  lightning_detected: boolean;
}

export interface EnvironmentalSensor {
  sensor_id: string;
  tower_id: string;
  timestamp: Date;
  power_quality: number; // 0-100%, voltage stability
  power_fluctuations: number; // number of fluctuations in last hour
  backup_battery_level: number; // 0-100%
  interference_level: number; // dBm, signal interference
  noise_floor: number; // dBm
  ground_resistance: number; // ohms
  cabinet_temperature: number; // celsius
  cabinet_humidity: number; // percent
  equipment_vibration: number; // 0-100 scale
  door_status: 'closed' | 'open' | 'tampered';
}

export interface EquipmentSensorData {
  sensor_id: string;
  tower_id: string;
  timestamp: Date;
  component_health: ComponentHealth[];
  firmware_version: string;
  last_reboot: Date;
  uptime_hours: number;
  error_log_count: number; // errors in last 24h
  warning_log_count: number; // warnings in last 24h
  fan_speed_rpm: number;
  power_consumption_watts: number;
  signal_quality_db: number;
}

export interface ComponentHealth {
  component_name: string;
  component_type: 'baseband' | 'rf_unit' | 'antenna' | 'power_supply' | 'cooling' | 'backhaul' | 'gps';
  health_score: number; // 0-100%
  status: 'healthy' | 'degraded' | 'critical' | 'failed';
  last_maintenance: Date;
  estimated_remaining_life_days: number;
  manufacturer: string;
  serial_number: string;
}

// ============================================
// Network Elements (AAU, HVAC, SMSC, HLR)
// ============================================

// Active Antenna Unit (AAU) - main network component in tower
export interface AAU {
  aau_id: string;
  tower_id: string;
  sector_id: string;
  manufacturer: string;
  model: string;
  serial_number: string;
  firmware_version: string;
  status: NetworkElementStatus;

  // RF characteristics
  frequency_bands: string[];
  max_tx_power_watts: number;
  current_tx_power_watts: number;
  antenna_ports: number;
  mimo_config: string; // e.g., "64T64R", "32T32R"
  beamforming_enabled: boolean;

  // Performance metrics
  temperature_celsius: number;
  power_consumption_watts: number;
  vswr: number; // Voltage Standing Wave Ratio
  efficiency_percent: number;

  // Timestamps
  installed_date: Date;
  last_maintenance: Date;
  last_calibration: Date;
}

// HVAC Unit for tower climate control
export interface HVACUnit {
  hvac_id: string;
  tower_id: string;
  manufacturer: string;
  model: string;
  serial_number: string;
  status: NetworkElementStatus;

  // Operational parameters
  cooling_capacity_kw: number;
  heating_capacity_kw: number;
  current_mode: 'cooling' | 'heating' | 'fan_only' | 'off' | 'auto';
  setpoint_celsius: number;
  current_temp_celsius: number;
  humidity_percent: number;

  // Performance
  power_consumption_watts: number;
  compressor_status: 'running' | 'idle' | 'fault';
  filter_condition: 'good' | 'replace_soon' | 'replace_now';
  refrigerant_level_percent: number;

  // Alarms
  high_temp_alarm: boolean;
  low_temp_alarm: boolean;
  compressor_fault: boolean;

  // Timestamps
  installed_date: Date;
  last_maintenance: Date;
  last_filter_change: Date;
}

// SMS Center (SMSC) for messaging services
export interface SMSC {
  smsc_id: string;
  region: GeographicRegion;
  provider: string;
  name: string;
  status: NetworkElementStatus;

  // Capacity and load
  max_tps: number; // Transactions per second
  current_tps: number;
  queue_depth: number;
  max_queue_depth: number;

  // Performance metrics
  delivery_success_rate: number;
  avg_delivery_time_ms: number;
  pending_messages: number;
  failed_messages_24h: number;

  // Connectivity
  connected_hlrs: string[];
  connected_gateways: string[];
  primary_ip: string;
  backup_ip: string;

  // Hardware
  cpu_utilization: number;
  memory_utilization: number;
  storage_utilization: number;

  // Timestamps
  last_restart: Date;
  last_health_check: Date;
}

// Home Location Register (HLR) for subscriber/location tracking
export interface HLR {
  hlr_id: string;
  region: GeographicRegion;
  provider: string;
  name: string;
  status: NetworkElementStatus;

  // Capacity
  max_subscribers: number;
  active_subscribers: number;
  subscriber_utilization: number;

  // Performance
  query_rate_per_second: number;
  avg_response_time_ms: number;
  failed_queries_24h: number;
  location_update_rate: number;

  // Connectivity
  connected_mscs: string[]; // Mobile Switching Centers
  connected_sgsns: string[]; // SGSN nodes
  connected_mmes: string[]; // MME nodes (4G)

  // Replication
  replication_status: 'synced' | 'syncing' | 'out_of_sync' | 'error';
  replica_lag_ms: number;
  backup_hlr_id?: string;

  // Hardware
  cpu_utilization: number;
  memory_utilization: number;
  disk_utilization: number;

  // Timestamps
  last_backup: Date;
  last_sync: Date;
}

// Provider/Carrier information per geographic region
export interface Provider {
  provider_id: string;
  name: string;
  region: GeographicRegion;
  country: string;
  tower_count: number;
  subscriber_count: number;
  market_share_percent: number;
  technologies: string[];
  primary_color: string; // For map visualization
}

// Geographic filter state
export interface GeographicFilter {
  regions: GeographicRegion[];
  providers: string[];
  showAAUs: boolean;
  showHVACs: boolean;
  showSMSCs: boolean;
  showHLRs: boolean;
}

// Enhanced AI Analysis with multi-source data
export interface EnhancedAnomalyContext {
  alert: Alert;
  tower: CellTower;
  recentKPIs: KPIMetrics[];
  antennaSensor?: AntennaSensorData[];
  weatherData?: WeatherData[];
  environmentalSensor?: EnvironmentalSensor[];
  equipmentSensor?: EquipmentSensorData[];
  neighborTowerData?: {
    tower: CellTower;
    kpis: KPIMetrics[];
    status: TowerStatus;
  }[];
}
