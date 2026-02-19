/**
 * API Client for connecting frontend to backend
 * Features: request deduplication, timeout handling, error handling
 */

import { systemSettingsService } from './systemSettingsService';

/**
 * Get the current API base URL (either from system settings or .env fallback)
 */
function getApiBaseUrl(): string {
  return systemSettingsService.getBackendUrl();
}

// In-flight request cache for deduplication
const inFlightRequests = new Map<string, Promise<unknown>>();

/**
 * Generic API request handler with error handling, timeout, and deduplication
 */
async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {},
  timeout: number = 30000 // 30 second default timeout
): Promise<T> {
  const method = options.method || 'GET';
  const cacheKey = `${method}:${endpoint}`;

  // For GET requests, deduplicate by returning existing promise if in flight
  if (method === 'GET') {
    const existingPromise = inFlightRequests.get(cacheKey);
    if (existingPromise) {
      return existingPromise as Promise<T>;
    }
  }

  const requestPromise = (async (): Promise<T> => {
    try {
      const API_V1 = `${getApiBaseUrl()}/api/v1`;
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), timeout);

      const response = await fetch(`${API_V1}${endpoint}`, {
        ...options,
        headers: {
          'Content-Type': 'application/json',
          ...options.headers,
        },
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        const error = await response.json().catch(() => ({ detail: response.statusText }));
        throw new Error(error.detail || `API Error: ${response.status}`);
      }

      return await response.json();
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new Error(`Request timeout after ${timeout / 1000} seconds for: ${endpoint}`);
      }
      // Ensure we have a proper error message
      let errorMessage: string;
      if (error instanceof Error) {
        errorMessage = error.message;
      } else if (typeof error === 'string') {
        errorMessage = error;
      } else if (error && typeof error === 'object' && 'message' in error) {
        errorMessage = String((error as { message: unknown }).message);
      } else {
        errorMessage = JSON.stringify(error);
      }
      console.error(`API request failed: ${endpoint}`, errorMessage);
      throw new Error(errorMessage);
    } finally {
      // Clean up after request completes (success or failure)
      inFlightRequests.delete(cacheKey);
    }
  })();

  // Only cache GET requests
  if (method === 'GET') {
    inFlightRequests.set(cacheKey, requestPromise);
  }

  return requestPromise;
}

// ===== CELL TOWERS =====

export interface CellTowerResponse {
  total: number;
  page: number;
  page_size: number;
  items: any[];
}

export async function getTowers(params: {
  skip?: number;
  limit?: number;
  region?: string;
  status?: string;
  manufacturer?: string;
} = {}): Promise<CellTowerResponse> {
  const queryParams = new URLSearchParams();
  if (params.skip !== undefined) queryParams.append('skip', params.skip.toString());
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());
  if (params.region) queryParams.append('region', params.region);
  if (params.status) queryParams.append('status', params.status);
  if (params.manufacturer) queryParams.append('manufacturer', params.manufacturer);

  return apiRequest(`/towers?${queryParams.toString()}`);
}

export async function getTowerById(towerId: string): Promise<any> {
  return apiRequest(`/towers/${towerId}`);
}

// Tower metadata summary (backhaul types, technologies, regions with counts)
export interface TowerMetadataSummary {
  total_towers: number;
  backhaul_types: { value: string; count: number }[];
  technologies: { value: string; count: number }[];
  regions: { value: string; count: number }[];
  statuses: { value: string; count: number }[];
}

export async function getTowerMetadataSummary(): Promise<TowerMetadataSummary> {
  return apiRequest('/towers/metadata/summary');
}

export async function generateTowers(count: number = 2000, region?: string, regenerate: boolean = false): Promise<any> {
  const queryParams = new URLSearchParams();
  if (regenerate) queryParams.append('regenerate', 'true');
  const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
  return apiRequest(`/generate/towers${query}`, {
    method: 'POST',
    body: JSON.stringify({ count, region }),
  });
}

// ===== DATACENTERS =====

export interface DatacenterResponse {
  dc_id: string;
  name: string;
  region: string;
  city: string;
  status: string;
  tier: string;
  location?: string;
  country?: string;
  power_capacity_mw?: number;
  current_power_mw?: number;
  total_rack_units?: number;
  used_rack_units?: number;
}

export interface DatacenterMetadataSummary {
  total_datacenters: number;
  regions: { value: string; count: number }[];
  cities: { value: string; count: number; region: string }[];
  statuses: { value: string; count: number }[];
}

export async function getDatacenters(params: {
  region?: string;
  city?: string;
  status?: string;
  skip?: number;
  limit?: number;
} = {}): Promise<{ items: DatacenterResponse[]; total: number }> {
  const queryParams = new URLSearchParams();
  if (params.region) queryParams.append('region', params.region);
  if (params.city) queryParams.append('city', params.city);
  if (params.status) queryParams.append('status', params.status);
  if (params.skip !== undefined) queryParams.append('skip', params.skip.toString());
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());

  return apiRequest(`/datacenters?${queryParams.toString()}`);
}

export async function getDatacenterMetadataSummary(): Promise<DatacenterMetadataSummary> {
  return apiRequest('/datacenters/metadata/summary');
}

// ===== KPI METRICS =====

export interface KPIMetricsResponse {
  total: number;
  page: number;
  page_size: number;
  items: any[];
}

export async function getKPIs(params: {
  skip?: number;
  limit?: number;
  tower_id?: string;
  start_time?: string;
  end_time?: string;
} = {}): Promise<KPIMetricsResponse> {
  const queryParams = new URLSearchParams();
  if (params.skip !== undefined) queryParams.append('skip', params.skip.toString());
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());
  if (params.tower_id) queryParams.append('tower_id', params.tower_id);
  if (params.start_time) queryParams.append('start_time', params.start_time);
  if (params.end_time) queryParams.append('end_time', params.end_time);

  return apiRequest(`/kpis?${queryParams.toString()}`);
}

export async function generateKPIs(towerIds?: string[], count: number = 100, regenerate: boolean = false): Promise<any> {
  const queryParams = new URLSearchParams();
  if (regenerate) queryParams.append('regenerate', 'true');
  const query = queryParams.toString() ? `?${queryParams.toString()}` : '';
  return apiRequest(`/generate/kpis${query}`, {
    method: 'POST',
    body: JSON.stringify({ tower_ids: towerIds, count }),
  });
}

export async function generateHistoricalKPIs(days: number = 60, intervalMinutes: number = 60): Promise<any> {
  const queryParams = new URLSearchParams();
  queryParams.append('days', days.toString());
  queryParams.append('interval_minutes', intervalMinutes.toString());
  // Use a longer timeout for historical generation (5 minutes)
  return apiRequest(`/generate/historical-kpis?${queryParams.toString()}`, { method: 'POST' }, 300000);
}

// Aggregated KPI data for charts (much smaller payload than raw KPIs)
export interface AggregatedKPIData {
  period: string;
  record_count: number;
  tower_count: number;
  avg_call_setup_success: number;
  avg_call_drop_rate: number;
  avg_handover_success: number;
  avg_throughput: number;
  avg_latency: number;
  avg_packet_loss: number;
  avg_active_users: number;
  avg_cpu: number;
  avg_memory: number;
  avg_temperature: number;
}

export interface AggregatedKPIsResponse {
  days: number;
  granularity: string;
  start_time: string;
  end_time: string;
  data_points: number;
  items: AggregatedKPIData[];
}

export async function getAggregatedKPIs(params: {
  days?: number;
  granularity?: 'hourly' | 'daily';
  tower_id?: string;
} = {}): Promise<AggregatedKPIsResponse> {
  const queryParams = new URLSearchParams();
  if (params.days !== undefined) queryParams.append('days', params.days.toString());
  if (params.granularity) queryParams.append('granularity', params.granularity);
  if (params.tower_id) queryParams.append('tower_id', params.tower_id);

  return apiRequest(`/kpis/aggregated?${queryParams.toString()}`);
}

// ===== ALERTS =====

export interface AlertsResponse {
  total: number;
  page: number;
  page_size: number;
  items: any[];
}

export async function getAlerts(params: {
  skip?: number;
  limit?: number;
  tower_id?: string;
  severity?: string;
  status?: string;
  start_time?: string;
} = {}): Promise<AlertsResponse> {
  const queryParams = new URLSearchParams();
  if (params.skip !== undefined) queryParams.append('skip', params.skip.toString());
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());
  if (params.tower_id) queryParams.append('tower_id', params.tower_id);
  if (params.severity) queryParams.append('severity', params.severity);
  if (params.status) queryParams.append('status', params.status);
  if (params.start_time) queryParams.append('start_time', params.start_time);

  return apiRequest(`/alerts?${queryParams.toString()}`);
}

export async function generateAlerts(towerIds?: string[], count: number = 50): Promise<any> {
  return apiRequest('/generate/alerts', {
    method: 'POST',
    body: JSON.stringify({ tower_ids: towerIds, count }),
  });
}

// ===== SELF-HEALING ACTIONS =====

export interface ActionsResponse {
  total: number;
  page: number;
  page_size: number;
  items: any[];
}

export async function getActions(params: {
  skip?: number;
  limit?: number;
  tower_id?: string;
  action_type?: string;
  status?: string;
  since_minutes?: number;
} = {}): Promise<ActionsResponse> {
  const queryParams = new URLSearchParams();
  if (params.skip !== undefined) queryParams.append('skip', params.skip.toString());
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());
  if (params.tower_id) queryParams.append('tower_id', params.tower_id);
  if (params.action_type) queryParams.append('action_type', params.action_type);
  if (params.status) queryParams.append('status', params.status);
  if (params.since_minutes !== undefined) queryParams.append('since_minutes', params.since_minutes.toString());

  return apiRequest(`/actions?${queryParams.toString()}`);
}

export async function cleanupOldActions(olderThanMinutes: number = 30): Promise<{ status: string; message: string; deleted: number }> {
  const queryParams = new URLSearchParams();
  queryParams.append('older_than_minutes', olderThanMinutes.toString());
  return apiRequest(`/actions/cleanup?${queryParams.toString()}`, {
    method: 'POST',
  });
}

export async function generateActions(alertIds?: string[], count: number = 20): Promise<any> {
  return apiRequest('/generate/actions', {
    method: 'POST',
    body: JSON.stringify({ alert_ids: alertIds, count }),
  });
}

// ===== STATISTICS =====

export interface StatsResponse {
  towers: number;
  kpi_metrics: number;
  alerts: number;
  actions: number;
  timestamp: string;
}

export async function getStats(): Promise<StatsResponse> {
  return apiRequest('/stats');
}

// ===== LLM CONFIGURATION =====

export interface LLMConfig {
  id: number;
  config_key: string;
  provider: string;
  endpoint_url?: string;
  api_key?: string;
  jwt_token?: string;
  jwt_token_expires?: string;
  model_name?: string;
  temperature: number;
  max_tokens: number;
  enabled: boolean;
  created_at: string;
  updated_at?: string;
}

export interface LLMConfigCreate {
  provider: string;
  endpoint_url?: string;
  api_key?: string;
  jwt_token?: string;
  jwt_token_expires?: string;
  model_name?: string;
  temperature?: number;
  max_tokens?: number;
  enabled?: boolean;
}

export interface LLMConfigUpdate {
  provider?: string;
  endpoint_url?: string;
  api_key?: string;
  jwt_token?: string;
  jwt_token_expires?: string;
  model_name?: string;
  temperature?: number;
  max_tokens?: number;
  enabled?: boolean;
}

export async function getLLMConfig(): Promise<LLMConfig> {
  return apiRequest('/llm/config');
}

export async function createOrUpdateLLMConfig(config: LLMConfigCreate): Promise<LLMConfig> {
  return apiRequest('/llm/config', {
    method: 'POST',
    body: JSON.stringify(config),
  });
}

export async function updateLLMConfig(config: LLMConfigUpdate): Promise<LLMConfig> {
  return apiRequest('/llm/config', {
    method: 'PATCH',
    body: JSON.stringify(config),
  });
}

export async function deleteLLMConfig(): Promise<{ status: string; message: string }> {
  return apiRequest('/llm/config', {
    method: 'DELETE',
  });
}

// ===== HEALTH CHECK =====

interface HealthCheckResponse {
  status: string;
  ready: boolean;
  startup_complete?: boolean;
  data_ready?: boolean;
  timestamp: string;
}

export async function checkBackendHealth(): Promise<boolean> {
  try {
    const controller = new AbortController();
    // Use a short timeout (1.5 seconds) for health checks to fail fast
    const timeoutId = setTimeout(() => controller.abort(), 1500);

    const response = await fetch(`${getApiBaseUrl()}/health`, {
      signal: controller.signal,
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      return false;
    }

    // Backend is available once the server has completed startup.
    // Historical data may still be generating in the background, but
    // the API is functional and the frontend can start fetching.
    const health: HealthCheckResponse = await response.json();
    return health.startup_complete === true || health.ready === true;
  } catch (error) {
    // Don't log abort errors - they're expected when backend is slow/unavailable
    if (!(error instanceof Error && error.name === 'AbortError')) {
      console.error('Backend health check failed:', error);
    }
    return false;
  }
}

// Export helper to get current API base URL
export { getApiBaseUrl };

// ===== SYSTEM CONTROL =====

export interface SystemStatus {
  data_generation: {
    running: boolean;
    paused: boolean;
    stats: {
      kpis_generated: number;
      alerts_generated: number;
      actions_generated: number;
      last_run: string | null;
      cycles: number;
      skipped_cycles: number;
    };
  };
  llm: {
    paused: boolean;
  };
  timestamp: string;
}

export async function getSystemStatus(): Promise<SystemStatus> {
  return apiRequest('/system/status');
}

export async function pauseSystem(options: {
  dataGeneration?: boolean;
  llm?: boolean;
} = { dataGeneration: true, llm: true }): Promise<{ status: string; paused: Record<string, string>; timestamp: string }> {
  const params = new URLSearchParams();
  if (options.dataGeneration !== undefined) params.append('data_generation', String(options.dataGeneration));
  if (options.llm !== undefined) params.append('llm', String(options.llm));

  return apiRequest(`/system/pause?${params.toString()}`, { method: 'POST' });
}

export async function resumeSystem(options: {
  dataGeneration?: boolean;
  llm?: boolean;
} = { dataGeneration: true, llm: true }): Promise<{ status: string; resumed: Record<string, string>; timestamp: string }> {
  const params = new URLSearchParams();
  if (options.dataGeneration !== undefined) params.append('data_generation', String(options.dataGeneration));
  if (options.llm !== undefined) params.append('llm', String(options.llm));

  return apiRequest(`/system/resume?${params.toString()}`, { method: 'POST' });
}

export async function isLLMPaused(): Promise<boolean> {
  try {
    const response = await apiRequest<{ paused: boolean }>('/system/llm-paused');
    return response.paused;
  } catch {
    return false; // Default to not paused if backend unavailable
  }
}

// Generic API client object for flexible endpoint access
export const apiClient = {
  async get<T>(endpoint: string): Promise<T> {
    return apiRequest<T>(endpoint);
  },
  async post<T>(endpoint: string, data?: unknown): Promise<T> {
    return apiRequest<T>(endpoint, {
      method: 'POST',
      body: data ? JSON.stringify(data) : undefined,
    });
  },
  async put<T>(endpoint: string, data?: unknown): Promise<T> {
    return apiRequest<T>(endpoint, {
      method: 'PUT',
      body: data ? JSON.stringify(data) : undefined,
    });
  },
  async delete<T>(endpoint: string): Promise<T> {
    return apiRequest<T>(endpoint, { method: 'DELETE' });
  },
};


// ===== AI INSIGHTS & ANALYSIS (Backend Autonomous AI) =====

export interface AIInsight {
  id: number;
  insight_id: string;
  insight_type: string;
  severity: string;
  title: string;
  description: string;
  recommendation: string;
  confidence: number;
  affected_tower_ids: string[];
  related_alert_ids: string[];
  metadata?: Record<string, unknown>;
  expires_at?: string;
  created_at: string;
}

export interface AIInsightsResponse {
  total: number;
  items: AIInsight[];
  generated_at: string;
}

export async function getAIInsights(params: {
  severity?: string;
  insight_type?: string;
  tower_id?: string;
  limit?: number;
  regenerate?: boolean;
} = {}): Promise<AIInsightsResponse> {
  const queryParams = new URLSearchParams();
  if (params.severity) queryParams.append('severity', params.severity);
  if (params.insight_type) queryParams.append('insight_type', params.insight_type);
  if (params.tower_id) queryParams.append('tower_id', params.tower_id);
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());
  if (params.regenerate) queryParams.append('regenerate', 'true');

  // AI insights can take longer due to rule-based analysis, use 90s timeout
  return apiRequest(`/ai/insights?${queryParams.toString()}`, {}, 90000);
}

export interface AIAnalysis {
  alert_id: string;
  tower_id: string;
  summary: string;
  root_cause: string;
  recommendations: string[];
  confidence: number;
  reasoning?: string;
  should_execute_autonomously: boolean;
  urgency_score: number;
  sensor_data_used?: Record<string, unknown>;
  analysis_time_ms?: number;
}

export interface AIAnalysisListResponse {
  total: number;
  items: AIAnalysis[];
}

export async function triggerAIAnalysis(
  alertId: string,
  useLLM: boolean = true
): Promise<AIAnalysis> {
  const queryParams = new URLSearchParams();
  queryParams.append('use_llm', String(useLLM));
  return apiRequest(`/ai/analyze/${alertId}?${queryParams.toString()}`, {
    method: 'POST',
  });
}

export async function getAIAnalyses(params: {
  skip?: number;
  limit?: number;
  alert_id?: string;
  tower_id?: string;
  autonomous_only?: boolean;
} = {}): Promise<AIAnalysisListResponse> {
  const queryParams = new URLSearchParams();
  if (params.skip !== undefined) queryParams.append('skip', params.skip.toString());
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());
  if (params.alert_id) queryParams.append('alert_id', params.alert_id);
  if (params.tower_id) queryParams.append('tower_id', params.tower_id);
  if (params.autonomous_only) queryParams.append('autonomous_only', 'true');

  return apiRequest(`/ai/analyses?${queryParams.toString()}`);
}

export interface AIActionStep {
  step_number: number;
  action_type: string;
  description: string;
  parameters?: Record<string, unknown>;
  estimated_duration_seconds: number;
  status: string;
  started_at?: string;
  completed_at?: string;
  result?: string;
}

export interface AIActionPlan {
  id: number;
  plan_id: string;
  alert_id: string;
  tower_id: string;
  analysis_id?: string;
  root_cause: string;
  priority: string;
  status: string;
  steps: AIActionStep[];
  current_step_index: number;
  started_at?: string;
  completed_at?: string;
  execution_log?: Record<string, unknown>[];
  failure_reason?: string;
  success?: boolean;
  created_actions?: string[];
  created_at: string;
  updated_at?: string;
}

export interface AIActionPlanListResponse {
  total: number;
  items: AIActionPlan[];
}

export async function getAIActionPlans(params: {
  skip?: number;
  limit?: number;
  status?: string;
  tower_id?: string;
  priority?: string;
} = {}): Promise<AIActionPlanListResponse> {
  const queryParams = new URLSearchParams();
  if (params.skip !== undefined) queryParams.append('skip', params.skip.toString());
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());
  if (params.status) queryParams.append('status', params.status);
  if (params.tower_id) queryParams.append('tower_id', params.tower_id);
  if (params.priority) queryParams.append('priority', params.priority);

  return apiRequest(`/ai/plans?${queryParams.toString()}`);
}

export async function getAIActionPlan(planId: string): Promise<AIActionPlan> {
  return apiRequest(`/ai/plans/${planId}`);
}

export async function cancelAIActionPlan(planId: string): Promise<{ message: string; status: string }> {
  return apiRequest(`/ai/plans/${planId}/cancel`, { method: 'POST' });
}

export interface AnalyzeAndExecuteResponse {
  analysis: AIAnalysis;
  plan?: AIActionPlan;
  executed: boolean;
}

export async function analyzeAndExecuteAlert(
  alertId: string,
  execute: boolean = true
): Promise<AnalyzeAndExecuteResponse> {
  const queryParams = new URLSearchParams();
  queryParams.append('execute', String(execute));
  return apiRequest(`/ai/analyze-and-execute/${alertId}?${queryParams.toString()}`, {
    method: 'POST',
  }, 120000);  // 2 minute timeout for analysis + execution
}

export interface AIStatus {
  enabled: boolean;
  llm_enabled: boolean;
  insights_count: number;
  insights_last_generated?: string;
  insights_expires_at?: string;
  active_analyses: number;
  pending_plans: number;
  executing_plans: number;
  completed_plans_24h: number;
  failed_plans_24h: number;
  timestamp: string;
}

export async function getAIStatus(): Promise<AIStatus> {
  return apiRequest('/ai/status');
}


// ===== SLA STATUS =====

export interface SLAConfig {
  uptime_target_percent: number;
  max_latency_ms: number;
  max_call_drop_rate: number;
  min_call_success_rate: number;
  warning_threshold_percent: number;
  critical_threshold_percent: number;
  created_at: string;
  updated_at?: string;
}

export interface SLAStatus {
  config: SLAConfig;
  current_uptime_percent: number;
  monthly_downtime_minutes: number;
  current_latency_avg_ms: number;
  current_call_success_rate: number;
  current_call_drop_rate: number;
  active_breaches: number;
  warning_alerts: number;
  breaches_this_month: number;
  total_penalty_exposure: number;
  status: 'healthy' | 'warning' | 'breach';
}

export async function getSLAStatus(): Promise<SLAStatus> {
  return apiRequest('/sla/status');
}


// ===== FINANCIAL SUMMARY =====

export interface FinancialSummary {
  id: number;
  summary_id: string;
  period_type: string;
  period_start: string;
  period_end: string;
  region?: string;
  total_revenue_at_risk: number;
  actual_revenue_loss: number;
  revenue_protected: number;
  operational_costs: number;
  sla_penalties: number;
  ai_savings: number;
  total_incidents: number;
  auto_resolved_incidents: number;
  manual_interventions: number;
  avg_resolution_time_minutes: number;
  uptime_percent: number;
  sla_breaches: number;
  near_breaches: number;
  created_at: string;
}

export async function getFinancialSummary(periodDays: number = 30): Promise<FinancialSummary> {
  return apiRequest(`/financial/summary?period_days=${periodDays}`);
}


// ===== DIGITAL TWIN / SIMULATION =====

// Capacity planning forecast type
export interface CapacityForecast {
  period_days: number;
  projected_tower_utilization: number;
  projected_dc_utilization: number;
  projected_bandwidth_usage_gbps: number;
  confidence: number;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
}

export interface BandwidthBottleneck {
  location: string;
  current_utilization: number;
  projected_breach_days: number | null;
}

export interface CapacityConstraint {
  resource: 'cpu' | 'memory' | 'bandwidth' | 'storage';
  affected_components: string[];
  severity: 'low' | 'medium' | 'high';
}

export interface SimulatedMetrics {
  uptime_percent: number;
  latency_ms: number;
  throughput_mbps: number;
  call_drop_rate: number;
  users_affected?: number;
  packet_loss_percent?: number;
  backhaul_utilization?: number;
  recovery_time_minutes?: number;
  cascade_impact?: number;
  capacity_utilization?: number;
  scenario_type?: string;
  // Capacity planning fields
  trend_direction?: string;
  growth_rate_percent_per_month?: number;
  current_tower_utilization?: number;
  current_dc_utilization?: number;
  current_bandwidth_utilization?: number;
  total_active_users?: number;
  total_throughput_gbps?: number;
  forecasts?: CapacityForecast[];
  bandwidth_bottlenecks?: BandwidthBottleneck[];
  capacity_constraints?: CapacityConstraint[];
  analysis_time_ms?: number;
  [key: string]: number | string | CapacityForecast[] | BandwidthBottleneck[] | CapacityConstraint[] | undefined;
}

export interface BaselineMetrics {
  uptime_percent: number;
  latency_ms: number;
  throughput_mbps: number;
  call_drop_rate: number;
  active_users?: number;
  backhaul_capacity?: number;
  datacenter_latency_ms?: number;
  packet_loss_percent?: number;
  data_source?: string;  // Historical data source used for baselines
  [key: string]: number | string | undefined;
}

export interface SimulationResult {
  id: number;
  result_id: string;
  scenario_id: string;
  simulation_start: string;
  simulation_end?: string;
  duration_seconds?: number;
  baseline_metrics: BaselineMetrics;
  simulated_metrics: SimulatedMetrics;
  affected_towers: string[];
  affected_tower_count: number;
  affected_users_estimated: number;
  affected_regions: string[];
  cascading_failures?: string[];
  neighbor_overload?: Record<string, number>;
  projected_revenue_loss: number;
  projected_sla_breaches: number;
  projected_penalty_cost: number;
  estimated_recovery_time_minutes?: number;
  recommended_actions: Array<{ action: string; priority: number }>;
  risk_score: number;
  executive_summary?: string;
  created_at: string;
}

export interface SimulationResultListResponse {
  total: number;
  items: SimulationResult[];
}

export interface RunSimulationRequest {
  scenario_id?: string;
  scenario_type?: string;
  target_towers?: string[];
  target_regions?: string[];
  target_count?: number;
  parameters?: Record<string, unknown>;
  region?: string;
  time_of_day?: 'peak' | 'normal' | 'off_peak';
  tower_types?: string[];
  cascading_failure?: boolean;
  recovery_strategy?: 'manual' | 'ai_assisted';
  custom_sla_uptime?: number;
  custom_sla_latency?: number;
  backhaul_capacity_percent?: number;
  datacenter_latency_ms?: number;
  network_congestion_factor?: number;
  packet_loss_percent?: number;
}

export async function runSimulation(request: RunSimulationRequest): Promise<SimulationResult> {
  return apiRequest('/simulation/run', {
    method: 'POST',
    body: JSON.stringify(request),
  });
}

export async function getSimulationResults(params: {
  skip?: number;
  limit?: number;
  scenario_type?: string;
} = {}): Promise<SimulationResultListResponse> {
  const queryParams = new URLSearchParams();
  if (params.skip !== undefined) queryParams.append('skip', params.skip.toString());
  if (params.limit !== undefined) queryParams.append('limit', params.limit.toString());
  if (params.scenario_type) queryParams.append('scenario_type', params.scenario_type);

  return apiRequest(`/simulation/results?${queryParams.toString()}`);
}

export async function deleteSimulationResult(resultId: string): Promise<{ message: string }> {
  return apiRequest(`/simulation/results/${resultId}`, {
    method: 'DELETE',
  });
}

export async function deleteSimulationResultsBatch(resultIds: string[]): Promise<{
  message: string;
  deleted_count: number;
  requested_count: number;
}> {
  return apiRequest('/simulation/results/delete-batch', {
    method: 'POST',
    body: JSON.stringify(resultIds),
  });
}


// ===== SIMULATION HISTORICAL CONTEXT =====

export interface HistoricalBaselines {
  kpi_baselines: {
    call_setup_success_rate?: number;
    call_drop_rate?: number;
    handover_success_rate?: number;
    avg_latency?: number;
    throughput_mbps?: number;
    packet_loss_rate?: number;
    active_users?: number;
    cpu_utilization?: number;
    memory_utilization?: number;
    temperature?: number;
    total_samples?: number;
    data_source?: string;
  };
  incident_baselines: {
    total_actions?: number;
    completed_actions?: number;
    failed_actions?: number;
    pending_actions?: number;
    success_rate?: number;
    mttr_minutes?: number;
    min_resolution_time_minutes?: number;
    max_resolution_time_minutes?: number;
    avg_effectiveness?: number;
  };
  network_baselines: {
    total_towers?: number;
    healthy_towers?: number;
    uptime_percent?: number;
    avg_alerts_per_hour?: number;
  };
  period_hours: number;
  calculated_at: string;
}

export interface SimilarHistoricalIncident {
  action_id: string;
  action_type: string;
  tower_id: string;
  duration_minutes: number;
  effectiveness_score: number | null;
  timestamp: string | null;
  outcome: string;
}

export interface SimulationHistoricalContext {
  baselines: HistoricalBaselines;
  similar_incidents: SimilarHistoricalIncident[];
  alert_patterns: {
    total_alerts?: number;
    by_type?: Record<string, number>;
    by_severity?: Record<string, number>;
    by_hour?: Record<string, number>;
    peak_hours?: Array<{ hour: number; count: number }>;
    period_hours?: number;
  };
  data_availability: Record<string, { records: number; has_data: boolean }>;
  confidence_score: number;
}

export async function getSimulationHistoricalContext(
  scenarioType: string = 'failure',
  affectedTowers: number = 10,
  periodHours: number = 168
): Promise<SimulationHistoricalContext> {
  const queryParams = new URLSearchParams();
  queryParams.append('scenario_type', scenarioType);
  queryParams.append('affected_towers', affectedTowers.toString());
  queryParams.append('period_hours', periodHours.toString());

  return apiRequest(`/simulation/historical-context?${queryParams.toString()}`);
}


// ===== EXECUTIVE DASHBOARD =====

export interface ExecutiveSummary {
  timestamp: string;
  period: string;
  // Network Health
  total_towers: number;
  healthy_towers: number;
  degraded_towers: number;
  outage_towers: number;
  maintenance_towers: number;
  network_uptime_percent: number;
  // SLA Status
  sla_compliance_percent: number;
  active_sla_breaches: number;
  near_breach_warnings: number;
  breaches_this_period: number;
  // Financial Summary
  revenue_at_risk: number;
  revenue_protected: number;
  actual_revenue_loss: number;
  ai_cost_savings: number;
  sla_penalty_exposure: number;
  net_financial_impact: number;
  // Incident Summary
  total_alerts: number;
  critical_alerts: number;
  warning_alerts: number;
  auto_resolved: number;
  manual_interventions: number;
  avg_resolution_time_minutes: number;
  // Performance Metrics
  avg_latency_ms: number;
  call_success_rate: number;
  throughput_mbps: number;
  affected_users_current: number;
  // Regional Breakdown
  regions: Array<{
    region: string;
    towers: number;
    uptime: number;
    revenue_impact: number;
    alerts: number;
  }>;
  // Top Issues
  top_issues: Array<{
    tower_id: string;
    issue_type: string;
    duration: number;
    impact: number;
  }>;
  // Trends
  trend_uptime: string;
  trend_incidents: string;
  trend_revenue_impact: string;
}

export async function getExecutiveSummary(periodHours: number = 24): Promise<ExecutiveSummary> {
  return apiRequest(`/executive/summary?period_hours=${periodHours}`);
}


// ===== AGENTIC CAPACITY PLANNING =====

export interface AgentThought {
  id: string;
  timestamp: string;
  agent_id: string;
  agent_name: string;
  type: string;  // thought, action, tool_call, tool_result, data, analysis, error
  content: string;
  progress_percent?: number;
  data_summary?: Record<string, unknown>;
}

export interface UpgradeImpactAnalysis {
  towers_analyzed: number;
  current_total_bandwidth_gbps: number;
  projected_total_bandwidth_gbps: number;
  bandwidth_improvement_percent: number;
  current_avg_latency_ms: number;
  projected_avg_latency_ms: number;
  latency_improvement_percent: number;
  towers_by_current_backhaul: Record<string, number>;
  upgrade_target: string;
  users_to_benefit: number;
}

export interface HardwareCompatibilityReport {
  total_towers_checked: number;
  compatible_count: number;
  partial_upgrade_count: number;
  replacement_count: number;
  compatibility_by_manufacturer: Record<string, Record<string, number>>;
  estimated_total_cost: number;
  estimated_upgrade_cost: number;
  estimated_replacement_cost: number;
  cost_breakdown_by_manufacturer: Record<string, number>;
  installation_timeline_days: number;
}

export interface AgenticCapacityPlanningRequest {
  analysis_mode: 'current_state' | 'upgrade_scenario' | 'add_redundancy';
  target_backhaul_type?: 'Fiber' | 'Starlink' | 'Microwave';
  current_backhaul_filter?: string[];
  region?: string;
  city?: string;
  datacenter_ids?: string[];
  tower_ids?: string[];
  forecast_periods?: number[];
  include_cost_estimate?: boolean;
}

export interface AgenticCapacityPlanningStartResponse {
  execution_id: string;
  status: string;
}

export interface DatacenterComponentStatus {
  component_id: string;
  component_type: string;
  name?: string;
  location?: string;
  region?: string;
  utilization_percent: number;
  status: string;
  health_score: number;
  trend_7d: string;
  trend_30d: string;
  recommendations: string[];
  estimated_upgrade_cost?: number;
}

export interface SiteAnalysis {
  dc_id: string;
  name: string;
  city: string;
  status: string;
  total_components: number;
  components_by_type: Record<string, number>;
  health_score: number;
  critical_count: number;
  high_count: number;
  issues: string[];
  power_capacity_mw: number;
  current_power_mw: number;
  power_utilization_percent: number;
  total_rack_units: number;
  used_rack_units: number;
  rack_utilization_percent: number;
  avg_growth_per_week: number;
  recommendations: string[];
}

export interface DatacenterAnalysis {
  datacenter_id?: string;
  datacenter_name?: string;
  total_components: number;
  overall_health_score: number;  // Backend uses overall_health_score
  critical_issues: string[];     // Array of issue descriptions
  estimated_total_upgrade_cost: number;
  components_by_type: Record<string, number>;
  components: DatacenterComponentStatus[];
  upgrade_recommendations: UpgradeRecommendation[];  // Backend uses upgrade_recommendations
  priority_upgrades: string[];
  // Site-level breakdown
  sites?: SiteAnalysis[];
  // Regional breakdown
  issues_by_location?: Record<string, string[]>;
  components_by_location?: Record<string, number>;
  health_by_location?: Record<string, number>;
  growth_by_location?: Record<string, {
    avg_growth_per_week: number;
    avg_growth_per_month: number;
    critical_count: number;
    high_count: number;
  }>;
}

export interface UpgradeRecommendation {
  component_id: string;
  component_type: string;
  name: string;
  priority: string;
  issues: string[];
  current_utilization: number;
  growth_trend?: number;
  estimated_cost: number;
  recommendation: string;
}

export interface DatacenterForecastPeriod {
  period_days: number;
  projected_power_util: number;
  projected_rack_util: number;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
}

export interface DatacenterForecast {
  dc_id: string;
  dc_name: string;
  city: string;
  current_power_util: number;
  current_rack_util: number;
  health_score: number;
  growth_rate_per_month: number;
  forecasts: DatacenterForecastPeriod[];
}

export interface AgenticCapacityPlanningStatus {
  execution_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  started_at: string;
  completed_at?: string;
  current_agent?: string;
  current_agent_name?: string;
  progress_percent: number;
  thoughts: AgentThought[];
  analysis_mode: string;
  target_backhaul_type?: string;
  upgrade_analysis?: UpgradeImpactAnalysis;
  hardware_compatibility?: HardwareCompatibilityReport;
  datacenter_analysis?: DatacenterAnalysis;
  result?: {
    trend_direction?: string;
    growth_rate_percent_per_month?: number;
    current_tower_utilization?: number;
    current_dc_utilization?: number;
    total_throughput_gbps?: number;
    forecasts?: CapacityForecast[];
    datacenter_forecasts?: DatacenterForecast[];
    bandwidth_bottlenecks?: BandwidthBottleneck[];
    capacity_constraints?: CapacityConstraint[];
    analysis_summary?: string;
    recommendations?: string[];
    upgrade_impact?: UpgradeImpactAnalysis;
    hardware_compatibility?: HardwareCompatibilityReport;
  };
  error?: string;
}

export async function startAgenticCapacityPlanning(
  request: AgenticCapacityPlanningRequest
): Promise<AgenticCapacityPlanningStartResponse> {
  return apiRequest('/capacity-planning/agentic/start', {
    method: 'POST',
    body: JSON.stringify(request),
  });
}

export async function getAgenticCapacityPlanningStatus(
  executionId: string
): Promise<AgenticCapacityPlanningStatus> {
  return apiRequest(`/capacity-planning/agentic/${executionId}`);
}


// ===== DC/EQUIPMENT CAPACITY SUMMARY =====

export interface ComponentCapacitySummary {
  component_type: string;
  total_count: number;
  avg_utilization_percent: number;
  max_utilization_percent: number;
  critical_count: number;
  high_count: number;
  avg_cpu_utilization: number;
  avg_memory_utilization: number;
  trend_direction: string;
  avg_growth_rate_per_month: number;
  projected_days_to_threshold: number | null;
}

export interface DCCapacitySummary {
  dc_id: string;
  name: string;
  city: string;
  region: string;
  status: string;
  tier: string;
  power_capacity_mw: number;
  current_power_mw: number;
  power_utilization_percent: number;
  cooling_capacity_mw: number;
  pue: number;
  total_rack_units: number;
  used_rack_units: number;
  rack_utilization_percent: number;
  network_uplinks_gbps: number;
  network_utilization_percent: number;
  avg_cpu_utilization: number;
  avg_memory_utilization: number;
  avg_storage_utilization: number;
  total_components: number;
  components_by_type: Record<string, number>;
  growth_rate_per_month: number;
  upgrade_priority: string;
}

export interface DCEquipmentCapacitySummaryResponse {
  timestamp: string;
  total_datacenters: number;
  total_components: number;
  avg_power_utilization: number;
  avg_rack_utilization: number;
  avg_network_utilization: number;
  datacenters: DCCapacitySummary[];
  component_summaries: ComponentCapacitySummary[];
  overall_health_score: number;
  critical_issues: string[];
  upgrade_priorities: Array<{
    dc_id: string;
    name: string;
    city: string;
    priority: string;
    max_utilization: number;
    reason: string;
  }>;
}

export async function getDCEquipmentCapacity(): Promise<DCEquipmentCapacitySummaryResponse> {
  return apiRequest('/capacity-planning/dc-equipment-summary');
}
