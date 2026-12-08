import base64
import socket
import unittest

import support  # noqa: F401  (sets sys.path)

import innerpy
from innerpy import filters, urls
from innerpy.models import parse_duration
from innerpy.parsing import walk


class UrlTests(unittest.TestCase):
    def test_video_links(self):
        for text in (
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=5s",
            "https://youtu.be/dQw4w9WgXcQ?si=x",
            "https://m.youtube.com/shorts/dQw4w9WgXcQ",
            "youtube.com/embed/dQw4w9WgXcQ",
            "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
            "look at this: https://youtu.be/dQw4w9WgXcQ.",
            "dQw4w9WgXcQ",
        ):
            self.assertEqual(urls.video_id(text), "dQw4w9WgXcQ", text)

    def test_playlist_inside_video_link(self):
        parsed = urls.parse("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PLabcdefghijklmnop")
        self.assertEqual((parsed.kind, parsed.playlist_id), ("video", "PLabcdefghijklmnop"))
        self.assertEqual(urls.playlist_id("https://www.youtube.com/playlist?list=PLabcdefghijklmnop"), "PLabcdefghijklmnop")

    def test_channels(self):
        cid = "UC" + "a" * 22
        self.assertEqual(urls.channel_id("https://www.youtube.com/channel/" + cid), cid)
        self.assertEqual(urls.parse("https://www.youtube.com/@Name").kind, "handle")
        self.assertEqual(urls.parse("@Name").id, "@Name")
        legacy = urls.parse("https://www.youtube.com/c/Some%20Name")
        self.assertEqual(legacy.kind, "channel_url")
        self.assertIn("/c/Some%20Name", legacy.url)

    def test_rejects_other_hosts_and_garbage(self):
        for text in ("", "hello world", "https://example.com/watch?v=dQw4w9WgXcQ", "https://notyoutube.com/x"):
            self.assertIsNone(urls.parse(text), text)

    def test_find_all(self):
        found = list(urls.find_all("a https://youtu.be/dQw4w9WgXcQ b https://youtu.be/aaaaaaaaaaa"))
        self.assertEqual([p.id for p in found], ["dQw4w9WgXcQ", "aaaaaaaaaaa"])


class FilterTests(unittest.TestCase):
    def test_known_values(self):
        self.assertEqual(filters.encode_search_params("video"), "EgIQAQ==")
        self.assertEqual(filters.encode_search_params("channel"), "EgIQAg==")
        self.assertEqual(filters.encode_search_params(), "")

    def test_combination_decodes(self):
        encoded = filters.encode_search_params("video", sort="date", upload_date="week", duration="long", features=["hd", "live"])
        raw = base64.b64decode(encoded)
        self.assertEqual(raw[:2], bytes([0x08, 0x02]))  # sort = 2
        self.assertIn(bytes([0x10, 0x01]), raw)  # type = video
        self.assertIn(bytes([0x08, 0x03]), raw)  # upload_date = week
        self.assertIn(bytes([0x18, 0x02]), raw)  # duration = long
        self.assertIn(bytes([0x20, 0x01]), raw)  # hd
        self.assertIn(bytes([0x40, 0x01]), raw)  # live

    def test_invalid_values(self):
        with self.assertRaises(innerpy.InvalidInputError):
            filters.encode_search_params("movies")
        with self.assertRaises(ValueError):
            filters.encode_search_params(features=["nope"])


class HelperTests(unittest.TestCase):
    def test_parse_duration(self):
        self.assertEqual(parse_duration("1:02:03"), 3723)
        self.assertEqual(parse_duration("4:05"), 245)
        self.assertEqual(parse_duration("LIVE"), 0)
        self.assertEqual(parse_duration(""), 0)

    def test_walk_helpers(self):
        self.assertEqual(walk.get({"a": [{"b": 1}]}, "a", 0, "b"), 1)
        self.assertEqual(walk.get({"a": []}, "a", 0, "b", default="x"), "x")
        self.assertEqual(walk.text({"runs": [{"text": "a"}, {"text": "b"}]}), "ab")
        self.assertEqual(walk.text({"content": "c"}), "c")
        self.assertEqual(walk.text(None), "")
        self.assertEqual(walk.first_token({"x": [{"continuationCommand": {"token": "T"}}]}), "T")

    def test_initial_data_errors(self):
        with self.assertRaises(innerpy.ParseError):
            walk.initial_data("<html></html>")
        with self.assertRaises(innerpy.ParseError):
            walk.initial_data("ytInitialData = {broken")

    def test_session_learn(self):
        session = innerpy.Session()
        self.assertFalse(session.learned)
        self.assertTrue(session.learn('"INNERTUBE_API_KEY":"K","INNERTUBE_CLIENT_VERSION":"9.9","VISITOR_DATA":"V"'))
        self.assertEqual((session.api_key, session.client_version, session.visitor_data), ("K", "9.9", "V"))
        context = session.context(innerpy.CLIENTS["IOS"])
        self.assertEqual(context["clientName"], "IOS")
        self.assertEqual(context["clientVersion"], "20.10.4")
        self.assertEqual(context["visitorData"], "V")
        self.assertEqual(session.context(innerpy.CLIENTS["WEB"])["clientVersion"], "9.9")

    def test_ipv4_sorted_first(self):
        import innerpy.transport as transport

        real = socket.getaddrinfo
        seen = []

        def fake(host, port, family=0, type=0):
            return [
                (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::1", port, 0, 0)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port)),
            ]

        class FakeSocket:
            def __init__(self, family, *_):
                seen.append(family)

            def settimeout(self, _):
                pass

            def connect(self, target):
                pass

            def close(self):
                pass

        socket.getaddrinfo = fake
        original = socket.socket
        socket.socket = FakeSocket
        try:
            transport._connect_prefer_ipv4(("example", 443), 5)
        finally:
            socket.getaddrinfo = real
            socket.socket = original
        self.assertEqual(seen, [socket.AF_INET])


if __name__ == "__main__":
    unittest.main()
