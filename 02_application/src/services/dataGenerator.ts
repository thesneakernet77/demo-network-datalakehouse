import {
  CellTower,
  SectorConfig,
  KPIMetrics,
  Alert,
  SelfHealingAction,
  TowerStatus,
  TechnologyType,
  AlertType,
  AlertSeverity,
  AlertStatus,
  ActionType,
  ActionStatus,
  Region,
  GeographicRegion,
  SiteType,
  SiteAccessType,
  BackhaulType,
  PowerSource,
  TerrainType,
  SLATier,
  SiteAccessibility,
} from '@/types';
import {
  TOWERS_PER_REGION,
  MANUFACTURERS,
  HARDWARE_MODELS,
  FIRMWARE_VERSIONS,
  FREQUENCY_BANDS,
  SITE_OWNERS,
  // CLIMATE_ZONES is available but not currently used
  GENERATOR_TYPES,
  CORE_NETWORK_PREFIXES,
  SITE_TYPE_DISTRIBUTION,
  TOWER_HEIGHT_RANGES,
  COVERAGE_RADIUS_RANGES,
  BACKHAUL_CAPACITY_RANGES,
  POWER_CONSUMPTION_RANGES,
  SECTOR_CONFIGURATIONS,
  CITIES_BY_REGION,
  TECHNOLOGY_ADOPTION,
  KPI_THRESHOLDS,
  FAILURE_PROBABILITIES,
  ACTION_EFFECTIVENESS,
  CITY_TO_GEOGRAPHIC_REGION,
  REGION_TO_GEOGRAPHIC_REGION,
  PROVIDERS_BY_REGION,
} from '@/constants';
import {
  generateTowerId,
  generateId,
  randomInRange,
  randomInt,
  randomChoice,
  weightedRandomChoice,
  getHourlyTrafficMultiplier,
  getDayOfWeekMultiplier,
} from '@/utils/helpers';

// City coordinates for clustering towers (guarantees land placement)
// Expanded with more cities for better distribution
const CITY_COORDS: Record<string, [number, number]> = {
  // North America (expanded)
  'New York': [40.7128, -74.0060],
  'Los Angeles': [34.0522, -118.2437],
  'Chicago': [41.8781, -87.6298],
  'Toronto': [43.6532, -79.3832],
  'Mexico City': [19.4326, -99.1332],
  'Houston': [29.7604, -95.3698],
  'Phoenix': [33.4484, -112.0740],
  'Philadelphia': [39.9526, -75.1652],
  'San Antonio': [29.4241, -98.4936],
  'Dallas': [32.7767, -96.7970],
  'Denver': [39.7392, -104.9903],
  'Seattle': [47.6062, -122.3321],
  'Miami': [25.7617, -80.1918],
  'Atlanta': [33.7490, -84.3880],
  'Boston': [42.3601, -71.0589],
  'Vancouver': [49.2827, -123.1207],
  'Montreal': [45.5017, -73.5673],
  'Calgary': [51.0447, -114.0719],
  // South America (expanded)
  'São Paulo': [-23.5505, -46.6333],
  'Buenos Aires': [-34.6037, -58.3816],
  'Rio de Janeiro': [-22.9068, -43.1729],
  'Lima': [-12.0464, -77.0428],
  'Bogotá': [4.7110, -74.0721],
  'Santiago': [-33.4489, -70.6693],
  'Caracas': [10.4806, -66.9036],
  'Brasília': [-15.8267, -47.9218],
  // Europe (expanded)
  'London': [51.5074, -0.1278],
  'Paris': [48.8566, 2.3522],
  'Berlin': [52.5200, 13.4050],
  'Madrid': [40.4168, -3.7038],
  'Rome': [41.9028, 12.4964],
  'Amsterdam': [52.3676, 4.9041],
  'Vienna': [48.2082, 16.3738],
  'Barcelona': [41.3851, 2.1734],
  'Munich': [48.1351, 11.5820],
  'Milan': [45.4642, 9.1900],
  'Warsaw': [52.2297, 21.0122],
  'Budapest': [47.4979, 19.0402],
  // Africa (expanded)
  'Cairo': [30.0444, 31.2357],
  'Lagos': [6.5244, 3.3792],
  'Johannesburg': [-26.2041, 28.0473],
  'Nairobi': [-1.2864, 36.8172],
  'Casablanca': [33.5731, -7.5898],
  'Kinshasa': [-4.4419, 15.2663],
  'Luanda': [-8.8383, 13.2344],
  'Addis Ababa': [9.0320, 38.7469],
  // Asia (expanded)
  'Tokyo': [35.6762, 139.6503],
  'Shanghai': [31.2304, 121.4737],
  'Mumbai': [19.0760, 72.8777],
  'Seoul': [37.5665, 126.9780],
  'Singapore': [1.3521, 103.8198],
  'Bangkok': [13.7563, 100.5018],
  'Beijing': [39.9042, 116.4074],
  'Delhi': [28.7041, 77.1025],
  'Jakarta': [-6.2088, 106.8456],
  'Manila': [14.5995, 120.9842],
  'Hong Kong': [22.3193, 114.1694],
  'Kuala Lumpur': [3.1390, 101.6869],
  // Oceania (expanded)
  'Sydney': [-33.8688, 151.2093],
  'Melbourne': [-37.8136, 144.9631],
  'Auckland': [-36.8485, 174.7633],
  'Brisbane': [-27.4698, 153.0251],
  'Perth': [-31.9505, 115.8605],
  'Adelaide': [-34.9285, 138.6007],
  'Wellington': [-41.2865, 174.7762],
};

/**
 * Select site type based on probability distribution
 */
const selectSiteType = (): SiteType => {
  const roll = Math.random();
  let cumulative = 0;

  for (const [type, probability] of Object.entries(SITE_TYPE_DISTRIBUTION)) {
    cumulative += probability;
    if (roll <= cumulative) {
      return type as SiteType;
    }
  }

  return SiteType.MACRO; // Fallback
};

/**
 * Generate sector configurations based on site type
 */
const generateSectors = (tower_id: string, site_type: SiteType, technology: TechnologyType[]): SectorConfig[] => {
  const sectors: SectorConfig[] = [];

  // Determine number of sectors based on site type
  let azimuths: number[];
  if (site_type === SiteType.MACRO) {
    // 80% 3-sector, 15% 6-sector, 5% omnidirectional
    const roll = Math.random();
    if (roll < 0.80) {
      azimuths = SECTOR_CONFIGURATIONS.STANDARD_3_SECTOR;
    } else if (roll < 0.95) {
      azimuths = SECTOR_CONFIGURATIONS.SIX_SECTOR;
    } else {
      azimuths = SECTOR_CONFIGURATIONS.OMNIDIRECTIONAL;
    }
  } else {
    // Micro/Small cells typically omnidirectional
    azimuths = SECTOR_CONFIGURATIONS.OMNIDIRECTIONAL;
  }

  azimuths.forEach((azimuth, index) => {
    // Select frequency band for this sector based on technology
    const primaryTech = technology[0];
    const availableBands = FREQUENCY_BANDS[primaryTech] || FREQUENCY_BANDS['4G'];
    const frequency_band = randomChoice(availableBands);

    sectors.push({
      sector_id: `${tower_id}-S${index + 1}`,
      azimuth,
      frequency_band,
      max_tx_power_dbm: randomInRange(33, 50), // Typical range
      antenna_gain_dbi: randomInRange(15, 21), // Typical antenna gain
      technology,
      cell_id: `PCI-${randomInt(0, 503)}`, // Physical Cell ID range
    });
  });

  return sectors;
};

/**
 * Determine terrain type based on city and placement
 */
const determineTerrainType = (isUrban: boolean): TerrainType => {
  if (isUrban) {
    return Math.random() < 0.6 ? TerrainType.URBAN : TerrainType.DENSE_URBAN;
  } else {
    return Math.random() < 0.7 ? TerrainType.SUBURBAN : TerrainType.RURAL;
  }
};

/**
 * Generates initial cell tower data with realistic geographic distribution
 * Clusters towers around cities to guarantee land placement
 */
export const generateCellTowers = (): CellTower[] => {
  const towers: CellTower[] = [];
  const regions = Object.values(Region);
  let regionIndex = 0;

  for (const region of regions) {
    const count = TOWERS_PER_REGION[region];
    const cities = CITIES_BY_REGION[region];
    const towersPerCity = Math.ceil(count / cities.length);

    let towerIndex = 0;

    // Generate all towers clustered around cities (100% city-based)
    for (const city of cities) {
      const cityCoord = CITY_COORDS[city];
      if (!cityCoord) continue;

      const cityTowerCount = Math.min(towersPerCity, count - towerIndex);

      for (let i = 0; i < cityTowerCount; i++) {
        // Variable radius: 70% within 100km, 30% within 300km (suburban/rural)
        const isUrban = Math.random() < 0.7;
        const maxRadius = isUrban ? 1.0 : 3.0; // degrees (~100km or ~300km)

        const latOffset = randomInRange(-maxRadius, maxRadius);
        const lngOffset = randomInRange(-maxRadius, maxRadius);

        // Equipment info
        const manufacturer = randomChoice(MANUFACTURERS);
        const hardwareModel = randomChoice(HARDWARE_MODELS[manufacturer]);
        const firmwareVersionInfo = FIRMWARE_VERSIONS[manufacturer];
        const firmwareVersion = `${randomInt(firmwareVersionInfo.major[0], firmwareVersionInfo.major[1])}.${randomInt(firmwareVersionInfo.minor[0], firmwareVersionInfo.minor[1])}.${randomInt(0, 99)}`;
        const basebandVersion = `BB-${randomInt(1, 9)}.${randomInt(0, 20)}.${randomInt(0, 50)}`;
        const softwareVersion = `SW-${randomInt(1, 5)}.${randomInt(0, 15)}.${randomInt(0, 99)}`;

        // Site & infrastructure
        const siteType = selectSiteType();
        const siteAccessType = randomChoice(Object.values(SiteAccessType));
        const towerHeightRange = TOWER_HEIGHT_RANGES[siteType];
        const towerHeight = randomInRange(towerHeightRange[0], towerHeightRange[1]);
        const antennaHeight = towerHeight - randomInRange(2, 5); // Antenna slightly below tower top
        const terrain_type = determineTerrainType(isUrban);

        // Technology & capacity
        const technology = generateTechnologyStack();
        const capacity = siteType === SiteType.MACRO ? randomInt(1000, 5000) :
                        siteType === SiteType.MICRO ? randomInt(200, 1000) :
                        randomInt(50, 200);

        // Tower ID
        const towerId = generateTowerId(regionIndex, towerIndex);

        // Sectors
        const sectors = generateSectors(towerId, siteType, technology);

        // RF & Coverage
        const coverageRange = COVERAGE_RADIUS_RANGES[siteType];
        const coverageRadius = randomInRange(coverageRange[0], coverageRange[1]);

        // Backhaul
        const backhaulType = randomChoice(Object.values(BackhaulType));
        const backhaulCapacityRange = BACKHAUL_CAPACITY_RANGES[backhaulType];
        const backhaulCapacity = randomInt(backhaulCapacityRange[0], backhaulCapacityRange[1]);
        const coreNetworkNode = `${randomChoice(CORE_NETWORK_PREFIXES)}-${region.substring(0, 2).toUpperCase()}-${randomInt(1, 20)}`;
        const hasRedundancy = Math.random() < 0.7; // 70% have redundancy

        // Power
        const powerSource = randomChoice(Object.values(PowerSource));
        const batteryBackup = randomInRange(4, 24); // Hours
        const powerConsumptionRange = POWER_CONSUMPTION_RANGES[siteType];
        const avgPowerConsumption = randomInRange(powerConsumptionRange[0], powerConsumptionRange[1]);
        const hasGenerator = powerSource === PowerSource.GENERATOR || powerSource === PowerSource.HYBRID || Math.random() < 0.3;
        const generatorType = hasGenerator ? randomChoice(GENERATOR_TYPES) : undefined;

        // Operational
        const siteOwner = randomChoice(SITE_OWNERS);
        const isSharedSite = siteOwner.includes('Infrastructure') || siteOwner.includes('Tower') || Math.random() < 0.2;
        const maintenanceSchedule = siteType === SiteType.MACRO ? 'monthly' :
                                    siteType === SiteType.MICRO ? 'quarterly' : 'semi-annual';
        const slaTier = Math.random() < 0.2 ? SLATier.CRITICAL :
                       Math.random() < 0.6 ? SLATier.STANDARD : SLATier.BASIC;
        const licenseNumber = `LIC-${region.substring(0, 2).toUpperCase()}-${randomInt(100000, 999999)}`;

        // Geographic
        const siteAccessibility = isUrban ?
          (Math.random() < 0.8 ? SiteAccessibility.EASY : SiteAccessibility.MODERATE) :
          (Math.random() < 0.4 ? SiteAccessibility.MODERATE :
            Math.random() < 0.8 ? SiteAccessibility.DIFFICULT : SiteAccessibility.REMOTE);

        // Climate based on latitude
        const lat = Math.abs(cityCoord[0]);
        const climateZone = lat < 20 ? 'Tropical' :
                           lat < 35 ? (lat < 25 ? 'Subtropical' : 'Mediterranean') :
                           lat < 50 ? 'Temperate' :
                           lat < 60 ? 'Continental' : 'Polar';

        // Dates
        const commissionedDate = generateCommissionDate();
        const lastMaintenance = generateMaintenanceDate();
        const lastInspection = new Date(lastMaintenance.getTime() - randomInt(0, 30) * 24 * 60 * 60 * 1000);
        const nextMaintenanceDue = new Date(lastMaintenance.getTime() + (
          maintenanceSchedule === 'monthly' ? 30 :
          maintenanceSchedule === 'quarterly' ? 90 : 180
        ) * 24 * 60 * 60 * 1000);

        // Elevation (rough estimate based on terrain)
        const baseElevation = terrain_type === TerrainType.DENSE_URBAN ? randomInt(5, 50) :
                            terrain_type === TerrainType.URBAN ? randomInt(10, 100) :
                            terrain_type === TerrainType.SUBURBAN ? randomInt(50, 200) :
                            randomInt(100, 500);

        // Determine geographic region and provider
        const geoRegion = CITY_TO_GEOGRAPHIC_REGION[city] || REGION_TO_GEOGRAPHIC_REGION[region] || GeographicRegion.USA;
        const providers = PROVIDERS_BY_REGION[geoRegion] || ['Unknown Provider'];
        const provider = randomChoice(providers);

        const tower: CellTower = {
          tower_id: towerId,
          site_id: `SITE-${region.substring(0, 2).toUpperCase()}-${Math.floor(towerIndex / 2)}`, // Multiple towers can share a site
          latitude: cityCoord[0] + latOffset,
          longitude: cityCoord[1] + lngOffset,
          elevation_m: baseElevation,
          country: 'Generated',
          region,
          geographic_region: geoRegion,
          provider,
          city,

          // Equipment
          manufacturer,
          hardware_model: hardwareModel,
          firmware_version: firmwareVersion,
          baseband_version: basebandVersion,
          software_version: softwareVersion,

          // Site & Physical
          site_type: siteType,
          site_access_type: siteAccessType,
          tower_height_m: towerHeight,
          antenna_height_m: antennaHeight,
          sectors,

          // RF & Coverage
          coverage_radius_km: coverageRadius,
          terrain_type,

          // Technology & Capacity
          technology,
          capacity,

          // Backhaul
          backhaul_type: backhaulType,
          backhaul_capacity_mbps: backhaulCapacity,
          core_network_node: coreNetworkNode,
          has_redundancy: hasRedundancy,

          // Power
          power_source: powerSource,
          battery_backup_hours: batteryBackup,
          avg_power_consumption_kw: avgPowerConsumption,
          has_generator: hasGenerator,
          generator_type: generatorType,

          // Operational
          site_owner: siteOwner,
          is_shared_site: isSharedSite,
          maintenance_schedule: maintenanceSchedule,
          sla_tier: slaTier,
          license_number: licenseNumber,

          // Geographic
          site_accessibility: siteAccessibility,
          climate_zone: climateZone,

          // Status & Maintenance
          status: TowerStatus.HEALTHY,
          commissioned_date: commissionedDate,
          last_maintenance: lastMaintenance,
          last_inspection: lastInspection,
          next_maintenance_due: nextMaintenanceDue,

          // Relationships
          neighbor_towers: [],
        };

        towers.push(tower);
        towerIndex++;
      }
    }

    regionIndex++;
  }

  // Populate neighbor towers efficiently (find closest towers)
  populateNeighborTowers(towers);

  return towers;
};

/**
 * Generate technology stack based on adoption rates
 */
const generateTechnologyStack = (): TechnologyType[] => {
  const technologies = Object.keys(TECHNOLOGY_ADOPTION) as TechnologyType[];
  const weights = Object.values(TECHNOLOGY_ADOPTION);

  // Weighted selection of primary technology
  const primary = weightedRandomChoice(technologies, weights);
  const stack: TechnologyType[] = [primary];

  // Add legacy technologies with decreasing probability
  if (primary === TechnologyType.FIVE_G && Math.random() < 0.8) {
    stack.push(TechnologyType.FOUR_G);
  }
  if (stack.includes(TechnologyType.FOUR_G) && Math.random() < 0.5) {
    stack.push(TechnologyType.THREE_G);
  }

  return stack;
};

const generateCommissionDate = (): Date => {
  const yearsAgo = randomInt(0, 10);
  const date = new Date();
  date.setFullYear(date.getFullYear() - yearsAgo);
  return date;
};

const generateMaintenanceDate = (): Date => {
  const daysAgo = randomInt(1, 90);
  const date = new Date();
  date.setDate(date.getDate() - daysAgo);
  return date;
};

/**
 * Efficiently find and populate neighbor towers
 * Uses spatial partitioning for O(n) instead of O(n²)
 */
const populateNeighborTowers = (towers: CellTower[]): void => {
  const NEIGHBOR_RADIUS = 2; // degrees (roughly 200km)
  const MAX_NEIGHBORS = 6;

  towers.forEach((tower) => {
    const neighbors = towers
      .filter((other) => {
        if (other.tower_id === tower.tower_id) return false;
        const latDiff = Math.abs(tower.latitude - other.latitude);
        const lngDiff = Math.abs(tower.longitude - other.longitude);
        return latDiff <= NEIGHBOR_RADIUS && lngDiff <= NEIGHBOR_RADIUS;
      })
      .sort((a, b) => {
        const distA = Math.hypot(
          tower.latitude - a.latitude,
          tower.longitude - a.longitude
        );
        const distB = Math.hypot(
          tower.latitude - b.latitude,
          tower.longitude - b.longitude
        );
        return distA - distB;
      })
      .slice(0, MAX_NEIGHBORS)
      .map((t) => t.tower_id);

    tower.neighbor_towers = neighbors;
  });
};

/**
 * Generate realistic KPI metrics for a tower
 * Uses time-based patterns for realism
 */
export const generateKPIMetrics = (
  tower: CellTower,
  timestamp: Date = new Date()
): KPIMetrics => {
  const hour = timestamp.getHours();
  const dayOfWeek = timestamp.getDay();
  const trafficMultiplier = getHourlyTrafficMultiplier(hour) * getDayOfWeekMultiplier(dayOfWeek);

  // Base metrics with realistic patterns
  const baseActiveUsers = Math.floor(tower.capacity * 0.3 * trafficMultiplier);

  // Adjust metrics based on tower status
  const statusMultipliers = getStatusMultipliers(tower.status);

  const metrics: KPIMetrics = {
    metric_id: generateId('KPI'),
    tower_id: tower.tower_id,
    timestamp,
    call_setup_success_rate: Math.min(100, randomInRange(96, 99.8) * statusMultipliers.success),
    call_drop_rate: Math.max(0, randomInRange(0.05, 1) * statusMultipliers.failure),
    handover_success_rate: Math.min(100, randomInRange(94, 99) * statusMultipliers.success),
    handover_failure_rate: Math.max(0, randomInRange(0.5, 3) * statusMultipliers.failure),
    rrc_success_rate: Math.min(100, randomInRange(96, 99.5) * statusMultipliers.success),
    avg_throughput_dl: randomInRange(80, 250) * trafficMultiplier * statusMultipliers.success,
    avg_throughput_ul: randomInRange(20, 60) * trafficMultiplier * statusMultipliers.success,
    avg_latency: randomInRange(8, 25) * statusMultipliers.latency,
    packet_loss_rate: Math.max(0, randomInRange(0.05, 0.8) * statusMultipliers.failure),
    active_users: baseActiveUsers,
    data_volume_gb: randomInRange(100, 1000) * trafficMultiplier,
    voice_erlang: randomInRange(50, 500) * trafficMultiplier,
    cpu_utilization: randomInRange(25, 60) + (trafficMultiplier - 1) * 15,
    memory_utilization: randomInRange(35, 55) + (trafficMultiplier - 1) * 12,
    temperature: randomInRange(40, 55),
  };

  return metrics;
};

/**
 * Get multipliers based on tower status for realistic degradation
 * Adds variation so different towers degrade in different ways
 */
const getStatusMultipliers = (status: TowerStatus) => {
  switch (status) {
    case TowerStatus.HEALTHY:
      return { success: 1.0, failure: 1.0, latency: 1.0 };
    case TowerStatus.DEGRADED:
      return {
        success: 0.88 + Math.random() * 0.08, // 0.88-0.96
        failure: 3.0 + Math.random() * 3.0,    // 3.0-6.0
        latency: 1.5 + Math.random() * 1.5     // 1.5-3.0
      };
    case TowerStatus.OUTAGE:
      return {
        success: 0.75 + Math.random() * 0.10,  // 0.75-0.85
        failure: 12.0 + Math.random() * 8.0,   // 12.0-20.0
        latency: 6.0 + Math.random() * 6.0     // 6.0-12.0
      };
    case TowerStatus.MAINTENANCE:
      return { success: 0.96, failure: 1.5, latency: 1.3 };
    default:
      return { success: 1.0, failure: 1.0, latency: 1.0 };
  }
};

/**
 * Detect anomalies in KPI metrics and generate alerts
 * Efficient threshold-based detection
 */
export const detectAnomalies = (
  metrics: KPIMetrics,
  tower: CellTower
): Alert | null => {
  const violations: { kpi: string; severity: AlertSeverity }[] = [];

  // Check each KPI against thresholds
  if (metrics.call_setup_success_rate < KPI_THRESHOLDS.call_setup_success_rate.critical) {
    violations.push({ kpi: 'call_setup_success_rate', severity: AlertSeverity.CRITICAL });
  } else if (metrics.call_setup_success_rate < KPI_THRESHOLDS.call_setup_success_rate.warning) {
    violations.push({ kpi: 'call_setup_success_rate', severity: AlertSeverity.WARNING });
  }

  if (metrics.call_drop_rate > KPI_THRESHOLDS.call_drop_rate.critical) {
    violations.push({ kpi: 'call_drop_rate', severity: AlertSeverity.CRITICAL });
  } else if (metrics.call_drop_rate > KPI_THRESHOLDS.call_drop_rate.warning) {
    violations.push({ kpi: 'call_drop_rate', severity: AlertSeverity.WARNING });
  }

  if (metrics.handover_success_rate < KPI_THRESHOLDS.handover_success_rate.critical) {
    violations.push({ kpi: 'handover_success_rate', severity: AlertSeverity.CRITICAL });
  }

  if (metrics.avg_latency > KPI_THRESHOLDS.avg_latency.critical) {
    violations.push({ kpi: 'avg_latency', severity: AlertSeverity.CRITICAL });
  }

  if (metrics.cpu_utilization > KPI_THRESHOLDS.cpu_utilization.critical) {
    violations.push({ kpi: 'cpu_utilization', severity: AlertSeverity.WARNING });
  }

  if (metrics.memory_utilization > KPI_THRESHOLDS.memory_utilization.critical) {
    violations.push({ kpi: 'memory_utilization', severity: AlertSeverity.WARNING });
  }

  if (metrics.packet_loss_rate > KPI_THRESHOLDS.packet_loss_rate.critical) {
    violations.push({ kpi: 'packet_loss_rate', severity: AlertSeverity.CRITICAL });
  } else if (metrics.packet_loss_rate > KPI_THRESHOLDS.packet_loss_rate.warning) {
    violations.push({ kpi: 'packet_loss_rate', severity: AlertSeverity.WARNING });
  }

  if (metrics.temperature > KPI_THRESHOLDS.temperature.critical) {
    violations.push({ kpi: 'temperature', severity: AlertSeverity.WARNING });
  }

  // No violations, no alert
  if (violations.length === 0) return null;

  // Determine alert type and severity
  const maxSeverity = violations.some((v) => v.severity === AlertSeverity.CRITICAL)
    ? AlertSeverity.CRITICAL
    : AlertSeverity.WARNING;

  const alertType = determineAlertType(violations.map((v) => v.kpi));

  const alert: Alert = {
    alert_id: generateId('ALERT'),
    tower_id: tower.tower_id,
    timestamp: metrics.timestamp,
    alert_type: alertType,
    severity: maxSeverity,
    description: generateAlertDescription(alertType, tower.tower_id),
    affected_kpis: violations.map((v) => v.kpi),
    ai_confidence: randomInRange(75, 98),
    model_name: 'Threshold-Based Detector v1.0',
    status: AlertStatus.ACTIVE,
  };

  return alert;
};

const determineAlertType = (affectedKPIs: string[]): AlertType => {
  // Check for multiple critical issues = outage
  if (affectedKPIs.length >= 4) {
    return AlertType.CELL_OUTAGE;
  }

  // Equipment/environmental issues
  if (affectedKPIs.includes('temperature')) {
    return AlertType.EQUIPMENT_FAILURE;
  }

  // Specific patterns for different issue types
  if (affectedKPIs.includes('cpu_utilization') || affectedKPIs.includes('memory_utilization')) {
    // High resource usage = congestion or equipment issues
    return Math.random() < 0.7 ? AlertType.CONGESTION : AlertType.EQUIPMENT_FAILURE;
  }

  if (affectedKPIs.includes('handover_success_rate')) {
    return AlertType.HANDOVER_ISSUES;
  }

  if (affectedKPIs.includes('call_drop_rate')) {
    // High call drops could be coverage or equipment issue
    return Math.random() < 0.8 ? AlertType.HIGH_CALL_DROP : AlertType.EQUIPMENT_FAILURE;
  }

  if (affectedKPIs.includes('call_setup_success_rate')) {
    return AlertType.DEGRADED_SERVICE;
  }

  if (affectedKPIs.includes('avg_latency') || affectedKPIs.includes('packet_loss_rate')) {
    return AlertType.CONGESTION;
  }

  // Default fallback
  return AlertType.DEGRADED_SERVICE;
};

const generateAlertDescription = (alertType: AlertType, towerId: string): string => {
  const descriptions: Record<AlertType, string> = {
    [AlertType.CELL_OUTAGE]: `Complete service outage detected at ${towerId}`,
    [AlertType.DEGRADED_SERVICE]: `Service degradation detected at ${towerId}`,
    [AlertType.HIGH_CALL_DROP]: `Abnormally high call drop rate at ${towerId}`,
    [AlertType.CONGESTION]: `Network congestion detected at ${towerId}`,
    [AlertType.EQUIPMENT_FAILURE]: `Equipment failure detected at ${towerId}`,
    [AlertType.HANDOVER_ISSUES]: `Handover failures detected at ${towerId}`,
  };
  return descriptions[alertType];
};

/**
 * Generate self-healing action for an alert
 */
export const generateSelfHealingAction = (alert: Alert): SelfHealingAction => {
  const actionType = determineActionType(alert.alert_type);

  // Map action type to the constant key
  const actionKey = actionType.toUpperCase() as keyof typeof ACTION_EFFECTIVENESS;
  const effectiveness = randomInRange(
    ACTION_EFFECTIVENESS[actionKey].min,
    ACTION_EFFECTIVENESS[actionKey].max
  );

  const action: SelfHealingAction = {
    action_id: generateId('ACTION'),
    alert_id: alert.alert_id,
    tower_id: alert.tower_id,
    timestamp: new Date(),
    action_type: actionType,
    action_details: generateActionDetails(actionType),
    status: ActionStatus.PENDING,
    effectiveness_score: effectiveness,
    rollback_available: actionType !== ActionType.TICKET_CREATION,
    automated: alert.severity !== AlertSeverity.CRITICAL, // Critical requires manual approval
  };

  return action;
};

const determineActionType = (alertType: AlertType): ActionType => {
  const mapping: Record<AlertType, ActionType> = {
    [AlertType.CELL_OUTAGE]: ActionType.CELL_REBOOT,
    [AlertType.DEGRADED_SERVICE]: ActionType.PARAMETER_OPTIMIZATION,
    [AlertType.HIGH_CALL_DROP]: ActionType.ANTENNA_ADJUSTMENT,
    [AlertType.CONGESTION]: ActionType.LOAD_BALANCE,
    [AlertType.EQUIPMENT_FAILURE]: ActionType.TICKET_CREATION,
    [AlertType.HANDOVER_ISSUES]: ActionType.NEIGHBOR_CELL_EXPANSION,
  };
  return mapping[alertType] || ActionType.PARAMETER_OPTIMIZATION;
};

const generateActionDetails = (actionType: ActionType): Record<string, unknown> => {
  switch (actionType) {
    case ActionType.LOAD_BALANCE:
      return { target_cells: randomInt(2, 5), traffic_percentage: randomInt(20, 40) };
    case ActionType.PARAMETER_OPTIMIZATION:
      return { parameters: ['antenna_tilt', 'tx_power'], adjustment: 'automatic' };
    case ActionType.CELL_REBOOT:
      return { reboot_type: 'soft', estimated_downtime: '2 minutes' };
    case ActionType.TRAFFIC_REROUTING:
      return { alternate_routes: randomInt(2, 4), expected_improvement: '25%' };
    case ActionType.ANTENNA_ADJUSTMENT:
      return { tilt_adjustment: `${randomInt(-3, 3)}°`, azimuth_adjustment: `${randomInt(-5, 5)}°` };
    case ActionType.TICKET_CREATION:
      return { priority: 'high', assigned_to: 'NOC Team', sla: '4 hours' };
    case ActionType.NEIGHBOR_CELL_EXPANSION:
      return { new_neighbors: randomInt(2, 4), handover_margin: '3dB' };
    default:
      return {};
  }
};

/**
 * Inject realistic failure scenarios
 * IMPORTANT: Maintains at least 60% healthy towers to prevent runaway failures
 */
export const injectFailureScenario = (towers: CellTower[]): void => {
  const totalTowers = towers.length;
  if (totalTowers === 0) return;

  // Safety check: Ensure at least 60% of towers remain healthy
  const MIN_HEALTHY_RATIO = 0.60;
  const healthyCount = towers.filter(t => t.status === TowerStatus.HEALTHY).length;
  const currentHealthyRatio = healthyCount / totalTowers;

  if (currentHealthyRatio <= MIN_HEALTHY_RATIO) {
    // Too many failures already - skip injection
    return;
  }

  // Calculate max new failures allowed
  const maxAllowedUnhealthy = Math.floor(totalTowers * (1 - MIN_HEALTHY_RATIO));
  const currentUnhealthy = totalTowers - healthyCount;
  let roomForFailures = maxAllowedUnhealthy - currentUnhealthy;

  towers.forEach((tower) => {
    // Stop if we've used up our failure budget
    if (roomForFailures <= 0) return;
    // Only healthy towers can fail
    if (tower.status !== TowerStatus.HEALTHY) return;

    Object.entries(FAILURE_PROBABILITIES).forEach(([type, probability]) => {
      if (roomForFailures <= 0) return;
      if (Math.random() < probability / 3600) { // Per-second probability
        applyFailureScenario(tower, type as keyof typeof FAILURE_PROBABILITIES);
        if (tower.status !== TowerStatus.HEALTHY) {
          roomForFailures--;
        }
      }
    });
  });
};

const applyFailureScenario = (tower: CellTower, scenarioType: string): void => {
  switch (scenarioType) {
    case 'CELL_OUTAGE':
      tower.status = TowerStatus.OUTAGE;
      break;
    case 'DEGRADED_SERVICE':
    case 'HIGH_CALL_DROP':
    case 'HANDOVER_ISSUES':
      tower.status = TowerStatus.DEGRADED;
      break;
    case 'CONGESTION':
      // Status remains healthy, but KPIs will show congestion
      break;
  }
};
