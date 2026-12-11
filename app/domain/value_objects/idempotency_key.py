from dataclasses import dataclass

from app.domain.errors import DomainError


@dataclass(frozen=True)
class Idenpotency_Key:
    value: str


    def __post_init__(self) -> None:
        cleaned = self.value.strip() if isinstance(self.value, str) else ""
        if not cleaned or len(cleaned) > 128:
            raise DomainError("Idempotency-Key must contain 1 to 128 characters.")
        object.__setattr__(self, "value", cleaned)
    