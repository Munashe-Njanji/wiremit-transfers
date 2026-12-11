from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class TransferCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    customer_id: int = Field(alias="customerId", gt=0, examples=[1])
    recipient_id: int = Field(alias="recipientId", gt=0, examples=[1])
    amount: Decimal = Field(allow_inf_nan=False, examples=["100.00"])


class TransferRead(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    customer_id: int = Field(serialization_alias="customerId")
    recipient_id: int = Field(serialization_alias="recipientId")
    amount: Decimal
    fee: Decimal
    total: Decimal
    status: str
    created_at: datetime = Field(serialization_alias="createdAt")
    updated_at: datetime = Field(serialization_alias="updatedAt")
    cancelled_at: datetime | None = Field(default=None, serialization_alias="cancelledAt")

    @classmethod
    def from_entity(cls, t) -> "TransferRead":
        return cls(
            id=t.id, customer_id=t.customer_id, recipient_id=t.recipient_id,
            amount=t.amount.amount, fee=t.fee.amount, total=t.total.amount,
            status=t.status.value, created_at=t.created_at, updated_at=t.updated_at,
            cancelled_at=t.cancelled_at,
        )


class FeePreview(BaseModel):
    amount: Decimal
    fee: Decimal
    total: Decimal


class ErrorResponse(BaseModel):
    """Consistent error envelope returned by all API error responses.

    ``detail`` is a human-readable message safe to show in a client UI.
    ``request_id`` echoes the ``X-Request-ID`` header so callers can
    correlate log entries with specific requests.
    """

    detail: str
    request_id: str | None = Field(default=None, serialization_alias="requestId")
