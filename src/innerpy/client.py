"""The synchronous InnerPy client."""

from __future__ import annotations

import dataclasses
import json
import re
import urllib.parse
import xml.etree.ElementTree as ElementTree
from typing import Any, Dict, Iterable, List, Optional, Sequence, Union

from . import filters, urls
from .constants import (
    API_URL,
    BASE_URL,
    CHANNEL_TABS,
    CLIENTS,
    DEFAULT_PLAYER_CLIENTS,
    OEMBED_URL,
    RSS_URL,
    SUGGEST_URL,
    ClientProfile,
)
from .errors import (
    InnerPyError,
    InvalidInputError,
    NetworkError,
    NoStreamError,
    NotFoundError,
    ParseError,
    PlayabilityError,
)
from .models import (
    CaptionTrack,
    ChannelInfo,
    ChannelPage,
    ChannelRef,
    Comment,
    Page,
    PlayerResponse,
    PlaylistPage,
    Video,
    VideoDetails,
)
from .parsing import channel as channel_parser
from .parsing import comments as comments_parser
from .parsing import player as player_parser
from .parsing import renderers, walk
from .parsing import watch as watch_parser
from .session import Session
from .transport import Transport, UrllibTransport

SEARCH_KINDS = ("video", "channel", "playlist", "short", "all")
_ATOM = "{http://www.w3.org/2005/Atom}"
_YOUTUBE = "{http://www.youtube.com/xml/schemas/2015}"
_MEDIA = "{http://search.yahoo.com/mrss/}"

ChannelLike = Union[str, ChannelRef, ChannelInfo]


class InnerPy:
    """A client for YouTube's InnerTube API.

    One instance is cheap, thread-safe, and meant to be reused: it keeps the
    session data (API key, client version, visitor id) that it learns from
    YouTube, so later requests are faster and stay valid.

    Args:
        language: Interface language (``hl``), for example ``"en"`` or ``"pt-BR"``.
            It decides the language of titles, counts ("1.2M views") and dates.
        region: Content region (``gl``), for example ``"US"`` or ``"BR"``. It
            decides what is available and which results are ranked first.
        transport: Custom HTTP layer implementing :class:`innerpy.Transport`.
            When given, the options below that configure the default transport
            are ignored.
        timeout: Default request timeout in seconds.
        retries: Retries for transient network errors (see
            :class:`innerpy.UrllibTransport`).
        prefer_ipv4: Try IPv4 before IPv6.
        user_agent: Override the default browser ``User-Agent``.
        cookies: Extra cookies to send, as a dict.
        proxy: Proxy URL.
        session: A pre-built :class:`innerpy.Session`, to share learned state
            between clients.

    Example:
        >>> from innerpy import InnerPy
        >>> client = InnerPy()
        >>> page = client.search("lofi hip hop")
        >>> page[0].title
        'lofi hip hop radio - beats to relax/study to'
        >>> streams = client.streams(page[0].id)
        >>> streams.streaming.best_url()
        'https://rr3---sn-...googlevideo.com/videoplayback?...'
    """

    def __init__(
        self,
        language: str = "en",
        region: str = "US",
        *,
        transport: Optional[Transport] = None,
        timeout: float = 20.0,
        retries: int = 2,
        prefer_ipv4: bool = True,
        user_agent: Optional[str] = None,
        cookies: Optional[Dict[str, str]] = None,
        proxy: Optional[str] = None,
        session: Optional[Session] = None,
    ) -> None:
        self.session = session or Session(language=language, region=region)
        if transport is None:
            options: Dict[str, Any] = dict(
                timeout=timeout, retries=retries, prefer_ipv4=prefer_ipv4, cookies=cookies, proxy=proxy
            )
            if user_agent:
                options["user_agent"] = user_agent
            transport = UrllibTransport(**options)
        self.transport = transport

    def __enter__(self) -> "InnerPy":
        return self

    def __exit__(self, *exc_info: Any) -> None:
        self.close()

    def close(self) -> None:
        """Release resources. Safe to call more than once.

        The default transport holds nothing that needs closing, so this is a
        no-op today. It exists so code written with ``with InnerPy() as c`` keeps
        working if a future transport needs cleanup.
        """

    def __repr__(self) -> str:
        return "InnerPy(language=%r, region=%r)" % (self.session.language, self.session.region)

    # ------------------------------------------------------------------ plumbing

    def _text(self, url: str, timeout: Optional[float] = None) -> str:
        return self.transport.request(url, timeout=timeout).decode("utf-8", "replace")

    def _ensure_session(self) -> None:
        if self.session.learned:
            return
        try:
            self.session.learn(self._text(BASE_URL + "/"))
        except InnerPyError:
            pass

    def call(
        self,
        endpoint: str,
        body: Optional[Dict[str, Any]] = None,
        client: Union[str, ClientProfile] = "WEB",
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Call any InnerTube endpoint and return the raw JSON.

        This is the escape hatch for everything InnerPy does not wrap yet. The
        request ``context`` is added for you.

        Args:
            endpoint: Endpoint path below ``/youtubei/v1/``, for example
                ``"search"``, ``"browse"``, ``"next"``, ``"player"`` or
                ``"navigation/resolve_url"``.
            body: Endpoint-specific fields (``{"query": "cats"}``).
            client: A key of :data:`innerpy.CLIENTS` or a custom
                :class:`innerpy.ClientProfile`.
            timeout: Seconds before giving up.

        Returns:
            The decoded JSON response.

        Raises:
            InvalidInputError: Unknown client name.
            NetworkError: The request failed.
            ParseError: The response was not JSON.
        """
        profile = self._profile(client)
        payload: Dict[str, Any] = {"context": {"client": self.session.context(profile)}}
        payload.update(body or {})
        url = "%s%s?prettyPrint=false&key=%s" % (API_URL, endpoint, self.session.key_for(profile))
        headers = {
            "Content-Type": "application/json",
            "Origin": BASE_URL,
            "X-YouTube-Client-Name": profile.client_id,
            "X-YouTube-Client-Version": str(payload["context"]["client"]["clientVersion"]),
        }
        if profile.user_agent:
            headers["User-Agent"] = profile.user_agent
        if self.session.visitor_data:
            headers["X-Goog-Visitor-Id"] = self.session.visitor_data
        raw = self.transport.request(url, json.dumps(payload).encode("utf-8"), headers, timeout)
        try:
            data = json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise ParseError("%s did not return JSON: %s" % (endpoint, exc)) from exc
        if not isinstance(data, dict):
            raise ParseError("%s returned an unexpected %s" % (endpoint, type(data).__name__))
        return data

    @staticmethod
    def _profile(client: Union[str, ClientProfile]) -> ClientProfile:
        if isinstance(client, ClientProfile):
            return client
        if client not in CLIENTS:
            raise InvalidInputError("unknown client %r (expected one of: %s)" % (client, ", ".join(CLIENTS)))
        return CLIENTS[client]

    @staticmethod
    def _video_id(value: str) -> str:
        found = urls.video_id(value or "")
        if not found:
            raise InvalidInputError("not a video ID or video link: %r" % (value,))
        return found

    @staticmethod
    def _check_kind(kind: str) -> None:
        if kind not in SEARCH_KINDS:
            raise InvalidInputError("unknown kind %r (expected one of: %s)" % (kind, ", ".join(SEARCH_KINDS)))

    @staticmethod
    def _fallback(channel: Optional[ChannelLike]) -> Optional[ChannelRef]:
        if channel is None:
            return None
        if isinstance(channel, ChannelRef):
            return channel
        if isinstance(channel, str):
            return ChannelRef(id=channel)
        return ChannelRef(id=channel.id, name=channel.name, avatar=channel.avatar, handle=channel.handle)

    # -------------------------------------------------------------------- search

    def search(
        self,
        query: str,
        kind: str = "video",
        *,
        sort: Optional[str] = None,
        upload_date: Optional[str] = None,
        duration: Optional[str] = None,
        features: Iterable[str] = (),
    ) -> Page:
        """Search YouTube.

        The website's results page is tried first and the API second, so a
        change in one of them does not break search.

        Args:
            query: What to search for.
            kind: ``"video"`` (default), ``"channel"``, ``"playlist"``,
                ``"short"`` or ``"all"``. With ``"all"`` the page mixes
                :class:`Video`, :class:`Channel` and :class:`Playlist` items in
                the order YouTube ranks them. The filters below are always
                sent, but YouTube may not honour them for ``"short"`` and
                ``"all"``.
            sort: ``"relevance"``, ``"rating"``, ``"date"`` or ``"views"``.
            upload_date: ``"hour"``, ``"today"``, ``"week"``, ``"month"`` or ``"year"``.
            duration: ``"short"`` (under 4 min), ``"medium"`` or ``"long"`` (over 20 min).
            features: Any of ``"hd"``, ``"subtitles"``, ``"creative_commons"``,
                ``"3d"``, ``"live"``, ``"purchased"``, ``"4k"``, ``"360"``,
                ``"location"``, ``"hdr"``, ``"vr180"``.

        Returns:
            A :class:`Page`. An empty page means a genuine "no results".

        Raises:
            InvalidInputError: Empty query or an unknown option.
            NetworkError: YouTube could not be reached by either route.
            ParseError: YouTube answered but the data could not be read.

        Example:
            >>> page = client.search("python tutorial", upload_date="month")
            >>> for video in page:
            ...     print(video.title, video.duration_text)
            >>> more = client.continue_search(page.continuation)
        """
        query = (query or "").strip()
        if not query:
            raise InvalidInputError("the search query is empty")
        self._check_kind(kind)
        type_filter = kind if kind in ("video", "channel", "playlist") else None
        params = filters.encode_search_params(type_filter, sort, upload_date, duration, features)
        errors: List[InnerPyError] = []
        reached = False
        try:
            url = "%s/results?hl=%s&gl=%s&search_query=%s" % (
                BASE_URL,
                urllib.parse.quote(self.session.language),
                urllib.parse.quote(self.session.region),
                urllib.parse.quote_plus(query),
            )
            if params:
                url += "&sp=" + urllib.parse.quote(params, safe="")
            html = self._text(url)
            self.session.learn(html)
            page = renderers.build_page(walk.collect(walk.initial_data(html)), kind)
            reached = True
            if page.items:
                return page
        except InnerPyError as exc:
            errors.append(exc)
        try:
            self._ensure_session()
            body: Dict[str, Any] = {"query": query}
            if params:
                body["params"] = params
            page = renderers.build_page(walk.collect(self.call("search", body)), kind)
            reached = True
            if page.items:
                return page
        except InnerPyError as exc:
            errors.append(exc)
        if reached:
            return Page()
        network = [e for e in errors if isinstance(e, NetworkError)]
        message = "; ".join(str(e) for e in errors)
        if network:
            raise NetworkError("search failed: " + message, network[0].url, network[0].status)
        raise ParseError("search failed: " + message)

    def continue_search(self, token: str, kind: str = "video") -> Page:
        """Load the next page of a search.

        Args:
            token: :attr:`Page.continuation` of the previous page.
            kind: The same *kind* that was used for the search.
        """
        self._check_kind(kind)
        self._ensure_session()
        return renderers.build_page(walk.collect(self.call("search", {"continuation": token})), kind)

    def suggestions(self, query: str) -> List[str]:
        """Autocomplete suggestions for a partial query.

        Args:
            query: What the user typed so far.

        Returns:
            Suggestions, best first. Empty for an empty query.
        """
        query = (query or "").strip()
        if not query:
            return []
        url = "%s?client=youtube&ds=yt&hl=%s&gl=%s&q=%s" % (
            SUGGEST_URL,
            urllib.parse.quote(self.session.language),
            urllib.parse.quote(self.session.region),
            urllib.parse.quote_plus(query),
        )
        body = self._text(url, timeout=10)
        start = body.find("(")
        end = body.rfind(")")
        payload = body[start + 1:end] if 0 <= start < end else body
        try:
            data = json.loads(payload)
            return [str(item[0]) for item in data[1] if item]
        except (ValueError, IndexError, TypeError, KeyError) as exc:
            raise ParseError("could not read the suggestions: %s" % exc) from exc

    # ------------------------------------------------------------------- videos

    def video(self, video: str) -> VideoDetails:
        """Everything the watch page knows about a video, except its streams.

        Args:
            video: Video ID or any YouTube video link.

        Returns:
            :class:`VideoDetails` with title, channel, description, counts,
            the first page of related videos and the token for comments.

        Raises:
            NotFoundError: The video does not exist, or no details could be read.
        """
        video_id = self._video_id(video)
        details = None
        try:
            self._ensure_session()
            details = watch_parser.details(video_id, self.call("next", {"videoId": video_id}))
        except InnerPyError:
            details = None
        if details is None or not details.video.title:
            try:
                data = self.oembed(video_id)
            except InnerPyError:
                data = {}
            if not data.get("title"):
                raise NotFoundError("the details of video %s are not available" % video_id)
            base = details or VideoDetails(video=Video(id=video_id))
            channel = ChannelRef(
                id=base.video.channel.id,
                name=base.video.channel.name or data.get("author_name", ""),
                avatar=base.video.channel.avatar,
            )
            details = VideoDetails(
                video=Video(id=video_id, title=data["title"], channel=channel),
                description=base.description,
                views_text=base.views_text,
                published_text=base.published_text,
                likes_text=base.likes_text,
                comment_count_text=base.comment_count_text,
                related=base.related,
                comments_continuation=base.comments_continuation,
            )
        return details

    def continue_related(self, token: str) -> Page:
        """Load more related videos.

        Args:
            token: :attr:`Page.continuation` of ``VideoDetails.related``.
        """
        self._ensure_session()
        return renderers.build_page(walk.collect(self.call("next", {"continuation": token})), "video")

    def oembed(self, video: str) -> Dict[str, Any]:
        """The public oEmbed data of a video (title, author, thumbnail).

        Needs no session and no API key, which makes it a reliable last resort.
        """
        video_id = self._video_id(video)
        watch = "https://www.youtube.com/watch?v=" + video_id
        raw = self.transport.request(OEMBED_URL % urllib.parse.quote(watch, safe=""), timeout=10)
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise ParseError("oEmbed did not return JSON: %s" % exc) from exc

    # ----------------------------------------------------------------- comments

    def comments(self, video: Union[str, VideoDetails], sort: str = "top") -> Page:
        """Load the first page of a video's comments.

        Args:
            video: Video ID, link, or a :class:`VideoDetails` you already
                have (this saves one request).
            sort: ``"top"`` or ``"newest"``.

        Returns:
            A :class:`Page` of :class:`Comment`. Empty when comments are
            turned off.
        """
        if sort not in ("top", "newest"):
            raise InvalidInputError("unknown sort %r (expected 'top' or 'newest')" % (sort,))
        details = video if isinstance(video, VideoDetails) else self.video(video)
        token = details.comments_continuation
        if not token:
            return Page()
        data = self.call("next", {"continuation": token})
        if sort == "newest":
            _, newest = comments_parser.sort_tokens(data)
            if newest:
                data = self.call("next", {"continuation": newest})
        return comments_parser.page(data)

    def continue_comments(self, token: str) -> Page:
        """Load more comments, or the replies of one comment.

        Args:
            token: :attr:`Page.continuation` of a comments page, or
                :attr:`Comment.replies_continuation`.
        """
        return comments_parser.page(self.call("next", {"continuation": token}))

    # ------------------------------------------------------------------ playback

    def player(self, video: str, client: Union[str, ClientProfile] = "ANDROID_VR", timeout: float = 8.0) -> PlayerResponse:
        """Ask the ``player`` endpoint about a video, with one client.

        Unlike :meth:`streams`, this never raises because a video is not
        playable: check :attr:`PlayerResponse.playable` and
        :attr:`PlayerResponse.reason`.

        Args:
            video: Video ID or link.
            client: Player client name (see :data:`innerpy.CLIENTS`) or a
                custom :class:`innerpy.ClientProfile`.
            timeout: Seconds before giving up.
        """
        video_id = self._video_id(video)
        profile = self._profile(client)
        body = {
            "videoId": video_id,
            "contentCheckOk": True,
            "racyCheckOk": True,
            "playbackContext": {"contentPlaybackContext": {"html5Preference": "HTML5_PREF_WANTS"}},
        }
        data = self.call("player", body, client=profile, timeout=timeout)
        return player_parser.player(video_id, profile.name, data)

    def streams(
        self,
        video: str,
        clients: Optional[Sequence[Union[str, ClientProfile]]] = None,
        *,
        require_direct: bool = True,
        prefer_muxed: bool = True,
        timeout: float = 8.0,
    ) -> PlayerResponse:
        """Get a playable answer for a video, trying several clients.

        Different player clients receive different stream URLs. This method
        walks through *clients* in order and returns the first answer that is
        playable and contains something a simple player can open: a muxed
        format (video and audio in one file) or an HLS manifest.

        YouTube frequently offers only separate video and audio streams. When
        no client has a muxed format or HLS, the first answer that has
        separate streams is returned instead (see
        :meth:`StreamingData.best_pair`).

        Args:
            video: Video ID or link.
            clients: Clients to try, in order. Default:
                :data:`innerpy.DEFAULT_PLAYER_CLIENTS`.
            require_direct: Count only formats whose URL works as it is (no
                signature to decipher, no throttling parameter).
            prefer_muxed: Keep trying further clients while the answer has
                only separate streams. ``False`` returns the first answer
                that has any usable stream.
            timeout: Seconds per client.

        Returns:
            The :class:`PlayerResponse` of the first client that worked.

        Raises:
            PlayabilityError: Every client said the video cannot be played for
                the same reason (private, removed, age-gated, ...).
            NoStreamError: The video is playable, but no client produced a
                usable stream. ``attempts`` lists what happened per client.
        """
        video_id = self._video_id(video)
        attempts: List[str] = []
        refusals: List[PlayabilityError] = []
        separate: Optional[PlayerResponse] = None
        for client in clients or DEFAULT_PLAYER_CLIENTS:
            profile = self._profile(client)
            try:
                response = self.player(video_id, profile, timeout=timeout)
            except InnerPyError as exc:
                attempts.append("%s: %s" % (profile.name, exc))
                continue
            if not response.playable:
                refusals.append(PlayabilityError(response.status, response.reason, profile.name))
                attempts.append("%s: %s: %s" % (profile.name, response.status, (response.reason or "")[:80]))
                continue
            streaming = response.streaming
            if streaming.muxed(require_direct) or streaming.hls_manifest_url:
                return response
            if streaming.audio_only(require_direct) or streaming.video_only(require_direct):
                if not prefer_muxed:
                    return response
                separate = separate or response
                continue
            attempts.append(
                "%s: no direct stream (muxed=%d, adaptive=%d, hls=%s)"
                % (
                    profile.name,
                    len(streaming.formats),
                    len(streaming.adaptive_formats),
                    "yes" if streaming.hls_manifest_url else "no",
                )
            )
        if separate is not None:
            return separate
        if refusals and len(refusals) == len(attempts) and len({r.status for r in refusals}) == 1:
            raise refusals[0]
        raise NoStreamError(attempts)

    def captions(self, video: str, client: Union[str, ClientProfile] = "WEB") -> List[CaptionTrack]:
        """List the subtitle tracks of a video.

        The ``WEB`` client is the default because the mobile clients do not
        always include captions.
        """
        return list(self.player(video, client).captions)

    def fetch_caption(self, track: CaptionTrack, fmt: str = "vtt") -> str:
        """Download a subtitle track.

        Args:
            track: An item of :meth:`captions`.
            fmt: ``"vtt"``, ``"srv3"``, ``"json3"``, ``"ttml"`` or ``""`` for
                YouTube's default XML.
        """
        url = track.url + ("&fmt=" + urllib.parse.quote(fmt) if fmt else "")
        return self._text(url)

    # ------------------------------------------------------------------ channels

    def resolve_url(self, url: str) -> Optional[urls.ParsedURL]:
        """Ask YouTube what a URL points to.

        Needed for links that cannot be decoded locally, such as
        ``youtube.com/c/Name`` or ``youtube.com/user/Name``.

        Returns:
            A :class:`innerpy.urls.ParsedURL`, or ``None`` when YouTube does
            not recognise the URL.
        """
        self._ensure_session()
        data = self.call("navigation/resolve_url", {"url": url})
        endpoint = data.get("endpoint") or {}
        browse = endpoint.get("browseEndpoint") or walk.find(data, "browseEndpoint") or {}
        browse_id = browse.get("browseId", "")
        if browse_id.startswith("UC"):
            return urls.ParsedURL("channel", browse_id)
        if browse_id.startswith("VL"):
            return urls.ParsedURL("playlist", browse_id[2:])
        watch = endpoint.get("watchEndpoint") or {}
        if watch.get("videoId"):
            return urls.ParsedURL("video", watch["videoId"], playlist_id=watch.get("playlistId", ""))
        return None

    def resolve_channel_id(self, channel: ChannelLike) -> str:
        """Turn anything that names a channel into its ``UC...`` ID.

        Args:
            channel: A channel ID, ``@handle``, channel URL, legacy ``/c/`` or
                ``/user/`` URL, a :class:`ChannelRef` or a :class:`ChannelInfo`.

        Raises:
            InvalidInputError: The text does not look like a channel.
            NotFoundError: YouTube does not know the channel.
        """
        if isinstance(channel, (ChannelRef, ChannelInfo)):
            if channel.id:
                return channel.id
            raise InvalidInputError("the channel has no ID")
        parsed = urls.parse(channel or "")
        if parsed is None or parsed.kind not in ("channel", "handle", "channel_url"):
            raise InvalidInputError("not a channel ID, handle or link: %r" % (channel,))
        if parsed.kind == "channel":
            return parsed.id
        target = parsed.url or "https://www.youtube.com/" + parsed.id
        try:
            resolved = self.resolve_url(target)
            if resolved and resolved.kind == "channel":
                return resolved.id
        except InnerPyError:
            pass
        try:
            html = self._text(target)
        except NetworkError as exc:
            if exc.status == 404:
                raise NotFoundError("the channel %r was not found" % (channel,)) from exc
            raise
        match = re.search(r"channel/(UC[0-9A-Za-z_-]{22})", html)
        if not match:
            raise NotFoundError("the channel %r was not found" % (channel,))
        return match.group(1)

    def channel(self, channel: ChannelLike) -> ChannelInfo:
        """Information about a channel.

        Args:
            channel: Anything accepted by :meth:`resolve_channel_id`.

        Raises:
            NotFoundError: The channel does not exist.
        """
        channel_id = self.resolve_channel_id(channel)
        info = channel_parser.info(self._browse(channel_id), channel_id)
        if not info.name:
            raise NotFoundError("the channel %s was not found" % channel_id)
        return info

    def _browse(self, browse_id: str, params: str = "") -> Dict[str, Any]:
        self._ensure_session()
        body: Dict[str, Any] = {"browseId": browse_id}
        if params:
            body["params"] = params
        try:
            return self.call("browse", body)
        except NetworkError as exc:
            if exc.status == 404:
                raise NotFoundError("%s was not found" % browse_id) from exc
            raise

    def _channel_tab(self, channel: ChannelLike, tab: str, kind: str) -> ChannelPage:
        channel_id = self.resolve_channel_id(channel)
        try:
            data = self._browse(channel_id, CHANNEL_TABS[tab])
        except NotFoundError:
            raise
        except InnerPyError:
            if tab != "videos":
                raise
            data = {}
        info = channel_parser.info(data, channel_id)
        page = channel_parser.tab(data, info, kind) if data else Page()
        if tab == "videos" and not page.items:
            page = self.rss(channel_id, ChannelRef(id=channel_id, name=info.name, avatar=info.avatar))
            if not info.name and page.items:
                info = dataclasses.replace(info, name=page.items[0].channel.name)
        elif not info.name and not page.items:
            raise NotFoundError("the channel %s was not found" % channel_id)
        return ChannelPage(info=info, page=page)

    def channel_videos(self, channel: ChannelLike) -> ChannelPage:
        """A channel and the first page of its **Videos** tab.

        If YouTube returns nothing for the tab, the channel's public RSS feed
        (its 15 latest uploads) is used instead.
        """
        return self._channel_tab(channel, "videos", "video")

    def channel_shorts(self, channel: ChannelLike) -> ChannelPage:
        """A channel and the first page of its **Shorts** tab."""
        return self._channel_tab(channel, "shorts", "short")

    def channel_streams(self, channel: ChannelLike) -> ChannelPage:
        """A channel and the first page of its **Live** tab."""
        return self._channel_tab(channel, "streams", "video")

    def channel_playlists(self, channel: ChannelLike) -> ChannelPage:
        """A channel and the first page of its **Playlists** tab."""
        return self._channel_tab(channel, "playlists", "playlist")

    def continue_channel(self, token: str, kind: str = "video", channel: Optional[ChannelLike] = None) -> Page:
        """Load the next page of a channel tab.

        Args:
            token: :attr:`Page.continuation` of the previous page.
            kind: ``"video"``, ``"short"`` or ``"playlist"``, matching the tab.
            channel: The channel (``ChannelInfo`` or ``ChannelRef``). Videos in
                a channel tab do not repeat the channel name, so it is filled in
                from this.
        """
        self._check_kind(kind)
        self._ensure_session()
        data = self.call("browse", {"continuation": token})
        return renderers.build_page(walk.collect(data), kind, self._fallback(channel))

    def rss(self, channel: ChannelLike, fallback: Optional[ChannelRef] = None) -> Page:
        """The latest uploads of a channel from its public RSS feed.

        It is fast, needs no session, and never fails because of YouTube's
        internal changes, but it only lists about 15 videos and has no
        continuation.
        """
        channel_id = self.resolve_channel_id(channel)
        fallback = fallback or ChannelRef(id=channel_id)
        raw = self.transport.request(RSS_URL % channel_id, timeout=15)
        try:
            root = ElementTree.fromstring(raw)
        except ElementTree.ParseError as exc:
            raise ParseError("the RSS feed is not valid XML: %s" % exc) from exc
        author = root.findtext(_ATOM + "author/" + _ATOM + "name") or fallback.name
        items = []
        for entry in root.findall(_ATOM + "entry"):
            video_id = entry.findtext(_YOUTUBE + "videoId")
            if not video_id:
                continue
            statistics = entry.find(_MEDIA + "group/" + _MEDIA + "community/" + _MEDIA + "statistics")
            views = "%s views" % statistics.get("views", "0") if statistics is not None else ""
            items.append(
                Video(
                    id=video_id,
                    title=entry.findtext(_ATOM + "title") or "",
                    channel=ChannelRef(id=channel_id, name=author, avatar=fallback.avatar, handle=fallback.handle),
                    views_text=views,
                    published_text=(entry.findtext(_ATOM + "published") or "")[:10],
                )
            )
        return Page(items=tuple(items))

    # ----------------------------------------------------------------- playlists

    def playlist(self, playlist: str) -> PlaylistPage:
        """A playlist and the first page of its videos.

        Args:
            playlist: Playlist ID or any link containing ``list=``.

        Raises:
            NotFoundError: The playlist does not exist or is private.
        """
        playlist_id = urls.playlist_id(playlist or "")
        if not playlist_id:
            raise InvalidInputError("not a playlist ID or link: %r" % (playlist,))
        browse_id = playlist_id if playlist_id.startswith("VL") else "VL" + playlist_id
        data = self._browse(browse_id)
        info = channel_parser.playlist_info(data, playlist_id[2:] if playlist_id.startswith("VL") else playlist_id)
        page = renderers.build_page(walk.collect(data), "video")
        if not info.title and not page.items:
            raise NotFoundError("the playlist %s was not found" % playlist_id)
        return PlaylistPage(info=info, page=page)

    def continue_playlist(self, token: str) -> Page:
        """Load the next page of a playlist's videos."""
        self._ensure_session()
        return renderers.build_page(walk.collect(self.call("browse", {"continuation": token})), "video")
