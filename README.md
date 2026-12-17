# httpx-retry-kit

Retry policy for `httpx` requests: exponential backoff, jitter and
`Retry-After` support. The core helpers work with any callable, so they are
easy to test without a network.

## Install

```sh
pip install httpx-retry-kit
```

## Usage

Wrap a transport:

```python
import httpx
from httpx_retry_kit import HttpxRetryTransport, RetryPolicy

client = httpx.Client(transport=HttpxRetryTransport(
    policy=RetryPolicy(attempts=4, backoff=0.2, max_backoff=5.0)
))

client.get("https://api.example.com/items")
```

Or retry any callable:

```python
from httpx_retry_kit import RetryPolicy, retry_call

res = retry_call(client.get, "https://api.example.com/items",
                 policy=RetryPolicy(attempts=3))
```

## Policy options

| option | default | meaning |
| --- | --- | --- |
| `attempts` | `3` | retries after the first call |
| `backoff` | `0.25` | base delay in seconds, doubled per attempt |
| `max_backoff` | `8.0` | cap for one delay |
| `jitter` | `True` | randomise between 50 % and 100 % of the backoff |
| `retry_statuses` | `408, 425, 429, 500, 502, 503, 504` | statuses that trigger a retry |
| `respect_retry_after` | `True` | wait at least as long as the header asks |
| `sleep` | `time.sleep` | injectable for tests |

Network errors are always retried; the last error is re-raised when the
attempts are exhausted.

## License

MIT
