import { memo, useMemo } from 'react';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';
import { LineChart, Line, ResponsiveContainer, YAxis, XAxis } from 'recharts';
import { AggregatedKPITrends, KPICurrentValues } from '@/services/kpiAggregator';

interface KPITrendsPanelProps {
  trends: AggregatedKPITrends;
  current: KPICurrentValues;
}

const KPITrendsPanel = memo(({ trends, current }: KPITrendsPanelProps) => {
  const metrics = useMemo(() => {
    // Calculate trends by comparing first and last values
    const getTrend = (data: { timestamp: number; value: number }[]): 'up' | 'down' | 'stable' => {
      if (data.length < 2) return 'stable';
      const first = data[0].value;
      const last = data[data.length - 1].value;
      const change = ((last - first) / first) * 100;
      if (change > 2) return 'up';
      if (change < -2) return 'down';
      return 'stable';
    };

    return [
      {
        label: 'Call Setup Success',
        value: `${current.call_setup_success_rate.toFixed(1)}%`,
        trend: getTrend(trends.call_setup_success_rate),
        color: current.call_setup_success_rate >= 95 ? 'text-green-500' : current.call_setup_success_rate >= 90 ? 'text-yellow-500' : 'text-red-500',
        chartData: trends.call_setup_success_rate,
        chartColor: current.call_setup_success_rate >= 95 ? '#10b981' : current.call_setup_success_rate >= 90 ? '#eab308' : '#ef4444',
        domain: [85, 100] as [number, number],
      },
      {
        label: 'Avg Throughput',
        value: `${current.avg_throughput.toFixed(0)} Mbps`,
        trend: getTrend(trends.avg_throughput),
        color: 'text-blue-500',
        chartData: trends.avg_throughput,
        chartColor: '#3b82f6',
        domain: [0, 'auto'] as [number, string],
      },
      {
        label: 'Call Drop Rate',
        value: `${current.call_drop_rate.toFixed(2)}%`,
        trend: getTrend(trends.call_drop_rate),
        color: current.call_drop_rate <= 2 ? 'text-green-500' : current.call_drop_rate <= 4 ? 'text-yellow-500' : 'text-red-500',
        chartData: trends.call_drop_rate,
        chartColor: current.call_drop_rate <= 2 ? '#10b981' : current.call_drop_rate <= 4 ? '#eab308' : '#ef4444',
        domain: [0, 10] as [number, number],
        invertTrend: true, // Lower is better
      },
      {
        label: 'Handover Success',
        value: `${current.handover_success_rate.toFixed(1)}%`,
        trend: getTrend(trends.handover_success_rate),
        color: current.handover_success_rate >= 92 ? 'text-green-500' : current.handover_success_rate >= 88 ? 'text-yellow-500' : 'text-red-500',
        chartData: trends.handover_success_rate,
        chartColor: current.handover_success_rate >= 92 ? '#10b981' : current.handover_success_rate >= 88 ? '#eab308' : '#ef4444',
        domain: [80, 100] as [number, number],
      },
    ];
  }, [trends, current]);

  const getTrendIcon = (trend: 'up' | 'down' | 'stable', invertTrend?: boolean) => {
    if (trend === 'stable') return Minus;

    // For metrics where lower is better (like call drop rate), invert the icon
    if (invertTrend) {
      return trend === 'down' ? TrendingUp : TrendingDown;
    }
    return trend === 'up' ? TrendingUp : TrendingDown;
  };

  return (
    <div className="bg-gray-800 rounded-lg shadow-lg border border-gray-700 p-6 h-full">
      <h2 className="text-lg font-semibold text-white mb-4">Real-Time KPI Trends</h2>
      <div className="space-y-4">
        {metrics.map((metric, index) => {
          const TrendIcon = getTrendIcon(metric.trend, metric.invertTrend);
          return (
            <div key={index} className="border-b border-gray-700 pb-3 last:border-0">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-gray-400">{metric.label}</span>
                <TrendIcon className={`w-4 h-4 ${metric.color}`} />
              </div>
              <div className={`text-2xl font-bold ${metric.color}`}>{metric.value}</div>
              <div className="h-16 mt-2">
                {metric.chartData.length >= 2 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={metric.chartData} margin={{ top: 5, right: 5, bottom: 5, left: 5 }}>
                      <XAxis dataKey="timestamp" hide />
                      <YAxis domain={metric.domain} hide />
                      <Line
                        type="monotone"
                        dataKey="value"
                        stroke={metric.chartColor}
                        strokeWidth={2.5}
                        dot={metric.chartData.length < 10 ? { fill: metric.chartColor, r: 3 } : false}
                        isAnimationActive={false}
                        connectNulls={true}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full bg-gray-900 rounded flex items-center justify-center text-xs text-gray-500">
                    Collecting data... ({metric.chartData.length} points)
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
});

KPITrendsPanel.displayName = 'KPITrendsPanel';

export default KPITrendsPanel;
