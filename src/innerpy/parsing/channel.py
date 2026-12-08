"""Parse channel and playlist ``browse`` responses."""

from __future__ import annotations

import re
from typing import Optional, Tuple

from ..models import ChannelInfo, ChannelRef, Page, Playlist
from . import renderers, walk


def info(data: dict, channel_id: str) -> ChannelInfo:
    """Build :class:`ChannelInfo` from a channel ``browse`` response."""
    metadata = walk.find(data, "channelMetadataRenderer") or {}
    avatar = walk.best_url(walk.thumbnails(metadata.get("avatar")))
    vanity = metadata.get("vanityChannelUrl", "") or ""
    handle = vanity.rsplit("/", 1)[-1] if "/@" in vanity else ""
    banner_node = (
        walk.find(data, "imageBannerViewModel") or walk.find(data, "banner") or {}
    )
    banner = walk.best_url(walk.thumbnails(banner_node.get("image") or banner_node))
    description = metadata.get("description", "") or ""
    keywords = tuple(k for k in re.split(r"\s+", metadata.get("keywords", "") or "") if k)
    return ChannelInfo(
        id=metadata.get("externalId") or channel_id,
        name=metadata.get("title", "") or "",
        avatar=avatar,
        handle=handle,
        subscribers_text=walk.find_text(data, walk.SUBSCRIBERS),
        video_count_text=walk.find_text(data, walk.VIDEO_COUNT),
        description=description,
        banner=banner,
        keywords=keywords,
        rss_url=metadata.get("rssUrl", "") or "",
        is_family_safe=metadata.get("isFamilySafe"),
    )


def tab(data: dict, channel: ChannelInfo, kind: str) -> Page:
    """Parse the content of a channel tab (*kind*: video, short or playlist)."""
    fallback = ChannelRef(id=channel.id, name=channel.name, avatar=channel.avatar, handle=channel.handle)
    found = walk.collect(data)
    return renderers.build_page(found, kind, fallback)


def playlist_info(data: dict, playlist_id: str) -> Playlist:
    """Build a :class:`Playlist` from a playlist ``browse`` response."""
    header = walk.find(data, "playlistHeaderRenderer") or {}
    micro = walk.find(data, "microformatDataRenderer") or {}
    owner = header.get("ownerText") or header.get("subtitle") or {}
    endpoint = walk.get(owner, "runs", 0, "navigationEndpoint", "browseEndpoint", default={})
    stats = [walk.text(s) for s in header.get("stats") or []]
    count_text = walk.text(header.get("numVideosText")) or next((s for s in stats if "video" in s.lower()), "")
    count = renderers._digits(count_text)
    if not header:
        view_model = walk.find(data, "pageHeaderViewModel") or {}
        title = walk.text(walk.get(view_model, "title", "dynamicTextViewModel", "text"))
        rows = walk.get(view_model, "metadata", "contentMetadataViewModel", "metadataRows", default=[])
        owner_name = ""
        for row in rows:
            for part in row.get("metadataParts") or []:
                value = walk.text(part.get("text"))
                if value and not renderers.PLAYLIST_COUNT.search(value) and not owner_name:
                    owner_name = value
                elif renderers.PLAYLIST_COUNT.search(value or ""):
                    count_text = count_text or value
        count = renderers._digits(count_text)
        return Playlist(
            id=playlist_id,
            title=title or micro.get("title", ""),
            owner=ChannelRef(name=owner_name),
            video_count_text=count_text,
            video_count=count,
            description=micro.get("description", "") or "",
            thumbnails=walk.thumbnails(micro.get("thumbnail")),
        )
    return Playlist(
        id=header.get("playlistId") or playlist_id,
        title=walk.text(header.get("title")) or micro.get("title", ""),
        owner=ChannelRef(id=endpoint.get("browseId", ""), name=walk.text(owner)),
        video_count_text=count_text,
        video_count=count,
        description=walk.text(header.get("descriptionText")) or micro.get("description", "") or "",
        thumbnails=walk.thumbnails(micro.get("thumbnail")),
    )
