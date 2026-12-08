"""Shared test helpers: a fake transport and hand-written InnerTube fixtures.

The fixtures are small, hand-written responses that follow the shapes YouTube
uses. They are *not* recordings, so they prove that the parsers handle those
shapes, not that YouTube still sends them. See docs/testing.md.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from innerpy import InnerPy, NetworkError  # noqa: E402


class FakeTransport:
    """A transport that answers from a list of ``(matcher, response)`` routes.

    *matcher* is a substring of the URL or a callable ``(url, body) -> bool``.
    *response* is bytes, str, a JSON-able object, an exception to raise, or a
    callable ``(url, body) -> response``.
    """

    def __init__(self, routes=()):
        self.routes = list(routes)
        self.calls = []

    def request(self, url, data=None, headers=None, timeout=None):
        body = json.loads(data.decode("utf-8")) if data else None
        self.calls.append({"url": url, "body": body, "headers": headers or {}, "timeout": timeout})
        for matcher, response in self.routes:
            hit = matcher(url, body) if callable(matcher) else matcher in url
            if not hit:
                continue
            if callable(response):
                response = response(url, body)
            if isinstance(response, Exception):
                raise response
            if isinstance(response, bytes):
                return response
            if isinstance(response, str):
                return response.encode("utf-8")
            return json.dumps(response).encode("utf-8")
        raise NetworkError("no route for %s" % url, url)

    def endpoints(self):
        return [call["url"].split("/youtubei/v1/")[1].split("?")[0] for call in self.calls if "/youtubei/v1/" in call["url"]]


def make_client(*routes, **options):
    transport = FakeTransport(routes)
    client = InnerPy(transport=transport, **options)
    client.session.learned = True
    return client, transport


def page_html(data):
    return "<html><script>var ytInitialData = %s;</script></html>" % json.dumps(data)


def token(value):
    return {"continuationItemRenderer": {"continuationEndpoint": {"continuationCommand": {"token": value}}}}


def runs(text):
    return {"runs": [{"text": text}]}


VIDEO_RENDERER = {
    "videoRenderer": {
        "videoId": "aaaaaaaaaaa",
        "title": runs("First video"),
        "ownerText": {
            "runs": [
                {
                    "text": "Chan One",
                    "navigationEndpoint": {
                        "browseEndpoint": {"browseId": "UC" + "a" * 22, "canonicalBaseUrl": "/@chanone"}
                    },
                }
            ]
        },
        "lengthText": {"simpleText": "4:05"},
        "viewCountText": {"simpleText": "1.2M views"},
        "publishedTimeText": {"simpleText": "3 years ago"},
        "thumbnail": {"thumbnails": [{"url": "https://i.ytimg.com/a.jpg", "width": 120, "height": 90}]},
        "channelThumbnailSupportedRenderers": {
            "channelThumbnailWithLinkRenderer": {"thumbnail": {"thumbnails": [{"url": "//yt3.ggpht.com/av"}]}}
        },
    }
}

LIVE_RENDERER = {
    "videoRenderer": {
        "videoId": "lllllllllll",
        "title": runs("Live now"),
        "ownerText": runs("Streamer"),
        "viewCountText": runs("500 watching"),
        "thumbnailOverlays": [{"thumbnailOverlayTimeStatusRenderer": {"style": "LIVE"}}],
    }
}

LOCKUP_VIDEO = {
    "lockupViewModel": {
        "contentId": "bbbbbbbbbbb",
        "contentType": "LOCKUP_CONTENT_TYPE_VIDEO",
        "contentImage": {
            "thumbnailViewModel": {
                "image": {"sources": [{"url": "https://i.ytimg.com/b.jpg", "width": 320, "height": 180}]},
                "overlays": [{"thumbnailOverlayBadgeViewModel": {"text": "12:34"}}],
            }
        },
        "metadata": {
            "lockupMetadataViewModel": {
                "title": {"content": "Lockup video"},
                "metadata": {
                    "contentMetadataViewModel": {
                        "metadataRows": [
                            {"metadataParts": [{"text": {"content": "Chan Two"}}]},
                            {
                                "metadataParts": [
                                    {"text": {"content": "10K views"}},
                                    {"text": {"content": "2 days ago"}},
                                ]
                            },
                        ]
                    }
                },
            }
        },
    }
}

CHANNEL_RENDERER = {
    "channelRenderer": {
        "channelId": "UC" + "c" * 22,
        "title": {"simpleText": "Chan Three"},
        "thumbnail": {"thumbnails": [{"url": "//yt3.ggpht.com/c"}]},
        "subscriberCountText": {"simpleText": "@chanthree"},
        "videoCountText": {"simpleText": "1.5M subscribers"},
        "descriptionSnippet": runs("About three"),
    }
}

PLAYLIST_RENDERER = {
    "playlistRenderer": {
        "playlistId": "PL" + "p" * 16,
        "title": {"simpleText": "A playlist"},
        "videoCount": "42",
        "shortBylineText": {
            "runs": [{"text": "Owner", "navigationEndpoint": {"browseEndpoint": {"browseId": "UC" + "o" * 22}}}]
        },
        "thumbnails": [{"thumbnails": [{"url": "https://i.ytimg.com/p.jpg", "width": 100, "height": 50}]}],
    }
}

SHORT_LOCKUP = {
    "shortsLockupViewModel": {
        "onTap": {"innertubeCommand": {"reelWatchEndpoint": {"videoId": "sssssssssss"}}},
        "overlayMetadata": {"primaryText": {"content": "A short"}, "secondaryText": {"content": "9K views"}},
        "thumbnail": {"sources": [{"url": "https://i.ytimg.com/s.jpg"}]},
    }
}

REEL = {"reelItemRenderer": {"videoId": "rrrrrrrrrrr", "headline": {"simpleText": "Reel"}}}


def search_response(items, more="NEXT"):
    contents = list(items)
    if more:
        contents.append(token(more))
    return {"contents": {"sectionListRenderer": {"contents": [{"itemSectionRenderer": {"contents": contents}}]}}}


def streaming(formats=None, adaptive=None, hls=""):
    data = {"formats": formats or [], "adaptiveFormats": adaptive or [], "expiresInSeconds": "21540"}
    if hls:
        data["hlsManifestUrl"] = hls
    return data


def fmt(itag, height, url=None, mime='video/mp4; codecs="avc1.42001E, mp4a.40.2"', **extra):
    entry = {"itag": itag, "mimeType": mime, "height": height, "width": height * 16 // 9, "qualityLabel": "%dp" % height}
    entry["url"] = url if url is not None else "https://cdn.example/%d?x=1" % itag
    entry.update(extra)
    return entry


def player_response(video_id="dQw4w9WgXcQ", status="OK", reason="", stream=None):
    data = {
        "playabilityStatus": {"status": status},
        "videoDetails": {
            "videoId": video_id,
            "title": "Never gonna",
            "author": "Rick",
            "channelId": "UC" + "r" * 22,
            "lengthSeconds": "212",
            "viewCount": "1000",
            "shortDescription": "desc",
            "keywords": ["a", "b"],
            "thumbnail": {"thumbnails": [{"url": "https://i.ytimg.com/t.jpg", "width": 1, "height": 1}]},
        },
    }
    if reason:
        data["playabilityStatus"]["reason"] = reason
    if stream is not None:
        data["streamingData"] = stream
    return data
