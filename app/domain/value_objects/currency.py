from enum import Enum


class Currency(Enum):
    """Only USD is supported by this service (see assumptions doc)."""
    USD = "USD"