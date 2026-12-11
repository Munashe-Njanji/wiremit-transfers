class ApplicationError(Exception):
    """Base for errors raised by use cases."""


class NotFoundError(ApplicationError):
    pass

class InvalidTransferError(ApplicationError):
    """Request is well-formed but violates a rule (maps to HTTP 400)."""


class ConflictError(ApplicationError):
    """State conflict (maps to HTTP 409)."""
    