import React, { useState, useEffect, useCallback } from 'react';
import { Database, RefreshCw, Loader2, CheckCircle, XCircle } from 'lucide-react';
import { getGraphStats, getGraphHealth, triggerGraphSync } from '../../services/graphService';
import type { GraphStats, GraphHealth } from '../../types/graph';

const GraphStatsBar: React.FC = () => {
  const [stats, setStats] = useState<GraphStats | null>(null);
  const [health, setHealth] = useState<GraphHealth | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [h, s] = await Promise.all([getGraphHealth(), getGraphStats()]);
      setHealth(h);
      setStats(s);
    } catch {
      setHealth({ status: 'unavailable', connected: false });
    }
  }, []);

  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, 30000);
    return () => clearInterval(interval);
  }, [refresh]);

  const handleSync = useCallback(async () => {
    setSyncing(true);
    setSyncMessage(null);
    try {
      const result = await triggerGraphSync();
      setSyncMessage(`Sync complete: ${JSON.stringify(result.statistics || result).substring(0, 100)}`);
      await refresh();
    } catch (e: any) {
      setSyncMessage(`Sync failed: ${e.message}`);
    } finally {
      setSyncing(false);
      setTimeout(() => setSyncMessage(null), 8000);
    }
  }, [refresh]);

  const nodeEntries = stats?.node_counts ? Object.entries(stats.node_counts) : [];
  const relEntries = stats?.relationship_counts ? Object.entries(stats.relationship_counts) : [];

  return (
    <div className="bg-gray-800 rounded-lg p-4 space-y-3">
      {/* Header row */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Database className="w-5 h-5 text-cyan-400" />
          <h3 className="text-white font-semibold">Knowledge Graph</h3>
          {health && (
            <span className={`flex items-center gap-1 text-xs px-2 py-0.5 rounded ${
              health.connected ? 'bg-green-900 text-green-300' : 'bg-red-900 text-red-300'
            }`}>
              {health.connected
                ? <><CheckCircle className="w-3 h-3" /> Connected</>
                : <><XCircle className="w-3 h-3" /> Disconnected</>
              }
            </span>
          )}
        </div>
        <button
          onClick={handleSync}
          disabled={syncing}
          className="flex items-center gap-1.5 text-xs bg-cyan-700 hover:bg-cyan-600 disabled:bg-gray-600
                     text-white rounded px-3 py-1.5 transition-colors"
          title="Synchronize PostgreSQL data to Neo4j knowledge graph"
        >
          {syncing
            ? <><Loader2 className="w-3 h-3 animate-spin" /> Syncing...</>
            : <><RefreshCw className="w-3 h-3" /> Sync Graph</>
          }
        </button>
      </div>

      {/* Sync message */}
      {syncMessage && (
        <div className={`text-xs rounded px-3 py-1.5 ${
          syncMessage.includes('failed') ? 'bg-red-900/30 text-red-300' : 'bg-green-900/30 text-green-300'
        }`}>
          {syncMessage}
        </div>
      )}

      {/* Stats grid */}
      {stats && !stats.error && (
        <div className="grid grid-cols-2 gap-3">
          {/* Nodes */}
          <div className="space-y-1">
            <div className="text-xs text-gray-400 font-medium mb-1">
              Nodes ({stats.total_nodes?.toLocaleString() || 0})
            </div>
            <div className="flex flex-wrap gap-1.5">
              {nodeEntries.map(([label, count]) => (
                <span key={label} className="text-xs bg-gray-700 text-gray-300 rounded px-2 py-0.5">
                  {label}: <span className="text-white font-medium">{count.toLocaleString()}</span>
                </span>
              ))}
            </div>
          </div>

          {/* Relationships */}
          <div className="space-y-1">
            <div className="text-xs text-gray-400 font-medium mb-1">
              Relationships ({stats.total_relationships?.toLocaleString() || 0})
            </div>
            <div className="flex flex-wrap gap-1.5">
              {relEntries.map(([type, count]) => (
                <span key={type} className="text-xs bg-gray-700 text-gray-300 rounded px-2 py-0.5">
                  {type}: <span className="text-white font-medium">{count.toLocaleString()}</span>
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      {stats?.error && (
        <div className="text-xs text-yellow-400">{stats.error}</div>
      )}
    </div>
  );
};

export default GraphStatsBar;
