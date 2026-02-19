/**
 * Graph RAG API Client - Provides access to knowledge graph endpoints
 * for natural language Q&A, impact analysis, and similar incidents.
 */

import { systemSettingsService } from './systemSettingsService';
import type {
  GraphQueryResponse,
  ImpactAnalysisResponse,
  SimilarIncident,
  ResolutionPattern,
  GraphStats,
  GraphHealth,
  CascadeFailureResponse,
  TopologySubgraph,
} from '../types/graph';

function getApiBaseUrl(): string {
  return systemSettingsService.getBackendUrl();
}

async function graphRequest<T>(
  endpoint: string,
  options: RequestInit = {},
  timeout: number = 60000
): Promise<T> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  try {
    const API_V1 = `${getApiBaseUrl()}/api/v1/graph`;
    const response = await fetch(`${API_V1}${endpoint}`, {
      ...options,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(options.headers || {}),
      },
    });

    if (!response.ok) {
      const errorText = await response.text().catch(() => 'Unknown error');
      throw new Error(`Graph API error ${response.status}: ${errorText}`);
    }

    return await response.json();
  } finally {
    clearTimeout(timeoutId);
  }
}

// ------------------------------------------------------------------
// Health & Stats
// ------------------------------------------------------------------

export async function getGraphHealth(): Promise<GraphHealth> {
  return graphRequest<GraphHealth>('/health');
}

export async function getGraphStats(): Promise<GraphStats> {
  return graphRequest<GraphStats>('/stats');
}

// ------------------------------------------------------------------
// Natural Language Q&A
// ------------------------------------------------------------------

export async function queryGraph(question: string): Promise<GraphQueryResponse> {
  return graphRequest<GraphQueryResponse>('/query', {
    method: 'POST',
    body: JSON.stringify({ question }),
  }, 120000); // 2 minute timeout for LLM queries
}

// ------------------------------------------------------------------
// Alert Analysis
// ------------------------------------------------------------------

export async function analyzeAlertWithGraph(alertId: string): Promise<{
  alert_id: string;
  tower_id?: string;
  graph_context?: Record<string, any>;
  formatted_context?: string;
}> {
  return graphRequest(`/analyze-alert/${alertId}`, {
    method: 'POST',
  }, 60000);
}

// ------------------------------------------------------------------
// Impact Analysis
// ------------------------------------------------------------------

export async function getImpactAnalysis(towerId: string): Promise<ImpactAnalysisResponse> {
  return graphRequest<ImpactAnalysisResponse>(`/impact/${towerId}`);
}

export async function getCascadeFailure(towerId: string): Promise<CascadeFailureResponse> {
  return graphRequest<CascadeFailureResponse>(`/cascade/${towerId}`);
}

// ------------------------------------------------------------------
// Topology
// ------------------------------------------------------------------

export async function getTopologySubgraph(
  towerId: string,
  depth: number = 2
): Promise<TopologySubgraph> {
  return graphRequest<TopologySubgraph>(`/topology/${towerId}?depth=${depth}`);
}

// ------------------------------------------------------------------
// Similar Incidents
// ------------------------------------------------------------------

export async function getSimilarIncidents(
  alertId: string,
  limit: number = 5
): Promise<SimilarIncident[]> {
  return graphRequest<SimilarIncident[]>(`/similar-incidents/${alertId}?limit=${limit}`);
}

// ------------------------------------------------------------------
// Resolution Patterns
// ------------------------------------------------------------------

export async function getResolutionPatterns(
  alertType: string,
  region?: string,
  limit: number = 10
): Promise<ResolutionPattern[]> {
  let url = `/resolution-patterns?alert_type=${encodeURIComponent(alertType)}&limit=${limit}`;
  if (region) {
    url += `&region=${encodeURIComponent(region)}`;
  }
  return graphRequest<ResolutionPattern[]>(url);
}

// ------------------------------------------------------------------
// Sync
// ------------------------------------------------------------------

export async function triggerGraphSync(): Promise<Record<string, any>> {
  return graphRequest('/sync', { method: 'POST' }, 300000); // 5 minute timeout
}
