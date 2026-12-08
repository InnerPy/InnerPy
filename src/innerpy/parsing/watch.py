"""Parse the ``next`` endpoint response (the watch page)."""

from __future__ import annotations

from typing import Optional

from ..models import ChannelRef, Page, Video, VideoDetails
from . import renderers, walk


def _likes(data: dict) -> str:
    segmented = walk.find(data, "segmentedLikeDislikeButtonViewModel")
    if segmented:
        button = walk.find(segmented.get("likeButtonViewModel") or segmented, "buttonViewModel") or {}
        value = button.get("title") or button.get("accessibilityText") or ""
        if isinstance(value, str):
            return value
    return ""


def _related(data: dict) -> Page:
    results = walk.get(data, "contents", "twoColumnWatchNextResults", "secondaryResults", "secondaryResults", "results")
    if results is None:
        return Page()
    found = walk.collect(results)
    return renderers.build_page(found, "video")


def details(video_id: str, data: dict) -> VideoDetails:
    """Build :class:`VideoDetails` from a ``next`` response."""
    primary = walk.find(data, "videoPrimaryInfoRenderer") or {}
    secondary = walk.find(data, "videoSecondaryInfoRenderer") or {}
    owner = walk.find(data, "videoOwnerRenderer") or {}
    browse = walk.get(owner, "navigationEndpoint", "browseEndpoint", default={})
    channel = ChannelRef(
        id=browse.get("browseId", ""),
        name=walk.text(owner.get("title")),
        avatar=walk.best_url(walk.thumbnails(owner.get("thumbnail"))),
        handle=(browse.get("canonicalBaseUrl") or "")[1:] if (browse.get("canonicalBaseUrl") or "").startswith("/@") else "",
        subscribers_text=walk.text(owner.get("subscriberCountText")),
    )
    views = walk.text(walk.get(primary, "viewCount", "videoViewCountRenderer", "viewCount"))
    description = walk.get(secondary, "attributedDescription", "content", default="") or walk.text(
        secondary.get("description")
    )
    video = Video(
        id=video_id,
        title=walk.text(primary.get("title")),
        channel=channel,
        views_text=views,
        published_text=walk.text(primary.get("dateText")),
        description=description,
    )
    return VideoDetails(
        video=video,
        description=description,
        views_text=views,
        published_text=walk.text(primary.get("dateText")),
        likes_text=_likes(primary),
        comment_count_text=_comment_count(data),
        related=_related(data),
        comments_continuation=comments_token(data),
    )


def _comment_panel(data: dict) -> Optional[dict]:
    for panel in walk.find_all(data, "engagementPanelSectionListRenderer"):
        if panel.get("panelIdentifier") == "engagement-panel-comments-section":
            return panel
    for section in walk.find_all(data, "itemSectionRenderer"):
        if section.get("sectionIdentifier") == "comment-item-section":
            return section
    return None


def comments_token(data: dict) -> Optional[str]:
    """Find the token that starts the comments of a watch page."""
    panel = _comment_panel(data)
    if panel is None:
        return None
    return walk.first_token(panel) or None


def _comment_count(data: dict) -> str:
    panel = _comment_panel(data)
    if panel is None:
        return ""
    header = walk.find(panel, "engagementPanelTitleHeaderRenderer") or {}
    contextual = walk.text(header.get("contextualInfo"))
    if contextual:
        return contextual
    return walk.text(walk.find(panel, "commentsEntryPointHeaderRenderer") or {})
