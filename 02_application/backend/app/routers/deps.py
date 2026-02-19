"""Shared dependencies for API routers."""
import logging

from slowapi import Limiter
from slowapi.util import get_remote_address

logger = logging.getLogger(__name__)

# Rate limiting configuration (single instance shared across app)
limiter = Limiter(key_func=get_remote_address)

# Global LLM pause state (separate from data generation pause)
llm_paused = False


def safe_error_response(e: Exception, context: str = "operation") -> str:
    """Log the full error but return a sanitized message to the client"""
    logger.error(f"{context} failed: {str(e)}", exc_info=True)
    return f"An error occurred during {context}. Please try again."
