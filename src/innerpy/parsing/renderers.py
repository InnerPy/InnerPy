"""Turn individual InnerTube renderers into models."""

from __future__ import annotations

import re
from typing import Dict, List, Optional

from ..constants import SHORT_MAX_SECONDS
from ..models import Channel, ChannelRef, Page, Playlist, Thumbnail, Video, parse_duration
from . import walk

META = re.compile(
    r"\b(views?|watching|subscribers?|ago)\b|^(streamed|premiered|live|new)\b|^no views",
    re.IGNORECASE,
)
VIEWS = re.compile(r"\b(views?|watching)\b|^no views", re.IGNORECASE)
PLAYLIST_COUNT = re.compile(r"\d[\d.,]*\s*(?:videos?|episodes?)", re.IGNORECASE)


def _handle_from(endpoint: dict) -> str:
    base = endpoint.get("canonicalBaseUrl", "") if isinstance(endpoint, dict) else ""
    return base[1:] if base.startswith("/@") else ""


def _is_live(renderer: dict, views: str) -> bool:
    if "watching" in views.lower():
        return True
    for overlay in renderer.get("thumbnailOverlays") or []:
        if walk.get(overlay, "thumbnailOverlayTimeStatusRenderer", "style") == "LIVE":
            return True
    for badge in renderer.get("badges") or []:
        if walk.get(badge, "metadataBadgeRenderer", "label", default="").upper() == "LIVE":
            return True
    return False


def _overlay_duration(renderer: dict) -> str:
    for overlay in renderer.get("thumbnailOverlays") or []:
        value = walk.text(walk.get(overlay, "thumbnailOverlayTimeStatusRenderer", "text"))
        if value and walk.CLOCK.match(value.strip()):
            return value.strip()
    return ""


def _clock(seconds: int) -> str:
    hours, rest = divmod(int(seconds), 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return "%d:%02d:%02d" % (hours, minutes, secs)
    return "%d:%02d" % (minutes, secs)


def video(renderer: dict, fallback: Optional[ChannelRef] = None) -> Video:
    """Build a :class:`Video` from a video renderer or a lockup view model."""
    fallback = fallback or ChannelRef()
    if "contentId" in renderer and "videoId" not in renderer:
        return _video_from_lockup(renderer, fallback)
    owner = renderer.get("ownerText") or renderer.get("longBylineText") or renderer.get("shortBylineText") or {}
    first_run = walk.get(owner, "runs", 0, default={})
    endpoint = walk.get(first_run, "navigationEndpoint", "browseEndpoint", default={})
    avatar = walk.best_url(
        walk.thumbnails(
            walk.get(renderer, "channelThumbnailSupportedRenderers", "channelThumbnailWithLinkRenderer", "thumbnail")
        )
    )
    views = walk.text(renderer.get("viewCountText")) or walk.text(renderer.get("shortViewCountText"))
    duration = walk.text(renderer.get("lengthText")) or _overlay_duration(renderer)
    if not duration and renderer.get("lengthSeconds"):
        duration = _clock(int(renderer["lengthSeconds"]))
    snippet = walk.text(walk.get(renderer, "detailedMetadataSnippets", 0, "snippetText")) or walk.text(
        renderer.get("descriptionSnippet")
    )
    thumbs = walk.thumbnails(renderer.get("thumbnail"))
    return Video(
        id=renderer["videoId"],
        title=walk.text(renderer.get("title")),
        channel=ChannelRef(
            id=endpoint.get("browseId") or fallback.id,
            name=walk.text(owner) or fallback.name,
            avatar=avatar or fallback.avatar,
            handle=_handle_from(endpoint) or fallback.handle,
        ),
        duration_text=duration,
        views_text=views,
        published_text=walk.text(renderer.get("publishedTimeText")),
        description=snippet,
        thumbnails=thumbs,
        is_live=_is_live(renderer, views),
    )


def _video_from_lockup(lockup: dict, fallback: ChannelRef) -> Video:
    metadata = walk.get(lockup, "metadata", "lockupMetadataViewModel", default={})
    rows = walk.get(metadata, "metadata", "contentMetadataViewModel", "metadataRows", default=[])
    channel_name = ""
    views = ""
    published = ""
    for row in rows:
        for part in row.get("metadataParts") or []:
            value = walk.text(part.get("text"))
            if not value:
                continue
            if VIEWS.search(value):
                views = views or value
            elif META.search(value):
                published = published or value
            elif not channel_name and not fallback.name:
                channel_name = value
    decorated = walk.get(metadata, "image", "decoratedAvatarViewModel", default={})
    sources = walk.thumbnails(walk.get(decorated, "avatar", "avatarViewModel", "image"))
    browse = walk.find(decorated, "browseEndpoint") or {}
    duration = walk.find_text(lockup.get("contentImage"), walk.CLOCK)
    thumbs = walk.thumbnails(
        walk.get(lockup, "contentImage", "thumbnailViewModel", "image")
    )
    live = not duration and ("watching" in views.lower())
    return Video(
        id=lockup["contentId"],
        title=walk.text(metadata.get("title")),
        channel=ChannelRef(
            id=browse.get("browseId") or fallback.id,
            name=channel_name or fallback.name,
            avatar=walk.best_url(sources) or fallback.avatar,
            handle=_handle_from(browse) or fallback.handle,
        ),
        duration_text=duration,
        views_text=views,
        published_text=published,
        thumbnails=thumbs,
        is_live=live,
    )


def channel(renderer: dict) -> Channel:
    """Build a :class:`Channel` from a ``channelRenderer``."""
    handle = ""
    subscribers = ""
    video_count = ""
    for key in ("subscriberCountText", "videoCountText"):
        value = walk.text(renderer.get(key))
        if not value:
            continue
        if value.startswith("@"):
            handle = value
        elif "subscriber" in value.lower():
            subscribers = value
        elif "video" in value.lower():
            video_count = value
    return Channel(
        id=renderer["channelId"],
        name=walk.text(renderer.get("title")),
        avatar=walk.best_url(walk.thumbnails(renderer.get("thumbnail"))),
        handle=handle,
        subscribers_text=subscribers,
        video_count_text=video_count,
        description=walk.text(renderer.get("descriptionSnippet")),
    )


def _digits(value: str) -> int:
    cleaned = re.sub(r"[^\d]", "", value or "")
    return int(cleaned) if cleaned else 0


def playlist(renderer: dict) -> Playlist:
    """Build a :class:`Playlist` from a playlist renderer or a lockup view model."""
    if "contentId" in renderer and "playlistId" not in renderer:
        return _playlist_from_lockup(renderer)
    owner = renderer.get("shortBylineText") or renderer.get("longBylineText") or {}
    endpoint = walk.get(owner, "runs", 0, "navigationEndpoint", "browseEndpoint", default={})
    thumbs = walk.thumbnails(walk.get(renderer, "thumbnails", 0)) or walk.thumbnails(renderer.get("thumbnail"))
    count_text = walk.text(renderer.get("videoCountText")) or walk.text(renderer.get("videoCountShortText"))
    count = _digits(str(renderer.get("videoCount", ""))) or _digits(count_text)
    return Playlist(
        id=renderer["playlistId"],
        title=walk.text(renderer.get("title")),
        owner=ChannelRef(id=endpoint.get("browseId", ""), name=walk.text(owner)),
        video_count_text=count_text or ("%d videos" % count if count else ""),
        video_count=count,
        thumbnails=thumbs,
    )


def _playlist_from_lockup(lockup: dict) -> Playlist:
    metadata = walk.get(lockup, "metadata", "lockupMetadataViewModel", default={})
    rows = walk.get(metadata, "metadata", "contentMetadataViewModel", "metadataRows", default=[])
    owner_name = ""
    for row in rows:
        for part in row.get("metadataParts") or []:
            value = walk.text(part.get("text"))
            if value and not owner_name and not PLAYLIST_COUNT.search(value):
                owner_name = value
    count_text = walk.find_text(lockup.get("contentImage"), PLAYLIST_COUNT)
    thumbs = walk.thumbnails(
        walk.get(lockup, "contentImage", "collectionThumbnailViewModel", "primaryThumbnail", "thumbnailViewModel", "image")
    )
    return Playlist(
        id=lockup["contentId"],
        title=walk.text(metadata.get("title")),
        owner=ChannelRef(name=owner_name),
        video_count_text=count_text,
        video_count=_digits(count_text),
        thumbnails=thumbs,
    )


def short(kind: str, node: dict) -> Optional[Video]:
    """Build a :class:`Video` (with ``is_short=True``) from a Shorts shelf entry.

    Returns ``None`` when the entry has no video ID.
    """
    if kind == "reelItemRenderer":
        video_id = node.get("videoId", "")
        if not video_id:
            return None
        return Video(
            id=video_id,
            title=walk.text(node.get("headline")),
            views_text=walk.text(node.get("viewCountText")),
            thumbnails=walk.thumbnails(node.get("thumbnail")),
            is_short=True,
        )
    reel = walk.find(node.get("onTap") or {}, "reelWatchEndpoint") or {}
    video_id = reel.get("videoId", "")
    if not video_id:
        entity = node.get("entityId", "")
        video_id = entity.rsplit("-", 1)[-1] if entity.startswith("shorts-shelf-item-") else ""
    if not video_id:
        return None
    overlay = node.get("overlayMetadata") or {}
    return Video(
        id=video_id,
        title=walk.text(overlay.get("primaryText")),
        views_text=walk.text(overlay.get("secondaryText")),
        thumbnails=walk.thumbnails(node.get("thumbnail")),
        is_short=True,
    )


def unique(items: List, key=lambda item: item.id) -> List:
    """Drop repeated items (same ID), keeping the first occurrence."""
    seen = set()
    result = []
    for item in items:
        marker = (type(item).__name__, key(item))
        if marker in seen:
            continue
        seen.add(marker)
        result.append(item)
    return result


def build_page(found: walk.Found, kind: str, fallback: Optional[ChannelRef] = None) -> Page:
    """Turn a :class:`walk.Found` into a :class:`Page` of the requested kind.

    *kind* is ``"video"``, ``"channel"``, ``"playlist"``, ``"short"`` or ``"all"``.
    """
    items: List = []
    for entry_kind, node in found.entries:
        if kind in ("video", "all") and entry_kind == "video":
            items.append(video(node, fallback))
        elif kind in ("channel", "all") and entry_kind == "channel":
            items.append(channel(node))
        elif kind in ("playlist", "all") and entry_kind == "playlist":
            items.append(playlist(node))
        elif kind in ("short", "all") and entry_kind == "short":
            item = short(node["_kind"], node)
            if item:
                items.append(item)
    if kind == "short":
        for entry_kind, node in found.entries:
            if entry_kind == "video":
                item = video(node, fallback)
                if 0 < item.duration_seconds <= SHORT_MAX_SECONDS:
                    items.append(item)
    return Page(items=tuple(unique(items)), continuation=found.next_token)
