import { memo, useState, useEffect, useMemo } from 'react';
import {
  Server, Database, Network, Wifi, Activity, Building2,
  Globe, Phone, MessageSquare, ArrowUpDown, RefreshCw,
  CheckCircle2, AlertTriangle, XCircle, Wrench, ChevronDown, ChevronUp
} from 'lucide-react';
import { ResponsiveContainer, YAxis, XAxis, Tooltip, BarChart, Bar } from 'recharts';
import { apiClient } from '@/services/apiClient';

// Types for core network elements
interface DataCenter {
  dc_id: string;
  region: string;
  provider: string;
  name: string;
  location: string;
  city: string;
  country: string;
  latitude: number;
  longitude: number;
  tier: string;
  status: string;
  total_rack_units: number;
  used_rack_units: number;
  power_capacity_mw: number;
  current_power_mw: number;
  cooling_capacity_mw: number;
  pue: number;
  hosted_elements: {
    mscs: number;
    sgws: number;
    pgws: number;
    mmes: number;
    hlrs: number;
    smscs: number;
  };
  network_uplinks_gbps: number;
  current_network_utilization_percent: number;
  connected_regions: string[];
  total_servers: number;
  active_servers: number;
  avg_cpu_utilization: number;
  avg_memory_utilization: number;
  avg_storage_utilization: number;
  avg_temperature_celsius: number;
  avg_humidity_percent: number;
  ups_status: string;
  generator_status: string;
  commissioned_date: string;
  last_maintenance: string;
}

interface MSC {
  msc_id: string;
  region: string;
  provider: string;
  name: string;
  location: string;
  status: string;
  max_call_capacity: number;
  active_calls: number;
  call_utilization_percent: number;
  max_subscribers: number;
  registered_subscribers: number;
  call_setup_success_rate: number;
  call_completion_rate: number;
  avg_call_duration_seconds: number;
  handover_success_rate: number;
  failed_calls_24h: number;
  cpu_utilization: number;
  memory_utilization: number;
  disk_utilization: number;
  last_restart: string;
  last_health_check: string;
}

interface SGW {
  sgw_id: string;
  region: string;
  provider: string;
  name: string;
  location: string;
  status: string;
  max_bearers: number;
  active_bearers: number;
  bearer_utilization_percent: number;
  max_throughput_gbps: number;
  current_throughput_gbps: number;
  gtp_tunnel_setup_success_rate: number;
  avg_latency_ms: number;
  packet_loss_rate: number;
  failed_bearer_setups_24h: number;
  cpu_utilization: number;
  memory_utilization: number;
  network_utilization_percent: number;
  last_restart: string;
  last_health_check: string;
}

interface PGW {
  pgw_id: string;
  region: string;
  provider: string;
  name: string;
  location: string;
  status: string;
  max_sessions: number;
  active_sessions: number;
  session_utilization_percent: number;
  max_throughput_gbps: number;
  current_throughput_gbps: number;
  session_setup_success_rate: number;
  avg_latency_ms: number;
  packet_loss_rate: number;
  failed_sessions_24h: number;
  total_ip_pool: number;
  assigned_ips: number;
  ip_utilization_percent: number;
  cpu_utilization: number;
  memory_utilization: number;
  network_utilization_percent: number;
  last_restart: string;
  last_health_check: string;
}

interface MME {
  mme_id: string;
  region: string;
  provider: string;
  name: string;
  location: string;
  status: string;
  max_ue_capacity: number;
  connected_ues: number;
  ue_utilization_percent: number;
  max_enbs: number;
  connected_enbs_count: number;
  attach_success_rate: number;
  handover_success_rate: number;
  paging_success_rate: number;
  avg_attach_latency_ms: number;
  failed_attaches_24h: number;
  cpu_utilization: number;
  memory_utilization: number;
  signaling_load_percent: number;
  last_restart: string;
  last_health_check: string;
}

interface HLR {
  hlr_id: string;
  region: string;
  provider: string;
  name: string;
  location: string;
  status: string;
  max_subscribers: number;
  active_subscribers: number;
  subscriber_utilization: number;
  query_rate_per_second: number;
  avg_response_time_ms: number;
  failed_queries_24h: number;
  location_update_rate: number;
  replication_status: string;
  replica_lag_ms: number;
  cpu_utilization: number;
  memory_utilization: number;
  disk_utilization: number;
  last_backup: string;
  last_sync: string;
  last_health_check: string;
}

interface SMSC {
  smsc_id: string;
  region: string;
  provider: string;
  name: string;
  location: string;
  status: string;
  max_tps: number;
  current_tps: number;
  tps_utilization_percent: number;
  queue_depth: number;
  max_queue_depth: number;
  delivery_success_rate: number;
  avg_delivery_time_ms: number;
  pending_messages: number;
  failed_messages_24h: number;
  cpu_utilization: number;
  memory_utilization: number;
  storage_utilization: number;
  last_restart: string;
  last_health_check: string;
}

interface CoreNetworkSummary {
  total_data_centers: number;
  total_mscs: number;
  total_sgws: number;
  total_pgws: number;
  total_mmes: number;
  total_hlrs: number;
  total_smscs: number;
  health_summary: {
    operational: number;
    degraded: number;
    maintenance: number;
    failed: number;
  };
  by_region: {
    [key: string]: {
      data_centers: number;
      mscs: number;
      sgws: number;
      pgws: number;
      mmes: number;
      hlrs: number;
      smscs: number;
      providers: string[];
    };
  };
}

interface CoreNetworkViewProps {
  selectedRegion?: string | null;
  selectedProvider?: string | null;
}

const GEOGRAPHIC_REGIONS = [
  'USA', 'CANADA', 'IRELAND', 'UK', 'EUROPE',
  'AFRICA', 'MIDDLE_EAST', 'APAC', 'AUSTRALIA_NZ'
];

const StatusBadge = ({ status }: { status: string }) => {
  const colors: Record<string, string> = {
    operational: 'bg-green-900/50 text-green-400',
    degraded: 'bg-yellow-900/50 text-yellow-400',
    maintenance: 'bg-blue-900/50 text-blue-400',
    failed: 'bg-red-900/50 text-red-400',
  };

  const icons: Record<string, React.ReactNode> = {
    operational: <CheckCircle2 className="w-3 h-3" />,
    degraded: <AlertTriangle className="w-3 h-3" />,
    maintenance: <Wrench className="w-3 h-3" />,
    failed: <XCircle className="w-3 h-3" />,
  };

  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 text-xs rounded-full ${colors[status] || 'bg-gray-700 text-gray-300'}`}>
      {icons[status]}
      {status}
    </span>
  );
};

const CoreNetworkView = memo(({ selectedRegion, selectedProvider }: CoreNetworkViewProps) => {
  const [loading, setLoading] = useState(true);
  const [summary, setSummary] = useState<CoreNetworkSummary | null>(null);
  const [dataCenters, setDataCenters] = useState<DataCenter[]>([]);
  const [mscs, setMscs] = useState<MSC[]>([]);
  const [sgws, setSgws] = useState<SGW[]>([]);
  const [pgws, setPgws] = useState<PGW[]>([]);
  const [mmes, setMmes] = useState<MME[]>([]);
  const [hlrs, setHlrs] = useState<HLR[]>([]);
  const [smscs, setSmscs] = useState<SMSC[]>([]);
  const [filterRegion, setFilterRegion] = useState<string>(selectedRegion || '');
  const [filterProvider, setFilterProvider] = useState<string>(selectedProvider || '');
  const [expandedSection, setExpandedSection] = useState<string | null>('data_centers');
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());

  // Fetch all core network data
  const fetchData = async () => {
    try {
      setLoading(true);
      const params: Record<string, string> = {};
      if (filterRegion) params.region = filterRegion;
      if (filterProvider) params.provider = filterProvider;

      const queryString = Object.keys(params).length
        ? '?' + new URLSearchParams(params).toString()
        : '';

      const [summaryRes, dcRes, mscRes, sgwRes, pgwRes, mmeRes, hlrRes, smscRes] = await Promise.all([
        apiClient.get<CoreNetworkSummary>(`/core-network/summary${queryString}`),
        apiClient.get<{ total: number; data_centers: DataCenter[] }>(`/core-network/data-centers${queryString}`),
        apiClient.get<{ total: number; mscs: MSC[] }>(`/core-network/mscs${queryString}`),
        apiClient.get<{ total: number; sgws: SGW[] }>(`/core-network/sgws${queryString}`),
        apiClient.get<{ total: number; pgws: PGW[] }>(`/core-network/pgws${queryString}`),
        apiClient.get<{ total: number; mmes: MME[] }>(`/core-network/mmes${queryString}`),
        apiClient.get<{ total: number; hlrs: HLR[] }>(`/core-network/hlrs${queryString}`),
        apiClient.get<{ total: number; smscs: SMSC[] }>(`/core-network/smscs${queryString}`),
      ]);

      setSummary(summaryRes);
      setDataCenters(dcRes.data_centers);
      setMscs(mscRes.mscs);
      setSgws(sgwRes.sgws);
      setPgws(pgwRes.pgws);
      setMmes(mmeRes.mmes);
      setHlrs(hlrRes.hlrs);
      setSmscs(smscRes.smscs);
      setLastRefresh(new Date());
    } catch (error) {
      console.error('Failed to fetch core network data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, [filterRegion, filterProvider]);

  // Get available providers for selected region
  const availableProviders = useMemo(() => {
    if (!summary || !filterRegion) return [];
    return summary.by_region[filterRegion]?.providers || [];
  }, [summary, filterRegion]);

  // Calculate element type distribution for bar chart
  const elementDistribution = useMemo(() => {
    if (!summary) return [];
    return [
      { name: 'DCs', count: summary.total_data_centers, color: '#8b5cf6' },
      { name: 'MSCs', count: summary.total_mscs, color: '#06b6d4' },
      { name: 'S-GWs', count: summary.total_sgws, color: '#10b981' },
      { name: 'P-GWs', count: summary.total_pgws, color: '#f59e0b' },
      { name: 'MMEs', count: summary.total_mmes, color: '#ec4899' },
      { name: 'HLRs', count: summary.total_hlrs, color: '#6366f1' },
      { name: 'SMSCs', count: summary.total_smscs, color: '#14b8a6' },
    ];
  }, [summary]);

  const toggleSection = (section: string) => {
    setExpandedSection(expandedSection === section ? null : section);
  };

  if (loading && !summary) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500 mx-auto mb-4"></div>
          <p className="text-gray-400">Loading Core Network Data...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header with Filters */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Server className="w-6 h-6 text-purple-400" />
          <h2 className="text-xl font-bold text-white">Core Network Elements (CHQ)</h2>
        </div>

        <div className="flex items-center gap-4">
          {/* Region Filter */}
          <div className="flex items-center gap-2">
            <Globe className="w-4 h-4 text-gray-400" />
            <select
              value={filterRegion}
              onChange={(e) => {
                setFilterRegion(e.target.value);
                setFilterProvider(''); // Reset provider when region changes
              }}
              className="bg-gray-700 text-gray-200 text-sm rounded px-3 py-1.5 border border-gray-600 focus:outline-none focus:border-blue-500"
            >
              <option value="">All Regions</option>
              {GEOGRAPHIC_REGIONS.map(region => (
                <option key={region} value={region}>{region.replace('_', ' ')}</option>
              ))}
            </select>
          </div>

          {/* Provider Filter */}
          <div className="flex items-center gap-2">
            <Building2 className="w-4 h-4 text-gray-400" />
            <select
              value={filterProvider}
              onChange={(e) => setFilterProvider(e.target.value)}
              className="bg-gray-700 text-gray-200 text-sm rounded px-3 py-1.5 border border-gray-600 focus:outline-none focus:border-blue-500"
              disabled={!filterRegion}
            >
              <option value="">All Providers</option>
              {availableProviders.map(provider => (
                <option key={provider} value={provider}>{provider}</option>
              ))}
            </select>
          </div>

          {/* Refresh Button */}
          <button
            onClick={fetchData}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-gray-700 text-gray-200 text-sm rounded hover:bg-gray-600 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <span className="text-xs text-gray-500">
            Last: {lastRefresh.toLocaleTimeString()}
          </span>
        </div>
      </div>

      {/* Summary Cards */}
      {summary && (
        <div className="grid grid-cols-4 gap-4">
          {/* Total Elements Card */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-medium text-gray-400">Total Elements</h3>
              <Network className="w-5 h-5 text-purple-400" />
            </div>
            <p className="text-3xl font-bold text-white">
              {summary.total_data_centers + summary.total_mscs + summary.total_sgws +
               summary.total_pgws + summary.total_mmes + summary.total_hlrs + summary.total_smscs}
            </p>
            <div className="mt-2 text-xs text-gray-500">
              Across {Object.keys(summary.by_region).length} regions
            </div>
          </div>

          {/* Health Summary Card */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-medium text-gray-400">Health Status</h3>
              <Activity className="w-5 h-5 text-green-400" />
            </div>
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-xs text-green-400">Operational</span>
                <span className="text-sm font-medium text-green-400">{summary.health_summary.operational}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-yellow-400">Degraded</span>
                <span className="text-sm font-medium text-yellow-400">{summary.health_summary.degraded}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-blue-400">Maintenance</span>
                <span className="text-sm font-medium text-blue-400">{summary.health_summary.maintenance}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-red-400">Failed</span>
                <span className="text-sm font-medium text-red-400">{summary.health_summary.failed}</span>
              </div>
            </div>
          </div>

          {/* Element Distribution Chart */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-medium text-gray-400">Element Distribution</h3>
            </div>
            <div className="h-24">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={elementDistribution} layout="vertical" margin={{ left: 0, right: 5, top: 0, bottom: 0 }}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="name" width={45} tick={{ fontSize: 10, fill: '#9ca3af' }} />
                  <Tooltip
                    content={({ active, payload }) => {
                      if (active && payload && payload.length) {
                        return (
                          <div className="bg-gray-900 border border-gray-700 px-2 py-1 rounded text-xs">
                            <span className="text-white">{payload[0].payload.name}: {payload[0].value}</span>
                          </div>
                        );
                      }
                      return null;
                    }}
                  />
                  <Bar dataKey="count" fill="#8b5cf6" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Data Centers Overview */}
          <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-medium text-gray-400">Data Centers</h3>
              <Database className="w-5 h-5 text-cyan-400" />
            </div>
            <p className="text-3xl font-bold text-white">{summary.total_data_centers}</p>
            <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
              <div>
                <span className="text-gray-500">MSCs: </span>
                <span className="text-cyan-400">{summary.total_mscs}</span>
              </div>
              <div>
                <span className="text-gray-500">MMEs: </span>
                <span className="text-pink-400">{summary.total_mmes}</span>
              </div>
              <div>
                <span className="text-gray-500">S-GWs: </span>
                <span className="text-green-400">{summary.total_sgws}</span>
              </div>
              <div>
                <span className="text-gray-500">P-GWs: </span>
                <span className="text-amber-400">{summary.total_pgws}</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Collapsible Sections */}
      <div className="space-y-4">
        {/* Data Centers Section */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <button
            onClick={() => toggleSection('data_centers')}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-700/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Database className="w-5 h-5 text-purple-400" />
              <span className="font-medium text-white">Data Centers / CHQ</span>
              <span className="text-sm text-gray-400">({dataCenters.length})</span>
            </div>
            {expandedSection === 'data_centers' ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
          </button>

          {expandedSection === 'data_centers' && (
            <div className="px-4 pb-4">
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {dataCenters.slice(0, 10).map(dc => (
                  <div key={dc.dc_id} className="bg-gray-900/50 rounded-lg p-4 border border-gray-700">
                    <div className="flex items-center justify-between mb-3">
                      <div>
                        <h4 className="font-medium text-white">{dc.name}</h4>
                        <p className="text-xs text-gray-500">{dc.dc_id} • {dc.location}</p>
                      </div>
                      <StatusBadge status={dc.status} />
                    </div>
                    <div className="grid grid-cols-4 gap-4 text-xs">
                      <div>
                        <p className="text-gray-500">Tier</p>
                        <p className="text-gray-200">{dc.tier}</p>
                      </div>
                      <div>
                        <p className="text-gray-500">Servers</p>
                        <p className="text-gray-200">{dc.active_servers}/{dc.total_servers}</p>
                      </div>
                      <div>
                        <p className="text-gray-500">CPU</p>
                        <p className={dc.avg_cpu_utilization > 80 ? 'text-yellow-400' : 'text-gray-200'}>{dc.avg_cpu_utilization}%</p>
                      </div>
                      <div>
                        <p className="text-gray-500">Network</p>
                        <p className="text-gray-200">{dc.current_network_utilization_percent}%</p>
                      </div>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-1">
                      {Object.entries(dc.hosted_elements).map(([type, count]) => (
                        <span key={type} className="px-2 py-0.5 text-xs bg-gray-700 rounded text-gray-300">
                          {type.toUpperCase()}: {count}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
              {dataCenters.length > 10 && (
                <p className="text-center text-gray-500 text-sm mt-4">
                  Showing 10 of {dataCenters.length} data centers
                </p>
              )}
            </div>
          )}
        </div>

        {/* MSCs Section */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <button
            onClick={() => toggleSection('mscs')}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-700/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Phone className="w-5 h-5 text-cyan-400" />
              <span className="font-medium text-white">Mobile Switching Centers (MSC)</span>
              <span className="text-sm text-gray-400">({mscs.length})</span>
            </div>
            {expandedSection === 'mscs' ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
          </button>

          {expandedSection === 'mscs' && (
            <div className="px-4 pb-4">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-gray-400 border-b border-gray-700">
                      <th className="pb-2 font-medium">MSC ID</th>
                      <th className="pb-2 font-medium">Name</th>
                      <th className="pb-2 font-medium">Status</th>
                      <th className="pb-2 font-medium">Active Calls</th>
                      <th className="pb-2 font-medium">Call Success</th>
                      <th className="pb-2 font-medium">CPU</th>
                      <th className="pb-2 font-medium">Memory</th>
                    </tr>
                  </thead>
                  <tbody className="text-gray-300">
                    {mscs.slice(0, 15).map(msc => (
                      <tr key={msc.msc_id} className="border-b border-gray-700/50 hover:bg-gray-700/30">
                        <td className="py-2 font-mono text-xs">{msc.msc_id}</td>
                        <td className="py-2">{msc.name}</td>
                        <td className="py-2"><StatusBadge status={msc.status} /></td>
                        <td className="py-2">{msc.active_calls.toLocaleString()} ({msc.call_utilization_percent}%)</td>
                        <td className="py-2 text-green-400">{msc.call_setup_success_rate}%</td>
                        <td className={`py-2 ${msc.cpu_utilization > 80 ? 'text-red-400' : msc.cpu_utilization > 60 ? 'text-yellow-400' : ''}`}>{msc.cpu_utilization}%</td>
                        <td className={`py-2 ${msc.memory_utilization > 80 ? 'text-red-400' : msc.memory_utilization > 60 ? 'text-yellow-400' : ''}`}>{msc.memory_utilization}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {mscs.length > 15 && (
                <p className="text-center text-gray-500 text-sm mt-4">
                  Showing 15 of {mscs.length} MSCs
                </p>
              )}
            </div>
          )}
        </div>

        {/* MMEs Section */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <button
            onClick={() => toggleSection('mmes')}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-700/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Wifi className="w-5 h-5 text-pink-400" />
              <span className="font-medium text-white">Mobility Management Entities (MME)</span>
              <span className="text-sm text-gray-400">({mmes.length})</span>
            </div>
            {expandedSection === 'mmes' ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
          </button>

          {expandedSection === 'mmes' && (
            <div className="px-4 pb-4">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-gray-400 border-b border-gray-700">
                      <th className="pb-2 font-medium">MME ID</th>
                      <th className="pb-2 font-medium">Name</th>
                      <th className="pb-2 font-medium">Status</th>
                      <th className="pb-2 font-medium">Connected UEs</th>
                      <th className="pb-2 font-medium">Attach Success</th>
                      <th className="pb-2 font-medium">Handover</th>
                      <th className="pb-2 font-medium">Signaling Load</th>
                    </tr>
                  </thead>
                  <tbody className="text-gray-300">
                    {mmes.slice(0, 15).map(mme => (
                      <tr key={mme.mme_id} className="border-b border-gray-700/50 hover:bg-gray-700/30">
                        <td className="py-2 font-mono text-xs">{mme.mme_id}</td>
                        <td className="py-2">{mme.name}</td>
                        <td className="py-2"><StatusBadge status={mme.status} /></td>
                        <td className="py-2">{mme.connected_ues.toLocaleString()} ({mme.ue_utilization_percent}%)</td>
                        <td className="py-2 text-green-400">{mme.attach_success_rate}%</td>
                        <td className="py-2 text-green-400">{mme.handover_success_rate}%</td>
                        <td className={`py-2 ${mme.signaling_load_percent > 80 ? 'text-red-400' : mme.signaling_load_percent > 60 ? 'text-yellow-400' : ''}`}>{mme.signaling_load_percent}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* S-GWs Section */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <button
            onClick={() => toggleSection('sgws')}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-700/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <ArrowUpDown className="w-5 h-5 text-green-400" />
              <span className="font-medium text-white">Serving Gateways (S-GW)</span>
              <span className="text-sm text-gray-400">({sgws.length})</span>
            </div>
            {expandedSection === 'sgws' ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
          </button>

          {expandedSection === 'sgws' && (
            <div className="px-4 pb-4">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-gray-400 border-b border-gray-700">
                      <th className="pb-2 font-medium">S-GW ID</th>
                      <th className="pb-2 font-medium">Name</th>
                      <th className="pb-2 font-medium">Status</th>
                      <th className="pb-2 font-medium">Active Bearers</th>
                      <th className="pb-2 font-medium">Throughput</th>
                      <th className="pb-2 font-medium">Latency</th>
                      <th className="pb-2 font-medium">GTP Success</th>
                    </tr>
                  </thead>
                  <tbody className="text-gray-300">
                    {sgws.slice(0, 15).map(sgw => (
                      <tr key={sgw.sgw_id} className="border-b border-gray-700/50 hover:bg-gray-700/30">
                        <td className="py-2 font-mono text-xs">{sgw.sgw_id}</td>
                        <td className="py-2">{sgw.name}</td>
                        <td className="py-2"><StatusBadge status={sgw.status} /></td>
                        <td className="py-2">{sgw.active_bearers.toLocaleString()} ({sgw.bearer_utilization_percent}%)</td>
                        <td className="py-2">{sgw.current_throughput_gbps} / {sgw.max_throughput_gbps} Gbps</td>
                        <td className={`py-2 ${sgw.avg_latency_ms > 20 ? 'text-yellow-400' : ''}`}>{sgw.avg_latency_ms}ms</td>
                        <td className="py-2 text-green-400">{sgw.gtp_tunnel_setup_success_rate}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* P-GWs Section */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <button
            onClick={() => toggleSection('pgws')}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-700/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Globe className="w-5 h-5 text-amber-400" />
              <span className="font-medium text-white">Packet Data Network Gateways (P-GW)</span>
              <span className="text-sm text-gray-400">({pgws.length})</span>
            </div>
            {expandedSection === 'pgws' ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
          </button>

          {expandedSection === 'pgws' && (
            <div className="px-4 pb-4">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-gray-400 border-b border-gray-700">
                      <th className="pb-2 font-medium">P-GW ID</th>
                      <th className="pb-2 font-medium">Name</th>
                      <th className="pb-2 font-medium">Status</th>
                      <th className="pb-2 font-medium">Sessions</th>
                      <th className="pb-2 font-medium">Throughput</th>
                      <th className="pb-2 font-medium">IP Utilization</th>
                      <th className="pb-2 font-medium">Session Success</th>
                    </tr>
                  </thead>
                  <tbody className="text-gray-300">
                    {pgws.slice(0, 15).map(pgw => (
                      <tr key={pgw.pgw_id} className="border-b border-gray-700/50 hover:bg-gray-700/30">
                        <td className="py-2 font-mono text-xs">{pgw.pgw_id}</td>
                        <td className="py-2">{pgw.name}</td>
                        <td className="py-2"><StatusBadge status={pgw.status} /></td>
                        <td className="py-2">{pgw.active_sessions.toLocaleString()} ({pgw.session_utilization_percent}%)</td>
                        <td className="py-2">{pgw.current_throughput_gbps} / {pgw.max_throughput_gbps} Gbps</td>
                        <td className={`py-2 ${pgw.ip_utilization_percent > 85 ? 'text-yellow-400' : ''}`}>{pgw.ip_utilization_percent}%</td>
                        <td className="py-2 text-green-400">{pgw.session_setup_success_rate}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* HLRs Section */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <button
            onClick={() => toggleSection('hlrs')}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-700/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Database className="w-5 h-5 text-indigo-400" />
              <span className="font-medium text-white">Home Location Registers (HLR)</span>
              <span className="text-sm text-gray-400">({hlrs.length})</span>
            </div>
            {expandedSection === 'hlrs' ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
          </button>

          {expandedSection === 'hlrs' && (
            <div className="px-4 pb-4">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-gray-400 border-b border-gray-700">
                      <th className="pb-2 font-medium">HLR ID</th>
                      <th className="pb-2 font-medium">Name</th>
                      <th className="pb-2 font-medium">Status</th>
                      <th className="pb-2 font-medium">Subscribers</th>
                      <th className="pb-2 font-medium">Query Rate</th>
                      <th className="pb-2 font-medium">Replication</th>
                      <th className="pb-2 font-medium">Disk</th>
                    </tr>
                  </thead>
                  <tbody className="text-gray-300">
                    {hlrs.slice(0, 15).map(hlr => (
                      <tr key={hlr.hlr_id} className="border-b border-gray-700/50 hover:bg-gray-700/30">
                        <td className="py-2 font-mono text-xs">{hlr.hlr_id}</td>
                        <td className="py-2">{hlr.name}</td>
                        <td className="py-2"><StatusBadge status={hlr.status} /></td>
                        <td className="py-2">{(hlr.active_subscribers / 1000000).toFixed(1)}M ({hlr.subscriber_utilization}%)</td>
                        <td className="py-2">{hlr.query_rate_per_second.toLocaleString()}/s</td>
                        <td className="py-2">
                          <span className={`${hlr.replication_status === 'synced' ? 'text-green-400' : hlr.replication_status === 'syncing' ? 'text-yellow-400' : 'text-red-400'}`}>
                            {hlr.replication_status}
                          </span>
                        </td>
                        <td className={`py-2 ${hlr.disk_utilization > 80 ? 'text-yellow-400' : ''}`}>{hlr.disk_utilization}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* SMSCs Section */}
        <div className="bg-gray-800 rounded-lg border border-gray-700">
          <button
            onClick={() => toggleSection('smscs')}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-700/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <MessageSquare className="w-5 h-5 text-teal-400" />
              <span className="font-medium text-white">SMS Centers (SMSC)</span>
              <span className="text-sm text-gray-400">({smscs.length})</span>
            </div>
            {expandedSection === 'smscs' ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
          </button>

          {expandedSection === 'smscs' && (
            <div className="px-4 pb-4">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-gray-400 border-b border-gray-700">
                      <th className="pb-2 font-medium">SMSC ID</th>
                      <th className="pb-2 font-medium">Name</th>
                      <th className="pb-2 font-medium">Status</th>
                      <th className="pb-2 font-medium">TPS</th>
                      <th className="pb-2 font-medium">Pending</th>
                      <th className="pb-2 font-medium">Delivery Success</th>
                      <th className="pb-2 font-medium">Queue</th>
                    </tr>
                  </thead>
                  <tbody className="text-gray-300">
                    {smscs.slice(0, 15).map(smsc => (
                      <tr key={smsc.smsc_id} className="border-b border-gray-700/50 hover:bg-gray-700/30">
                        <td className="py-2 font-mono text-xs">{smsc.smsc_id}</td>
                        <td className="py-2">{smsc.name}</td>
                        <td className="py-2"><StatusBadge status={smsc.status} /></td>
                        <td className="py-2">{smsc.current_tps.toLocaleString()} / {smsc.max_tps.toLocaleString()}</td>
                        <td className="py-2">{smsc.pending_messages.toLocaleString()}</td>
                        <td className="py-2 text-green-400">{smsc.delivery_success_rate}%</td>
                        <td className="py-2">{smsc.queue_depth.toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
});

CoreNetworkView.displayName = 'CoreNetworkView';

export default CoreNetworkView;
