"""Parse comment responses.

YouTube ships comments in two shapes, and InnerPy reads both:

* **Legacy**: every thread carries a full ``commentRenderer``.
* **View model** (current): a thread carries a ``commentViewModel`` with only a
  key, and the real data lives in ``frameworkUpdates.entityBatchUpdate.mutations``
  as ``commentEntityPayload`` objects, linked by comment ID.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..models import ChannelRef, Comment, Page
from . import walk


def _digits(value: str) -> int:
    cleaned = "".join(ch for ch in value or "" if ch.isdigit())
    return int(cleaned) if cleaned else 0


def _entities(data: dict) -> Dict[str, dict]:
    payloads: Dict[str, dict] = {}
    for mutation in walk.get(data, "frameworkUpdates", "entityBatchUpdate", "mutations", default=[]):
        payload = walk.get(mutation, "payload", "commentEntityPayload")
        comment_id = walk.get(payload, "properties", "commentId")
        if comment_id:
            payloads[comment_id] = payload
    return payloads


def _from_entity(payload: dict, replies_token: Optional[str], reply_count: int) -> Comment:
    properties = payload.get("properties") or {}
    author = payload.get("author") or {}
    toolbar = payload.get("toolbar") or {}
    avatar = payload.get("avatar") or {}
    likes = toolbar.get("likeCountNotliked") or toolbar.get("likeCountLiked") or ""
    return Comment(
        id=properties.get("commentId", ""),
        author=ChannelRef(
            id=author.get("channelId", ""),
            name=author.get("displayName", ""),
            avatar=walk.best_url(walk.thumbnails(walk.get(avatar, "image"))) or author.get("avatarThumbnailUrl", ""),
        ),
        text=walk.text(properties.get("content")),
        likes_text=likes if likes != "0" else "",
        published_text=properties.get("publishedTime", ""),
        reply_count=_digits(toolbar.get("replyCount", "")) or reply_count,
        replies_continuation=replies_token,
        is_pinned=bool(payload.get("pinnedText") or properties.get("isPinned")),
        is_hearted=bool(toolbar.get("heartState") == "TOOLBAR_HEART_STATE_HEARTED"),
    )


def _from_legacy(renderer: dict, replies_token: Optional[str]) -> Comment:
    browse = walk.get(renderer, "authorEndpoint", "browseEndpoint", default={})
    return Comment(
        id=renderer.get("commentId", ""),
        author=ChannelRef(
            id=browse.get("browseId", ""),
            name=walk.text(renderer.get("authorText")),
            avatar=walk.best_url(walk.thumbnails(renderer.get("authorThumbnail"))),
        ),
        text=walk.text(renderer.get("contentText")),
        likes_text=walk.text(renderer.get("voteCount")),
        published_text=walk.text(renderer.get("publishedTimeText")),
        reply_count=_digits(str(renderer.get("replyCount", ""))),
        replies_continuation=replies_token,
        is_pinned=bool(renderer.get("pinnedCommentBadge")),
        is_hearted=bool(walk.get(renderer, "actionButtons", "commentActionButtonsRenderer", "creatorHeart")),
    )


def page(data: dict) -> Page:
    """Build a :class:`Page` of :class:`Comment` from a comments response."""
    entities = _entities(data)
    comments: List[Comment] = []
    seen = set()
    for thread in walk.find_all(data, "commentThreadRenderer"):
        replies = thread.get("replies") or {}
        replies_token = walk.first_token(replies) or None
        reply_count = 0
        view_model = walk.get(thread, "commentViewModel", "commentViewModel") or thread.get("commentViewModel")
        comment: Optional[Comment] = None
        if isinstance(view_model, dict) and view_model.get("commentId") in entities:
            comment = _from_entity(entities[view_model["commentId"]], replies_token, reply_count)
        elif isinstance(thread.get("comment"), dict) and "commentRenderer" in thread["comment"]:
            comment = _from_legacy(thread["comment"]["commentRenderer"], replies_token)
        if comment and comment.id and comment.id not in seen:
            seen.add(comment.id)
            comments.append(comment)
    if not comments:
        for comment_id, payload in entities.items():
            if comment_id not in seen:
                seen.add(comment_id)
                comments.append(_from_entity(payload, None, 0))
    token = _last_continuation(data)
    return Page(items=tuple(comments), continuation=token)


def _last_continuation(data: dict) -> Optional[str]:
    """The token that loads more top level comments.

    It is the ``continuationItemRenderer`` that sits directly in the list of
    continuation items. Tokens nested inside a thread belong to its replies
    and are ignored here.
    """
    token = ""
    for endpoint in data.get("onResponseReceivedEndpoints") or []:
        if not isinstance(endpoint, dict):
            continue
        for action in endpoint.values():
            items = action.get("continuationItems") if isinstance(action, dict) else None
            for item in items or []:
                if isinstance(item, dict) and "continuationItemRenderer" in item:
                    token = walk.first_token(item["continuationItemRenderer"]) or token
    return token or None


def sort_tokens(data: dict) -> Tuple[Optional[str], Optional[str]]:
    """Return ``(top_token, newest_token)`` from the comments header, when present."""
    menu = walk.find(data, "sortFilterSubMenuRenderer") or {}
    items = menu.get("subMenuItems") or []
    tokens = [walk.first_token(item) or None for item in items]
    while len(tokens) < 2:
        tokens.append(None)
    return tokens[0], tokens[1]
