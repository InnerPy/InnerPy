"""HTTP transport.

InnerPy only needs one thing from the network layer: send a request, get the
response body back. That contract is the :class:`Transport` protocol below, and
:class:`UrllibTransport` is the default implementation, built on the standard
library so InnerPy has no dependencies.

Why a separate layer?

* **Testing**: tests inject a fake transport and never touch the network.
* **Integration**: an application that already has its own HTTP stack, proxy
  rules or cache can implement :class:`Transport` and pass it to the client.
* **Resilience**: retries, backoff and IPv4-first connections live here, not in
  the endpoint code.
"""

from __future__ import annotations

import gzip
import http.client
import socket
import time
import urllib.error
import urllib.request
import zlib
from typing import Callable, Dict, Optional

from .constants import CONSENT_COOKIE, DESKTOP_USER_AGENT
from .errors import NetworkError, RateLimitedError

try:  # Python 3.8+: typing.Protocol
    from typing import Protocol
except ImportError:  # pragma: no cover
    Protocol = object  # type: ignore

RETRY_STATUSES = frozenset({500, 502, 503, 504})


class Transport(Protocol):
    """What the client needs from an HTTP layer.

    Implement this to plug your own HTTP stack into InnerPy.
    """

    def request(
        self,
        url: str,
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> bytes:
        """Send a request and return the response body.

        Args:
            url: Absolute URL.
            data: Request body. When given, the request is a ``POST``.
            headers: Extra headers, overriding the defaults.
            timeout: Seconds before giving up. ``None`` means the transport default.

        Raises:
            innerpy.NetworkError: On any failure. Use
                :class:`innerpy.RateLimitedError` for HTTP 429.
        """
        ...  # pragma: no cover


def _connect_prefer_ipv4(address, timeout, source_address=None):
    """Open a TCP connection trying IPv4 addresses before IPv6 ones.

    Many mobile and home networks advertise IPv6 but cannot actually use it,
    which makes the default behaviour hang until the IPv6 attempt times out.
    """
    host, port = address
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    infos.sort(key=lambda entry: entry[0] != socket.AF_INET)
    last_error: Optional[OSError] = None
    for family, socktype, proto, _, target in infos:
        sock = None
        try:
            sock = socket.socket(family, socktype, proto)
            if isinstance(timeout, (int, float)):
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(target)
            return sock
        except OSError as exc:
            last_error = exc
            if sock is not None:
                sock.close()
    raise last_error or OSError("getaddrinfo returned no results")


class _IPv4FirstHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        sock = _connect_prefer_ipv4((self.host, self.port), self.timeout, self.source_address)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        if self._tunnel_host:
            self.sock = sock
            self._tunnel()
            server_hostname = self._tunnel_host
        else:
            server_hostname = self.host
        self.sock = self._context.wrap_socket(sock, server_hostname=server_hostname)


class _IPv4FirstHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_IPv4FirstHTTPSConnection, req, context=self._context)


class UrllibTransport:
    """Default transport, built on :mod:`urllib` (standard library only).

    Args:
        timeout: Default seconds before a request is abandoned.
        retries: How many times a transient failure is retried (timeouts,
            connection errors and HTTP 500/502/503/504). HTTP 429 is never
            retried automatically: it raises :class:`RateLimitedError` so the
            caller decides how long to wait.
        backoff: Seconds to wait before the first retry. It doubles on every
            further retry.
        prefer_ipv4: Try IPv4 addresses before IPv6 ones (see
            :func:`_connect_prefer_ipv4`). It only affects this transport's
            own connections and never changes global socket behaviour.
        user_agent: Default ``User-Agent`` header.
        cookies: Extra cookies, as a ``{"name": "value"}`` dict. The EU
            consent cookie is always sent.
        proxy: Proxy URL (``"http://host:port"``). ``None`` uses the
            environment's proxy settings, as :mod:`urllib` normally does.
        sleep: Function used to wait between retries. Tests replace it.
    """

    def __init__(
        self,
        timeout: float = 20.0,
        retries: int = 2,
        backoff: float = 0.5,
        prefer_ipv4: bool = True,
        user_agent: str = DESKTOP_USER_AGENT,
        cookies: Optional[Dict[str, str]] = None,
        proxy: Optional[str] = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.timeout = timeout
        self.retries = max(0, int(retries))
        self.backoff = backoff
        self.user_agent = user_agent
        self._sleep = sleep
        parts = [CONSENT_COOKIE]
        for name, value in (cookies or {}).items():
            parts.append("%s=%s" % (name, value))
        self._cookie_header = "; ".join(parts)
        handlers = []
        if proxy:
            handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        if prefer_ipv4:
            handlers.append(_IPv4FirstHTTPSHandler())
        self._opener = urllib.request.build_opener(*handlers)

    def request(
        self,
        url: str,
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> bytes:
        merged = {
            "User-Agent": self.user_agent,
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "Cookie": self._cookie_header,
        }
        if headers:
            merged.update(headers)
        wait = self.backoff
        attempt = 0
        while True:
            try:
                return self._once(url, data, merged, timeout if timeout is not None else self.timeout)
            except NetworkError as exc:
                transient = exc.status is None or exc.status in RETRY_STATUSES
                if isinstance(exc, RateLimitedError) or not transient or attempt >= self.retries:
                    raise
            attempt += 1
            self._sleep(wait)
            wait *= 2

    def _once(self, url, data, headers, timeout) -> bytes:
        request = urllib.request.Request(url, data=data, headers=headers)
        try:
            with self._opener.open(request, timeout=timeout) as response:
                body = response.read()
                encoding = (response.headers.get("Content-Encoding") or "").lower()
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise RateLimitedError("HTTP 429 for %s" % url, url, 429) from exc
            raise NetworkError("HTTP %d for %s" % (exc.code, url), url, exc.code) from exc
        except (urllib.error.URLError, OSError, http.client.HTTPException) as exc:
            raise NetworkError("%s: %s" % (url, exc), url) from exc
        try:
            if encoding == "gzip":
                return gzip.decompress(body)
            if encoding == "deflate":
                return zlib.decompress(body)
        except (OSError, zlib.error) as exc:
            raise NetworkError("could not decode the response of %s: %s" % (url, exc), url) from exc
        return body
