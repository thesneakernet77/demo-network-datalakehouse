import { memo, useState, useEffect, useCallback, useMemo } from 'react';
import { CellTower, NetworkHealthSummary, Region } from '@/types';
import GlobalMap from '../map/GlobalMap';
import MapLegend from '../map/MapLegend';
import MapStats, { TowerStatusFilter } from '../map/MapStats';
import WeatherPanel from '../map/WeatherPanel';
import NetworkHealthPanel from '../panels/NetworkHealthPanel';
import HorizontalKPIPanel, { FilterType } from '../panels/HorizontalKPIPanel';
import TowerStatusReportModal from '../panels/TowerStatusReportModal';
import GeographicFilterPanel, { GeographicFilterState } from '../panels/GeographicFilterPanel';
import {
  getNetworkHealthSummary,
  getRecentKPIMetrics,
} from '@/services/memoryStore';
import { aggregateKPITrends, AggregatedKPITrends, KPICurrentValues } from '@/services/kpiAggregator';
import { UPDATE_INTERVALS } from '@/constants';

interface MapDashboardProps {
  towers: CellTower[];
  onProviderChange?: (provider: string | null) => void;
}

const MapDashboard = memo(({ towers, onProviderChange }: MapDashboardProps) => {
  const [healthSummary, setHealthSummary] = useState<NetworkHealthSummary | null>(null);
  const [kpiTrends, setKpiTrends] = useState<AggregatedKPITrends | null>(null);
  const [kpiCurrent, setKpiCurrent] = useState<KPICurrentValues | null>(null);
  const [regionFilter, setRegionFilter] = useState<FilterType>('all');
  const [towerStatusFilter, setTowerStatusFilter] = useState<TowerStatusFilter>('all');
  const [geoFilter, setGeoFilter] = useState<GeographicFilterState>({
    selectedRegions: [],
    selectedProviders: [],
  });
  const [showAIReport, setShowAIReport] = useState(false);
  const [aiReportTower, setAiReportTower] = useState<CellTower | null>(null);

  // Memoized geographic filter handler
  const handleGeoFilterChange = useCallback((filter: GeographicFilterState) => {
    setGeoFilter(filter);
    // Notify parent of provider change for header title
    if (onProviderChange) {
      if (filter.selectedProviders.length === 1) {
        onProviderChange(filter.selectedProviders[0]);
      } else {
        onProviderChange(null);
      }
    }
  }, [onProviderChange]);

  // Filter towers based on geographic filter and status filter
  const filteredTowers = useMemo(() => {
    return towers.filter(tower => {
      // Apply geographic region filter
      const matchesRegion = geoFilter.selectedRegions.length === 0 ||
        geoFilter.selectedRegions.includes(tower.geographic_region);

      // Apply provider filter
      const matchesProvider = geoFilter.selectedProviders.length === 0 ||
        geoFilter.selectedProviders.includes(tower.provider);

      return matchesRegion && matchesProvider;
    });
  }, [towers, geoFilter]);

  // Note: Backend refresh is now handled by the parent Dashboard component.
  // This component only reads from the local store.

  // Refresh dashboard UI from local store periodically (matches UI_REFRESH interval - 5 seconds)
  useEffect(() => {
    const refreshData = async () => {
      const [summary, kpiMetrics] = await Promise.all([
        getNetworkHealthSummary(),
        getRecentKPIMetrics(10000), // Get 10k records - enough for trend display
      ]);

      setHealthSummary(summary);

      // Aggregate KPI trends from recent data
      const { trends, current } = aggregateKPITrends(
        kpiMetrics,
        5000, // 5 second buckets
        towers, // Pass towers for region filtering
        regionFilter === 'all' ? 'all' : regionFilter as Region
      );
      setKpiTrends(trends);
      setKpiCurrent(current);
    };

    refreshData();
    const interval = setInterval(refreshData, UPDATE_INTERVALS.UI_REFRESH);

    return () => clearInterval(interval);
  }, [regionFilter, towers]);

  const handleTowerClick = async (tower: CellTower) => {
    // Show AI-powered tower analysis report
    console.log(`[MapDashboard] Tower clicked: ${tower.tower_id}, status: ${tower.status}`);
    setAiReportTower(tower);
    setShowAIReport(true);
  };

  const handleCloseAIReport = () => {
    setShowAIReport(false);
    setAiReportTower(null);
  };

  return (
    <div className="space-y-6">
      {/* Network Health Summary */}
      {healthSummary && <NetworkHealthPanel summary={healthSummary} />}

      {/* Geographic Filter Panel */}
      <GeographicFilterPanel
        towers={towers}
        onFilterChange={handleGeoFilterChange}
      />

      {/* Map - Full Width */}
      <div className="bg-gray-800 rounded-lg shadow-lg border border-gray-700 overflow-hidden relative">
        <div className="h-[600px]">
          <GlobalMap towers={filteredTowers} onTowerClick={handleTowerClick} statusFilter={towerStatusFilter} />
          <WeatherPanel refreshInterval={60000} />
          <MapStats towers={filteredTowers} statusFilter={towerStatusFilter} onFilterChange={setTowerStatusFilter} />
          <MapLegend towers={filteredTowers} />
        </div>
      </div>

      {/* KPI Trends - Horizontal Below Map */}
      {kpiTrends && kpiCurrent ? (
        <HorizontalKPIPanel
          trends={kpiTrends}
          current={kpiCurrent}
          onFilterChange={(filter) => setRegionFilter(filter)}
        />
      ) : (
        <div className="bg-gray-800 rounded-lg shadow-lg border border-gray-700 p-6 h-full flex items-center justify-center">
          <p className="text-gray-400">Loading KPI trends...</p>
        </div>
      )}

      {/* AI Tower Status Report Modal - key forces remount when tower changes */}
      {showAIReport && aiReportTower && (
        <TowerStatusReportModal
          key={aiReportTower.tower_id}
          tower={aiReportTower}
          onClose={handleCloseAIReport}
        />
      )}
    </div>
  );
});

MapDashboard.displayName = 'MapDashboard';

export default MapDashboard;
