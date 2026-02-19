/**
 * Analytics service for identifying common issues from real network data
 */

import { Alert, SelfHealingAction, CellTower, AlertType, IssueCategory } from '@/types';

export interface CommonIssueData {
  category: IssueCategory;
  description: string;
  occurrences: number;
  affectedTowers: number;
  trend: 'increasing' | 'stable' | 'decreasing';
  commonFactors: string[];
  affectedCities: string[];
}

/**
 * Analyzes alerts and actions to identify common issues with geographic patterns
 */
export const analyzeCommonIssues = (
  alerts: Alert[],
  _actions: SelfHealingAction[], // Reserved for future action pattern analysis
  towers: CellTower[]
): CommonIssueData[] => {
  // Create tower lookup for fast access
  const towerMap = new Map(towers.map(t => [t.tower_id, t]));

  // Group alerts by type
  const alertsByType = new Map<AlertType, Alert[]>();
  alerts.forEach(alert => {
    const existing = alertsByType.get(alert.alert_type) || [];
    alertsByType.set(alert.alert_type, [...existing, alert]);
  });

  const issues: CommonIssueData[] = [];

  // Analyze each alert type
  alertsByType.forEach((typeAlerts, alertType) => {
    if (typeAlerts.length < 3) return; // Skip if too few occurrences

    // Get affected towers and cities
    const affectedTowerIds = new Set(typeAlerts.map(a => a.tower_id));
    const affectedCities = new Set<string>();
    const cityOccurrences = new Map<string, number>();

    affectedTowerIds.forEach(towerId => {
      const tower = towerMap.get(towerId);
      if (tower?.city) {
        affectedCities.add(tower.city);
        cityOccurrences.set(tower.city, (cityOccurrences.get(tower.city) || 0) + 1);
      }
    });

    // Get top 3 affected cities
    const topCities = Array.from(cityOccurrences.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3)
      .map(([city]) => city);

    // Determine trend (simple: check if recent alerts are increasing)
    const recentThreshold = new Date(Date.now() - 30 * 60 * 1000); // Last 30 minutes
    const recentCount = typeAlerts.filter(a => a.timestamp >= recentThreshold).length;
    const trend = recentCount > typeAlerts.length * 0.4 ? 'increasing' : 'stable';

    // Map alert type to issue
    const issue = createIssueFromAlertType(
      alertType,
      typeAlerts.length,
      affectedTowerIds.size,
      trend,
      topCities
    );

    if (issue) {
      issues.push(issue);
    }
  });

  // Sort by occurrences (most common first)
  return issues.sort((a, b) => b.occurrences - a.occurrences).slice(0, 5);
};

/**
 * Maps alert type to a common issue with appropriate category and factors
 */
const createIssueFromAlertType = (
  alertType: AlertType,
  occurrences: number,
  affectedTowers: number,
  trend: 'increasing' | 'stable' | 'decreasing',
  affectedCities: string[]
): CommonIssueData | null => {
  const cityList = affectedCities.length > 0
    ? affectedCities.join(', ')
    : 'Multiple locations';

  switch (alertType) {
    case AlertType.CELL_OUTAGE:
      return {
        category: IssueCategory.EQUIPMENT,
        description: 'Cell tower outages',
        occurrences,
        affectedTowers,
        trend,
        commonFactors: ['Equipment failure', 'Power supply issues'],
        affectedCities: [cityList]
      };

    case AlertType.DEGRADED_SERVICE:
      return {
        category: IssueCategory.CONFIGURATION,
        description: 'Service degradation',
        occurrences,
        affectedTowers,
        trend,
        commonFactors: ['Configuration drift', 'Suboptimal parameters'],
        affectedCities: [cityList]
      };

    case AlertType.HIGH_CALL_DROP:
      return {
        category: IssueCategory.CONFIGURATION,
        description: 'High call drop rate',
        occurrences,
        affectedTowers,
        trend,
        commonFactors: ['Poor coverage overlap', 'Interference issues'],
        affectedCities: [cityList]
      };

    case AlertType.CONGESTION:
      return {
        category: IssueCategory.CAPACITY,
        description: 'Network congestion',
        occurrences,
        affectedTowers,
        trend,
        commonFactors: ['Peak hour traffic', 'Insufficient capacity'],
        affectedCities: [cityList]
      };

    case AlertType.EQUIPMENT_FAILURE:
      return {
        category: IssueCategory.EQUIPMENT,
        description: 'Equipment hardware failures',
        occurrences,
        affectedTowers,
        trend,
        commonFactors: ['Component aging', 'Environmental stress'],
        affectedCities: [cityList]
      };

    case AlertType.HANDOVER_ISSUES:
      return {
        category: IssueCategory.CONFIGURATION,
        description: 'Handover failures',
        occurrences,
        affectedTowers,
        trend,
        commonFactors: ['Neighbor cell misconfiguration', 'Coverage gaps'],
        affectedCities: [cityList]
      };

    default:
      return null;
  }
};
