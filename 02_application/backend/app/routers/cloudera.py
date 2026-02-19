"""Cloudera services configuration and connectivity endpoints."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from ..config import settings
from ..database import get_db
from ..models import ClouderaServicesModel
from ..schemas import ClouderaServices, ClouderaServicesCreate, ClouderaServicesUpdate, ClouderaServiceStatus
from .deps import safe_error_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Cloudera"])


@router.get(f"{settings.API_V1_STR}/cloudera/services", response_model=ClouderaServices)
def get_cloudera_services(db: Session = Depends(get_db)):
    """Get Cloudera services configuration"""
    query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
    result = db.execute(query)
    services = result.scalar_one_or_none()

    if not services:
        # Fallback to config_key lookup
        query = select(ClouderaServicesModel).where(ClouderaServicesModel.config_key == "default")
        result = db.execute(query)
        services = result.scalar_one_or_none()

    if not services:
        raise HTTPException(status_code=404, detail="Cloudera services not configured. Create configuration first.")

    return services


@router.post(f"{settings.API_V1_STR}/cloudera/services", response_model=ClouderaServices)
def create_or_update_cloudera_services(
    services_data: ClouderaServicesCreate,
    db: Session = Depends(get_db),
):
    """Create or update Cloudera services configuration"""
    try:
        # Check if config exists by ID
        query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
        result = db.execute(query)
        existing_config = result.scalar_one_or_none()

        if existing_config:
            # Update existing config
            for key, value in services_data.model_dump().items():
                setattr(existing_config, key, value)
            existing_config.config_key = "default"
            db.commit()
            db.refresh(existing_config)
            return existing_config
        else:
            # Create new config with manual ID assignment
            new_config = ClouderaServicesModel(
                id=1,
                config_key="default",
                **services_data.model_dump()
            )
            db.add(new_config)
            db.commit()
            db.refresh(new_config)
            return new_config
    except Exception as e:
        db.rollback()
        if "Duplicate key" in str(e) or "UNIQUE constraint" in str(e):
            try:
                db.rollback()
                query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
                result = db.execute(query)
                existing_config = result.scalar_one_or_none()
                if existing_config:
                    for key, value in services_data.model_dump().items():
                        setattr(existing_config, key, value)
                    existing_config.config_key = "default"
                    db.commit()
                    db.refresh(existing_config)
                    return existing_config
            except Exception as retry_error:
                db.rollback()
                raise HTTPException(status_code=500, detail=safe_error_response(retry_error, "Cloudera services save"))
        raise HTTPException(status_code=500, detail=safe_error_response(e, "Cloudera services creation"))


@router.patch(f"{settings.API_V1_STR}/cloudera/services", response_model=ClouderaServices)
def update_cloudera_services(
    services_data: ClouderaServicesUpdate,
    db: Session = Depends(get_db),
):
    """Partially update Cloudera services configuration"""
    try:
        query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
        result = db.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            query = select(ClouderaServicesModel).where(ClouderaServicesModel.config_key == "default")
            result = db.execute(query)
            config = result.scalar_one_or_none()

        if not config:
            raise HTTPException(status_code=404, detail="Cloudera services not configured. Create configuration first.")

        # Update only provided fields
        update_data = services_data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(config, key, value)

        db.commit()
        db.refresh(config)
        return config
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=safe_error_response(e, "Cloudera services update"))


@router.get(f"{settings.API_V1_STR}/cloudera/services/status")
def get_cloudera_services_status(db: Session = Depends(get_db)):
    """Get status of all Cloudera services"""
    query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        return {
            "configured": False,
            "services": []
        }

    services = [
        {"service": "nifi", "name": "Apache NiFi", "enabled": config.nifi_enabled, "status": config.nifi_status, "url": config.nifi_url},
        {"service": "kafka", "name": "Apache Kafka", "enabled": config.kafka_enabled, "status": config.kafka_status, "url": config.kafka_bootstrap_servers},
        {"service": "spark", "name": "Apache Spark", "enabled": config.spark_enabled, "status": config.spark_status, "url": config.spark_master_url},
        {"service": "kudu", "name": "Apache Kudu", "enabled": config.kudu_enabled, "status": config.kudu_status, "url": config.kudu_master_addresses},
        {"service": "iceberg", "name": "Apache Iceberg", "enabled": config.iceberg_enabled, "status": config.iceberg_status, "url": config.iceberg_catalog_url},
        {"service": "atlas", "name": "Apache Atlas", "enabled": config.atlas_enabled, "status": config.atlas_status, "url": config.atlas_url},
        {"service": "airflow", "name": "Apache Airflow", "enabled": config.airflow_enabled, "status": config.airflow_status, "url": config.airflow_url},
        {"service": "cml", "name": "Cloudera ML", "enabled": config.cml_enabled, "status": config.cml_status, "url": config.cml_workspace_url},
        {"service": "cdw", "name": "Cloudera Data Warehouse", "enabled": config.cdw_enabled, "status": config.cdw_status, "url": config.cdw_jdbc_url},
    ]

    return {
        "configured": True,
        "services": services,
        "summary": {
            "total": len(services),
            "enabled": sum(1 for s in services if s["enabled"]),
            "connected": sum(1 for s in services if s["status"] == "connected"),
        }
    }


@router.post(f"{settings.API_V1_STR}/cloudera/services/test/{{service_name}}")
async def test_cloudera_service_connection(
    service_name: str,
    db: Session = Depends(get_db)
):
    """Test connection to a specific Cloudera service"""
    import httpx

    query = select(ClouderaServicesModel).where(ClouderaServicesModel.id == 1)
    result = db.execute(query)
    config = result.scalar_one_or_none()

    if not config:
        raise HTTPException(status_code=404, detail="Cloudera services not configured")

    service_map = {
        "nifi": ("nifi_url", "nifi_enabled", "nifi_status"),
        "kafka": ("kafka_bootstrap_servers", "kafka_enabled", "kafka_status"),
        "spark": ("spark_master_url", "spark_enabled", "spark_status"),
        "kudu": ("kudu_master_addresses", "kudu_enabled", "kudu_status"),
        "iceberg": ("iceberg_catalog_url", "iceberg_enabled", "iceberg_status"),
        "atlas": ("atlas_url", "atlas_enabled", "atlas_status"),
        "airflow": ("airflow_url", "airflow_enabled", "airflow_status"),
        "cml": ("cml_workspace_url", "cml_enabled", "cml_status"),
        "cdw": ("cdw_jdbc_url", "cdw_enabled", "cdw_status"),
    }

    if service_name not in service_map:
        raise HTTPException(status_code=400, detail=f"Unknown service: {service_name}")

    url_field, enabled_field, status_field = service_map[service_name]
    url = getattr(config, url_field)
    enabled = getattr(config, enabled_field)

    if not enabled:
        return {"service": service_name, "status": "disabled", "message": "Service is not enabled"}

    if not url:
        setattr(config, status_field, "error")
        db.commit()
        return {"service": service_name, "status": "error", "message": "No URL configured"}

    # Try to connect to the service
    try:
        # For HTTP-based services, try a health check
        if service_name in ["nifi", "atlas", "airflow", "cml"]:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # NiFi uses /nifi-api/system-diagnostics
                # Atlas uses /api/atlas/admin/status
                # Airflow uses /health
                # CML varies
                health_endpoints = {
                    "nifi": "/nifi-api/system-diagnostics",
                    "atlas": "/api/atlas/admin/status",
                    "airflow": "/health",
                    "cml": "/api/v1/projects",
                }
                endpoint = health_endpoints.get(service_name, "/health")
                test_url = url.rstrip('/') + endpoint

                # Add auth headers if configured
                headers = {}
                if service_name == "atlas":
                    username = config.atlas_username
                    password = config.atlas_password
                    if username and password:
                        import base64
                        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                        headers["Authorization"] = f"Basic {credentials}"
                elif service_name == "airflow":
                    username = config.airflow_username
                    password = config.airflow_password
                    if username and password:
                        import base64
                        credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                        headers["Authorization"] = f"Basic {credentials}"
                elif service_name == "cml":
                    api_key = config.cml_api_key
                    if api_key:
                        headers["Authorization"] = f"Bearer {api_key}"

                response = await client.get(test_url, headers=headers)
                if response.status_code < 400:
                    setattr(config, status_field, "connected")
                    db.commit()
                    return {"service": service_name, "status": "connected", "message": "Connection successful"}
                else:
                    setattr(config, status_field, "error")
                    db.commit()
                    return {"service": service_name, "status": "error", "message": f"HTTP {response.status_code}"}
        else:
            # For non-HTTP services (Kafka, Spark, Kudu, Iceberg, CDW), mark as configured but can't test directly
            setattr(config, status_field, "configured")
            db.commit()
            return {
                "service": service_name,
                "status": "configured",
                "message": f"{service_name.upper()} is configured. Connection test requires client libraries."
            }

    except httpx.ConnectError:
        setattr(config, status_field, "error")
        db.commit()
        return {"service": service_name, "status": "error", "message": "Connection refused"}
    except httpx.TimeoutException:
        setattr(config, status_field, "error")
        db.commit()
        return {"service": service_name, "status": "error", "message": "Connection timeout"}
    except Exception as e:
        setattr(config, status_field, "error")
        db.commit()
        return {"service": service_name, "status": "error", "message": str(e)}
