import React, { useState, useCallback } from 'react';
import { Search, Send, Loader2, Network, AlertCircle } from 'lucide-react';
import { queryGraph, getGraphHealth } from '../../services/graphService';
import type { GraphQueryResponse, GraphHealth } from '../../types/graph';

const EXAMPLE_QUESTIONS = [
  'What towers are neighbors of TWR-01-0042?',
  'How do we usually fix CELL_OUTAGE alerts?',
  'What is the impact if TWR-01-0001 goes down?',
  'Show me active critical alerts',
  'What resolution patterns work best for HIGH_LATENCY?',
];

const GraphQueryPanel: React.FC = () => {
  const [question, setQuestion] = useState('');
  const [response, setResponse] = useState<GraphQueryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [health, setHealth] = useState<GraphHealth | null>(null);

  const checkHealth = useCallback(async () => {
    try {
      const h = await getGraphHealth();
      setHealth(h);
    } catch {
      setHealth({ status: 'unavailable', connected: false });
    }
  }, []);

  React.useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  const handleSubmit = useCallback(async (q?: string) => {
    const queryText = q || question;
    if (!queryText.trim()) return;

    setLoading(true);
    setError(null);
    setResponse(null);

    try {
      const result = await queryGraph(queryText);
      setResponse(result);
    } catch (e: any) {
      setError(e.message || 'Failed to query knowledge graph');
    } finally {
      setLoading(false);
    }
  }, [question]);

  return (
    <div className="bg-gray-800 rounded-lg p-4 space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Network className="w-5 h-5 text-purple-400" />
          <h3 className="text-white font-semibold">Knowledge Graph Q&A</h3>
        </div>
        {health && (
          <span className={`text-xs px-2 py-1 rounded ${
            health.connected ? 'bg-green-900 text-green-300' : 'bg-red-900 text-red-300'
          }`}>
            {health.connected ? 'Connected' : 'Disconnected'}
          </span>
        )}
      </div>

      {/* Question input */}
      <div className="flex gap-2">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSubmit()}
            placeholder="Ask about the network..."
            className="w-full bg-gray-700 text-white rounded-lg pl-10 pr-4 py-2 text-sm
                       placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-purple-500"
          />
        </div>
        <button
          onClick={() => handleSubmit()}
          disabled={loading || !question.trim()}
          className="bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 text-white
                     rounded-lg px-4 py-2 flex items-center gap-2 text-sm transition-colors"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          Ask
        </button>
      </div>

      {/* Example questions */}
      <div className="flex flex-wrap gap-2">
        {EXAMPLE_QUESTIONS.map((eq) => (
          <button
            key={eq}
            onClick={() => {
              setQuestion(eq);
              handleSubmit(eq);
            }}
            className="text-xs bg-gray-700 hover:bg-gray-600 text-gray-300 rounded-full
                       px-3 py-1 transition-colors"
          >
            {eq}
          </button>
        ))}
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 text-red-400 text-sm bg-red-900/20 rounded-lg p-3">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          {error}
        </div>
      )}

      {/* Response */}
      {response && (
        <div className="space-y-3">
          <div className="bg-gray-700 rounded-lg p-4">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs bg-purple-900 text-purple-300 px-2 py-0.5 rounded">
                Intent: {response.intent}
              </span>
              {response.sources.length > 0 && (
                <span className="text-xs text-gray-400">
                  {response.sources.length} source{response.sources.length !== 1 ? 's' : ''}
                </span>
              )}
            </div>
            <p className="text-gray-200 text-sm whitespace-pre-wrap">{response.answer}</p>
          </div>

          {/* Sources */}
          {response.sources.length > 0 && (
            <div className="text-xs text-gray-400">
              <span className="font-medium">Sources: </span>
              {response.sources.map((s, i) => (
                <span key={s}>
                  {i > 0 && ', '}
                  <span className="text-gray-500">{s}</span>
                </span>
              ))}
            </div>
          )}

          {/* Entity extraction */}
          {response.entities && Object.keys(response.entities).length > 0 && (
            <div className="text-xs text-gray-400">
              <span className="font-medium">Extracted: </span>
              {Object.entries(response.entities).map(([key, val]) => (
                <span key={key} className="mr-3">
                  {key}: <span className="text-gray-300">{JSON.stringify(val)}</span>
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default GraphQueryPanel;
