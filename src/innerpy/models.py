"""Data types returned by InnerPy.

All models are plain, immutable :mod:`dataclasses`. They never hold a reference
to the client, so they are safe to cache, pickle, compare and pass between
threads. Every model has a :meth:`to_dict` method that returns JSON-friendly
data, which makes it easy to hand results to code that expects dictionaries.

Text fields such as ``views_text`` ("1.2M views") are kept exactly as YouTube
renders them. YouTube does not expose exact numbers in most responses, and
guessing them would be wrong more often than not.
"""

from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Generic, Iterator, List, Optional, Tuple, TypeVar

T = TypeVar("T")

_DURATION = re.compile(r"^\d{1,2}(:\d{2}){1,2}$")


def parse_duration(text: str) -> int:
    """Convert ``"1:02:03"`` or ``"4:05"`` to seconds.

    Returns ``0`` for anything that is not a clock string (for example
    ``"LIVE"`` or an empty string).

    Example:
        >>> parse_duration("1:02:03")
        3723
    """
    if not text or not _DURATION.match(text):
        return 0
    total = 0
    for part in text.split(":"):
        total = total * 60 + int(part)
    return total


def _plain(value: Any) -> Any:
    if isinstance(value, _Model):
        return value.to_dict()
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    return value


class _Model:
    """Mixin that gives every model a ``to_dict`` method."""

    def to_dict(self) -> Dict[str, Any]:
        """Return the model as nested dictionaries and lists (JSON-friendly).

        Nested models are converted with their own ``to_dict``, so computed
        values such as ``Video.duration_seconds`` appear at every level.
        """
        return {
            item.name: _plain(getattr(self, item.name))
            for item in dataclasses.fields(self)  # type: ignore[arg-type]
        }


@dataclass(frozen=True)
class Thumbnail(_Model):
    """One size of an image.

    Attributes:
        url: Absolute image URL.
        width: Width in pixels, ``0`` when unknown.
        height: Height in pixels, ``0`` when unknown.
    """

    url: str
    width: int = 0
    height: int = 0


@dataclass(frozen=True)
class ChannelRef(_Model):
    """A short reference to a channel, as shown next to a video.

    Attributes:
        id: Channel ID (``UC...``), empty when YouTube did not provide it.
        name: Display name.
        avatar: URL of the best available avatar.
        handle: ``@handle``, empty when unknown.
        subscribers_text: Subscriber count as text, empty when unknown.
    """

    id: str = ""
    name: str = ""
    avatar: str = ""
    handle: str = ""
    subscribers_text: str = ""

    @property
    def url(self) -> str:
        """Channel page URL, empty when the ID is unknown."""
        return "https://www.youtube.com/channel/" + self.id if self.id else ""


@dataclass(frozen=True)
class Video(_Model):
    """A video, as listed in search results, channels, playlists or related videos.

    Attributes:
        id: The 11 character video ID.
        title: Video title.
        channel: The uploader.
        duration_text: Length as shown by YouTube (``"4:05"``), empty for live streams.
        views_text: View count as text (``"1.2M views"``).
        published_text: Age as text (``"3 years ago"``).
        description: A short snippet of the description, when the listing has one.
        thumbnails: Available thumbnails, smallest first.
        is_live: ``True`` for live streams.
        is_short: ``True`` when the item came from a Shorts shelf or is a Short.
    """

    id: str
    title: str = ""
    channel: ChannelRef = field(default_factory=ChannelRef)
    duration_text: str = ""
    views_text: str = ""
    published_text: str = ""
    description: str = ""
    thumbnails: Tuple[Thumbnail, ...] = ()
    is_live: bool = False
    is_short: bool = False

    @property
    def url(self) -> str:
        """Watch URL."""
        return "https://www.youtube.com/watch?v=" + self.id

    @property
    def duration_seconds(self) -> int:
        """Length in seconds, ``0`` for live streams or unknown lengths."""
        return parse_duration(self.duration_text)

    @property
    def thumbnail_url(self) -> str:
        """Best listed thumbnail, or the standard medium thumbnail of the video."""
        if self.thumbnails:
            return self.thumbnails[-1].url
        return "https://i.ytimg.com/vi/%s/mqdefault.jpg" % self.id

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update(
            url=self.url,
            duration_seconds=self.duration_seconds,
            thumbnail_url=self.thumbnail_url,
        )
        return data


@dataclass(frozen=True)
class Channel(_Model):
    """A channel, as listed in search results.

    Attributes:
        id: Channel ID (``UC...``).
        name: Display name.
        avatar: URL of the best available avatar.
        handle: ``@handle``, empty when unknown.
        subscribers_text: Subscriber count as text.
        video_count_text: Number of videos as text.
        description: Short description snippet.
    """

    id: str
    name: str = ""
    avatar: str = ""
    handle: str = ""
    subscribers_text: str = ""
    video_count_text: str = ""
    description: str = ""

    @property
    def url(self) -> str:
        """Channel page URL."""
        return "https://www.youtube.com/channel/" + self.id


@dataclass(frozen=True)
class ChannelInfo(Channel):
    """Full information about a channel, from its page.

    Adds the fields below to :class:`Channel`.

    Attributes:
        banner: URL of the banner image, empty when the channel has none.
        keywords: Channel keywords.
        rss_url: URL of the channel's public RSS feed.
        is_family_safe: Whether YouTube marks the channel as family safe
            (``None`` when unknown).
    """

    banner: str = ""
    keywords: Tuple[str, ...] = ()
    rss_url: str = ""
    is_family_safe: Optional[bool] = None


@dataclass(frozen=True)
class Playlist(_Model):
    """A playlist.

    Attributes:
        id: Playlist ID (``PL...``).
        title: Playlist title.
        owner: The channel that owns it.
        video_count_text: Number of videos as text (``"42 videos"``).
        video_count: Number of videos, ``0`` when unknown.
        description: Description, when available.
        thumbnails: Available thumbnails, smallest first.
    """

    id: str
    title: str = ""
    owner: ChannelRef = field(default_factory=ChannelRef)
    video_count_text: str = ""
    video_count: int = 0
    description: str = ""
    thumbnails: Tuple[Thumbnail, ...] = ()

    @property
    def url(self) -> str:
        """Playlist URL."""
        return "https://www.youtube.com/playlist?list=" + self.id


@dataclass(frozen=True)
class Comment(_Model):
    """A comment or a reply.

    Attributes:
        id: Comment ID.
        author: The commenter.
        text: Comment text.
        likes_text: Like count as text (empty when zero).
        published_text: Age as text (``"2 days ago"``).
        reply_count: Number of replies.
        replies_continuation: Token for :meth:`innerpy.InnerPy.continue_comments`
            that loads the replies, or ``None``.
        is_pinned: Pinned by the video owner.
        is_hearted: Hearted by the video owner.
    """

    id: str
    author: ChannelRef = field(default_factory=ChannelRef)
    text: str = ""
    likes_text: str = ""
    published_text: str = ""
    reply_count: int = 0
    replies_continuation: Optional[str] = None
    is_pinned: bool = False
    is_hearted: bool = False


@dataclass(frozen=True)
class Page(_Model, Generic[T]):
    """One page of a paginated list.

    A page behaves like a read-only list of its items. To get the next page,
    pass :attr:`continuation` to the matching ``continue_*`` method of the
    client (``continue_search``, ``continue_channel``, ...).

    Attributes:
        items: The items of this page.
        continuation: Opaque token for the next page, ``None`` on the last page.
    """

    items: Tuple[T, ...] = ()
    continuation: Optional[str] = None

    @property
    def has_more(self) -> bool:
        """``True`` when there is another page."""
        return bool(self.continuation)

    def __iter__(self) -> Iterator[T]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, index):
        return self.items[index]

    def __bool__(self) -> bool:
        return bool(self.items)


@dataclass(frozen=True)
class ChannelPage(_Model):
    """A channel together with one tab of its content.

    Attributes:
        info: Information about the channel.
        page: The first page of the tab (videos, shorts, streams or playlists).
    """

    info: ChannelInfo
    page: Page = field(default_factory=Page)


@dataclass(frozen=True)
class PlaylistPage(_Model):
    """A playlist together with its first page of videos.

    Attributes:
        info: Information about the playlist.
        page: The first page of videos.
    """

    info: Playlist
    page: Page = field(default_factory=Page)


@dataclass(frozen=True)
class VideoDetails(_Model):
    """Everything the watch page knows about a video, except its streams.

    Attributes:
        video: Basic data (title, channel with subscribers and avatar).
        description: Full description text.
        views_text: View count as text (``"1,234,567 views"``).
        published_text: Publish date as text (``"Jan 1, 2020"``).
        likes_text: Like count as text, empty when hidden.
        comment_count_text: Comment count as text, empty when unknown.
        related: First page of related videos.
        comments_continuation: Token for :meth:`innerpy.InnerPy.continue_comments`,
            ``None`` when comments are off.
    """

    video: Video
    description: str = ""
    views_text: str = ""
    published_text: str = ""
    likes_text: str = ""
    comment_count_text: str = ""
    related: Page = field(default_factory=Page)
    comments_continuation: Optional[str] = None


@dataclass(frozen=True)
class Format(_Model):
    """One downloadable or streamable version of a video.

    Attributes:
        itag: YouTube's format number.
        url: Direct URL, or ``None`` when the format needs its signature
            deciphered first (see :attr:`needs_decipher`).
        mime_type: Full MIME type, for example ``'video/mp4; codecs="avc1.42001E, mp4a.40.2"'``.
        container: Container part of the MIME type (``"mp4"``, ``"webm"``, ...).
        video_codec: Video codec (``"avc1.42001E"``), empty for audio only.
        audio_codec: Audio codec (``"mp4a.40.2"``), empty for video only.
        width: Width in pixels, ``0`` for audio only.
        height: Height in pixels, ``0`` for audio only.
        fps: Frames per second, ``0`` for audio only.
        bitrate: Peak bitrate in bits per second.
        average_bitrate: Average bitrate in bits per second, ``0`` when unknown.
        content_length: Size in bytes, ``0`` when unknown.
        quality_label: Label such as ``"720p"``, empty for audio only.
        audio_sample_rate: Audio sample rate in Hz, ``0`` when unknown.
        duration_ms: Duration in milliseconds, ``0`` when unknown.
        needs_decipher: ``True`` when YouTube hid the URL behind a signature
            cipher. InnerPy does not run YouTube's JavaScript, so these
            formats cannot be used directly.
    """

    itag: int
    url: Optional[str] = None
    mime_type: str = ""
    container: str = ""
    video_codec: str = ""
    audio_codec: str = ""
    width: int = 0
    height: int = 0
    fps: int = 0
    bitrate: int = 0
    average_bitrate: int = 0
    content_length: int = 0
    quality_label: str = ""
    audio_sample_rate: int = 0
    duration_ms: int = 0
    needs_decipher: bool = False

    @property
    def has_video(self) -> bool:
        """The format contains a video track."""
        return bool(self.video_codec)

    @property
    def has_audio(self) -> bool:
        """The format contains an audio track."""
        return bool(self.audio_codec)

    @property
    def is_throttled(self) -> bool:
        """``True`` when the URL carries an ``n`` parameter.

        YouTube slows these URLs down unless the parameter is transformed by
        running its JavaScript. Direct, un-throttled URLs are the ones without it.
        """
        return bool(self.url) and re.search(r"[?&]n=", self.url or "") is not None

    @property
    def is_direct(self) -> bool:
        """``True`` when :attr:`url` can be played as it is, at full speed."""
        return bool(self.url) and not self.is_throttled


@dataclass(frozen=True)
class StreamingData(_Model):
    """The streams of a video.

    Attributes:
        formats: Muxed formats (video and audio together), the simplest to play.
        adaptive_formats: Separate video-only and audio-only formats.
        hls_manifest_url: HLS playlist URL, used for live streams and some videos.
        dash_manifest_url: DASH manifest URL, when offered.
        expires_in_seconds: How long the URLs stay valid, ``0`` when unknown.
    """

    formats: Tuple[Format, ...] = ()
    adaptive_formats: Tuple[Format, ...] = ()
    hls_manifest_url: str = ""
    dash_manifest_url: str = ""
    expires_in_seconds: int = 0

    @property
    def all_formats(self) -> Tuple[Format, ...]:
        """Muxed and adaptive formats together."""
        return self.formats + self.adaptive_formats

    def muxed(self, direct_only: bool = True) -> List[Format]:
        """Muxed MP4 formats with H.264/AAC, highest resolution first.

        Args:
            direct_only: Keep only formats whose URL works as it is.
        """
        found = [
            f
            for f in self.formats
            if f.height and f.has_audio and f.has_video and f.container == "mp4"
            and (f.is_direct or not direct_only)
            and f.url
        ]
        return sorted(found, key=lambda f: f.height, reverse=True)

    def best_muxed(self, max_height: Optional[int] = None, direct_only: bool = True) -> Optional[Format]:
        """Pick the best muxed format, optionally capped in height.

        If every muxed format is taller than *max_height*, the smallest one is
        returned, so a result is given whenever any muxed format exists.
        """
        options = self.muxed(direct_only)
        if not options:
            return None
        if max_height:
            capped = [f for f in options if f.height <= max_height]
            return capped[0] if capped else options[-1]
        return options[0]

    def best_url(self, max_height: Optional[int] = 720) -> str:
        """Pick one URL that a simple player can open, or ``""``.

        The choice, in order: the best direct muxed format not taller than
        *max_height*; the HLS manifest; the smallest direct muxed format.

        Returns ``""`` when YouTube offered no muxed format and no HLS
        manifest. Use :meth:`best_pair` in that case.

        Args:
            max_height: Height cap. ``None`` removes the cap.
        """
        options = self.muxed(True)
        capped = [f for f in options if not max_height or f.height <= max_height]
        if capped:
            return capped[0].url or ""
        if self.hls_manifest_url:
            return self.hls_manifest_url
        return options[-1].url or "" if options else ""

    def best_pair(
        self, max_height: Optional[int] = 720, direct_only: bool = True
    ) -> Optional[Tuple[Format, Format]]:
        """Pick a video-only and an audio-only format to be played together.

        YouTube often offers **no** muxed (video and audio in one file)
        format. Players that accept two inputs (VLC with ``--input-slave``,
        mpv with ``--audio-file``, ffmpeg) can play the pair instead.

        The video is the tallest one not above *max_height* (the smallest one
        if all are taller), preferring MP4/H.264 for compatibility. The audio
        is the best one in the same container family.

        Args:
            max_height: Height cap. ``None`` removes the cap.
            direct_only: Consider only formats whose URL works as it is.

        Returns:
            ``(video, audio)``, or ``None`` when either side is missing.
        """
        videos = self.video_only(direct_only)
        if not videos or not self.audio_only(direct_only):
            return None
        capped = [f for f in videos if not max_height or f.height <= max_height]
        pool = capped or [min(videos, key=lambda f: f.height)]
        video = max(pool, key=lambda f: (f.container == "mp4", f.height, f.fps, f.bitrate))
        audio = self.best_audio("mp4" if video.container == "mp4" else video.container, direct_only)
        return (video, audio) if audio else None

    def audio_only(self, direct_only: bool = True) -> List[Format]:
        """Audio-only formats, best bitrate first."""
        found = [
            f
            for f in self.adaptive_formats
            if f.has_audio and not f.has_video and f.url and (f.is_direct or not direct_only)
        ]
        return sorted(found, key=lambda f: f.average_bitrate or f.bitrate, reverse=True)

    def best_audio(self, prefer_container: str = "mp4", direct_only: bool = True) -> Optional[Format]:
        """Pick the best audio-only format, preferring *prefer_container*."""
        options = self.audio_only(direct_only)
        preferred = [f for f in options if f.container == prefer_container]
        pool = preferred or options
        return pool[0] if pool else None

    def video_only(self, direct_only: bool = True) -> List[Format]:
        """Video-only formats, highest resolution first."""
        found = [
            f
            for f in self.adaptive_formats
            if f.has_video and not f.has_audio and f.url and (f.is_direct or not direct_only)
        ]
        return sorted(found, key=lambda f: (f.height, f.fps, f.bitrate), reverse=True)


@dataclass(frozen=True)
class CaptionTrack(_Model):
    """A subtitle track.

    Attributes:
        url: URL that returns the track. Append ``&fmt=json3`` or
            ``&fmt=vtt`` to choose the format.
        language_code: BCP-47 code (``"en"``, ``"pt-BR"``).
        name: Display name (``"English (auto-generated)"``).
        is_auto_generated: ``True`` for speech-recognition tracks.
        is_translatable: ``True`` when YouTube can translate it.
    """

    url: str
    language_code: str = ""
    name: str = ""
    is_auto_generated: bool = False
    is_translatable: bool = False


@dataclass(frozen=True)
class PlayerResponse(_Model):
    """The answer of YouTube's ``player`` endpoint for one video.

    Attributes:
        video_id: The video ID.
        client: Name of the player client that produced this response.
        status: ``playabilityStatus.status`` (``"OK"`` when playable).
        reason: Why the video is not playable, when it is not.
        title: Video title.
        author: Channel name.
        channel_id: Channel ID.
        length_seconds: Video length in seconds, ``0`` for live streams.
        view_count: Exact view count, ``0`` when not provided.
        short_description: Description text.
        keywords: Video keywords.
        is_live: ``True`` for live streams.
        thumbnails: Thumbnails of the video.
        streaming: The streams.
        captions: Subtitle tracks.
        raw: The untouched response, for fields InnerPy does not model.
    """

    video_id: str
    client: str = ""
    status: str = ""
    reason: str = ""
    title: str = ""
    author: str = ""
    channel_id: str = ""
    length_seconds: int = 0
    view_count: int = 0
    short_description: str = ""
    keywords: Tuple[str, ...] = ()
    is_live: bool = False
    thumbnails: Tuple[Thumbnail, ...] = ()
    streaming: StreamingData = field(default_factory=StreamingData)
    captions: Tuple[CaptionTrack, ...] = ()
    raw: Dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @property
    def playable(self) -> bool:
        """``True`` when YouTube allows playback."""
        return self.status == "OK"

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.pop("raw", None)
        data["playable"] = self.playable
        return data
