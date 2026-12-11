from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.persistence.models.base import Base


class TransferModel(Base):
    __tablename__ = "transfers"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','PAID','FAILED','CANCELLED')",
            name="ck_transfer_status",
        ),
        CheckConstraint(
            "amount BETWEEN 10.00 AND 1000.00", name="ck_transfer_amount_range"
        ),
        CheckConstraint("fee >= 2.00", name="ck_transfer_fee"),
        CheckConstraint("total = amount + fee", name="ck_transfer_total"),
        CheckConstraint(
            "(status = 'CANCELLED') = (cancelled_at IS NOT NULL)",
            name="ck_transfer_cancelled_at",
        ),
        CheckConstraint(
            "(idempotency_key IS NULL) = (request_hash IS NULL)",
            name="ck_transfer_idempotency_pair",
        ),
        ForeignKeyConstraint(
            ["customer_id", "recipient_id"],
            ["recipients.customer_id", "recipients.id"],
            name="fk_transfer_customer_recipient",
        ),
        UniqueConstraint(
            "customer_id", "idempotency_key", name="uq_transfer_idempotency"
        ),
        Index("ix_transfers_customer_created", "customer_id", text("created_at DESC")),
        Index("ix_transfers_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=False), primary_key=True
    )
    customer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("customers.id"))
    recipient_id: Mapped[int] = mapped_column(BigInteger)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    fee: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(12), default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    request_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
