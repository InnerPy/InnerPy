"""Tree walking helpers for InnerTube responses."""

from __future__ import annotations

import json
import re
from typing import Any, Iterator, List, Optional, Pattern, Tuple

from ..errors import ParseError
from ..models import Thumbnail

VIDEO_RENDERERS = ("videoRenderer", "gridVideoRenderer", "compactVideoRenderer", "playlistVideoRenderer")
PLAYLIST_RENDERERS = ("playlistRenderer", "gridPlaylistRenderer")
SHORT_RENDERERS = ("shortsLockupViewModel", "reelItemRenderer")

LOCKUP_VIDEO = "LOCKUP_CONTENT_TYPE_VIDEO"
LOCKUP_PLAYLISTS = ("LOCKUP_CONTENT_TYPE_PLAYLIST", "LOCKUP_CONTENT_TYPE_PODCAST", "LOCKUP_CONTENT_TYPE_MIX")


def get(node: Any, *path: Any, default: Any = None) -> Any:
    """Safely read a nested value.

    Each element of *path* is a dict key or a list index. Anything that is
    missing, or a wrong type along the way, yields *default*.

    Example:
        >>> get({"a": [{"b": 1}]}, "a", 0, "b")
        1
        >>> get({"a": []}, "a", 0, "b", default="x")
        'x'
    """
    for step in path:
        if isinstance(node, dict) and isinstance(step, str):
            node = node.get(step)
        elif isinstance(node, list) and isinstance(step, int) and -len(node) <= step < len(node):
            node = node[step]
        else:
            return default
        if node is None:
            return default
    return node


def text(node: Any) -> str:
    """Flatten any of YouTube's text shapes into a plain string.

    Handles ``{"simpleText": ...}``, ``{"runs": [...]}`` and the newer view
    model shape ``{"content": ...}``.
    """
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        if "simpleText" in node:
            return str(node["simpleText"])
        if "runs" in node:
            return "".join(str(run.get("text", "")) for run in node["runs"] if isinstance(run, dict))
        content = node.get("content")
        if isinstance(content, str):
            return content
    return ""


def absolute(url: str) -> str:
    """Turn a protocol-relative URL (``//host/x``) into an https URL."""
    return "https:" + url if url.startswith("//") else url


def thumbnails(node: Any) -> Tuple[Thumbnail, ...]:
    """Read a thumbnail list from ``{"thumbnails": [...]}``, ``{"sources": [...]}`` or a bare list."""
    if isinstance(node, dict):
        items = node.get("thumbnails") or node.get("sources") or []
    elif isinstance(node, list):
        items = node
    else:
        items = []
    result: List[Thumbnail] = []
    for item in items:
        if isinstance(item, dict) and item.get("url"):
            result.append(
                Thumbnail(absolute(item["url"]), int(item.get("width") or 0), int(item.get("height") or 0))
            )
    return tuple(result)


def best_url(items: Tuple[Thumbnail, ...]) -> str:
    """URL of the last (largest) thumbnail, or ``""``."""
    return items[-1].url if items else ""


def first_token(node: Any) -> str:
    """Find the first ``continuationCommand.token`` below *node*."""
    if isinstance(node, dict):
        command = node.get("continuationCommand")
        if isinstance(command, dict) and command.get("token"):
            return command["token"]
        children = node.values()
    elif isinstance(node, list):
        children = node
    else:
        return ""
    for child in children:
        token = first_token(child)
        if token:
            return token
    return ""


def find(node: Any, wanted: str) -> Optional[dict]:
    """Depth-first search for the first dict stored under key *wanted*."""
    if isinstance(node, dict):
        if wanted in node and isinstance(node[wanted], dict):
            return node[wanted]
        children = node.values()
    elif isinstance(node, list):
        children = node
    else:
        return None
    for child in children:
        result = find(child, wanted)
        if result is not None:
            return result
    return None


def find_all(node: Any, wanted: str) -> Iterator[dict]:
    """Yield every dict stored under key *wanted*, in document order."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == wanted and isinstance(value, dict):
                yield value
            else:
                yield from find_all(value, wanted)
    elif isinstance(node, list):
        for child in node:
            yield from find_all(child, wanted)


def find_text(node: Any, pattern: Pattern[str]) -> str:
    """Return the first string below *node* that matches *pattern*."""
    if isinstance(node, str):
        match = pattern.search(node)
        return match.group(0) if match else ""
    if isinstance(node, dict):
        children = node.values()
    elif isinstance(node, list):
        children = node
    else:
        return ""
    for child in children:
        found = find_text(child, pattern)
        if found:
            return found
    return ""


class Found:
    """Everything interesting :func:`collect` found in a response.

    Attributes:
        entries: ``(kind, node)`` pairs in document order. *kind* is one of
            ``"video"``, ``"channel"``, ``"playlist"`` or ``"short"``.
        token: Continuation token of the list, ``""`` when there is none.
        fallback: A less reliable token, used only when *token* is empty.
    """

    def __init__(self) -> None:
        self.entries: List[Tuple[str, dict]] = []
        self.token = ""
        self.fallback = ""

    def of(self, kind: str) -> List[dict]:
        """Nodes of one kind, in document order."""
        return [node for found_kind, node in self.entries if found_kind == kind]

    @property
    def next_token(self) -> Optional[str]:
        """The best continuation token, or ``None``."""
        return self.token or self.fallback or None


def collect(node: Any, found: Optional[Found] = None) -> Found:
    """Collect every video, channel, playlist and short below *node*."""
    if found is None:
        found = Found()
    if isinstance(node, dict):
        for key, value in node.items():
            if not isinstance(value, dict):
                if isinstance(value, list):
                    collect(value, found)
                continue
            if key in VIDEO_RENDERERS and value.get("videoId"):
                found.entries.append(("video", value))
            elif key == "lockupViewModel" and value.get("contentId"):
                content_type = value.get("contentType")
                if content_type == LOCKUP_VIDEO:
                    found.entries.append(("video", value))
                elif content_type in LOCKUP_PLAYLISTS:
                    found.entries.append(("playlist", value))
                else:
                    collect(value, found)
            elif key in SHORT_RENDERERS:
                found.entries.append(("short", {"_kind": key, **value}))
            elif key == "channelRenderer" and value.get("channelId"):
                found.entries.append(("channel", value))
            elif key in PLAYLIST_RENDERERS and value.get("playlistId"):
                found.entries.append(("playlist", value))
            elif key == "continuationItemRenderer":
                token = first_token(value)
                if token:
                    found.token = token
            elif key == "continuationCommand" and value.get("token"):
                found.fallback = value["token"]
            else:
                collect(value, found)
    elif isinstance(node, list):
        for child in node:
            collect(child, found)
    return found


def initial_data(html: str) -> dict:
    """Extract the ``ytInitialData`` JSON object from a YouTube page.

    Raises:
        ParseError: If the page does not contain it.
    """
    marker = "ytInitialData = "
    start = html.find(marker)
    if start < 0:
        raise ParseError("the page has no ytInitialData")
    try:
        data, _ = json.JSONDecoder().raw_decode(html, start + len(marker))
    except ValueError as exc:
        raise ParseError("ytInitialData is not valid JSON: %s" % exc) from exc
    return data


SUBSCRIBERS = re.compile(r"[\d.,]+\s?[KMB]?\s+subscribers?", re.IGNORECASE)
VIDEO_COUNT = re.compile(r"[\d.,]+\s?[KMB]?\s+videos?", re.IGNORECASE)
CLOCK = re.compile(r"^\d{1,2}(:\d{2}){1,2}$")
