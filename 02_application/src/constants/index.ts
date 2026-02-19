import { Region, TechnologyType, GeographicRegion } from '@/types';

// Geographic constants for realistic tower distribution (focused on continental interiors)
export const REGION_COORDINATES: Record<Region, { lat: [number, number]; lng: [number, number] }> = {
  [Region.NORTH_AMERICA]: { lat: [32, 48], lng: [-118, -82] }, // US interior (avoid coasts)
  [Region.SOUTH_AMERICA]: { lat: [-45, 5], lng: [-75, -45] }, // South America core
  [Region.EUROPE]: { lat: [42, 62], lng: [0, 30] }, // Central/Eastern Europe
  [Region.AFRICA]: { lat: [-28, 28], lng: [-10, 42] }, // African interior
  [Region.ASIA]: { lat: [0, 45], lng: [75, 130] }, // Central/East Asia
  [Region.OCEANIA]: { lat: [-38, -18], lng: [120, 150] }, // Eastern Australia
};

// Tower distribution targets (total = 2000) - synced with backend constants.py
export const TOWERS_PER_REGION: Record<Region, number> = {
  [Region.NORTH_AMERICA]: 350,
  [Region.SOUTH_AMERICA]: 200,
  [Region.EUROPE]: 400,
  [Region.AFRICA]: 300,
  [Region.ASIA]: 500,
  [Region.OCEANIA]: 250,
};

// Cell tower equipment manufacturers
export const MANUFACTURERS: string[] = [
  'Ericsson',
  'Nokia',
  'Huawei',
  'Samsung',
  'ZTE',
  'NEC',
];

// Hardware models by manufacturer
export const HARDWARE_MODELS: Record<string, string[]> = {
  'Ericsson': ['RBS 6000', 'RBS 6100', 'AIR 3268', 'AIR 6468', 'Baseband 6630'],
  'Nokia': ['AirScale', 'Flexi Zone', 'AirFrame', 'MetroHopper', 'Flexi Multiradio'],
  'Huawei': ['BBU5900', 'DBS5900', 'AAU5613', 'RRU5258', 'ATN 950'],
  'Samsung': ['Compact Macro', 'Massive MIMO', '5G RAN', 'Virtualized RAN', 'Baseband Unit'],
  'ZTE': ['BBU', 'RRU', 'UniSite', 'FlexiSite', '5G AAU'],
  'NEC': ['iParafait', 'PASOLINK', 'iPasolink', 'OpenFlow', 'Virtuora'],
};

// Firmware version ranges by manufacturer
export const FIRMWARE_VERSIONS: Record<string, { major: [number, number], minor: [number, number] }> = {
  'Ericsson': { major: [20, 23], minor: [1, 15] },
  'Nokia': { major: [18, 22], minor: [0, 12] },
  'Huawei': { major: [19, 23], minor: [0, 18] },
  'Samsung': { major: [5, 8], minor: [0, 20] },
  'ZTE': { major: [4, 7], minor: [5, 25] },
  'NEC': { major: [10, 14], minor: [0, 10] },
};

// Frequency bands by technology type
export const FREQUENCY_BANDS: Record<string, string[]> = {
  '5G': ['700 MHz', '2600 MHz', '3500 MHz', '26 GHz', '28 GHz', '39 GHz'],
  '4G': ['700 MHz', '800 MHz', '1800 MHz', '2100 MHz', '2600 MHz'],
  '3G': ['900 MHz', '1800 MHz', '2100 MHz'],
  '2G': ['900 MHz', '1800 MHz'],
};

// Site owners (carriers and infrastructure companies)
export const SITE_OWNERS = [
  'Verizon', 'AT&T', 'T-Mobile', 'Vodafone', 'Orange', 'China Mobile',
  'Telefonica', 'Deutsche Telekom', 'BT Group', 'NTT Docomo',
  'American Tower', 'Crown Castle', 'SBA Communications', // Infrastructure companies
  'Shared Infrastructure Co.', 'TowerCo', 'Wireless Infrastructure Group',
];

// Climate zones
export const CLIMATE_ZONES = [
  'Tropical', 'Arid', 'Temperate', 'Continental', 'Polar',
  'Mediterranean', 'Subtropical', 'Oceanic',
];

// Generator types
export const GENERATOR_TYPES = [
  'Diesel', 'Natural Gas', 'Propane', 'Hybrid Diesel-Solar',
];

// Core network nodes (example naming convention)
export const CORE_NETWORK_PREFIXES = ['MME', 'SGW', 'AMF', 'UPF', 'SMF'];

// Site type distribution probabilities
export const SITE_TYPE_DISTRIBUTION: Record<string, number> = {
  'Macro': 0.65,        // 65% - Most common for wide area coverage
  'Micro': 0.20,        // 20% - Urban areas
  'Small Cell': 0.10,   // 10% - Dense urban, capacity boost
  'Indoor DAS': 0.04,   // 4% - Buildings, venues
  'Femtocell': 0.01,    // 1% - Rare in network operator deployments
};

// Tower height ranges by site type (meters)
export const TOWER_HEIGHT_RANGES: Record<string, [number, number]> = {
  'Macro': [30, 60],
  'Micro': [10, 20],
  'Small Cell': [5, 10],
  'Indoor DAS': [3, 8],
  'Femtocell': [2, 4],
};

// Coverage radius by site type (km)
export const COVERAGE_RADIUS_RANGES: Record<string, [number, number]> = {
  'Macro': [2, 35],
  'Micro': [0.5, 2],
  'Small Cell': [0.1, 0.5],
  'Indoor DAS': [0.05, 0.2],
  'Femtocell': [0.01, 0.05],
};

// Backhaul capacity ranges by type (Mbps)
export const BACKHAUL_CAPACITY_RANGES: Record<string, [number, number]> = {
  'Fiber': [1000, 10000],      // 1-10 Gbps
  'Microwave': [100, 1000],    // 100 Mbps - 1 Gbps
  'Satellite': [10, 100],      // 10-100 Mbps
  'Copper': [10, 100],         // 10-100 Mbps
};

// Power consumption by site type (kW)
export const POWER_CONSUMPTION_RANGES: Record<string, [number, number]> = {
  'Macro': [3, 8],
  'Micro': [1, 3],
  'Small Cell': [0.1, 0.5],
  'Indoor DAS': [0.5, 2],
  'Femtocell': [0.01, 0.05],
};

// Typical sector configurations
export const SECTOR_CONFIGURATIONS = {
  STANDARD_3_SECTOR: [0, 120, 240],      // Most common
  OMNIDIRECTIONAL: [0],                   // Micro/small cells
  DUAL_SECTOR: [0, 180],                  // Some urban deployments
  SIX_SECTOR: [0, 60, 120, 180, 240, 300], // Dense urban capacity boost
};

export const CITIES_BY_REGION: Record<Region, string[]> = {
  [Region.NORTH_AMERICA]: ['New York', 'Los Angeles', 'Chicago', 'Toronto', 'Mexico City', 'Houston', 'Phoenix', 'Philadelphia', 'San Antonio', 'Dallas', 'Denver', 'Seattle', 'Miami', 'Atlanta', 'Boston', 'Vancouver', 'Montreal', 'Calgary'],
  [Region.SOUTH_AMERICA]: ['São Paulo', 'Buenos Aires', 'Rio de Janeiro', 'Lima', 'Bogotá', 'Santiago', 'Caracas', 'Brasília'],
  [Region.EUROPE]: ['London', 'Paris', 'Berlin', 'Madrid', 'Rome', 'Amsterdam', 'Vienna', 'Barcelona', 'Munich', 'Milan', 'Warsaw', 'Budapest', 'Dublin', 'Cork', 'Galway', 'Limerick'],
  [Region.AFRICA]: ['Cairo', 'Lagos', 'Johannesburg', 'Nairobi', 'Casablanca', 'Kinshasa', 'Luanda', 'Addis Ababa'],
  [Region.ASIA]: ['Tokyo', 'Shanghai', 'Mumbai', 'Seoul', 'Singapore', 'Bangkok', 'Beijing', 'Delhi', 'Jakarta', 'Manila', 'Hong Kong', 'Kuala Lumpur'],
  [Region.OCEANIA]: ['Sydney', 'Melbourne', 'Auckland', 'Brisbane', 'Perth', 'Adelaide', 'Wellington'],
};

// KPI thresholds for anomaly detection (relaxed for realistic demo)
export const KPI_THRESHOLDS = {
  call_setup_success_rate: { critical: 85, warning: 90, healthy: 95 },
  call_drop_rate: { critical: 8, warning: 4, healthy: 2 },
  handover_success_rate: { critical: 80, warning: 88, healthy: 92 },
  rrc_success_rate: { critical: 85, warning: 90, healthy: 95 },
  avg_latency: { critical: 150, warning: 80, healthy: 30 }, // ms
  packet_loss_rate: { critical: 5, warning: 2, healthy: 1 },
  cpu_utilization: { critical: 95, warning: 85, healthy: 70 },
  memory_utilization: { critical: 90, warning: 80, healthy: 65 },
  temperature: { critical: 80, warning: 70, healthy: 55 }, // Celsius
};

// Time windows for KPI trend charts
export const TIME_WINDOWS = [
  { value: 1, unit: 'hour' as const, label: '1 Hour' },
  { value: 6, unit: 'hour' as const, label: '6 Hours' },
  { value: 24, unit: 'hour' as const, label: '24 Hours' },
];

// Technology adoption rates (for realistic distribution)
export const TECHNOLOGY_ADOPTION: Record<TechnologyType, number> = {
  [TechnologyType.TWO_G]: 0.05,
  [TechnologyType.THREE_G]: 0.15,
  [TechnologyType.FOUR_G]: 0.60,
  [TechnologyType.FIVE_G]: 0.20,
};

// Cache configuration for query optimization (increased TTLs for better performance)
export const CACHE_CONFIG = {
  TOWER_DATA: 60000, // 1 minute
  KPI_METRICS: 10000, // 10 seconds (increased from 5s)
  ALERTS: 15000, // 15 seconds (increased from 10s)
  ACTIONS: 15000, // 15 seconds (increased from 10s)
  NETWORK_HEALTH: 10000, // 10 seconds (increased from 5s)
  COMMON_ISSUES: 300000, // 5 minutes
};

// Update intervals for real-time simulation
// Increased intervals to reduce memory pressure and CPU usage
export const UPDATE_INTERVALS = {
  KPI_GENERATION: 5000, // Generate new KPIs every 5 seconds (backend)
  ALERT_CHECK: 10000, // Check for anomalies every 10 seconds
  SELF_HEALING: 15000, // Process self-healing every 15 seconds
  UI_REFRESH: 10000, // UI refresh rate - 10 seconds (increased from 5s to reduce memory churn)
  AI_ANALYSIS: 60000, // AI analysis every 60 seconds (increased from 30s)
  AI_PATTERN_ANALYSIS: 120000, // Pattern analysis every 2 minutes (increased from 60s)
};

// Failure scenario probabilities (per hour per tower)
export const FAILURE_PROBABILITIES = {
  CELL_OUTAGE: 0.001,
  DEGRADED_SERVICE: 0.01,
  HIGH_CALL_DROP: 0.02,
  CONGESTION: 0.05,
  EQUIPMENT_FAILURE: 0.005,
  HANDOVER_ISSUES: 0.03,
};

// Self-healing action effectiveness ranges
export const ACTION_EFFECTIVENESS = {
  LOAD_BALANCE: { min: 70, max: 95 },
  PARAMETER_OPTIMIZATION: { min: 60, max: 90 },
  CELL_REBOOT: { min: 80, max: 100 },
  TRAFFIC_REROUTING: { min: 75, max: 95 },
  ANTENNA_ADJUSTMENT: { min: 65, max: 85 },
  TICKET_CREATION: { min: 50, max: 70 },
  NEIGHBOR_CELL_EXPANSION: { min: 70, max: 90 },
};

// Database configuration
// Note: Backend now uses tiered retention (raw: 1hr, 1min: 6hr, 5min: 24hr, hourly: 7d, daily: 30d)
// Frontend keeps minimal data in memory - relies on backend/NVMe for storage
export const DB_CONFIG = {
  RETENTION_DAYS: 1, // Keep only 1 day in frontend memory (backend has full history on NVMe)
  INITIAL_HISTORY_DAYS: 1, // Generate 1 day of historical data at startup
  BATCH_SIZE: 100, // For bulk inserts
  MAX_RECORDS: 5000, // Maximum KPI records in frontend memory (rely on backend for more)
  MAX_ALERTS: 200, // Maximum alerts in memory
  MAX_ACTIONS: 200, // Maximum actions in memory
  PERSIST_INTERVAL_MS: 15000, // Save to IndexedDB every 15 seconds
  INDEXEDDB_MAX_RECORDS: 2000, // Maximum records to persist to IndexedDB
};

// ============================================
// Geographic Filtering Configuration
// ============================================

// Providers by geographic region (4 fictional providers per region)
export const PROVIDERS_BY_REGION: Record<GeographicRegion, string[]> = {
  [GeographicRegion.USA]: ['StarLink Mobile', 'Liberty Wireless', 'Eagle Telecom', 'Frontier Connect'],
  [GeographicRegion.CANADA]: ['Maple Communications', 'Northern Bell', 'Aurora Wireless', 'Pacific Link'],
  [GeographicRegion.SOUTH_AMERICA]: ['Sol Telecom', 'Andes Mobile', 'Rio Connect', 'Pampas Wireless'],
  [GeographicRegion.IRELAND]: ['Celtic Mobile', 'Emerald Telecom', 'Shannon Wireless', 'Clover Connect'],
  [GeographicRegion.UK]: ['Britannia Mobile', 'Crown Telecom', 'Thames Wireless', 'Sterling Connect'],
  [GeographicRegion.EUROPE]: ['Europa Telecom', 'Continental Mobile', 'Alpine Wireless', 'Rhine Connect'],
  [GeographicRegion.AFRICA]: ['Savanna Mobile', 'Sahara Telecom', 'Serengeti Wireless', 'Nile Connect'],
  [GeographicRegion.MIDDLE_EAST]: ['Oasis Telecom', 'Desert Mobile', 'Crescent Wireless', 'Gulf Connect'],
  [GeographicRegion.APAC]: ['Pacific Rim Mobile', 'Dragon Telecom', 'Lotus Wireless', 'Orient Connect'],
  [GeographicRegion.AUSTRALIA_NZ]: ['Outback Mobile', 'Southern Cross Telecom', 'Kiwi Wireless', 'Coral Connect'],
};

// Cities to geographic region mapping
export const CITY_TO_GEOGRAPHIC_REGION: Record<string, GeographicRegion> = {
  // USA
  'New York': GeographicRegion.USA,
  'Los Angeles': GeographicRegion.USA,
  'Chicago': GeographicRegion.USA,
  'Houston': GeographicRegion.USA,
  'Phoenix': GeographicRegion.USA,
  'Philadelphia': GeographicRegion.USA,
  'San Antonio': GeographicRegion.USA,
  'Dallas': GeographicRegion.USA,
  'Denver': GeographicRegion.USA,
  'Seattle': GeographicRegion.USA,
  'Miami': GeographicRegion.USA,
  'Atlanta': GeographicRegion.USA,
  'Boston': GeographicRegion.USA,
  'San Francisco': GeographicRegion.USA,
  'Las Vegas': GeographicRegion.USA,
  'Portland': GeographicRegion.USA,
  'Omaha': GeographicRegion.USA,
  'Kansas City': GeographicRegion.USA,
  'Oklahoma City': GeographicRegion.USA,

  // Canada
  'Toronto': GeographicRegion.CANADA,
  'Vancouver': GeographicRegion.CANADA,
  'Montreal': GeographicRegion.CANADA,
  'Calgary': GeographicRegion.CANADA,
  'Edmonton': GeographicRegion.CANADA,
  'Ottawa': GeographicRegion.CANADA,
  'Winnipeg': GeographicRegion.CANADA,

  // South America
  'São Paulo': GeographicRegion.SOUTH_AMERICA,
  'Buenos Aires': GeographicRegion.SOUTH_AMERICA,
  'Rio de Janeiro': GeographicRegion.SOUTH_AMERICA,
  'Lima': GeographicRegion.SOUTH_AMERICA,
  'Bogotá': GeographicRegion.SOUTH_AMERICA,
  'Santiago': GeographicRegion.SOUTH_AMERICA,
  'Caracas': GeographicRegion.SOUTH_AMERICA,
  'Brasília': GeographicRegion.SOUTH_AMERICA,
  'Medellín': GeographicRegion.SOUTH_AMERICA,
  'Cali': GeographicRegion.SOUTH_AMERICA,

  // Ireland
  'Dublin': GeographicRegion.IRELAND,
  'Cork': GeographicRegion.IRELAND,
  'Galway': GeographicRegion.IRELAND,
  'Limerick': GeographicRegion.IRELAND,

  // UK
  'London': GeographicRegion.UK,
  'Manchester': GeographicRegion.UK,
  'Birmingham': GeographicRegion.UK,
  'Edinburgh': GeographicRegion.UK,
  'Glasgow': GeographicRegion.UK,
  'Leeds': GeographicRegion.UK,
  'Liverpool': GeographicRegion.UK,
  'Bristol': GeographicRegion.UK,

  // Europe (Continental)
  'Paris': GeographicRegion.EUROPE,
  'Berlin': GeographicRegion.EUROPE,
  'Madrid': GeographicRegion.EUROPE,
  'Rome': GeographicRegion.EUROPE,
  'Amsterdam': GeographicRegion.EUROPE,
  'Vienna': GeographicRegion.EUROPE,
  'Barcelona': GeographicRegion.EUROPE,
  'Munich': GeographicRegion.EUROPE,
  'Milan': GeographicRegion.EUROPE,
  'Warsaw': GeographicRegion.EUROPE,
  'Budapest': GeographicRegion.EUROPE,
  'Prague': GeographicRegion.EUROPE,
  'Stockholm': GeographicRegion.EUROPE,
  'Oslo': GeographicRegion.EUROPE,
  'Copenhagen': GeographicRegion.EUROPE,
  'Helsinki': GeographicRegion.EUROPE,
  'Zurich': GeographicRegion.EUROPE,
  'Brussels': GeographicRegion.EUROPE,

  // Africa
  'Cairo': GeographicRegion.AFRICA,
  'Lagos': GeographicRegion.AFRICA,
  'Johannesburg': GeographicRegion.AFRICA,
  'Nairobi': GeographicRegion.AFRICA,
  'Casablanca': GeographicRegion.AFRICA,
  'Kinshasa': GeographicRegion.AFRICA,
  'Luanda': GeographicRegion.AFRICA,
  'Addis Ababa': GeographicRegion.AFRICA,
  'Cape Town': GeographicRegion.AFRICA,
  'Accra': GeographicRegion.AFRICA,
  'Dar es Salaam': GeographicRegion.AFRICA,

  // Middle East
  'Dubai': GeographicRegion.MIDDLE_EAST,
  'Abu Dhabi': GeographicRegion.MIDDLE_EAST,
  'Riyadh': GeographicRegion.MIDDLE_EAST,
  'Jeddah': GeographicRegion.MIDDLE_EAST,
  'Tehran': GeographicRegion.MIDDLE_EAST,
  'Istanbul': GeographicRegion.MIDDLE_EAST,
  'Baghdad': GeographicRegion.MIDDLE_EAST,
  'Tel Aviv': GeographicRegion.MIDDLE_EAST,
  'Doha': GeographicRegion.MIDDLE_EAST,
  'Kuwait City': GeographicRegion.MIDDLE_EAST,
  'Amman': GeographicRegion.MIDDLE_EAST,
  'Beirut': GeographicRegion.MIDDLE_EAST,

  // APAC
  'Tokyo': GeographicRegion.APAC,
  'Shanghai': GeographicRegion.APAC,
  'Mumbai': GeographicRegion.APAC,
  'Seoul': GeographicRegion.APAC,
  'Singapore': GeographicRegion.APAC,
  'Bangkok': GeographicRegion.APAC,
  'Beijing': GeographicRegion.APAC,
  'Delhi': GeographicRegion.APAC,
  'Jakarta': GeographicRegion.APAC,
  'Manila': GeographicRegion.APAC,
  'Hong Kong': GeographicRegion.APAC,
  'Kuala Lumpur': GeographicRegion.APAC,
  'Ho Chi Minh City': GeographicRegion.APAC,
  'Taipei': GeographicRegion.APAC,
  'Osaka': GeographicRegion.APAC,
  'Bangalore': GeographicRegion.APAC,
  'Chennai': GeographicRegion.APAC,
  'Kolkata': GeographicRegion.APAC,

  // Australia & New Zealand
  'Sydney': GeographicRegion.AUSTRALIA_NZ,
  'Melbourne': GeographicRegion.AUSTRALIA_NZ,
  'Auckland': GeographicRegion.AUSTRALIA_NZ,
  'Brisbane': GeographicRegion.AUSTRALIA_NZ,
  'Perth': GeographicRegion.AUSTRALIA_NZ,
  'Adelaide': GeographicRegion.AUSTRALIA_NZ,
  'Wellington': GeographicRegion.AUSTRALIA_NZ,
  'Christchurch': GeographicRegion.AUSTRALIA_NZ,
  'Gold Coast': GeographicRegion.AUSTRALIA_NZ,
  'Canberra': GeographicRegion.AUSTRALIA_NZ,
};

// Default geographic region by base region (fallback mapping)
export const REGION_TO_GEOGRAPHIC_REGION: Record<Region, GeographicRegion> = {
  [Region.NORTH_AMERICA]: GeographicRegion.USA,
  [Region.SOUTH_AMERICA]: GeographicRegion.SOUTH_AMERICA,
  [Region.EUROPE]: GeographicRegion.EUROPE,
  [Region.AFRICA]: GeographicRegion.AFRICA,
  [Region.ASIA]: GeographicRegion.APAC,
  [Region.OCEANIA]: GeographicRegion.AUSTRALIA_NZ,
};

// Provider colors for map visualization (fictional providers)
export const PROVIDER_COLORS: Record<string, string> = {
  // USA
  'StarLink Mobile': '#cd040b',
  'Liberty Wireless': '#00a8e0',
  'Eagle Telecom': '#e20074',
  'Frontier Connect': '#0033a0',

  // Canada
  'Maple Communications': '#da291c',
  'Northern Bell': '#003087',
  'Aurora Wireless': '#4b286d',
  'Pacific Link': '#2bb673',

  // South America
  'Sol Telecom': '#da291c',
  'Andes Mobile': '#00a0df',
  'Rio Connect': '#660099',
  'Pampas Wireless': '#00348a',

  // Ireland
  'Celtic Mobile': '#e60000',
  'Emerald Telecom': '#ff7300',
  'Shannon Wireless': '#00b2a9',
  'Clover Connect': '#231f20',

  // UK
  'Britannia Mobile': '#007b85',
  'Crown Telecom': '#e60000',
  'Thames Wireless': '#ff7300',
  'Sterling Connect': '#0019a5',

  // Europe
  'Europa Telecom': '#e20074',
  'Continental Mobile': '#ff7900',
  'Alpine Wireless': '#00a0df',
  'Rhine Connect': '#001155',

  // Africa
  'Savanna Mobile': '#ffcc00',
  'Sahara Telecom': '#e60000',
  'Serengeti Wireless': '#4fa83d',
  'Nile Connect': '#ff7900',

  // Middle East
  'Oasis Telecom': '#5cb95c',
  'Desert Mobile': '#4f2683',
  'Crescent Wireless': '#ff0066',
  'Gulf Connect': '#3cc3dc',

  // APAC
  'Pacific Rim Mobile': '#0078d4',
  'Dragon Telecom': '#da0000',
  'Lotus Wireless': '#ea002a',
  'Orient Connect': '#e60012',

  // Australia & NZ
  'Outback Mobile': '#0064d2',
  'Southern Cross Telecom': '#4cc34c',
  'Kiwi Wireless': '#e60000',
  'Coral Connect': '#ffd500',
};

// AAU manufacturers and models
export const AAU_MANUFACTURERS: Record<string, string[]> = {
  'Ericsson': ['AIR 6449', 'AIR 6419', 'AIR 3268', 'AIR 6488'],
  'Nokia': ['AEQD', 'AEHC', 'AEHF', 'AEMD'],
  'Huawei': ['AAU5613', 'AAU5614', 'AAU5639', 'AAU5912'],
  'Samsung': ['MT6407', 'MT6408', 'MT6409', 'MT6410'],
  'ZTE': ['A9611', 'A9614', 'A9621', 'A9631'],
};

// HVAC manufacturers
export const HVAC_MANUFACTURERS: string[] = [
  'Vertiv', 'Schneider Electric', 'Emerson', 'Delta', 'Huawei NetEngine',
];

// SMSC/HLR network element names by region
export const CORE_ELEMENT_NAMES: Record<GeographicRegion, { smsc: string[], hlr: string[] }> = {
  [GeographicRegion.USA]: {
    smsc: ['SMSC-US-EAST', 'SMSC-US-WEST', 'SMSC-US-CENTRAL', 'SMSC-US-SOUTH'],
    hlr: ['HLR-US-PRIMARY', 'HLR-US-SECONDARY', 'HLR-US-DR'],
  },
  [GeographicRegion.CANADA]: {
    smsc: ['SMSC-CA-EAST', 'SMSC-CA-WEST'],
    hlr: ['HLR-CA-PRIMARY', 'HLR-CA-SECONDARY'],
  },
  [GeographicRegion.SOUTH_AMERICA]: {
    smsc: ['SMSC-SA-BRAZIL', 'SMSC-SA-ANDEAN', 'SMSC-SA-SOUTH'],
    hlr: ['HLR-SA-PRIMARY', 'HLR-SA-SECONDARY'],
  },
  [GeographicRegion.IRELAND]: {
    smsc: ['SMSC-IE-DUBLIN'],
    hlr: ['HLR-IE-PRIMARY'],
  },
  [GeographicRegion.UK]: {
    smsc: ['SMSC-UK-LONDON', 'SMSC-UK-MANCHESTER'],
    hlr: ['HLR-UK-PRIMARY', 'HLR-UK-SECONDARY'],
  },
  [GeographicRegion.EUROPE]: {
    smsc: ['SMSC-EU-WEST', 'SMSC-EU-CENTRAL', 'SMSC-EU-NORTH', 'SMSC-EU-SOUTH'],
    hlr: ['HLR-EU-PRIMARY', 'HLR-EU-SECONDARY', 'HLR-EU-DR'],
  },
  [GeographicRegion.AFRICA]: {
    smsc: ['SMSC-AF-NORTH', 'SMSC-AF-SOUTH', 'SMSC-AF-WEST', 'SMSC-AF-EAST'],
    hlr: ['HLR-AF-PRIMARY', 'HLR-AF-SECONDARY'],
  },
  [GeographicRegion.MIDDLE_EAST]: {
    smsc: ['SMSC-ME-GULF', 'SMSC-ME-LEVANT'],
    hlr: ['HLR-ME-PRIMARY', 'HLR-ME-SECONDARY'],
  },
  [GeographicRegion.APAC]: {
    smsc: ['SMSC-AP-EAST', 'SMSC-AP-SOUTH', 'SMSC-AP-SOUTHEAST', 'SMSC-AP-JAPAN'],
    hlr: ['HLR-AP-PRIMARY', 'HLR-AP-SECONDARY', 'HLR-AP-DR'],
  },
  [GeographicRegion.AUSTRALIA_NZ]: {
    smsc: ['SMSC-ANZ-SYDNEY', 'SMSC-ANZ-MELBOURNE'],
    hlr: ['HLR-ANZ-PRIMARY', 'HLR-ANZ-SECONDARY'],
  },
};
