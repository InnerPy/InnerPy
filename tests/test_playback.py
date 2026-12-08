import unittest
from urllib.parse import quote

import support
from support import fmt, make_client, player_response, streaming

import innerpy

VID = "dQw4w9WgXcQ"
AUDIO = 'audio/mp4; codecs="mp4a.40.2"'
WEBM_AUDIO = 'audio/webm; codecs="opus"'


def player_route(*answers):
    """Return a /player route that answers per client name, in order of ``answers`` dicts."""
    by_client = {}
    for client, response in answers:
        by_client[client] = response

    def respond(url, body):
        return by_client[body["context"]["client"]["clientName"]]

    return ("/youtubei/v1/player", respond)


class PlayerTests(unittest.TestCase):
    def test_player_parses_formats(self):
        stream = streaming(
            formats=[fmt(18, 360), fmt(22, 720)],
            adaptive=[
                fmt(137, 1080, mime='video/mp4; codecs="avc1.640028"', bitrate=5000),
                fmt(140, 0, mime=AUDIO, averageBitrate=129000, contentLength="3000", audioSampleRate="44100"),
                fmt(251, 0, mime=WEBM_AUDIO, averageBitrate=150000),
            ],
            hls="https://manifest.example/hls",
        )
        client, transport = make_client(player_route(("ANDROID_VR", player_response(stream=stream))))
        response = client.player(VID)
        self.assertTrue(response.playable)
        self.assertEqual((response.title, response.author, response.length_seconds, response.view_count), ("Never gonna", "Rick", 212, 1000))
        self.assertEqual(response.keywords, ("a", "b"))
        streams = response.streaming
        self.assertEqual(streams.expires_in_seconds, 21540)
        self.assertEqual([f.height for f in streams.muxed()], [720, 360])
        self.assertEqual(streams.best_muxed().itag, 22)
        self.assertEqual(streams.best_muxed(max_height=480).itag, 18)
        self.assertEqual(streams.best_muxed(max_height=144).itag, 18)  # smallest when all are taller
        self.assertEqual(streams.best_audio().itag, 140)  # mp4 preferred
        self.assertEqual(streams.best_audio(prefer_container="webm").itag, 251)
        self.assertEqual([f.itag for f in streams.video_only()], [137])
        audio = streams.audio_only()[0]
        self.assertEqual((audio.container, audio.audio_codec, audio.video_codec), ("webm", "opus", ""))
        video = streams.muxed()[0]
        self.assertEqual((video.container, video.video_codec, video.audio_codec), ("mp4", "avc1.42001E", "mp4a.40.2"))
        self.assertEqual(streams.best_url(), "https://cdn.example/22?x=1")
        body = transport.calls[0]["body"]
        self.assertEqual(body["videoId"], VID)
        self.assertEqual(body["context"]["client"]["clientName"], "ANDROID_VR")
        self.assertEqual(body["context"]["client"]["deviceModel"], "Quest 3")
        self.assertIn("oculus", transport.calls[0]["headers"]["User-Agent"])
        self.assertEqual(transport.calls[0]["headers"]["X-YouTube-Client-Name"], "28")
        self.assertNotIn("raw", response.to_dict())

    def test_best_url_prefers_hls_when_only_tall_muxed(self):
        stream = streaming(formats=[fmt(37, 1080)], hls="https://manifest/hls")
        client, _ = make_client(player_route(("ANDROID_VR", player_response(stream=stream))))
        self.assertEqual(client.player(VID).streaming.best_url(max_height=720), "https://manifest/hls")
        self.assertEqual(client.player(VID).streaming.best_url(max_height=None), "https://cdn.example/37?x=1")

    def test_throttled_and_cipher_formats_are_not_direct(self):
        stream = streaming(
            formats=[
                fmt(18, 360, url="https://cdn.example/18?n=abc&x=1"),
                {"itag": 22, "mimeType": 'video/mp4; codecs="avc1, mp4a.40.2"', "height": 720, "signatureCipher": "s=x&sp=sig&url=" + quote("https://cdn.example/22")},
            ]
        )
        client, _ = make_client(player_route(("ANDROID_VR", player_response(stream=stream))))
        streams = client.player(VID).streaming
        self.assertTrue(streams.formats[0].is_throttled)
        self.assertFalse(streams.formats[0].is_direct)
        self.assertTrue(streams.formats[1].needs_decipher)
        self.assertIsNone(streams.formats[1].url)
        self.assertEqual(streams.muxed(), [])
        self.assertEqual([f.itag for f in streams.muxed(direct_only=False)], [18])
        self.assertIsNone(streams.best_muxed())


class StreamsTests(unittest.TestCase):
    def test_first_client_wins(self):
        good = player_response(stream=streaming(formats=[fmt(18, 360)]))
        client, transport = make_client(player_route(("ANDROID_VR", good)))
        self.assertEqual(client.streams(VID).client, "ANDROID_VR")
        self.assertEqual(len(transport.calls), 1)

    def test_falls_back_to_the_next_client(self):
        bad = player_response(status="LOGIN_REQUIRED", reason="Sign in")
        good = player_response(stream=streaming(formats=[fmt(18, 360)]))
        client, transport = make_client(player_route(("ANDROID_VR", bad), ("IOS", good)))
        response = client.streams("https://youtu.be/" + VID)
        self.assertEqual(response.client, "IOS")
        self.assertEqual(len(transport.calls), 2)

    def test_falls_back_when_no_direct_stream(self):
        throttled = player_response(stream=streaming(formats=[fmt(18, 360, url="https://x/?n=1")]))
        good = player_response(stream=streaming(formats=[fmt(18, 360)]))
        client, _ = make_client(player_route(("ANDROID_VR", throttled), ("IOS", good)))
        self.assertEqual(client.streams(VID).client, "IOS")
        client, _ = make_client(player_route(("ANDROID_VR", throttled), ("IOS", throttled)))
        with self.assertRaises(innerpy.NoStreamError) as caught:
            client.streams(VID)
        self.assertEqual(len(caught.exception.attempts), 2)
        self.assertIn("no direct stream", caught.exception.attempts[0])
        # direct_only can be turned off
        client, _ = make_client(player_route(("ANDROID_VR", throttled)))
        self.assertEqual(client.streams(VID, require_direct=False).client, "ANDROID_VR")

    def test_separate_streams_only_are_still_returned(self):
        adaptive = streaming(
            adaptive=[
                fmt(137, 1080, mime='video/mp4; codecs="avc1.640028"'),
                fmt(136, 720, mime='video/mp4; codecs="avc1.4d401f"'),
                fmt(247, 720, mime='video/webm; codecs="vp9"'),
                fmt(140, 0, mime=AUDIO, averageBitrate=129000),
                fmt(251, 0, mime=WEBM_AUDIO, averageBitrate=150000),
            ]
        )
        only = player_response(stream=adaptive)
        client, transport = make_client(player_route(("ANDROID_VR", innerpy.NetworkError("bot")), ("IOS", only)))
        response = client.streams(VID)
        self.assertEqual(response.client, "IOS")
        self.assertEqual(response.streaming.best_url(), "")
        video, audio = response.streaming.best_pair(max_height=720)
        self.assertEqual((video.itag, audio.itag), (136, 140))  # mp4 preferred, capped at 720
        video, audio = response.streaming.best_pair(max_height=None)
        self.assertEqual(video.itag, 137)
        video, audio = response.streaming.best_pair(max_height=144)
        self.assertEqual(video.height, 720)  # smallest available when all are taller

    def test_keeps_looking_for_a_muxed_stream(self):
        adaptive = player_response(stream=streaming(adaptive=[fmt(137, 1080, mime='video/mp4; codecs="avc1"'), fmt(140, 0, mime=AUDIO)]))
        muxed = player_response(stream=streaming(formats=[fmt(18, 360)]))
        client, transport = make_client(player_route(("ANDROID_VR", adaptive), ("IOS", muxed)))
        self.assertEqual(client.streams(VID).client, "IOS")
        self.assertEqual(len(transport.calls), 2)
        client, transport = make_client(player_route(("ANDROID_VR", adaptive), ("IOS", muxed)))
        self.assertEqual(client.streams(VID, prefer_muxed=False).client, "ANDROID_VR")
        self.assertEqual(len(transport.calls), 1)

    def test_best_pair_needs_both_sides(self):
        only_audio = player_response(stream=streaming(adaptive=[fmt(140, 0, mime=AUDIO)]))
        client, _ = make_client(("/player", only_audio))
        self.assertIsNone(client.player(VID).streaming.best_pair())

    def test_same_refusal_everywhere_raises_playability_error(self):
        gone = player_response(status="UNPLAYABLE", reason="Video unavailable")
        client, _ = make_client(player_route(("ANDROID_VR", gone), ("IOS", gone)))
        with self.assertRaises(innerpy.PlayabilityError) as caught:
            client.streams(VID)
        self.assertNotIsInstance(caught.exception, innerpy.NoStreamError)
        self.assertEqual((caught.exception.status, caught.exception.reason), ("UNPLAYABLE", "Video unavailable"))

    def test_network_failure_of_one_client_is_not_fatal(self):
        good = player_response(stream=streaming(formats=[fmt(18, 360)]))
        client, _ = make_client(player_route(("ANDROID_VR", innerpy.NetworkError("boom")), ("IOS", good)))
        self.assertEqual(client.streams(VID).client, "IOS")

    def test_custom_client_list_and_profile(self):
        good = player_response(stream=streaming(formats=[fmt(18, 360)]))
        profile = innerpy.ClientProfile("CUSTOM", "99", version="1.2.3", user_agent="agent/1")
        client, transport = make_client(("/player", good))
        client.streams(VID, clients=[profile])
        self.assertEqual(transport.calls[0]["body"]["context"]["client"]["clientVersion"], "1.2.3")
        self.assertEqual(transport.calls[0]["headers"]["User-Agent"], "agent/1")
        with self.assertRaises(innerpy.InvalidInputError):
            client.streams(VID, clients=["NOPE"])

    def test_invalid_video(self):
        client, _ = make_client()
        with self.assertRaises(innerpy.InvalidInputError):
            client.streams("not a video")

    def test_captions(self):
        data = player_response()
        data["captions"] = {
            "playerCaptionsTracklistRenderer": {
                "captionTracks": [
                    {"baseUrl": "https://yt/api/timedtext?v=1", "languageCode": "en", "name": {"simpleText": "English"}, "isTranslatable": True},
                    {"baseUrl": "https://yt/api/timedtext?v=2", "languageCode": "pt", "name": {"runs": [{"text": "Portuguese (auto-generated)"}]}, "kind": "asr"},
                ]
            }
        }
        client, transport = make_client(("/player", data), ("timedtext", "WEBVTT"))
        tracks = client.captions(VID)
        self.assertEqual([t.language_code for t in tracks], ["en", "pt"])
        self.assertFalse(tracks[0].is_auto_generated)
        self.assertTrue(tracks[1].is_auto_generated)
        self.assertEqual(client.fetch_caption(tracks[0]), "WEBVTT")
        self.assertTrue(transport.calls[-1]["url"].endswith("&fmt=vtt"))


if __name__ == "__main__":
    unittest.main()
