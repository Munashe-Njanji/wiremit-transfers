import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import get_service
from app.application.services.transfer_service import TransferService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health")
def health(
    service: Annotated[TransferService, Depends(get_service)],
) -> dict[str, str] | JSONResponse:
    try:
        service.ping()
    except SQLAlchemyError:
        logger.exception("Database health check failed")
        return JSONResponse(
            status_code=503,
            content={"status": "error", "detail": "Database unreachable."},
        )
    return {"status": "ok"}
