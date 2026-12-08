"""Recognise YouTube links and IDs.

These helpers never touch the network. They answer "what is this text?" so an
application can accept anything a user might paste: a watch link, a short
``youtu.be`` link, a Shorts link, a channel link, an ``@handle`` or a bare ID.

Example:
    >>> from innerpy import urls
    >>> urls.parse("https://youtu.be/dQw4w9WgXcQ?t=42")
    ParsedURL(kind='video', id='dQw4w9WgXcQ', url='', playlist_id='')
    >>> urls.video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ")
    'dQw4w9WgXcQ'
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from typing import Iterator, Optional

from .constants import CHANNEL_ID_PATTERN, PLAYLIST_ID_PATTERN, VIDEO_ID_PATTERN

URL_PATTERN = re.compile(
    r"(?<![\w.@/-])(?:https?://)?(?:[\w-]+\.)*(?:youtube\.com|youtu\.be|youtube-nocookie\.com)(?:[/?#][^\s]*)?",
    re.IGNORECASE,
)
_HOSTS = ("youtube.com", "youtube-nocookie.com")
_VIDEO_PREFIXES = ("shorts", "embed", "live", "v", "e")
_TRAILING = ".,;:!?)]}>'\""
_HANDLE = re.compile(r"^@[\w.-]{3,30}$")


@dataclass(frozen=True)
class ParsedURL:
    """The result of :func:`parse`.

    Attributes:
        kind: What the text points to:

            * ``"video"``: :attr:`id` is the video ID (:attr:`playlist_id` may
              also be set when the link had a ``list=`` parameter);
            * ``"playlist"``: :attr:`id` is the playlist ID;
            * ``"channel"``: :attr:`id` is the channel ID (``UC...``);
            * ``"handle"``: :attr:`id` is the ``@handle``;
            * ``"channel_url"``: a legacy ``/c/name`` or ``/user/name`` link;
              :attr:`url` holds the normalised URL that needs resolving with
              :meth:`innerpy.InnerPy.resolve_url`.
        id: The identifier, empty for ``"channel_url"``.
        url: Normalised URL, only set for ``"channel_url"``.
        playlist_id: Playlist ID found alongside a video, empty otherwise.
    """

    kind: str
    id: str = ""
    url: str = ""
    playlist_id: str = ""


def _clean(candidate: str) -> str:
    return candidate.rstrip(_TRAILING)


def _host_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def _video(video_id: str, playlist_id: str = "") -> Optional[ParsedURL]:
    if VIDEO_ID_PATTERN.match(video_id or ""):
        return ParsedURL("video", video_id, playlist_id=playlist_id)
    return None


def _from_url(raw: str) -> Optional[ParsedURL]:
    candidate = _clean(raw)
    if "://" not in candidate:
        candidate = "https://" + candidate
    try:
        parsed = urllib.parse.urlsplit(candidate)
    except ValueError:
        return None
    host = (parsed.hostname or "").lower()
    segments = [urllib.parse.unquote(part) for part in parsed.path.split("/") if part]
    query = urllib.parse.parse_qs(parsed.query)
    list_id = (query.get("list") or [""])[0]
    list_id = list_id if PLAYLIST_ID_PATTERN.match(list_id) else ""
    if _host_matches(host, "youtu.be"):
        return _video(segments[0], list_id) if segments else None
    if not any(_host_matches(host, domain) for domain in _HOSTS) or not segments:
        return None
    first = segments[0]
    if first == "watch":
        found = _video((query.get("v") or [""])[0], list_id)
        return found or (ParsedURL("playlist", list_id) if list_id else None)
    if first == "playlist":
        return ParsedURL("playlist", list_id) if list_id else None
    if first in _VIDEO_PREFIXES and len(segments) > 1:
        return _video(segments[1], list_id)
    if first == "channel" and len(segments) > 1:
        return ParsedURL("channel", segments[1]) if CHANNEL_ID_PATTERN.match(segments[1]) else None
    if first.startswith("@") and len(first) > 1:
        return ParsedURL("handle", first)
    if first in ("c", "user") and len(segments) > 1:
        return ParsedURL(
            "channel_url", url="https://www.youtube.com/%s/%s" % (first, urllib.parse.quote(segments[1]))
        )
    return None


def parse(text: str) -> Optional[ParsedURL]:
    """Work out what a piece of text refers to.

    The text may be a bare ID, an ``@handle``, a URL, or a sentence that
    contains a URL (the first YouTube link in it is used).

    Args:
        text: Anything a user might paste.

    Returns:
        A :class:`ParsedURL`, or ``None`` when the text is not recognised.
    """
    stripped = (text or "").strip()
    if not stripped:
        return None
    if VIDEO_ID_PATTERN.match(stripped):
        return ParsedURL("video", stripped)
    if CHANNEL_ID_PATTERN.match(stripped):
        return ParsedURL("channel", stripped)
    if PLAYLIST_ID_PATTERN.match(stripped):
        return ParsedURL("playlist", stripped)
    if _HANDLE.match(stripped):
        return ParsedURL("handle", stripped)
    for match in URL_PATTERN.finditer(stripped):
        result = _from_url(match.group(0))
        if result:
            return result
    return None


def find_all(text: str) -> Iterator[ParsedURL]:
    """Yield every recognised YouTube link in *text*, in order."""
    for match in URL_PATTERN.finditer(text or ""):
        result = _from_url(match.group(0))
        if result:
            yield result


def video_id(text: str) -> Optional[str]:
    """Return the video ID of a link or bare ID, or ``None``."""
    parsed = parse(text)
    return parsed.id if parsed and parsed.kind == "video" else None


def channel_id(text: str) -> Optional[str]:
    """Return the channel ID (``UC...``) of a link or bare ID, or ``None``.

    Handles and legacy ``/c/`` links need a network lookup, so they yield
    ``None`` here. Use :meth:`innerpy.InnerPy.resolve_channel_id` for those.
    """
    parsed = parse(text)
    return parsed.id if parsed and parsed.kind == "channel" else None


def playlist_id(text: str) -> Optional[str]:
    """Return the playlist ID of a link or bare ID, or ``None``."""
    parsed = parse(text)
    if not parsed:
        return None
    if parsed.kind == "playlist":
        return parsed.id
    return parsed.playlist_id or None
