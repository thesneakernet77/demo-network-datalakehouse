/**
 * Aggregates KPI metrics into trend data for charting
 */

import { KPIMetrics, CellTower, Region } from '@/types';

export interface KPITrendPoint {
  timestamp: number;
  value: number;
}

export interface AggregatedKPITrends {
  call_setup_success_rate: KPITrendPoint[];
  avg_throughput: KPITrendPoint[];
  call_drop_rate: KPITrendPoint[];
  handover_success_rate: KPITrendPoint[];
  avg_latency: KPITrendPoint[];
  active_users: KPITrendPoint[];
}

export interface KPICurrentValues {
  call_setup_success_rate: number;
  avg_throughput: number;
  call_drop_rate: number;
  handover_success_rate: number;
  avg_latency: number;
  active_users: number;
}

/**
 * Aggregate KPI metrics into time-series data for charting
 * Groups metrics by time buckets and averages values
 */
export const aggregateKPITrends = (
  metrics: KPIMetrics[],
  bucketSizeMs: number = 5000, // 5 seconds by default (matches KPI generation interval)
  towers?: CellTower[], // Optional: for filtering by region
  regionFilter?: Region | 'all' // Optional: filter by specific region
): { trends: AggregatedKPITrends; current: KPICurrentValues } => {
  // Apply region filter if provided
  let filteredMetrics = metrics;
  if (towers && regionFilter && regionFilter !== 'all') {
    const towerIdsByRegion = new Set(
      towers.filter(t => t.region === regionFilter).map(t => t.tower_id)
    );
    filteredMetrics = metrics.filter(m => towerIdsByRegion.has(m.tower_id));
  }

  if (filteredMetrics.length === 0) {
    const emptyTrends: AggregatedKPITrends = {
      call_setup_success_rate: [],
      avg_throughput: [],
      call_drop_rate: [],
      handover_success_rate: [],
      avg_latency: [],
      active_users: [],
    };
    const emptyCurrent: KPICurrentValues = {
      call_setup_success_rate: 0,
      avg_throughput: 0,
      call_drop_rate: 0,
      handover_success_rate: 0,
      avg_latency: 0,
      active_users: 0,
    };
    return { trends: emptyTrends, current: emptyCurrent };
  }

  // Group metrics by time buckets
  const buckets = new Map<number, KPIMetrics[]>();

  filteredMetrics.forEach((metric) => {
    const bucketTime = Math.floor(metric.timestamp.getTime() / bucketSizeMs) * bucketSizeMs;
    if (!buckets.has(bucketTime)) {
      buckets.set(bucketTime, []);
    }
    buckets.get(bucketTime)!.push(metric);
  });

  // Aggregate each bucket
  const sortedBuckets = Array.from(buckets.entries()).sort((a, b) => a[0] - b[0]);

  const trends: AggregatedKPITrends = {
    call_setup_success_rate: [],
    avg_throughput: [],
    call_drop_rate: [],
    handover_success_rate: [],
    avg_latency: [],
    active_users: [],
  };

  sortedBuckets.forEach(([timestamp, bucketMetrics]) => {
    const count = bucketMetrics.length;

    trends.call_setup_success_rate.push({
      timestamp,
      value: bucketMetrics.reduce((sum, m) => sum + m.call_setup_success_rate, 0) / count,
    });

    trends.avg_throughput.push({
      timestamp,
      value: bucketMetrics.reduce((sum, m) => sum + (m.avg_throughput_dl + m.avg_throughput_ul) / 2, 0) / count,
    });

    trends.call_drop_rate.push({
      timestamp,
      value: bucketMetrics.reduce((sum, m) => sum + m.call_drop_rate, 0) / count,
    });

    trends.handover_success_rate.push({
      timestamp,
      value: bucketMetrics.reduce((sum, m) => sum + m.handover_success_rate, 0) / count,
    });

    trends.avg_latency.push({
      timestamp,
      value: bucketMetrics.reduce((sum, m) => sum + m.avg_latency, 0) / count,
    });

    trends.active_users.push({
      timestamp,
      value: bucketMetrics.reduce((sum, m) => sum + m.active_users, 0),
    });
  });

  // Get current values (most recent bucket)
  const latestMetrics = sortedBuckets[sortedBuckets.length - 1]?.[1] || [];
  const current: KPICurrentValues = {
    call_setup_success_rate: latestMetrics.reduce((sum, m) => sum + m.call_setup_success_rate, 0) / latestMetrics.length,
    avg_throughput: latestMetrics.reduce((sum, m) => sum + (m.avg_throughput_dl + m.avg_throughput_ul) / 2, 0) / latestMetrics.length,
    call_drop_rate: latestMetrics.reduce((sum, m) => sum + m.call_drop_rate, 0) / latestMetrics.length,
    handover_success_rate: latestMetrics.reduce((sum, m) => sum + m.handover_success_rate, 0) / latestMetrics.length,
    avg_latency: latestMetrics.reduce((sum, m) => sum + m.avg_latency, 0) / latestMetrics.length,
    active_users: latestMetrics.reduce((sum, m) => sum + m.active_users, 0),
  };

  return { trends, current };
};
