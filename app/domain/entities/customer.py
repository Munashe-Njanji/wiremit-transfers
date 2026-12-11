from dataclasses import field, dataclass

from datetime import datetime

@dataclass
class Customer:
    id: int
    id: int
    name: str
    email: str
    created_at: datetime | None = field(default=None)
    