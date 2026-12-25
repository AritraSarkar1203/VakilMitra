"""Core exception classes for VAIDH."""


class VAIDHError(Exception):
    """Base exception for all VAIDH errors."""


class PermissionDeniedError(VAIDHError):
    """Raised when an actor lacks matter or visibility permission."""


class ResourceNotFoundError(VAIDHError):
    """Raised when a requested document, unit, or record does not exist."""


class ApprovalRequiredError(VAIDHError):
    """Raised when an action requires explicit human approval before execution."""
