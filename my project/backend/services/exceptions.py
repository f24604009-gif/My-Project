"""Custom exception types raised by the service layer."""


class ExternalServiceError(Exception):
    """Raised when the Google Fact Check API returns a non-2xx response
    or a network-level failure occurs (connection refused, DNS error, etc.)."""


class APITimeoutError(Exception):
    """Raised when the Google Fact Check API request exceeds the 10-second
    timeout threshold."""
