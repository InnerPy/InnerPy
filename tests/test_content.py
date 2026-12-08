import asyncio
import io
import json
import unittest
from contextlib import redirect_stdout

import support
from support import (
    LOCKUP_VIDEO,
    PLAYLIST_RENDERER,
    SHORT_LOCKUP,
    VIDEO_RENDERER,
    make_client,
    runs,
    token,
)

import innerpy
from innerpy import ChannelInfo, ChannelRef

CID = "UC" + "a" * 22
VID = "dQw4w9WgXcQ"


def next_response():
    return {
        "contents": {
            "twoColumnWatchNextResults": {
                "results": {
                    "results": {
                        "contents": [
                            {
                                "videoPrimaryInfoRenderer": {
                                    "title": runs("Never gonna give you up"),
                                    "viewCount": {"videoViewCountRenderer": {"viewCount": {"simpleText": "1,234 views"}}},
                                    "dateText": {"simpleText": "Oct 25, 2009"},
                                    "videoActions": {
                                        "menuRenderer": {
                                            "topLevelButtons": [
                                                {
                                                    "segmentedLikeDislikeButtonViewModel": {
                                                        "likeButtonViewModel": {
                                                            "likeButtonViewModel": {
                                                                "toggleButtonViewModel": {
                                                                    "toggleButtonViewModel": {
                                                                        "defaultButtonViewModel": {"buttonViewModel": {"title": "17M"}}
                                                                    }
                                                                }
                                                            }
                                                        }
                                                    }
                                                }
                                            ]
                                        }
                                    },
                                }
                            },
                            {
                                "videoSecondaryInfoRenderer": {
                                    "attributedDescription": {"content": "The description"},
                                    "owner": {
                                        "videoOwnerRenderer": {
                                            "title": runs("Rick Astley"),
                                            "subscriberCountText": {"simpleText": "4M subscribers"},
                                            "thumbnail": {"thumbnails": [{"url": "https://yt3/rick"}]},
                                            "navigationEndpoint": {"browseEndpoint": {"browseId": CID, "canonicalBaseUrl": "/@RickAstley"}},
                                        }
                                    },
                                }
                            },
                        ]
                    }
                },
                "secondaryResults": {
                    "secondaryResults": {
                        "results": [
                            {"compactVideoRenderer": {"videoId": "ccccccccccc", "title": {"simpleText": "Related one"}, "longBylineText": runs("Other"), "lengthText": {"simpleText": "3:00"}}},
                            LOCKUP_VIDEO,
                            token("REL2"),
                        ]
                    }
                },
            }
        },
        "engagementPanels": [
            {
                "engagementPanelSectionListRenderer": {
                    "panelIdentifier": "engagement-panel-comments-section",
                    "header": {"engagementPanelTitleHeaderRenderer": {"contextualInfo": runs("2,345")}},
                    "content": {"sectionListRenderer": {"contents": [{"itemSectionRenderer": {"contents": [token("CMT1")]}}]}},
                }
            }
        ],
    }


def comments_response(view_model=True, more="CMT2"):
    threads = []
    mutations = []
    for number in (1, 2):
        comment_id = "c%d" % number
        if view_model:
            threads.append(
                {
                    "commentThreadRenderer": {
                        "commentViewModel": {"commentViewModel": {"commentId": comment_id, "commentKey": "k%d" % number}},
                        "replies": {"commentRepliesRenderer": {"contents": [token("REPLIES%d" % number)]}} if number == 1 else {},
                    }
                }
            )
            mutations.append(
                {
                    "payload": {
                        "commentEntityPayload": {
                            "properties": {"commentId": comment_id, "content": {"content": "text %d" % number}, "publishedTime": "2 days ago"},
                            "author": {"channelId": "UCx", "displayName": "@user%d" % number, "avatarThumbnailUrl": "https://yt3/u"},
                            "toolbar": {"likeCountNotliked": "12" if number == 1 else "0", "replyCount": "3" if number == 1 else "", "heartState": "TOOLBAR_HEART_STATE_HEARTED" if number == 1 else ""},
                        }
                    }
                }
            )
        else:
            threads.append(
                {
                    "commentThreadRenderer": {
                        "comment": {
                            "commentRenderer": {
                                "commentId": comment_id,
                                "authorText": {"simpleText": "legacy%d" % number},
                                "contentText": runs("legacy text %d" % number),
                                "voteCount": {"simpleText": "5"},
                                "publishedTimeText": runs("1 day ago"),
                                "replyCount": 2,
                            }
                        }
                    }
                }
            )
    items = threads + ([token(more)] if more else [])
    header = {
        "commentsHeaderRenderer": {
            "sortMenu": {
                "sortFilterSubMenuRenderer": {
                    "subMenuItems": [
                        {"title": "Top", "serviceEndpoint": {"continuationCommand": {"token": "TOPTOKEN"}}},
                        {"title": "Newest", "serviceEndpoint": {"continuationCommand": {"token": "NEWTOKEN"}}},
                    ]
                }
            }
        }
    }
    return {
        "onResponseReceivedEndpoints": [
            {"reloadContinuationItemsCommand": {"slot": "RELOAD_CONTINUATION_SLOT_BODY", "continuationItems": [header] + items}}
        ],
        "frameworkUpdates": {"entityBatchUpdate": {"mutations": mutations}},
    }


class VideoTests(unittest.TestCase):
    def test_video_details(self):
        client, transport = make_client(("/youtubei/v1/next", next_response()))
        details = client.video("https://www.youtube.com/watch?v=" + VID)
        self.assertEqual(details.video.id, VID)
        self.assertEqual(details.video.title, "Never gonna give you up")
        self.assertEqual(details.description, "The description")
        self.assertEqual((details.views_text, details.published_text, details.likes_text), ("1,234 views", "Oct 25, 2009", "17M"))
        channel = details.video.channel
        self.assertEqual((channel.id, channel.name, channel.subscribers_text, channel.handle), (CID, "Rick Astley", "4M subscribers", "@RickAstley"))
        self.assertEqual(details.comments_continuation, "CMT1")
        self.assertEqual(details.comment_count_text, "2,345")
        self.assertEqual([v.id for v in details.related], ["ccccccccccc", "bbbbbbbbbbb"])
        self.assertEqual(details.related.continuation, "REL2")
        self.assertEqual(transport.calls[0]["body"]["videoId"], VID)

    def test_oembed_fallback(self):
        client, _ = make_client(
            ("/youtubei/v1/next", innerpy.NetworkError("down")),
            ("oembed", {"title": "From oEmbed", "author_name": "Someone"}),
        )
        details = client.video(VID)
        self.assertEqual((details.video.title, details.video.channel.name), ("From oEmbed", "Someone"))

    def test_not_found(self):
        client, _ = make_client(("/youtubei/v1/next", {}), ("oembed", innerpy.NetworkError("404", status=404)))
        with self.assertRaises(innerpy.NotFoundError):
            client.video(VID)

    def test_related_continuation(self):
        client, transport = make_client(("/youtubei/v1/next", {"x": [LOCKUP_VIDEO]}))
        page = client.continue_related("REL2")
        self.assertEqual(page[0].id, "bbbbbbbbbbb")
        self.assertEqual(transport.calls[0]["body"]["continuation"], "REL2")


class CommentTests(unittest.TestCase):
    def test_view_model_comments(self):
        client, transport = make_client(("/youtubei/v1/next", lambda url, body: next_response() if "videoId" in body else comments_response()))
        page = client.comments(VID)
        self.assertEqual([c.id for c in page], ["c1", "c2"])
        first = page[0]
        self.assertEqual((first.text, first.likes_text, first.published_text), ("text 1", "12", "2 days ago"))
        self.assertEqual((first.author.name, first.author.id), ("@user1", "UCx"))
        self.assertEqual((first.reply_count, first.replies_continuation, first.is_hearted), (3, "REPLIES1", True))
        self.assertEqual(page[1].likes_text, "")
        self.assertIsNone(page[1].replies_continuation)
        self.assertEqual(page.continuation, "CMT2")  # the nested reply token is not the page token
        self.assertEqual(transport.calls[1]["body"]["continuation"], "CMT1")

    def test_legacy_comments(self):
        client, _ = make_client(("/youtubei/v1/next", comments_response(view_model=False, more="")))
        page = client.continue_comments("X")
        self.assertEqual([c.text for c in page], ["legacy text 1", "legacy text 2"])
        self.assertEqual((page[0].likes_text, page[0].reply_count), ("5", 2))
        self.assertIsNone(page.continuation)

    def test_newest_sort_uses_the_sort_menu(self):
        def respond(url, body):
            if "videoId" in body:
                return next_response()
            return comments_response()

        client, transport = make_client(("/youtubei/v1/next", respond))
        client.comments(VID, sort="newest")
        self.assertEqual([c["body"].get("continuation") for c in transport.calls[1:]], ["CMT1", "NEWTOKEN"])
        with self.assertRaises(innerpy.InvalidInputError):
            client.comments(VID, sort="best")

    def test_replies_without_threads(self):
        data = comments_response()
        data["onResponseReceivedEndpoints"][0]["reloadContinuationItemsCommand"]["continuationItems"] = []
        client, _ = make_client(("/youtubei/v1/next", data))
        self.assertEqual(len(client.continue_comments("REPLIES1")), 2)

    def test_comments_off(self):
        data = next_response()
        del data["engagementPanels"]
        client, transport = make_client(("/youtubei/v1/next", data))
        self.assertEqual(len(client.comments(VID)), 0)
        self.assertEqual(len(transport.calls), 1)


def channel_response(items, more=""):
    return {
        "metadata": {
            "channelMetadataRenderer": {
                "title": "Chan One",
                "externalId": CID,
                "description": "About",
                "vanityChannelUrl": "http://www.youtube.com/@chanone",
                "avatar": {"thumbnails": [{"url": "https://yt3/av"}]},
                "keywords": "music \"live\"",
                "rssUrl": "https://www.youtube.com/feeds/videos.xml?channel_id=" + CID,
                "isFamilySafe": True,
            }
        },
        "header": {"x": {"subscriberCountText": {"simpleText": "1.5M subscribers"}, "videosCountText": runs("123 videos")}},
        "contents": {"tab": {"content": items + ([token(more)] if more else [])}},
    }


RSS = """<?xml version="1.0"?><feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom">
<author><name>RSS Author</name></author>
<entry><yt:videoId>rssvideo001</yt:videoId><title>RSS video</title><published>2024-05-06T10:00:00+00:00</published>
<media:group><media:community><media:statistics views="777"/></media:community></media:group></entry></feed>"""


class ChannelTests(unittest.TestCase):
    def test_channel_info(self):
        client, transport = make_client(("/youtubei/v1/browse", channel_response([])))
        info = client.channel(CID)
        self.assertIsInstance(info, ChannelInfo)
        self.assertEqual((info.id, info.name, info.handle), (CID, "Chan One", "@chanone"))
        self.assertEqual((info.subscribers_text, info.video_count_text), ("1.5M subscribers", "123 videos"))
        self.assertEqual((info.is_family_safe, info.keywords[0]), (True, "music"))
        self.assertEqual(transport.calls[0]["body"], {**transport.calls[0]["body"], "browseId": CID})

    def test_handle_is_resolved(self):
        resolved = {"endpoint": {"browseEndpoint": {"browseId": CID}}}
        client, transport = make_client(("navigation/resolve_url", resolved), ("/youtubei/v1/browse", channel_response([])))
        self.assertEqual(client.channel("@chanone").id, CID)
        self.assertEqual(transport.calls[0]["body"]["url"], "https://www.youtube.com/@chanone")

    def test_handle_html_fallback(self):
        client, _ = make_client(
            ("navigation/resolve_url", innerpy.NetworkError("x")),
            ("youtube.com/@", '<link rel="canonical" href="https://www.youtube.com/channel/%s">' % CID),
        )
        self.assertEqual(client.resolve_channel_id("@chanone"), CID)

    def test_videos_tab_and_continuation(self):
        client, transport = make_client(("/youtubei/v1/browse", lambda url, body: channel_response([VIDEO_RENDERER, LOCKUP_VIDEO], "MORE") if "browseId" in body else {"x": [VIDEO_RENDERER]}))
        result = client.channel_videos(CID)
        self.assertEqual(result.info.name, "Chan One")
        self.assertEqual(len(result.page), 2)
        self.assertEqual(result.page.continuation, "MORE")
        self.assertEqual(transport.calls[0]["body"]["params"], innerpy.CHANNEL_TABS["videos"])
        more = client.continue_channel("MORE", channel=result.info)
        self.assertEqual(more[0].id, "aaaaaaaaaaa")
        # videos in a tab inherit the channel when they do not name one
        bare = {"videoRenderer": {"videoId": "nnnnnnnnnnn", "title": runs("Bare")}}
        client, _ = make_client(("/youtubei/v1/browse", {"x": [bare]}))
        page = client.continue_channel("T", channel=ChannelRef(id=CID, name="Fallback"))
        self.assertEqual((page[0].channel.id, page[0].channel.name), (CID, "Fallback"))

    def test_videos_tab_falls_back_to_rss(self):
        client, _ = make_client(("/youtubei/v1/browse", innerpy.NetworkError("down")), ("feeds/videos.xml", RSS))
        result = client.channel_videos(CID)
        self.assertEqual(result.page[0].id, "rssvideo001")
        self.assertEqual((result.page[0].views_text, result.page[0].published_text), ("777 views", "2024-05-06"))
        self.assertEqual(result.info.id, CID)

    def test_shorts_and_playlists_tabs(self):
        client, transport = make_client(("/youtubei/v1/browse", channel_response([SHORT_LOCKUP])))
        self.assertEqual(client.channel_shorts(CID).page[0].id, "sssssssssss")
        self.assertEqual(transport.calls[-1]["body"]["params"], innerpy.CHANNEL_TABS["shorts"])
        client, _ = make_client(("/youtubei/v1/browse", channel_response([PLAYLIST_RENDERER])))
        self.assertEqual(client.channel_playlists(CID).page[0].video_count, 42)

    def test_unknown_channel(self):
        client, _ = make_client(("/youtubei/v1/browse", innerpy.NetworkError("nf", status=404)))
        with self.assertRaises(innerpy.NotFoundError):
            client.channel(CID)
        with self.assertRaises(innerpy.InvalidInputError):
            client.channel("hello there")

    def test_resolve_url_kinds(self):
        client, _ = make_client(("navigation/resolve_url", {"endpoint": {"watchEndpoint": {"videoId": VID}}}))
        self.assertEqual(client.resolve_url("https://x").kind, "video")
        client, _ = make_client(("navigation/resolve_url", {"endpoint": {"browseEndpoint": {"browseId": "VLPLabcdefghijklmnop"}}}))
        self.assertEqual(client.resolve_url("https://x").id, "PLabcdefghijklmnop")
        client, _ = make_client(("navigation/resolve_url", {}))
        self.assertIsNone(client.resolve_url("https://x"))


class PlaylistTests(unittest.TestCase):
    def test_playlist(self):
        item = {"playlistVideoRenderer": {"videoId": "ddddddddddd", "title": runs("In playlist"), "shortBylineText": runs("Uploader"), "lengthSeconds": "125"}}
        data = {
            "header": {"playlistHeaderRenderer": {"playlistId": "PLabcdefghijklmnop", "title": {"simpleText": "My list"}, "numVideosText": runs("7 videos"), "ownerText": runs("Me")}},
            "contents": {"x": [item, token("PLNEXT")]},
        }
        client, transport = make_client(("/youtubei/v1/browse", data))
        result = client.playlist("https://www.youtube.com/playlist?list=PLabcdefghijklmnop")
        self.assertEqual(transport.calls[0]["body"]["browseId"], "VLPLabcdefghijklmnop")
        self.assertEqual((result.info.title, result.info.video_count, result.info.owner.name), ("My list", 7, "Me"))
        self.assertEqual((result.page[0].id, result.page[0].duration_text, result.page[0].channel.name), ("ddddddddddd", "2:05", "Uploader"))
        self.assertEqual(result.page.continuation, "PLNEXT")
        again, _ = make_client(("/youtubei/v1/browse", {"x": [item]}))
        more = again.continue_playlist("PLNEXT")
        self.assertEqual([v.id for v in more], ["ddddddddddd"])
        self.assertIsNone(more.continuation)

    def test_not_found_and_invalid(self):
        client, _ = make_client(("/youtubei/v1/browse", {}))
        with self.assertRaises(innerpy.NotFoundError):
            client.playlist("PLabcdefghijklmnop")
        with self.assertRaises(innerpy.InvalidInputError):
            client.playlist("nope")


class AsyncAndCliTests(unittest.TestCase):
    def test_async_mirrors_sync(self):
        async def main():
            async with innerpy.AsyncInnerPy(transport=support.FakeTransport([("/youtubei/v1/search", support.search_response([VIDEO_RENDERER]))])) as client:
                client.session.learned = True
                page, again = await asyncio.gather(client.continue_search("T"), client.continue_search("T"))
                return page, again

        page, again = asyncio.run(main())
        self.assertEqual(page[0].id, again[0].id)
        for name in ("search", "streams", "video", "comments", "channel_videos", "playlist"):
            self.assertTrue(asyncio.iscoroutinefunction(getattr(innerpy.AsyncInnerPy, name)), name)
        self.assertIn("Search YouTube", innerpy.AsyncInnerPy.search.__doc__)

    def test_async_propagates_errors(self):
        async def main():
            client = innerpy.AsyncInnerPy(transport=support.FakeTransport())
            await client.search("x")

        with self.assertRaises(innerpy.NetworkError):
            asyncio.run(main())

    def test_cli_parse(self):
        from innerpy.cli import main

        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["parse", "https://youtu.be/" + VID])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["id"], VID)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["parse", "nothing"]), 1)

    def test_cli_url_prints_one_url_or_a_pair(self):
        from innerpy import cli

        muxed = support.player_response(stream=support.streaming(formats=[support.fmt(18, 360)]))
        pair = support.player_response(
            stream=support.streaming(
                adaptive=[
                    support.fmt(136, 720, mime='video/mp4; codecs="avc1"'),
                    support.fmt(140, 0, mime='audio/mp4; codecs="mp4a.40.2"'),
                ]
            )
        )
        outputs = []
        for answer in (muxed, pair):
            fake = support.FakeTransport([("/player", answer)])
            original = cli.InnerPy
            cli.InnerPy = lambda **options: innerpy.InnerPy(transport=fake)
            out = io.StringIO()
            try:
                with redirect_stdout(out):
                    self.assertEqual(cli.main(["url", VID]), 0)
            finally:
                cli.InnerPy = original
            outputs.append(out.getvalue().splitlines())
        self.assertEqual(outputs[0], ["https://cdn.example/18?x=1"])
        self.assertEqual(outputs[1], ["video: https://cdn.example/136?x=1", "audio: https://cdn.example/140?x=1"])

    def test_every_async_method_exists_on_the_sync_client(self):
        from innerpy.aio import _METHODS

        for name in _METHODS:
            self.assertTrue(callable(getattr(innerpy.InnerPy, name)), name)


if __name__ == "__main__":
    unittest.main()
