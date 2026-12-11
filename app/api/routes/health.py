import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import get_service
from app.application.services.transfer_service import TransferService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health")
def health(
    response: Response,
    service: Annotated[TransferService, Depends(get_service)],
) -> dict[str, str]:
    try:
        service.ping()
    except (SQLAlchemyError, ConnectionError, OSError):
        logger.exception("Database health check failed")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "error", "detail": "Database unreachable."}
    return {"status": "ok"}
