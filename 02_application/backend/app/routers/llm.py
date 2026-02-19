"""LLM configuration, queue management, and completion endpoints."""
import logging
import time
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional

from ..config import settings
from ..database import get_db
from ..models import LLMConfigModel
from ..schemas import LLMConfig, LLMConfigCreate, LLMConfigUpdate
from .deps import safe_error_response

from ..llm_queue import llm_queue, LLMJob, JobStatus

logger = logging.getLogger(__name__)

router = APIRouter(tags=["LLM"])


def _prepare_llm_request(config, messages: list) -> tuple:
    """
    Prepare LLM request parameters based on provider config.
    Returns (api_url, headers, payload)
    """
    provider = config.provider.lower()

    if provider == 'openai':
        api_url = config.endpoint_url or "https://api.openai.com/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.api_key}"
        }
        payload = {
            "model": config.model_name or "gpt-4",
            "messages": messages,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens
        }

    elif provider == 'anthropic':
        api_url = config.endpoint_url or "https://api.anthropic.com/v1/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": config.api_key,
            "anthropic-version": "2023-06-01"
        }
        system_msg = next((m['content'] for m in messages if m['role'] == 'system'), None)
        anthropic_messages = [m for m in messages if m['role'] != 'system']
        payload = {
            "model": config.model_name or "anthropic-model",
            "messages": anthropic_messages,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature
        }
        if system_msg:
            payload["system"] = system_msg

    elif provider in ['cloudera', 'custom']:
        if not config.endpoint_url:
            raise HTTPException(status_code=400, detail=f"{provider} requires endpoint_url")

        api_url = config.endpoint_url
        if not api_url.endswith('/chat/completions'):
            if api_url.endswith('/v1'):
                api_url = f"{api_url}/chat/completions"
            elif '/v1' not in api_url:
                api_url = f"{api_url}/v1/chat/completions"
            else:
                api_url = f"{api_url}/chat/completions"

        headers = {"Content-Type": "application/json"}

        if config.jwt_token:
            headers["Authorization"] = f"Bearer {config.jwt_token}"
        elif config.api_key:
            headers["Authorization"] = f"Bearer {config.api_key}"

        payload = {
            "model": config.model_name or "default",
            "messages": messages,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens
        }
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    return api_url, headers, payload


# ===== LLM CONFIGURATION ENDPOINTS =====

@router.get(f"{settings.API_V1_STR}/llm/config", response_model=LLMConfig)
def get_llm_config(db: Session = Depends(get_db)):
    """Get LLM configuration (shared across all users)"""
    # Try by ID first (more reliable), then by config_key
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        # Fallback to config_key lookup
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found. Create one first.")

    return config


@router.post(f"{settings.API_V1_STR}/llm/config", response_model=LLMConfig)
def create_or_update_llm_config(
    config_data: LLMConfigCreate,
    db: Session = Depends(get_db),
):
    """Create or update LLM configuration"""
    try:
        # Check if config exists by ID (single config record)
        query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
        result = db.execute(query)
        existing_config = result.scalar_one_or_none()

        if existing_config:
            # Update existing config
            for key, value in config_data.model_dump().items():
                setattr(existing_config, key, value)
            existing_config.config_key = "default"  # Ensure config_key is set
            db.commit()
            db.refresh(existing_config)
            return existing_config
        else:
            # Create new config with manual ID assignment
            new_config = LLMConfigModel(
                id=1,  # Single config record with ID 1
                config_key="default",
                **config_data.model_dump()
            )
            db.add(new_config)
            db.commit()
            db.refresh(new_config)
            return new_config
    except Exception as e:
        db.rollback()
        # If duplicate key error, try to update instead
        if "Duplicate key" in str(e) or "UNIQUE constraint" in str(e):
            try:
                db.rollback()
                query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
                result = db.execute(query)
                existing_config = result.scalar_one_or_none()
                if existing_config:
                    for key, value in config_data.model_dump().items():
                        setattr(existing_config, key, value)
                    existing_config.config_key = "default"
                    db.commit()
                    db.refresh(existing_config)
                    return existing_config
            except Exception as retry_error:
                db.rollback()
                raise HTTPException(status_code=500, detail=safe_error_response(retry_error, "LLM config update"))
        raise HTTPException(status_code=500, detail=safe_error_response(e, "LLM config creation"))


@router.patch(f"{settings.API_V1_STR}/llm/config", response_model=LLMConfig)
def update_llm_config(
    config_data: LLMConfigUpdate,
    db: Session = Depends(get_db),
):
    """Partially update LLM configuration"""
    try:
        # Get existing config
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            raise HTTPException(status_code=404, detail="LLM configuration not found. Create one first.")

        # Update only provided fields
        update_data = config_data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(config, key, value)

        db.commit()
        db.refresh(config)
        return config
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "LLM config update"))


@router.delete(f"{settings.API_V1_STR}/llm/config")
def delete_llm_config(db: Session = Depends(get_db)):
    """Delete LLM configuration"""
    try:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            raise HTTPException(status_code=404, detail="LLM configuration not found")

        db.delete(config)
        db.commit()

        return {"status": "success", "message": "LLM configuration deleted"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "LLM config deletion"))


# ===== LLM QUEUE ENDPOINTS =====

@router.get(f"{settings.API_V1_STR}/llm/queue/status")
def get_llm_queue_status():
    """Get the current LLM queue status"""
    return llm_queue.get_queue_status()


@router.get(f"{settings.API_V1_STR}/llm/queue/job/{{job_id}}")
def get_llm_job_status(job_id: str):
    """Get status of a specific LLM job"""
    status = llm_queue.get_job_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="Job not found")
    return status


@router.post(f"{settings.API_V1_STR}/llm/queue/submit")
def submit_llm_job(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Submit an LLM request to the queue (async).
    Returns job_id for polling status.

    Use this for non-blocking requests where you poll for results.
    """
    # Get LLM config
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found")

    if not config.enabled:
        raise HTTPException(status_code=403, detail="LLM is not enabled")

    messages = request.get('messages', [])
    if not messages:
        raise HTTPException(status_code=400, detail="Messages are required")

    priority = request.get('priority', 0)

    # Prepare request
    api_url, headers, payload = _prepare_llm_request(config, messages)

    # Submit to queue
    job_id = llm_queue.submit_job(
        messages=messages,
        provider=config.provider,
        api_url=api_url,
        headers=headers,
        payload=payload,
        priority=priority
    )

    return {
        "job_id": job_id,
        "status": "pending",
        "queue_position": len(llm_queue.pending_queue),
        "message": "Job submitted. Poll /llm/queue/job/{job_id} for status."
    }


@router.post(f"{settings.API_V1_STR}/llm/complete")
def llm_complete(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Proxy LLM completion requests through the backend with queue management.
    This is a BLOCKING call - waits for result (with queue rate limiting).

    Request body should contain:
    - messages: List of message objects with role and content
    - priority: Optional priority (higher = processed sooner)
    """
    # Get LLM config
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found. Configure LLM first.")

    if not config.enabled:
        raise HTTPException(status_code=403, detail="LLM is not enabled")

    messages = request.get('messages', [])
    if not messages:
        raise HTTPException(status_code=400, detail="Messages are required")

    priority = request.get('priority', 0)

    # Prepare request
    api_url, headers, payload = _prepare_llm_request(config, messages)

    # Submit to queue
    job_id = llm_queue.submit_job(
        messages=messages,
        provider=config.provider,
        api_url=api_url,
        headers=headers,
        payload=payload,
        priority=priority
    )

    # Wait for slot to be available (rate limiting)
    max_wait = 120  # Max 2 minutes wait
    waited = 0
    while not llm_queue.can_process_now() and waited < max_wait:
        time.sleep(0.5)
        waited += 0.5

    if waited >= max_wait:
        raise HTTPException(status_code=503, detail="Queue timeout - too many pending requests")

    # Get job and process
    job = llm_queue.jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=500, detail="Job not found after submission")

    # Remove from pending queue since we're processing inline
    try:
        llm_queue.pending_queue.remove(job_id)
    except ValueError:
        pass  # Already removed

    # Mark as processing
    job.status = JobStatus.PROCESSING
    job.started_at = datetime.utcnow()
    llm_queue.active_requests += 1
    llm_queue.last_request_time = time.time()

    try:
        result = llm_queue.process_job_sync(job)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_response(e, "LLM request"))


# ===== LLM BATCH ENDPOINTS =====

@router.post(f"{settings.API_V1_STR}/llm/batch/submit")
def submit_llm_batch(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Submit multiple LLM requests as a batch (async, non-blocking).
    All requests are queued and processed in parallel.

    Request body:
    {
        "requests": [
            {"messages": [...], "priority": 0, "request_id": "custom-id-1"},
            {"messages": [...], "priority": 0, "request_id": "custom-id-2"},
            ...
        ],
        "parallel": true  // Optional: use fast parallel mode (default: true)
    }

    Returns batch_id and job_ids for polling status.
    """
    # Get LLM config
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found")

    if not config.enabled:
        raise HTTPException(status_code=403, detail="LLM is not enabled")

    requests_list = request.get('requests', [])
    if not requests_list:
        raise HTTPException(status_code=400, detail="No requests provided")

    if len(requests_list) > 50:
        raise HTTPException(status_code=400, detail="Maximum 50 requests per batch")

    # Validate each request has messages
    for idx, req in enumerate(requests_list):
        if not req.get('messages'):
            raise HTTPException(status_code=400, detail=f"Request {idx} missing messages")

    # Get base request parameters
    sample_messages = requests_list[0].get('messages', [])
    api_url, headers, base_payload = _prepare_llm_request(config, sample_messages)

    # Remove messages from base_payload (will be added per-request)
    base_payload.pop('messages', None)

    # Use parallel mode by default
    use_parallel = request.get('parallel', True)

    if use_parallel:
        batch_result = llm_queue.submit_batch_parallel(
            requests=requests_list,
            provider=config.provider,
            api_url=api_url,
            headers=headers,
            base_payload=base_payload
        )
    else:
        batch_result = llm_queue.submit_batch(
            requests=requests_list,
            provider=config.provider,
            api_url=api_url,
            headers=headers,
            base_payload=base_payload
        )

    return batch_result


@router.get(f"{settings.API_V1_STR}/llm/batch/status")
def get_llm_batch_status(
    job_ids: str = Query(..., description="Comma-separated list of job IDs")
):
    """
    Get status of multiple jobs (batch status).

    Query params:
    - job_ids: Comma-separated list of job IDs

    Returns aggregated status and individual job statuses.
    """
    job_id_list = [jid.strip() for jid in job_ids.split(',') if jid.strip()]

    if not job_id_list:
        raise HTTPException(status_code=400, detail="No job IDs provided")

    if len(job_id_list) > 100:
        raise HTTPException(status_code=400, detail="Maximum 100 job IDs per request")

    return llm_queue.get_batch_status(job_id_list)


@router.post(f"{settings.API_V1_STR}/llm/batch/wait")
def wait_for_llm_batch(
    request: dict,
    timeout: float = Query(120.0, description="Maximum time to wait in seconds")
):
    """
    Wait for a batch of jobs to complete (blocking).

    Request body:
    {
        "job_ids": ["job-id-1", "job-id-2", ...]
    }

    Returns when all jobs complete or timeout is reached.
    """
    job_ids = request.get('job_ids', [])

    if not job_ids:
        raise HTTPException(status_code=400, detail="No job IDs provided")

    if len(job_ids) > 100:
        raise HTTPException(status_code=400, detail="Maximum 100 job IDs per request")

    # Cap timeout at 5 minutes
    timeout = min(timeout, 300.0)

    return llm_queue.wait_for_batch(job_ids, timeout=timeout)


@router.post(f"{settings.API_V1_STR}/llm/batch/complete")
def llm_batch_complete(
    request: dict,
    db: Session = Depends(get_db)
):
    """
    Submit batch and wait for all results (blocking).
    Combines submit + wait in one call for convenience.

    Request body:
    {
        "requests": [
            {"messages": [...], "priority": 0},
            {"messages": [...], "priority": 0},
            ...
        ],
        "timeout": 120  // Optional: max wait time in seconds
    }

    Returns all results when complete.
    """
    # Get LLM config
    query = select(LLMConfigModel).where(LLMConfigModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        query = select(LLMConfigModel).where(LLMConfigModel.config_key == "default")
        result = db.execute(query)
        config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found")

    if not config.enabled:
        raise HTTPException(status_code=403, detail="LLM is not enabled")

    requests_list = request.get('requests', [])
    if not requests_list:
        raise HTTPException(status_code=400, detail="No requests provided")

    if len(requests_list) > 20:
        raise HTTPException(status_code=400, detail="Maximum 20 requests for blocking batch (use /batch/submit for larger batches)")

    timeout = min(request.get('timeout', 120), 300.0)

    # Validate each request has messages
    for idx, req in enumerate(requests_list):
        if not req.get('messages'):
            raise HTTPException(status_code=400, detail=f"Request {idx} missing messages")

    # Get base request parameters
    sample_messages = requests_list[0].get('messages', [])
    api_url, headers, base_payload = _prepare_llm_request(config, sample_messages)
    base_payload.pop('messages', None)

    # Submit batch with parallel processing
    batch_result = llm_queue.submit_batch_parallel(
        requests=requests_list,
        provider=config.provider,
        api_url=api_url,
        headers=headers,
        base_payload=base_payload
    )

    # Extract job IDs
    job_ids = [job['job_id'] for job in batch_result['jobs']]

    # Wait for completion
    final_status = llm_queue.wait_for_batch(job_ids, timeout=timeout)

    return {
        "batch_id": batch_result['batch_id'],
        "status": final_status
    }
