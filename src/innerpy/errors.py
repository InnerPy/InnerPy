"""Exceptions raised by InnerPy.

Every exception raised on purpose by the library derives from
:class:`InnerPyError`, so a single ``except InnerPyError`` is enough to catch
anything that goes wrong while talking to YouTube::

    try:
        page = client.search("lofi")
    except innerpy.RateLimitedError:
        ...  # back off and retry later
    except innerpy.InnerPyError as exc:
        print("InnerPy failed:", exc)

Hierarchy::

    InnerPyError
    ├── InvalidInputError   (also a ValueError)
    ├── NetworkError
    │   └── RateLimitedError
    ├── ParseError
    ├── NotFoundError
    └── PlayabilityError
        └── NoStreamError
"""

from __future__ import annotations

from typing import List, Optional


class InnerPyError(Exception):
    """Base class of every error raised by InnerPy."""


class InvalidInputError(InnerPyError, ValueError):
    """An argument given by the caller is not valid.

    Examples: an empty search query, a malformed video ID, an unknown search
    ``kind``. It is also a :class:`ValueError`, so generic validation code
    keeps working.
    """


class NetworkError(InnerPyError):
    """A request could not be completed.

    Attributes:
        url: The URL that was requested.
        status: The HTTP status code, or ``None`` when no response arrived
            (DNS failure, timeout, connection reset, ...).
    """

    def __init__(self, message: str, url: str = "", status: Optional[int] = None) -> None:
        super().__init__(message)
        self.url = url
        self.status = status


class RateLimitedError(NetworkError):
    """YouTube answered with HTTP 429 (too many requests)."""


class ParseError(InnerPyError):
    """YouTube answered, but the response did not have the expected shape.

    This usually means YouTube changed its internal data format. Please open
    an issue and include the failing call.
    """


class NotFoundError(InnerPyError):
    """The requested video, channel or playlist does not exist or is private."""


class PlayabilityError(InnerPyError):
    """YouTube refused to play a video.

    Attributes:
        status: YouTube's ``playabilityStatus.status`` (``"LOGIN_REQUIRED"``,
            ``"UNPLAYABLE"``, ``"ERROR"``, ...).
        reason: The human readable reason given by YouTube, when any.
        client: The name of the player client that received the answer.
    """

    def __init__(self, status: str, reason: str = "", client: str = "") -> None:
        text = status if not reason else "%s: %s" % (status, reason)
        super().__init__(text)
        self.status = status
        self.reason = reason
        self.client = client


class NoStreamError(PlayabilityError):
    """No player client produced a directly playable stream.

    Attributes:
        attempts: One line per player client that was tried, describing why
            it failed. Useful to log or to decide on a fallback (for example
            handing the video over to a tool that can decipher signatures).
    """

    def __init__(self, attempts: List[str]) -> None:
        super().__init__("NO_STREAM", " | ".join(attempts))
        self.attempts = attempts
