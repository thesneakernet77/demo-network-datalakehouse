import { useMemo } from 'react';
import { TowerStatus, CellTower } from '@/types';
import { getMarkerColor } from '@/utils/helpers';

interface MapLegendProps {
  towers?: CellTower[];
}

const MapLegend = ({ towers }: MapLegendProps) => {
  const stats = useMemo(() => {
    if (!towers) return null;

    const counts = towers.reduce((acc, tower) => {
      acc[tower.status] = (acc[tower.status] || 0) + 1;
      return acc;
    }, {} as Record<TowerStatus, number>);

    const total = towers.length;
    return {
      total,
      items: [
        {
          status: TowerStatus.HEALTHY,
          label: 'Healthy',
          count: counts[TowerStatus.HEALTHY] || 0,
          percentage: ((counts[TowerStatus.HEALTHY] || 0) / total) * 100,
        },
        {
          status: TowerStatus.DEGRADED,
          label: 'Degraded',
          count: counts[TowerStatus.DEGRADED] || 0,
          percentage: ((counts[TowerStatus.DEGRADED] || 0) / total) * 100,
        },
        {
          status: TowerStatus.OUTAGE,
          label: 'Outage',
          count: counts[TowerStatus.OUTAGE] || 0,
          percentage: ((counts[TowerStatus.OUTAGE] || 0) / total) * 100,
        },
        {
          status: TowerStatus.MAINTENANCE,
          label: 'Maintenance',
          count: counts[TowerStatus.MAINTENANCE] || 0,
          percentage: ((counts[TowerStatus.MAINTENANCE] || 0) / total) * 100,
        },
      ],
    };
  }, [towers]);

  const legendItems = stats?.items || [
    { status: TowerStatus.HEALTHY, label: 'Healthy', count: 0, percentage: 0 },
    { status: TowerStatus.DEGRADED, label: 'Degraded', count: 0, percentage: 0 },
    { status: TowerStatus.OUTAGE, label: 'Outage', count: 0, percentage: 0 },
    { status: TowerStatus.MAINTENANCE, label: 'Maintenance', count: 0, percentage: 0 },
  ];

  return (
    <div className="absolute bottom-6 right-6 bg-gray-800 rounded-lg shadow-lg border border-gray-700 p-4 z-[1000]">
      <h3 className="text-sm font-semibold text-gray-200 mb-3">Tower Status</h3>
      <div className="space-y-2">
        {legendItems.map(({ status, label, count, percentage }) => (
          <div key={status} className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2 flex-1">
              <div
                className="w-4 h-4 rounded-full border-2 border-gray-700 flex-shrink-0"
                style={{ backgroundColor: getMarkerColor(status) }}
              />
              <span className="text-sm text-gray-300">{label}</span>
            </div>
            {stats && (
              <div className="flex items-center gap-2 text-xs">
                <span className="text-gray-400 font-medium">{count}</span>
                <span className="text-gray-600">({percentage.toFixed(1)}%)</span>
              </div>
            )}
          </div>
        ))}
      </div>
      {stats && (
        <div className="mt-3 pt-3 border-t border-gray-700 text-xs text-gray-500">
          Click any tower to view details
        </div>
      )}
    </div>
  );
};

export default MapLegend;
