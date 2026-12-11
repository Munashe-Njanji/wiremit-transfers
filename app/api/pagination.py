"""Reusable pagination primitives shared across collection endpoints."""
from dataclasses import dataclass
from typing import Annotated, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field

T = TypeVar("T")

_MAX_LIMIT = 100
_DEFAULT_LIMIT = 20


@dataclass(frozen=True)
class PaginationParams:
    """Validated pagination inputs.  Injected via FastAPI Depends."""

    limit: int
    offset: int

    @property
    def is_valid(self) -> bool:
        return self.limit > 0 and self.offset >= 0


def pagination_params(
    limit: Annotated[
        int,
        Query(ge=1, le=_MAX_LIMIT, description="Number of records to return (1–100)."),
    ] = _DEFAULT_LIMIT,
    offset: Annotated[
        int,
        Query(ge=0, description="Number of records to skip."),
    ] = 0,
) -> PaginationParams:
    return PaginationParams(limit=limit, offset=offset)


class PaginationMeta(BaseModel):
    limit: int = Field(examples=[20])
    offset: int = Field(examples=[0])
    total: int = Field(examples=[125])
    has_more: bool = Field(examples=[True])


class PageResponse(BaseModel, Generic[T]):
    """Generic paginated collection response.

    ``data`` contains the items; ``pagination`` carries the metadata.
    Generic so individual endpoints can declare ``PageResponse[TransferRead]``
    and have OpenAPI render the correct schema.
    """

    data: list[T]
    pagination: PaginationMeta

    @classmethod
    def build(cls, items: list[T], total: int, params: PaginationParams) -> "PageResponse[T]":
        return cls(
            data=items,
            pagination=PaginationMeta(
                limit=params.limit,
                offset=params.offset,
                total=total,
                has_more=(params.offset + params.limit) < total,
            ),
        )
