"""
Embedding Service - Multi-provider embedding generation for the Graph RAG system.

Generates vector embeddings for alerts, analyses, and resolution patterns,
then stores them in Neo4j native vector indexes for semantic search.

Supported providers (reuses existing LLM config):
- OpenAI: text-embedding-3-small (1536 dims)
- Cloudera/Custom: /embeddings endpoint of configured URL
- Ollama: nomic-embed-text (768 dims)
- Local fallback: sentence-transformers/all-MiniLM-L6-v2 (384 dims)
"""

import logging
from typing import List, Dict, Any, Optional

import httpx

from .config import settings
from .graph_service import graph_service

logger = logging.getLogger(__name__)

# Lazy-loaded local model
_local_model = None
_local_model_loaded = False


def _get_local_model():
    """Lazy-load the local sentence-transformers model."""
    global _local_model, _local_model_loaded
    if _local_model_loaded:
        return _local_model
    try:
        from sentence_transformers import SentenceTransformer
        _local_model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("Loaded local embedding model: all-MiniLM-L6-v2 (384 dims)")
    except Exception as e:
        logger.warning(f"Could not load local embedding model: {e}")
        _local_model = None
    _local_model_loaded = True
    return _local_model


class EmbeddingService:
    """Generates embeddings from multiple providers and stores them in Neo4j."""

    def __init__(self):
        self._http_client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(timeout=30.0)
        return self._http_client

    async def close(self):
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()

    # ------------------------------------------------------------------
    # Core embedding generation
    # ------------------------------------------------------------------

    async def generate_embedding(
        self, text: str, llm_config: Optional[Dict[str, Any]] = None
    ) -> Optional[List[float]]:
        """Generate an embedding for a single text string.

        Tries providers in order of preference based on config:
        1. OpenAI embeddings API
        2. Cloudera/Custom embeddings endpoint
        3. Ollama embeddings
        4. Local sentence-transformers (synchronous fallback)
        """
        if not text or not text.strip():
            return None

        # Truncate to ~500 tokens (~2000 chars) - alerts are small
        text = text[:2000].strip()

        if llm_config:
            provider = llm_config.get("provider", "").lower()

            if provider == "openai" and llm_config.get("api_key"):
                result = await self._embed_openai(text, llm_config)
                if result:
                    return result

            if provider in ("cloudera", "custom") and llm_config.get("endpoint_url"):
                result = await self._embed_custom(text, llm_config)
                if result:
                    return result

            if provider == "ollama":
                endpoint = llm_config.get("endpoint_url", "http://localhost:11434")
                result = await self._embed_ollama(text, endpoint)
                if result:
                    return result

        # Fallback: local model
        return self._embed_local(text)

    async def generate_embeddings_batch(
        self, texts: List[str], llm_config: Optional[Dict[str, Any]] = None
    ) -> List[Optional[List[float]]]:
        """Generate embeddings for a batch of texts."""
        results = []
        for text in texts:
            emb = await self.generate_embedding(text, llm_config)
            results.append(emb)
        return results

    # ------------------------------------------------------------------
    # Provider implementations
    # ------------------------------------------------------------------

    async def _embed_openai(self, text: str, config: Dict[str, Any]) -> Optional[List[float]]:
        """Generate embedding via OpenAI API."""
        try:
            client = await self._get_client()
            response = await client.post(
                "https://api.openai.com/v1/embeddings",
                headers={
                    "Authorization": f"Bearer {config['api_key']}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "text-embedding-3-small",
                    "input": text,
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["data"][0]["embedding"]
        except Exception as e:
            logger.debug(f"OpenAI embedding failed: {e}")
            return None

    async def _embed_custom(self, text: str, config: Dict[str, Any]) -> Optional[List[float]]:
        """Generate embedding via Cloudera/Custom endpoint."""
        try:
            endpoint = config["endpoint_url"].rstrip("/")
            # Try /embeddings endpoint
            url = f"{endpoint}/embeddings"

            headers = {"Content-Type": "application/json"}
            if config.get("api_key"):
                headers["Authorization"] = f"Bearer {config['api_key']}"
            elif config.get("jwt_token"):
                headers["Authorization"] = f"Bearer {config['jwt_token']}"

            client = await self._get_client()
            response = await client.post(
                url,
                headers=headers,
                json={"input": text, "model": config.get("model_name", "")},
            )
            response.raise_for_status()
            data = response.json()

            # Handle different response formats
            if "data" in data and data["data"]:
                return data["data"][0].get("embedding")
            if "embedding" in data:
                return data["embedding"]
            return None
        except Exception as e:
            logger.debug(f"Custom embedding failed: {e}")
            return None

    async def _embed_ollama(self, text: str, endpoint: str) -> Optional[List[float]]:
        """Generate embedding via Ollama API."""
        try:
            url = f"{endpoint.rstrip('/')}/api/embeddings"
            client = await self._get_client()
            response = await client.post(
                url,
                json={"model": "nomic-embed-text", "prompt": text},
            )
            response.raise_for_status()
            data = response.json()
            return data.get("embedding")
        except Exception as e:
            logger.debug(f"Ollama embedding failed: {e}")
            return None

    def _embed_local(self, text: str) -> Optional[List[float]]:
        """Generate embedding using local sentence-transformers model."""
        model = _get_local_model()
        if model is None:
            return None
        try:
            embedding = model.encode(text, show_progress_bar=False)
            return embedding.tolist()
        except Exception as e:
            logger.debug(f"Local embedding failed: {e}")
            return None

    # ------------------------------------------------------------------
    # Batch embed & store in Neo4j
    # ------------------------------------------------------------------

    async def embed_and_store_alerts(
        self, alert_dicts: List[Dict[str, Any]], llm_config: Optional[Dict[str, Any]] = None
    ) -> int:
        """Generate embeddings for alerts and store them in Neo4j."""
        if not graph_service.available:
            return 0

        count = 0
        for alert in alert_dicts:
            text = self._build_alert_text(alert)
            embedding = await self.generate_embedding(text, llm_config)
            if embedding:
                self._store_alert_embedding(alert["alert_id"], embedding)
                count += 1
        logger.info(f"Stored embeddings for {count}/{len(alert_dicts)} alerts")
        return count

    async def embed_and_store_analyses(
        self, analysis_dicts: List[Dict[str, Any]], llm_config: Optional[Dict[str, Any]] = None
    ) -> int:
        """Generate embeddings for analyses and store them in Neo4j."""
        if not graph_service.available:
            return 0

        count = 0
        for analysis in analysis_dicts:
            text = self._build_analysis_text(analysis)
            embedding = await self.generate_embedding(text, llm_config)
            if embedding:
                self._store_analysis_embedding(analysis["analysis_id"], embedding)
                count += 1
        logger.info(f"Stored embeddings for {count}/{len(analysis_dicts)} analyses")
        return count

    # ------------------------------------------------------------------
    # Text builders
    # ------------------------------------------------------------------

    @staticmethod
    def _build_alert_text(alert: Dict[str, Any]) -> str:
        """Build searchable text from alert data."""
        parts = []
        if alert.get("title"):
            parts.append(alert["title"])
        if alert.get("description"):
            parts.append(alert["description"])
        if alert.get("type"):
            parts.append(f"Alert type: {alert['type']}")
        if alert.get("root_cause"):
            parts.append(f"Root cause: {alert['root_cause']}")
        return " | ".join(parts) or "Unknown alert"

    @staticmethod
    def _build_analysis_text(analysis: Dict[str, Any]) -> str:
        """Build searchable text from analysis data."""
        parts = []
        if analysis.get("summary"):
            parts.append(analysis["summary"])
        if analysis.get("root_cause"):
            parts.append(f"Root cause: {analysis['root_cause']}")
        if analysis.get("recommendations"):
            recs = analysis["recommendations"]
            if isinstance(recs, list):
                parts.append("Recommendations: " + "; ".join(recs[:5]))
        return " | ".join(parts) or "Unknown analysis"

    # ------------------------------------------------------------------
    # Neo4j storage helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _store_alert_embedding(alert_id: str, embedding: List[float]):
        """Store embedding on Alert node in Neo4j."""
        try:
            with graph_service._driver.session(database=settings.NEO4J_DATABASE) as session:
                session.run(
                    "MATCH (a:Alert {alert_id: $alert_id}) SET a.embedding = $embedding",
                    alert_id=alert_id, embedding=embedding,
                )
        except Exception as e:
            logger.debug(f"Failed to store alert embedding: {e}")

    @staticmethod
    def _store_analysis_embedding(analysis_id: str, embedding: List[float]):
        """Store embedding on AIAnalysis node in Neo4j."""
        try:
            with graph_service._driver.session(database=settings.NEO4J_DATABASE) as session:
                session.run(
                    "MATCH (a:AIAnalysis {analysis_id: $analysis_id}) SET a.embedding = $embedding",
                    analysis_id=analysis_id, embedding=embedding,
                )
        except Exception as e:
            logger.debug(f"Failed to store analysis embedding: {e}")


# Module-level singleton
embedding_service = EmbeddingService()
