import React, { useState, useCallback } from 'react';
import { GitBranch, Search, Loader2, AlertTriangle, Server } from 'lucide-react';
import { getCascadeFailure } from '../../services/graphService';
import type { CascadeFailureResponse } from '../../types/graph';

interface Props {
  initialTowerId?: string;
}

const CascadeFailurePanel: React.FC<Props> = ({ initialTowerId }) => {
  const [towerId, setTowerId] = useState(initialTowerId || '');
  const [result, setResult] = useState<CascadeFailureResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const analyze = useCallback(async () => {
    if (!towerId.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await getCascadeFailure(towerId.trim());
      setResult(data);
    } catch (e: any) {
      setError(e.message || 'Cascade failure analysis failed');
    } finally {
      setLoading(false);
    }
  }, [towerId]);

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
        <GitBranch className="w-5 h-5 text-red-400" />
        <h3 className="text-white font-semibold">Cascade Failure Trace</h3>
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
                     placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-red-500"
        />
        <button
          onClick={analyze}
          disabled={loading || !towerId.trim()}
          className="bg-red-600 hover:bg-red-700 disabled:bg-gray-600 text-white
                     rounded-lg px-4 py-2 flex items-center gap-2 text-sm transition-colors"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
          Trace
        </button>
      </div>

      {error && (
        <div className="text-red-400 text-sm bg-red-900/20 rounded-lg p-3">{error}</div>
      )}

      {result && !result.error && (
        <div className="space-y-3">
          {/* Summary */}
          <div className="grid grid-cols-2 gap-3">
            <div className="bg-gray-700 rounded-lg p-3 text-center">
              <div className="text-2xl font-bold text-white">{result.cascade_paths.length}</div>
              <div className="text-xs text-gray-400">Cascade Paths</div>
            </div>
            <div className="bg-gray-700 rounded-lg p-3 text-center">
              <div className={`text-2xl font-bold ${result.total_at_risk > 5 ? 'text-red-400' : result.total_at_risk > 0 ? 'text-yellow-400' : 'text-green-400'}`}>
                {result.total_at_risk}
              </div>
              <div className="text-xs text-gray-400">Towers at Risk</div>
            </div>
          </div>

          {/* Cascade paths */}
          {result.cascade_paths.length > 0 ? (
            <div className="space-y-2">
              <h4 className="text-sm font-medium text-gray-300">Cascade Paths</h4>
              {result.cascade_paths.map((path, i) => (
                <div key={i} className="bg-gray-700/50 rounded-lg p-3 space-y-2">
                  {/* Source tower */}
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-red-400" />
                    <span className="text-white font-mono text-sm">{path.source_tower}</span>
                    <span className={`text-xs ${statusColor(path.source_status)}`}>
                      {path.source_status}
                    </span>
                  </div>

                  {/* Core element */}
                  {path.core_element && (
                    <div className="flex items-center gap-2 ml-6">
                      <Server className="w-3 h-3 text-blue-400" />
                      <span className="text-xs text-blue-300">
                        via {path.core_element.type.join(', ')}
                      </span>
                    </div>
                  )}

                  {/* Dependent towers */}
                  {path.dependent_towers.length > 0 && (
                    <div className="ml-6 space-y-1">
                      <span className="text-xs text-gray-400">
                        {path.dependent_towers.length} dependent tower{path.dependent_towers.length !== 1 ? 's' : ''}:
                      </span>
                      <div className="space-y-1 max-h-32 overflow-y-auto">
                        {path.dependent_towers.map((dt) => (
                          <div key={dt.tower_id} className="flex items-center justify-between
                                                            bg-gray-800/50 rounded px-2 py-1 text-xs">
                            <span className="text-white font-mono">{dt.tower_id}</span>
                            <div className="flex items-center gap-2">
                              <span className={statusColor(dt.status)}>{dt.status}</span>
                              <span className="text-gray-500">{dt.city}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="text-sm text-gray-400 text-center py-4">
              No cascade failure paths detected for this tower.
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

export default CascadeFailurePanel;
