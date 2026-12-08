# Handling errors

Everything InnerPy raises on purpose derives from `InnerPyError`:

```text
InnerPyError
├── InvalidInputError   (also a ValueError)   your argument is wrong
├── NetworkError                              the request failed
│   └── RateLimitedError                      HTTP 429
├── ParseError                                YouTube answered, but not as expected
├── NotFoundError                             video/channel/playlist does not exist
└── PlayabilityError                          YouTube refuses to play the video
    └── NoStreamError                         playable, but no usable stream
```

## What each one means, and what to do

| Error | Typical cause | Suggested reaction |
| ----- | ------------- | ------------------ |
| `InvalidInputError` | empty query, malformed ID, unknown option | fix the call; show a validation message |
| `NetworkError` | offline, DNS, timeout, HTTP 4xx/5xx | `.status` and `.url` tell more; offer retry |
| `RateLimitedError` | too many requests | wait (a minute or more) before trying again; InnerPy never retries this automatically |
| `ParseError` | YouTube changed a response format | update InnerPy; if already latest, open an issue |
| `NotFoundError` | removed, private or mistyped | tell the user it does not exist |
| `PlayabilityError` | private, removed, age-gated, region-locked, members only | show `.reason`; `.status` is YouTube's code |
| `NoStreamError` | only ciphered or throttled formats | use a fallback tool; `.attempts` explains each client |

## Transient failures are retried for you

The default transport retries timeouts, connection errors and HTTP
500/502/503/504 (twice, with exponential backoff). Client errors such as 404 and
rate limiting (429) are not retried. See [Configuration](guide-configuration.md).

## Patterns

Catch narrow first, broad last:

```python
import innerpy

try:
    answer = client.streams(video_id)
except innerpy.PlayabilityError as exc:
    if isinstance(exc, innerpy.NoStreamError):
        return fallback(video_id, exc.attempts)
    return show_unavailable(exc.reason)
except innerpy.RateLimitedError:
    return retry_later()
except innerpy.NetworkError as exc:
    return show_offline(exc.status)
except innerpy.InnerPyError as exc:
    return show_generic(str(exc))
```

(`NoStreamError` is a subclass of `PlayabilityError`, so it is checked inside that
branch.)

## Search "no results" is not an error

`search()` raises only when it could not reach YouTube by any route. A query with
no results returns an empty `Page`.
