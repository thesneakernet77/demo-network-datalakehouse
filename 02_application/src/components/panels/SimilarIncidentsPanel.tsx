import React, { useState, useEffect } from 'react';
import { History, Loader2, CheckCircle } from 'lucide-react';
import { getSimilarIncidents } from '../../services/graphService';
import type { SimilarIncident } from '../../types/graph';

interface Props {
  alertId: string;
  onClose?: () => void;
}

const SimilarIncidentsPanel: React.FC<Props> = ({ alertId, onClose }) => {
  const [incidents, setIncidents] = useState<SimilarIncident[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const fetchData = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await getSimilarIncidents(alertId, 5);
        if (!cancelled) setIncidents(data);
      } catch (e: any) {
        if (!cancelled) setError(e.message || 'Failed to load similar incidents');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    fetchData();
    return () => { cancelled = true; };
  }, [alertId]);

  return (
    <div className="bg-gray-800 rounded-lg p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <History className="w-5 h-5 text-blue-400" />
          <h3 className="text-white font-semibold text-sm">Similar Past Incidents</h3>
        </div>
        {onClose && (
          <button onClick={onClose} className="text-gray-400 hover:text-white text-sm">
            Close
          </button>
        )}
      </div>

      {loading && (
        <div className="flex items-center justify-center py-4">
          <Loader2 className="w-5 h-5 text-blue-400 animate-spin" />
          <span className="text-gray-400 text-sm ml-2">Finding similar incidents...</span>
        </div>
      )}

      {error && (
        <div className="text-red-400 text-sm bg-red-900/20 rounded p-2">{error}</div>
      )}

      {!loading && incidents.length === 0 && !error && (
        <p className="text-gray-500 text-sm text-center py-3">No similar incidents found</p>
      )}

      {incidents.map((inc, idx) => (
        <div key={inc.alert_id || idx} className="bg-gray-700/50 rounded-lg p-3 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-white text-sm font-medium">
              {inc.type || 'Unknown'}
            </span>
            <span className={`text-xs px-2 py-0.5 rounded ${
              inc.severity === 'CRITICAL' ? 'bg-red-900 text-red-300' :
              inc.severity === 'WARNING' ? 'bg-yellow-900 text-yellow-300' :
              'bg-blue-900 text-blue-300'
            }`}>
              {inc.severity}
            </span>
          </div>

          {inc.title && (
            <p className="text-gray-300 text-xs">{inc.title}</p>
          )}

          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-400">
            {inc.tower_id && (
              <span>Tower: <span className="text-gray-300 font-mono">{inc.tower_id}</span></span>
            )}
            {inc.resolution_action && (
              <span className="flex items-center gap-1">
                <CheckCircle className="w-3 h-3 text-green-400" />
                Resolved: <span className="text-gray-300">{inc.resolution_action}</span>
              </span>
            )}
            {inc.effectiveness != null && (
              <span>
                Effectiveness: <span className={
                  inc.effectiveness > 0.7 ? 'text-green-400' :
                  inc.effectiveness > 0.4 ? 'text-yellow-400' :
                  'text-red-400'
                }>{(inc.effectiveness * 100).toFixed(0)}%</span>
              </span>
            )}
          </div>

          {inc.root_cause && (
            <div className="text-xs text-gray-400 border-t border-gray-600 pt-1 mt-1">
              Root cause: <span className="text-gray-300">{inc.root_cause}</span>
            </div>
          )}
        </div>
      ))}
    </div>
  );
};

export default SimilarIncidentsPanel;
