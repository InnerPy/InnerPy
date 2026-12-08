"""Parse the ``player`` endpoint response."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs

from ..models import CaptionTrack, Format, PlayerResponse, StreamingData
from . import walk

_MIME = re.compile(r"^(?P<type>[a-z]+)/(?P<container>[a-z0-9]+)(?:;\s*codecs=\"(?P<codecs>[^\"]*)\")?", re.IGNORECASE)


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _split_codecs(mime: str) -> Tuple[str, str, str]:
    """Return ``(container, video_codec, audio_codec)`` from a MIME type."""
    match = _MIME.match(mime or "")
    if not match:
        return "", "", ""
    container = match.group("container").lower()
    kind = match.group("type").lower()
    codecs = [c.strip() for c in (match.group("codecs") or "").split(",") if c.strip()]
    video_codec = ""
    audio_codec = ""
    for codec in codecs:
        head = codec.split(".")[0].lower()
        if head in ("mp4a", "opus", "vorbis", "ac-3", "ec-3", "flac"):
            audio_codec = audio_codec or codec
        else:
            video_codec = video_codec or codec
    if kind == "audio":
        video_codec = ""
        audio_codec = audio_codec or "unknown"
    elif kind == "video" and not codecs:
        video_codec = "unknown"
    return container, video_codec, audio_codec


def format_from(raw: dict) -> Format:
    """Build a :class:`Format` from an entry of ``formats`` or ``adaptiveFormats``."""
    url = raw.get("url")
    cipher = raw.get("signatureCipher") or raw.get("cipher")
    if not url and cipher:
        url = (parse_qs(cipher).get("url") or [None])[0]
    needs = bool(cipher) and not raw.get("url")
    container, video_codec, audio_codec = _split_codecs(raw.get("mimeType", ""))
    return Format(
        itag=_int(raw.get("itag")),
        url=None if needs else url,
        mime_type=raw.get("mimeType", ""),
        container=container,
        video_codec=video_codec,
        audio_codec=audio_codec,
        width=_int(raw.get("width")),
        height=_int(raw.get("height")),
        fps=_int(raw.get("fps")),
        bitrate=_int(raw.get("bitrate")),
        average_bitrate=_int(raw.get("averageBitrate")),
        content_length=_int(raw.get("contentLength")),
        quality_label=raw.get("qualityLabel", ""),
        audio_sample_rate=_int(raw.get("audioSampleRate")),
        duration_ms=_int(raw.get("approxDurationMs")),
        needs_decipher=needs,
    )


def streaming(data: Optional[dict]) -> StreamingData:
    """Build :class:`StreamingData` from a ``streamingData`` object."""
    data = data or {}
    return StreamingData(
        formats=tuple(format_from(f) for f in data.get("formats") or []),
        adaptive_formats=tuple(format_from(f) for f in data.get("adaptiveFormats") or []),
        hls_manifest_url=data.get("hlsManifestUrl", ""),
        dash_manifest_url=data.get("dashManifestUrl", ""),
        expires_in_seconds=_int(data.get("expiresInSeconds")),
    )


def captions(data: dict) -> Tuple[CaptionTrack, ...]:
    """Read the subtitle tracks of a player response."""
    tracks = walk.get(data, "captions", "playerCaptionsTracklistRenderer", "captionTracks", default=[])
    result = []
    for track in tracks:
        url = track.get("baseUrl")
        if not url:
            continue
        result.append(
            CaptionTrack(
                url=url,
                language_code=track.get("languageCode", ""),
                name=walk.text(track.get("name")),
                is_auto_generated=track.get("kind") == "asr",
                is_translatable=bool(track.get("isTranslatable")),
            )
        )
    return tuple(result)


def player(video_id: str, client: str, data: Dict[str, Any]) -> PlayerResponse:
    """Build a :class:`PlayerResponse` from the raw ``player`` response."""
    status = data.get("playabilityStatus") or {}
    details = data.get("videoDetails") or {}
    reason = status.get("reason") or walk.text(walk.get(status, "errorScreen", "playerErrorMessageRenderer", "reason"))
    return PlayerResponse(
        video_id=details.get("videoId") or video_id,
        client=client,
        status=status.get("status", ""),
        reason=reason or "",
        title=details.get("title", ""),
        author=details.get("author", ""),
        channel_id=details.get("channelId", ""),
        length_seconds=_int(details.get("lengthSeconds")),
        view_count=_int(details.get("viewCount")),
        short_description=details.get("shortDescription", ""),
        keywords=tuple(details.get("keywords") or ()),
        is_live=bool(details.get("isLive") or details.get("isLiveContent") and not details.get("lengthSeconds")),
        thumbnails=walk.thumbnails(details.get("thumbnail")),
        streaming=streaming(data.get("streamingData")),
        captions=captions(data),
        raw=data,
    )
