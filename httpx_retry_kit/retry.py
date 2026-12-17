"""Retry policy and helpers for httpx (and any other callable)."""

import random
import time

RETRY_STATUSES = (408, 425, 429, 500, 502, 503, 504)

_DEFAULTS = {
    "attempts": 3,
    "backoff": 0.25,
    "max_backoff": 8.0,
    "jitter": True,
    "respect_retry_after": True,
}


def configure(partial):
    """Merge runtime defaults."""
    if isinstance(partial, dict):
        _DEFAULTS.update(partial)


def get_defaults():
    """Return a copy of the current defaults."""
    return dict(_DEFAULTS)


class RetryPolicy:
    """How and when to retry."""

    def __init__(self, attempts=None, backoff=None, max_backoff=None, jitter=None,
                 retry_statuses=None, respect_retry_after=None, sleep=None):
        self.attempts = _DEFAULTS["attempts"] if attempts is None else int(attempts)
        self.backoff = _DEFAULTS["backoff"] if backoff is None else float(backoff)
        self.max_backoff = _DEFAULTS["max_backoff"] if max_backoff is None else float(max_backoff)
        self.jitter = _DEFAULTS["jitter"] if jitter is None else bool(jitter)
        self.respect_retry_after = (_DEFAULTS["respect_retry_after"]
                                    if respect_retry_after is None else bool(respect_retry_after))
        self.retry_statuses = tuple(retry_statuses) if retry_statuses else RETRY_STATUSES
        self._sleep = sleep or time.sleep

    def delay_for(self, attempt):
        """Delay in seconds before retry number ``attempt`` (1 based)."""
        base = self.backoff * (2 ** (attempt - 1))
        capped = min(base, self.max_backoff)
        if not self.jitter:
            return capped
        return capped / 2 + random.random() * (capped / 2)

    def should_retry(self, response, error):
        if error is not None:
            return True
        status = getattr(response, "status_code", None)
        return status in self.retry_statuses


def retry_after_seconds(response):
    """Parse a Retry-After header into seconds, or None."""
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    raw = None
    try:
        raw = headers.get("retry-after")
    except Exception:
        raw = None
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except (TypeError, ValueError):
        pass
    try:
        from email.utils import parsedate_to_datetime
        import datetime as _dt
        when = parsedate_to_datetime(raw)
        if when.tzinfo is None:
            when = when.replace(tzinfo=_dt.timezone.utc)
        return max(0.0, (when - _dt.datetime.now(_dt.timezone.utc)).total_seconds())
    except Exception:
        return None


def retry_call(fn, *args, policy=None, **kwargs):
    """Call ``fn`` until it succeeds or the policy gives up."""
    pol = policy or RetryPolicy()
    attempt = 0
    while True:
        attempt += 1
        response = None
        error = None
        try:
            response = fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - retried on purpose
            error = exc
        if attempt > pol.attempts or not pol.should_retry(response, error):
            if error is not None:
                raise error
            return response
        wait = pol.delay_for(attempt)
        if pol.respect_retry_after:
            ra = retry_after_seconds(response)
            if ra is not None:
                wait = max(wait, ra)
        pol._sleep(wait)


class HttpxRetryTransport:
    """Wrap an httpx transport so requests are retried.

    ``httpx`` is imported lazily, so the rest of this package works without it.
    """

    def __init__(self, transport=None, policy=None):
        self._policy = policy or RetryPolicy()
        self._transport = transport
        self._httpx = None

    def _load(self):
        if self._httpx is None:
            import httpx  # noqa: PLC0415 - optional dependency
            self._httpx = httpx
        return self._httpx

    def handle_request(self, request):
        httpx = self._load()
        transport = self._transport or httpx.HTTPTransport()
        return retry_call(transport.handle_request, request, policy=self._policy)

    def close(self):
        if self._transport is not None and hasattr(self._transport, "close"):
            self._transport.close()
