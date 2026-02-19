/**
 * TypeScript types for Graph RAG features
 */

export interface GraphQueryRequest {
  question: string;
}

export interface GraphQueryResponse {
  answer: string;
  intent: string;
  entities?: Record<string, any>;
  graph_context?: Record<string, any>;
  sources: string[];
}

export interface ImpactAnalysisResponse {
  tower_id: string;
  affected_neighbors: NeighborInfo[];
  neighbor_count: number;
  shared_infrastructure: SharedInfrastructure[];
  active_alerts_on_neighbors: NeighborAlert[];
  estimated_affected_users: number;
  sla_risk: string;
  error?: string;
}

export interface NeighborInfo {
  tower_id: string;
  status: string;
  capacity?: number;
  sla_tier?: string;
  city?: string;
  hop_distance?: number;
}

export interface SharedInfrastructure {
  dc_id?: string;
  dc_name?: string;
  core_type?: string[];
  affected_towers?: string[];
}

export interface NeighborAlert {
  alert_id: string;
  type: string;
  severity: string;
  affected_tower: string;
}

export interface SimilarIncident {
  alert_id?: string;
  type?: string;
  severity?: string;
  title?: string;
  description?: string;
  resolved_at?: string;
  tower_id?: string;
  resolution_action?: string;
  effectiveness?: number;
  root_cause?: string;
  analysis_confidence?: number;
}

export interface ResolutionPattern {
  action_type?: string;
  avg_effectiveness?: number;
  usage_count?: number;
  regions?: string[];
}

export interface GraphStats {
  node_counts: Record<string, number>;
  relationship_counts: Record<string, number>;
  total_nodes: number;
  total_relationships: number;
  error?: string;
}

export interface GraphHealth {
  status: string;
  connected: boolean;
  uri?: string;
  error?: string;
}

export interface CascadeFailureResponse {
  tower_id: string;
  cascade_paths: CascadePath[];
  total_at_risk: number;
  error?: string;
}

export interface CascadePath {
  source_tower: string;
  source_status: string;
  core_element?: {
    type: string[];
    id: Record<string, any>;
  };
  dependent_towers: {
    tower_id: string;
    status: string;
    city: string;
  }[];
}

export interface TopologySubgraph {
  nodes: TopologyNode[];
  edges: TopologyEdge[];
  error?: string;
}

export interface TopologyNode {
  id: string;
  labels: string[];
  properties: Record<string, any>;
}

export interface TopologyEdge {
  id: string;
  type: string;
  start: string;
  end: string;
}
