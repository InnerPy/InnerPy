import unittest

import support
from support import (
    CHANNEL_RENDERER,
    LIVE_RENDERER,
    LOCKUP_VIDEO,
    PLAYLIST_RENDERER,
    REEL,
    SHORT_LOCKUP,
    VIDEO_RENDERER,
    make_client,
    page_html,
    search_response,
)

import innerpy
from innerpy import Channel, Playlist, Video


class SearchTests(unittest.TestCase):
    def test_video_search_from_results_page(self):
        data = search_response([VIDEO_RENDERER, LOCKUP_VIDEO, LIVE_RENDERER, VIDEO_RENDERER])
        client, transport = make_client(("/results", page_html(data)))
        page = client.search("lofi")
        self.assertEqual([v.id for v in page], ["aaaaaaaaaaa", "bbbbbbbbbbb", "lllllllllll"])
        self.assertEqual(page.continuation, "NEXT")
        self.assertTrue(page.has_more)
        first = page[0]
        self.assertIsInstance(first, Video)
        self.assertEqual(first.title, "First video")
        self.assertEqual(first.channel.name, "Chan One")
        self.assertEqual(first.channel.id, "UC" + "a" * 22)
        self.assertEqual(first.channel.handle, "@chanone")
        self.assertEqual(first.channel.avatar, "https://yt3.ggpht.com/av")
        self.assertEqual((first.duration_text, first.duration_seconds), ("4:05", 245))
        self.assertEqual((first.views_text, first.published_text), ("1.2M views", "3 years ago"))
        self.assertEqual(first.thumbnail_url, "https://i.ytimg.com/a.jpg")
        self.assertFalse(first.is_live)
        lockup = page[1]
        self.assertEqual((lockup.title, lockup.channel.name, lockup.duration_text), ("Lockup video", "Chan Two", "12:34"))
        self.assertEqual((lockup.views_text, lockup.published_text), ("10K views", "2 days ago"))
        live = page[2]
        self.assertTrue(live.is_live)
        self.assertEqual(live.duration_text, "")
        self.assertIn("sp=EgIQAQ%3D%3D", transport.calls[0]["url"])
        self.assertIn("search_query=lofi", transport.calls[0]["url"])

    def test_default_thumbnail_when_missing(self):
        self.assertEqual(Video(id="abc").thumbnail_url, "https://i.ytimg.com/vi/abc/mqdefault.jpg")

    def test_falls_back_to_the_api(self):
        data = search_response([VIDEO_RENDERER], more="T2")
        client, transport = make_client(("/results", "<html>blocked</html>"), ("/youtubei/v1/search", data))
        page = client.search("cats", sort="date")
        self.assertEqual(page[0].id, "aaaaaaaaaaa")
        self.assertEqual(page.continuation, "T2")
        body = transport.calls[1]["body"]
        self.assertEqual(body["query"], "cats")
        self.assertIn("params", body)
        self.assertEqual(body["context"]["client"]["clientName"], "WEB")

    def test_genuine_empty_results_is_an_empty_page(self):
        client, _ = make_client(("/results", page_html({"contents": {}})), ("/youtubei/v1/search", {"contents": {}}))
        page = client.search("zzzzqqqq")
        self.assertEqual(len(page), 0)
        self.assertFalse(page)
        self.assertFalse(page.has_more)

    def test_both_routes_failing_raises(self):
        client, _ = make_client()
        with self.assertRaises(innerpy.NetworkError):
            client.search("cats")

    def test_channel_search(self):
        data = search_response([CHANNEL_RENDERER])
        client, transport = make_client(("/results", page_html(data)))
        page = client.search("three", kind="channel")
        channel = page[0]
        self.assertIsInstance(channel, Channel)
        self.assertEqual(channel.handle, "@chanthree")
        self.assertEqual(channel.subscribers_text, "1.5M subscribers")
        self.assertEqual(channel.avatar, "https://yt3.ggpht.com/c")
        self.assertIn("sp=EgIQAg%3D%3D", transport.calls[0]["url"])

    def test_playlist_search(self):
        data = search_response([PLAYLIST_RENDERER])
        client, _ = make_client(("/results", page_html(data)))
        playlist = client.search("pl", kind="playlist")[0]
        self.assertIsInstance(playlist, Playlist)
        self.assertEqual((playlist.title, playlist.video_count, playlist.owner.name), ("A playlist", 42, "Owner"))
        self.assertEqual(playlist.video_count_text, "42 videos")

    def test_all_keeps_ranking_order_and_mixes_types(self):
        data = search_response([CHANNEL_RENDERER, VIDEO_RENDERER, PLAYLIST_RENDERER, SHORT_LOCKUP])
        client, _ = make_client(("/results", page_html(data)))
        kinds = [type(item).__name__ for item in client.search("x", kind="all")]
        self.assertEqual(kinds, ["Channel", "Video", "Playlist", "Video"])

    def test_shorts(self):
        data = search_response([SHORT_LOCKUP, REEL, VIDEO_RENDERER])
        client, _ = make_client(("/results", page_html(data)))
        page = client.search("funny #shorts", kind="short")
        self.assertEqual([v.id for v in page], ["sssssssssss", "rrrrrrrrrrr"])
        self.assertTrue(all(v.is_short for v in page))
        self.assertEqual(page[0].title, "A short")
        self.assertEqual(page[0].views_text, "9K views")

    def test_short_kind_keeps_short_regular_videos(self):
        short = {"videoRenderer": {"videoId": "qqqqqqqqqqq", "title": support.runs("tiny"), "lengthText": {"simpleText": "0:45"}}}
        data = search_response([short, VIDEO_RENDERER])
        client, _ = make_client(("/results", page_html(data)))
        self.assertEqual([v.id for v in client.search("x", kind="short")], ["qqqqqqqqqqq"])

    def test_continue_search(self):
        client, transport = make_client(("/youtubei/v1/search", search_response([LOCKUP_VIDEO], more="")))
        page = client.continue_search("TOKEN")
        self.assertEqual(page[0].id, "bbbbbbbbbbb")
        self.assertIsNone(page.continuation)
        self.assertEqual(transport.calls[0]["body"]["continuation"], "TOKEN")

    def test_validation(self):
        client, _ = make_client()
        for call in (lambda: client.search("  "), lambda: client.search("x", kind="movie"), lambda: client.search("x", sort="best")):
            with self.assertRaises(innerpy.InvalidInputError):
                call()

    def test_suggestions(self):
        body = 'window.google.ac.h(["lo",[["lofi",0,[512]],["lo-fi beats",0]],{"k":1}])'
        client, transport = make_client(("suggestqueries", body))
        self.assertEqual(client.suggestions("lo"), ["lofi", "lo-fi beats"])
        self.assertEqual(client.suggestions(" "), [])
        client2, _ = make_client(("suggestqueries", "nonsense"))
        with self.assertRaises(innerpy.ParseError):
            client2.suggestions("lo")

    def test_to_dict_is_json_friendly(self):
        import json

        data = search_response([VIDEO_RENDERER])
        client, _ = make_client(("/results", page_html(data)))
        page = client.search("x")
        encoded = json.dumps(page.to_dict())
        self.assertIn("duration_seconds", encoded)
        self.assertEqual(json.loads(encoded)["items"][0]["id"], "aaaaaaaaaaa")


if __name__ == "__main__":
    unittest.main()
