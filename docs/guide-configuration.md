# Configuration

```python
from innerpy import InnerPy

client = InnerPy(
    language="pt-BR",     # hl: language of titles, counts and dates
    region="BR",          # gl: content region
    timeout=20.0,         # seconds per request
    retries=2,            # retries for transient failures
    prefer_ipv4=True,     # try IPv4 before IPv6
    user_agent=None,      # override the browser User-Agent
    cookies=None,         # {"name": "value"} extra cookies
    proxy=None,           # "http://host:port"
)
```

## Language and region

`language` and `region` are sent with every request. They change the *text*
YouTube returns (view counts, "3 years ago") and the content that is ranked first.
They do not translate titles. The values are shared by the session, so they can
be changed at run time:

```python
client.session.language = "es"
client.session.region = "MX"
```

## Timeouts and retries

The default transport retries timeouts, connection errors and HTTP 500, 502, 503
and 504 up to `retries` times, waiting 0.5 s, then 1 s, then 2 s... HTTP 429 and
other client errors are raised immediately. `timeout` is per attempt.

Player calls use their own, shorter timeout (`timeout=8.0` on `player()` and
`streams()`) because they are tried client by client.

## IPv4 first

Some networks advertise IPv6 but cannot use it, which makes connections hang
until the IPv6 attempt times out. `prefer_ipv4=True` (the default) tries IPv4
addresses first. It only affects InnerPy's own connections; it never patches
global socket behaviour.

## Proxy

```python
InnerPy(proxy="http://127.0.0.1:8080")
```

Without `proxy`, the standard `HTTP_PROXY` / `HTTPS_PROXY` environment variables
are honoured, as usual for `urllib`.

## Consent cookie

InnerPy always sends `SOCS=CAI`, which tells YouTube the EU consent dialog was
answered, so pages are not replaced by the consent wall. `cookies=` adds more.

## Session

`client.session` is a [`Session`](api-reference.md#session). It holds the API
key, client version and visitor id that InnerPy learns from YouTube. Sharing one
session between clients (`InnerPy(session=session)`) avoids learning twice.

## Custom transport

To use your own HTTP stack, implement one method and pass the object in:

```python
class MyTransport:
    def request(self, url, data=None, headers=None, timeout=None) -> bytes:
        ...   # return the response body, or raise innerpy.NetworkError

client = InnerPy(transport=MyTransport())
```

The contract:

* `data` is `None` for GET and `bytes` for POST.
* `headers` are *extra* headers (content type, client name, user agent for the
  player clients). Merge them over your own defaults.
* Return the **decoded-from-compression** body as `bytes`.
* Raise `innerpy.NetworkError(message, url, status)` for any failure and
  `innerpy.RateLimitedError` for HTTP 429, so InnerPy's error handling works.
* Retries and backoff are the transport's job; the client does not retry.

A custom transport makes the other network options of `InnerPy(...)` irrelevant.
It is also the way tests inject fake responses (see [Testing](testing.md)).

## Custom client profiles

Client versions drift. To try a newer one without waiting for a release:

```python
from innerpy import ClientProfile

profile = ClientProfile(
    name="ANDROID_VR", client_id="28", version="1.62.0",
    user_agent="com.google.android.apps.youtube.vr.oculus/1.62.0 (Linux; U; Android 12L) gzip",
    extra={"deviceMake": "Oculus", "deviceModel": "Quest 3", "osName": "Android",
           "osVersion": "12L", "androidSdkVersion": 32},
)
client.streams(video_id, clients=[profile])
```
