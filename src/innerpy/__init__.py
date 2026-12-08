"""InnerPy: a complete, dependency-free Python client for YouTube's InnerTube API.

InnerPy talks to the same internal API that YouTube's own apps use. It can
search, read videos, channels, playlists and comments, and obtain playable
stream URLs, all with nothing but the Python standard library.

Quick start::

    from innerpy import InnerPy

    client = InnerPy()
    page = client.search("lofi hip hop")
    for video in page:
        print(video.title, video.duration_text)

    answer = client.streams(page[0].id)
    print(answer.streaming.best_url())

Asynchronous code uses :class:`AsyncInnerPy`, which has the same methods as
coroutines.

The public API is everything exported from this module. Names that start with
an underscore, and the ``innerpy.parsing`` package, are internal.

InnerPy is an independent project and is not affiliated with or endorsed by
YouTube or Google.
"""

from . import filters, urls
from ._version import __version__
from .aio import AsyncInnerPy
from .client import SEARCH_KINDS, InnerPy
from .constants import CHANNEL_TABS, CLIENTS, DEFAULT_PLAYER_CLIENTS, ClientProfile
from .errors import (
    InnerPyError,
    InvalidInputError,
    NetworkError,
    NoStreamError,
    NotFoundError,
    ParseError,
    PlayabilityError,
    RateLimitedError,
)
from .models import (
    CaptionTrack,
    Channel,
    ChannelInfo,
    ChannelPage,
    ChannelRef,
    Comment,
    Format,
    Page,
    PlayerResponse,
    Playlist,
    PlaylistPage,
    StreamingData,
    Thumbnail,
    Video,
    VideoDetails,
    parse_duration,
)
from .session import Session
from .transport import Transport, UrllibTransport

__all__ = [
    "__version__",
    "InnerPy",
    "AsyncInnerPy",
    "Session",
    "Transport",
    "UrllibTransport",
    "ClientProfile",
    "CLIENTS",
    "DEFAULT_PLAYER_CLIENTS",
    "CHANNEL_TABS",
    "SEARCH_KINDS",
    "filters",
    "urls",
    "parse_duration",
    # models
    "Thumbnail",
    "ChannelRef",
    "Video",
    "Channel",
    "ChannelInfo",
    "Playlist",
    "Comment",
    "Page",
    "ChannelPage",
    "PlaylistPage",
    "VideoDetails",
    "Format",
    "StreamingData",
    "CaptionTrack",
    "PlayerResponse",
    # errors
    "InnerPyError",
    "InvalidInputError",
    "NetworkError",
    "RateLimitedError",
    "ParseError",
    "NotFoundError",
    "PlayabilityError",
    "NoStreamError",
]
