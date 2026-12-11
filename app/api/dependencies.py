from fastapi import Request

from app.application.services.transfer_service import TransferService


def get_service(request: Request) -> TransferService:
    """Tests override this (or build the app with a fake Unit of Work factory)."""
    return request.app.state.service
