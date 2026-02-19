import { useState, useEffect, useCallback, lazy, Suspense } from 'react';
import { Activity, Settings, Loader2, Pause, Play } from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from './shared/Tabs';
import BackendSetup from './BackendSetup';

// Lazy load tab components for faster initial render
const MapDashboard = lazy(() => import('./dashboard/MapDashboard'));
const ArchitectureView = lazy(() => import('./dashboard/ArchitectureView'));
const NOCOperationsView = lazy(() => import('./dashboard/NOCOperationsView'));
const CoreNetworkView = lazy(() => import('./dashboard/CoreNetworkView'));
const AgentStudioView = lazy(() => import('./dashboard/AgentStudioView'));
const DigitalTwinView = lazy(() => import('./dashboard/DigitalTwinView'));
const ExecutiveView = lazy(() => import('./dashboard/ExecutiveView'));
const AISettingsPanel = lazy(() => import('./panels/AISettingsPanel'));
const GraphQueryPanel = lazy(() => import('./panels/GraphQueryPanel'));
const ImpactAnalysisPanel = lazy(() => import('./panels/ImpactAnalysisPanel'));
const CascadeFailurePanel = lazy(() => import('./panels/CascadeFailurePanel'));
const GraphStatsBar = lazy(() => import('./panels/GraphStatsBar'));

// Loading fallback for lazy-loaded components
const TabLoadingFallback = () => (
  <div className="flex items-center justify-center h-64 bg-gray-800 rounded-lg">
    <div className="flex items-center gap-3 text-gray-400">
      <Loader2 className="w-6 h-6 animate-spin" />
      <span>Loading view...</span>
    </div>
  </div>
);
import { TimeRangeSelector, type TimeRange, timeRangeToHours } from './shared/TimeRangeSelector';
import {
  getCellTowers,
  getActiveAlerts,
  getAllActions,
  getRecentKPIMetrics,
  insertAntennaSensors,
  insertWeatherData,
  insertEnvSensors,
  insertEquipmentSensors,
  clearAllInMemoryData,
  loadFromBackend,
  isBackendEnabled,
  refreshFromBackend,
  fetchHistoricalKPIs,
} from '@/services/memoryStore';
import { generateSensorDataBatch } from '@/services/sensorDataGenerator';
import { CellTower, Alert, SelfHealingAction } from '@/types';
import { AIInsight, AIActionPlan, CrewDispatch } from '@/types/llm';
import { UPDATE_INTERVALS } from '@/constants';
import { dataFlowTracker, DataFlowMetrics } from '@/services/dataFlowMetrics';
import { llmService } from '@/services/llmService';
import { crewDispatchService } from '@/services/crewDispatchService';
import { getAIInsights, getAIActionPlans } from '@/services/apiClient';
import { systemSettingsService } from '@/services/systemSettingsService';
import { pauseSystem, resumeSystem, getSystemStatus } from '@/services/apiClient';

const Dashboard = () => {
  // Backend setup gate - show configuration page if no backend URL is configured
  const [needsSetup, setNeedsSetup] = useState(() => !systemSettingsService.isBackendConfigured());

  const handleBackendConfigured = useCallback(() => {
    setNeedsSetup(false);
    setLoading(true);
    setLoadingMessage('Connecting to backend...');
  }, []);

  const [loading, setLoading] = useState(true);
  const [loadingMessage, setLoadingMessage] = useState('Initializing...');
  const [error, setError] = useState<string | null>(null);
  const [towers, setTowers] = useState<CellTower[]>([]);
  const [archMetrics, setArchMetrics] = useState<DataFlowMetrics | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [actions, setActions] = useState<SelfHealingAction[]>([]);
  const [aiInsights, setAiInsights] = useState<AIInsight[]>([]);
  const [aiActionPlans, setAiActionPlans] = useState<AIActionPlan[]>([]);
  const [crewDispatches, setCrewDispatches] = useState<CrewDispatch[]>([]);
  const [showSettings, setShowSettings] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [selectedProvider, setSelectedProvider] = useState<string | null>(null);
  const [timeRange, setTimeRange] = useState<TimeRange>('1h');
  const [timeRangeLoading, setTimeRangeLoading] = useState(false);

  // System pause state - when true, data generation and LLM queries are paused
  const [systemPaused, setSystemPaused] = useState(false);
  const [pauseLoading, setPauseLoading] = useState(false);

  useEffect(() => {
    // Don't try to connect if backend URL is not configured yet
    if (needsSetup) {
      setLoading(false);
      return;
    }

    const initialize = async () => {
      try {
        let currentTowers: CellTower[];

        // Load system settings first (determines backend URL)
        setLoadingMessage('Loading system settings...');
        await systemSettingsService.loadSettings();

        // Connect to backend - retry with fast initial attempts
        let backendLoaded = false;
        let retryCount = 0;
        const maxRetries = 30; // Try for up to ~30 seconds (30 * 1s timeout)

        while (!backendLoaded && retryCount < maxRetries) {
          if (retryCount === 0) {
            setLoadingMessage('Connecting to backend...');
          } else {
            setLoadingMessage(`Connecting to backend... (attempt ${retryCount + 1})`);
          }

          backendLoaded = await loadFromBackend();

          if (!backendLoaded) {
            retryCount++;
            console.log(`⚠️ Backend not available, retrying in 1 second... (attempt ${retryCount}/${maxRetries})`);
            await new Promise(resolve => setTimeout(resolve, 1000));
          }
        }

        if (!backendLoaded) {
          // If no explicit URL was configured (using relative path default),
          // the backend likely isn't co-hosted — show setup page so user can enter the URL.
          if (!systemSettingsService.hasExplicitUrl()) {
            console.log('⚠️ Relative URL failed — prompting for backend URL');
            setNeedsSetup(true);
            setLoading(false);
            return;
          }
          throw new Error('Unable to connect to backend after multiple attempts. Please ensure the backend server is running.');
        }

        // Successfully loaded from backend
        console.log('✅ Using backend data source');
        setLoadingMessage('Loading data from backend...');
        currentTowers = await getCellTowers();
        console.log(`Loaded ${currentTowers.length} towers from backend`);

        // Sensor data is now generated after initial render (deferred for faster startup)
        setTowers(currentTowers);

        // Initialize LLM service from backend (or localStorage as fallback)
        try {
          const initialized = await llmService.initializeFromBackend();
          if (initialized) {
            console.log('✅ LLM service initialized from backend');
          } else {
            console.log('ℹ️ LLM service not configured');
          }
        } catch (err) {
          console.error('Failed to initialize LLM service:', err);
        }

        setLoadingMessage('Starting real-time monitoring...');
        setLoading(false);
      } catch (err) {
        console.error('Initialization error:', err);
        setError('Failed to initialize application');
        setLoading(false);
      }
    };

    initialize();
  }, [needsSetup]);

  // Deferred sensor data generation - runs after initial render for faster startup
  useEffect(() => {
    if (loading || towers.length === 0) return;

    // Use setTimeout to defer sensor generation, allowing UI to render first
    const timeoutId = setTimeout(() => {
      console.log(`🔧 Generating sensor data for ${towers.length} towers (deferred)...`);
      const sensorBatch = generateSensorDataBatch(towers, new Date());
      insertAntennaSensors(sensorBatch.antennaSensors);
      insertWeatherData(sensorBatch.weatherData);
      insertEnvSensors(sensorBatch.environmentalSensors);
      insertEquipmentSensors(sensorBatch.equipmentSensors);
      console.log(`✅ Sensor data generation complete`);
    }, 100);

    return () => clearTimeout(timeoutId);
  }, [loading, towers.length]);

  // Handle time range changes - fetch historical data on-demand
  const handleTimeRangeChange = async (newRange: TimeRange) => {
    if (newRange === timeRange) return;

    setTimeRange(newRange);

    // Only fetch more data if expanding the time range
    const newHours = timeRangeToHours(newRange);
    const currentHours = timeRangeToHours(timeRange);

    if (newHours > currentHours && isBackendEnabled()) {
      setTimeRangeLoading(true);
      console.log(`📈 Time range expanded from ${timeRange} to ${newRange}, fetching more data...`);

      try {
        await fetchHistoricalKPIs(newHours);
      } catch (error) {
        console.error('Failed to fetch historical data:', error);
      } finally {
        setTimeRangeLoading(false);
      }
    }
  };

  // Handle pause/resume toggle for data generation and LLM queries
  const handleTogglePause = async () => {
    setPauseLoading(true);
    try {
      if (systemPaused) {
        await resumeSystem({ dataGeneration: true, llm: true });
        setSystemPaused(false);
        console.log('▶️ System RESUMED - data generation and AI analysis active');
      } else {
        await pauseSystem({ dataGeneration: true, llm: true });
        setSystemPaused(true);
        console.log('⏸️ System PAUSED - data generation and AI analysis stopped');
      }
    } catch (error) {
      console.error('Failed to toggle system pause:', error);
    } finally {
      setPauseLoading(false);
    }
  };

  // Fetch initial system status after loading
  useEffect(() => {
    if (loading || needsSetup) return;

    const fetchSystemStatus = async () => {
      try {
        const status = await getSystemStatus();
        const isPaused = status.data_generation.paused || status.llm.paused;
        setSystemPaused(isPaused);
        if (isPaused) {
          console.log('⏸️ System is currently PAUSED');
        }
      } catch (error) {
        // Backend might not support this endpoint yet, that's okay
        console.debug('Could not fetch system status:', error);
      }
    };

    fetchSystemStatus();
  }, [loading]);

  // Backend refresh interval - fetch from backend every 5 seconds
  useEffect(() => {
    if (loading || needsSetup || !isBackendEnabled()) return;

    const refreshBackendData = async () => {
      try {
        await refreshFromBackend();
        // Also update towers if they changed
        const updatedTowers = await getCellTowers();
        if (updatedTowers.length > 0 && updatedTowers.length !== towers.length) {
          setTowers(updatedTowers);
        }
      } catch (error) {
        console.error('Backend refresh error:', error);
      }
    };

    refreshBackendData();
    const backendInterval = setInterval(refreshBackendData, 5000); // Refresh from backend every 5 seconds

    return () => clearInterval(backendInterval);
  }, [loading, towers.length]);

  // Update architecture metrics, alerts, and actions periodically (fast UI updates)
  useEffect(() => {
    if (loading || needsSetup) return;

    const updateData = async () => {
      // Reduced KPI fetch limit to prevent memory bloat
      const [kpiMetrics, activeAlerts, recentActions] = await Promise.all([
        getRecentKPIMetrics(200), // Reduced from 1000 - enough for UI display
        getActiveAlerts(),
        getAllActions(),
      ]);

      // Debug: log action statuses and remediation steps
      const statusCounts = recentActions.reduce((acc, a) => {
        acc[a.status] = (acc[a.status] || 0) + 1;
        return acc;
      }, {} as Record<string, number>);
      const withSteps = recentActions.filter(a => (a.remediation_steps?.length ?? 0) > 0);
      const inProgressWithSteps = withSteps.filter(a => a.status === 'in_progress');
      if (inProgressWithSteps.length > 0) {
        const sample = inProgressWithSteps[0];
        console.log('📊 Dashboard actions:', statusCounts, `| In-progress w/steps: ${inProgressWithSteps.length}`,
          `| Sample steps: ${sample.remediation_steps?.length}, currentStep: ${sample.current_step_index}`);
      } else {
        console.log('📊 Dashboard actions by status:', statusCounts);
      }

      const metrics = dataFlowTracker.getMetrics(kpiMetrics, activeAlerts, recentActions, towers.length);
      setArchMetrics(metrics);
      setAlerts(activeAlerts);
      setActions(recentActions);

      // Update sensor data periodically (every 5 updates = ~5 seconds with 1s interval)
      // Only update affected towers to keep it lightweight
      if (Math.random() < 0.2) {
        const affectedTowerIds = new Set([
          ...activeAlerts.map(a => a.tower_id),
          ...recentActions.slice(0, 10).map(a => a.tower_id),
        ]);

        if (affectedTowerIds.size > 0) {
          const towersToUpdate = towers.filter(t => affectedTowerIds.has(t.tower_id));
          if (towersToUpdate.length > 0) {
            const sensorBatch = generateSensorDataBatch(towersToUpdate);
            insertAntennaSensors(sensorBatch.antennaSensors);
            insertWeatherData(sensorBatch.weatherData);
            insertEnvSensors(sensorBatch.environmentalSensors);
            insertEquipmentSensors(sensorBatch.equipmentSensors);
          }
        }
      }

      // Update AI UI state from backend
      try {
        // Fetch AI insights from backend (backend runs analysis autonomously)
        const insightsResponse = await getAIInsights({ limit: 50 });
        if (insightsResponse.items) {
          // Convert backend format to frontend AIInsight format
          const backendInsights: AIInsight[] = insightsResponse.items.map(item => ({
            id: item.insight_id || `insight-${item.id}`,
            type: (item.insight_type || 'pattern_detected') as AIInsight['type'],
            severity: (item.severity || 'info') as AIInsight['severity'],
            title: item.title,
            description: item.description,
            recommendation: item.recommendation,
            confidence: item.confidence,
            timestamp: new Date(item.created_at || Date.now()),
            affectedTowers: item.affected_tower_ids || [],
            relatedAlerts: item.related_alert_ids || [],
            metadata: item.metadata,
          }));
          setAiInsights(backendInsights);
        }

        // Fetch AI action plans from backend
        const plansResponse = await getAIActionPlans({ limit: 20 });
        if (plansResponse.items) {
          // Convert backend format to frontend AIActionPlan format
          const backendPlans: AIActionPlan[] = plansResponse.items.map(item => ({
            id: item.plan_id,
            triggeredBy: item.alert_id,
            timestamp: new Date(item.created_at),
            rootCause: item.root_cause,
            priority: (item.priority || 'medium') as AIActionPlan['priority'],
            status: (item.status || 'pending') as AIActionPlan['status'],
            steps: (item.steps || []).map((step, idx) => ({
              id: `step-${item.plan_id}-${idx}`,
              order: step.step_number || idx + 1,
              type: 'automated_healing' as const,
              description: step.description,
              status: (step.status || 'pending') as 'pending' | 'in_progress' | 'completed' | 'failed' | 'skipped',
              startTime: step.started_at ? new Date(step.started_at) : undefined,
              completionTime: step.completed_at ? new Date(step.completed_at) : undefined,
            })),
            executionStartTime: item.started_at ? new Date(item.started_at) : undefined,
            completionTime: item.completed_at ? new Date(item.completed_at) : undefined,
            confidence: 0.8, // Backend doesn't track confidence on plans, use default
            reasoning: item.failure_reason || '', // Use failure_reason if available
            affectedTowers: [item.tower_id],
          }));
          setAiActionPlans(backendPlans);
        }

        // Process crew dispatches (still frontend for now)
        crewDispatchService.processDispatches();
        crewDispatchService.cleanup();
        setCrewDispatches(crewDispatchService.getAllDispatches().slice(0, 20));
      } catch (error) {
        console.error('Failed to fetch AI data from backend:', error);
      }
    };

    updateData();
    const interval = setInterval(updateData, UPDATE_INTERVALS.UI_REFRESH);

    return () => clearInterval(interval);
  }, [loading, towers.length]);

  // NOTE: AI analysis and pattern analysis are now handled by the backend autonomously.
  // The frontend just fetches the results via getAIInsights() and getAIActionPlans() in the updateData function above.

  // Regenerate all data (60 days) via backend
  const handleRegenerateAllData = async () => {
    if (!confirm('This will delete all existing data and regenerate 60 days of historical data via the backend. This may take a few minutes. Continue?')) {
      return;
    }

    setRegenerating(true);

    try {
      // Import API functions
      const { generateTowers, generateHistoricalKPIs } = await import('@/services/apiClient');

      // Clear in-memory data first
      clearAllInMemoryData();

      setLoadingMessage('Regenerating tower data on backend...');

      // Generate fresh towers on backend (with regenerate=true to clear existing)
      await generateTowers(2000, undefined, true);

      setLoadingMessage('Generating 60 days of historical KPI data on backend... This may take a few minutes.');

      // Generate historical KPIs on backend
      await generateHistoricalKPIs(60, 60);

      setLoadingMessage('Loading fresh data from backend...');

      // Reload all data from backend
      await loadFromBackend();
      const freshTowers = await getCellTowers();
      setTowers(freshTowers);

      // Generate sensor data locally (backend doesn't provide sensor data)
      setLoadingMessage('Generating sensor data for all towers...');
      const sensorBatch = generateSensorDataBatch(freshTowers);
      insertAntennaSensors(sensorBatch.antennaSensors);
      insertWeatherData(sensorBatch.weatherData);
      insertEnvSensors(sensorBatch.environmentalSensors);
      insertEquipmentSensors(sensorBatch.equipmentSensors);

      setLoadingMessage('Data regeneration complete!');
      console.log('✅ All data regenerated successfully via backend');

      // Show success message briefly before continuing
      setTimeout(() => {
        setRegenerating(false);
        setLoadingMessage('');
      }, 1500);

    } catch (error) {
      console.error('Error regenerating data:', error);
      setError('Failed to regenerate data. Is the backend running?');
      setRegenerating(false);
    }
  };

  if (needsSetup) {
    return <BackendSetup onConfigured={handleBackendConfigured} />;
  }

  if (loading || regenerating) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center">
        <div className="text-center max-w-md">
          <div className="animate-spin rounded-full h-16 w-16 border-b-2 border-blue-500 mx-auto mb-4"></div>
          <p className="text-gray-300 text-lg mb-2">
            {regenerating ? 'Regenerating Data...' : 'Network Data Lakehouse'}
          </p>
          <p className="text-gray-400 text-sm mb-4">{loadingMessage}</p>
          <p className="text-gray-600 text-xs">
            Loading network data from backend...
          </p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center">
        <div className="text-center text-red-400">
          <p className="text-lg font-semibold">{error}</p>
          <p className="text-gray-500 text-sm mt-2">
            Current backend URL: {systemSettingsService.getBackendUrl() || '(relative — no URL configured)'}
          </p>
          <div className="flex gap-3 justify-center mt-4">
            <button
              onClick={() => {
                setNeedsSetup(true);
                setError(null);
                setLoading(true);
              }}
              className="px-4 py-2 bg-gray-700 text-white rounded hover:bg-gray-600"
            >
              Change URL
            </button>
            <button
              onClick={() => setShowSettings(true)}
              className="px-4 py-2 bg-gray-700 text-white rounded hover:bg-gray-600 flex items-center gap-2"
            >
              <Settings className="w-4 h-4" />
              Settings
            </button>
            <button
              onClick={() => window.location.reload()}
              className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
            >
              Retry
            </button>
          </div>
        </div>
        {showSettings && (
          <Suspense fallback={<TabLoadingFallback />}>
            <AISettingsPanel
              onClose={() => setShowSettings(false)}
              onRegenerateData={handleRegenerateAllData}
            />
          </Suspense>
        )}
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-900">
      <header className="bg-gray-800 shadow-lg border-b border-gray-700">
        <div className="max-w-full mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-white">
                {selectedProvider ? `${selectedProvider} Data Lakehouse` : 'Network Data Lakehouse'}
              </h1>
              <p className="text-sm text-gray-400 mt-1">
                AI-Powered Network Monitoring & Automated Remediation
              </p>
            </div>
            <div className="flex items-center gap-4 text-sm text-gray-400">
              <div className="flex items-center gap-2">
                <div className="relative">
                  <Activity className="w-4 h-4 text-green-500" />
                  <div className="absolute -top-0.5 -right-0.5 w-2 h-2 bg-green-500 rounded-full animate-pulse" />
                </div>
                <span className="font-medium text-green-500">Live</span>
              </div>
              <span className="text-gray-600">•</span>
              <span className="text-gray-300">{towers.length} Towers</span>
              <span className="text-gray-600">•</span>
              <TimeRangeSelector
                value={timeRange}
                onChange={handleTimeRangeChange}
                loading={timeRangeLoading}
              />
              {/* Pause/Resume System Button */}
              <button
                onClick={handleTogglePause}
                disabled={pauseLoading}
                className={`flex items-center gap-2 px-3 py-1.5 rounded-md transition-colors ${
                  systemPaused
                    ? 'bg-yellow-600 hover:bg-yellow-500 text-white'
                    : 'bg-gray-700 hover:bg-gray-600 text-gray-300'
                } ${pauseLoading ? 'opacity-50 cursor-not-allowed' : ''}`}
                title={systemPaused ? 'Resume data generation & AI analysis' : 'Pause data generation & AI analysis (reduce GPU load)'}
              >
                {pauseLoading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : systemPaused ? (
                  <Play className="w-4 h-4" />
                ) : (
                  <Pause className="w-4 h-4" />
                )}
                <span className="text-sm font-medium">
                  {systemPaused ? 'Resume' : 'Pause'}
                </span>
              </button>
              <button
                onClick={() => setShowSettings(true)}
                className="p-2 text-gray-400 hover:text-white transition-colors rounded-md hover:bg-gray-700"
                title="AI Agent Settings"
              >
                <Settings className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <Tabs defaultValue="dashboard" className="w-full">
          <TabsList className="mb-6">
            <TabsTrigger value="dashboard">Global Network Dashboard</TabsTrigger>
            <TabsTrigger value="executive">Executive Summary</TabsTrigger>
            <TabsTrigger value="digital-twin">Digital Twin</TabsTrigger>
            <TabsTrigger value="core-network">Core Network (CHQ)</TabsTrigger>
            <TabsTrigger value="operations">Operations Center</TabsTrigger>
            <TabsTrigger value="architecture">Architecture & Data Flow</TabsTrigger>
            <TabsTrigger value="agent-studio">Cloudera Agent Studio</TabsTrigger>
            <TabsTrigger value="graph-rag">Graph Q&A</TabsTrigger>
          </TabsList>

          <TabsContent value="dashboard">
            <Suspense fallback={<TabLoadingFallback />}>
              <MapDashboard towers={towers} onProviderChange={setSelectedProvider} />
            </Suspense>
          </TabsContent>

          <TabsContent value="executive">
            <Suspense fallback={<TabLoadingFallback />}>
              <ExecutiveView />
            </Suspense>
          </TabsContent>

          <TabsContent value="digital-twin">
            <Suspense fallback={<TabLoadingFallback />}>
              <DigitalTwinView />
            </Suspense>
          </TabsContent>

          <TabsContent value="core-network">
            <Suspense fallback={<TabLoadingFallback />}>
              <CoreNetworkView />
            </Suspense>
          </TabsContent>

          <TabsContent value="operations">
            <Suspense fallback={<TabLoadingFallback />}>
              <NOCOperationsView
                alerts={alerts}
                actions={actions}
                towers={towers}
                aiInsights={aiInsights}
                aiActionPlans={aiActionPlans}
                crewDispatches={crewDispatches}
                onAlertClick={(alert) => {
                  console.log('Alert clicked:', alert.alert_id);
                }}
              />
            </Suspense>
          </TabsContent>

          <TabsContent value="architecture">
            <Suspense fallback={<TabLoadingFallback />}>
              <ArchitectureView towers={towers.length} metrics={archMetrics || undefined} />
            </Suspense>
          </TabsContent>

          <TabsContent value="agent-studio">
            <Suspense fallback={<TabLoadingFallback />}>
              <AgentStudioView />
            </Suspense>
          </TabsContent>

          <TabsContent value="graph-rag">
            <Suspense fallback={<TabLoadingFallback />}>
              <div className="space-y-6">
                <GraphStatsBar />
                <GraphQueryPanel />
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <ImpactAnalysisPanel />
                  <CascadeFailurePanel />
                </div>
              </div>
            </Suspense>
          </TabsContent>
        </Tabs>
      </main>

      {/* AI Settings Modal */}
      {showSettings && (
        <Suspense fallback={<TabLoadingFallback />}>
          <AISettingsPanel
            onClose={() => setShowSettings(false)}
            onRegenerateData={handleRegenerateAllData}
          />
        </Suspense>
      )}
    </div>
  );
};

export default Dashboard;
