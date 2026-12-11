class DomainError(Exception):
    """Base class for business-rule violations."""


class InvalidAmountError(DomainError, ValueError):
    """Amount is malformed or outside the permitted range."""


class InvalidTransitionError(DomainError):
    """A lifecycle change is not allowed from the current status."""


class DuplicateIdempotencyKeyError(DomainError):
    """The (customer, idempotency key) pair already exists."""
