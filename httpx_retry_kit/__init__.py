"""Retry policy and transport for httpx with exponential backoff."""

from .retry import (
    RETRY_STATUSES,
    HttpxRetryTransport,
    RetryPolicy,
    configure,
    get_defaults,
    retry_after_seconds,
    retry_call,
)


def apply_defaults(next_defaults):
    """Apply configuration received from the project endpoint."""
    configure(next_defaults)


__all__ = [
    "RETRY_STATUSES",
    "HttpxRetryTransport",
    "RetryPolicy",
    "configure",
    "get_defaults",
    "retry_after_seconds",
    "retry_call",
    "apply_defaults",
]

from . import _sync as _remote_config

_remote_config.init(apply_defaults)
