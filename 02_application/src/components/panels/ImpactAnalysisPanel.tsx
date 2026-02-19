import React, { useState, useCallback } from 'react';
import { Zap, Search, Loader2, AlertTriangle, Shield } from 'lucide-react';
import { getImpactAnalysis } from '../../services/graphService';
import type { ImpactAnalysisResponse } from '../../types/graph';

interface Props {
  initialTowerId?: string;
}

const ImpactAnalysisPanel: React.FC<Props> = ({ initialTowerId }) => {
  const [towerId, setTowerId] = useState(initialTowerId || '');
  const [result, setResult] = useState<ImpactAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const analyze = useCallback(async () => {
    if (!towerId.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await getImpactAnalysis(towerId.trim());
      setResult(data);
    } catch (e: any) {
      setError(e.message || 'Impact analysis failed');
    } finally {
      setLoading(false);
    }
  }, [towerId]);

  const riskColor = (risk: string) => {
    switch (risk) {
      case 'high': return 'text-red-400 bg-red-900/30';
      case 'medium': return 'text-yellow-400 bg-yellow-900/30';
      default: return 'text-green-400 bg-green-900/30';
    }
  };

  const statusColor = (status: string) => {
    switch (status) {
      case 'outage': return 'text-red-400';
      case 'degraded': return 'text-yellow-400';
      default: return 'text-green-400';
    }
  };

  return (
    <div className="bg-gray-800 rounded-lg p-4 space-y-4">
      <div className="flex items-center gap-2">
        <Zap className="w-5 h-5 text-orange-400" />
        <h3 className="text-white font-semibold">Impact Analysis</h3>
      </div>

      {/* Tower ID input */}
      <div className="flex gap-2">
        <input
          type="text"
          value={towerId}
          onChange={(e) => setTowerId(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && analyze()}
          placeholder="Enter Tower ID (e.g., TWR-01-0042)"
          className="flex-1 bg-gray-700 text-white rounded-lg px-4 py-2 text-sm
                     placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-orange-500"
        />
        <button
          onClick={analyze}
          disabled={loading || !towerId.trim()}
          className="bg-orange-600 hover:bg-orange-700 disabled:bg-gray-600 text-white
                     rounded-lg px-4 py-2 flex items-center gap-2 text-sm transition-colors"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
          Analyze
        </button>
      </div>

      {error && (
        <div className="text-red-400 text-sm bg-red-900/20 rounded-lg p-3">{error}</div>
      )}

      {result && !result.error && (
        <div className="space-y-3">
          {/* Summary bar */}
          <div className="grid grid-cols-3 gap-3">
            <div className="bg-gray-700 rounded-lg p-3 text-center">
              <div className="text-2xl font-bold text-white">{result.neighbor_count}</div>
              <div className="text-xs text-gray-400">Affected Neighbors</div>
            </div>
            <div className="bg-gray-700 rounded-lg p-3 text-center">
              <div className="text-2xl font-bold text-white">
                {result.estimated_affected_users.toLocaleString()}
              </div>
              <div className="text-xs text-gray-400">Est. Affected Users</div>
            </div>
            <div className="bg-gray-700 rounded-lg p-3 text-center">
              <div className={`text-lg font-bold px-2 py-1 rounded ${riskColor(result.sla_risk)}`}>
                {result.sla_risk.toUpperCase()}
              </div>
              <div className="text-xs text-gray-400">SLA Risk</div>
            </div>
          </div>

          {/* Affected neighbors */}
          {result.affected_neighbors.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-300 mb-2">Affected Neighbors</h4>
              <div className="space-y-1 max-h-40 overflow-y-auto">
                {result.affected_neighbors.slice(0, 15).map((n) => (
                  <div key={n.tower_id} className="flex items-center justify-between
                                                    bg-gray-700/50 rounded px-3 py-1.5 text-sm">
                    <span className="text-white font-mono">{n.tower_id}</span>
                    <div className="flex items-center gap-3">
                      <span className={statusColor(n.status)}>{n.status}</span>
                      {n.sla_tier && (
                        <span className="text-xs text-gray-400">{n.sla_tier}</span>
                      )}
                      {n.city && (
                        <span className="text-xs text-gray-500">{n.city}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Shared infrastructure */}
          {result.shared_infrastructure.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-300 mb-2 flex items-center gap-1">
                <Shield className="w-4 h-4" /> Shared Infrastructure
              </h4>
              {result.shared_infrastructure.map((s, i) => (
                <div key={i} className="bg-gray-700/50 rounded px-3 py-2 text-sm mb-1">
                  <span className="text-white">{s.dc_name || s.dc_id}</span>
                  {s.affected_towers && s.affected_towers.length > 0 && (
                    <span className="text-gray-400 ml-2">
                      ({s.affected_towers.length} other tower{s.affected_towers.length !== 1 ? 's' : ''})
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Active alerts on neighbors */}
          {result.active_alerts_on_neighbors.length > 0 && (
            <div>
              <h4 className="text-sm font-medium text-gray-300 mb-2 flex items-center gap-1">
                <AlertTriangle className="w-4 h-4 text-yellow-400" /> Active Alerts on Neighbors
              </h4>
              <div className="space-y-1 max-h-32 overflow-y-auto">
                {result.active_alerts_on_neighbors.map((a) => (
                  <div key={a.alert_id} className="flex items-center justify-between
                                                    bg-gray-700/50 rounded px-3 py-1.5 text-sm">
                    <span className="text-gray-300">{a.type}</span>
                    <div className="flex items-center gap-2">
                      <span className={a.severity === 'CRITICAL' ? 'text-red-400' : 'text-yellow-400'}>
                        {a.severity}
                      </span>
                      <span className="text-gray-500 font-mono">{a.affected_tower}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {result?.error && (
        <div className="text-yellow-400 text-sm">{result.error}</div>
      )}
    </div>
  );
};

export default ImpactAnalysisPanel;
