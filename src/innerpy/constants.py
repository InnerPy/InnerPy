"""Constants used to talk to InnerTube.

Everything here is data, not behaviour. YouTube changes some of these values
from time to time (client versions in particular), which is why they live in
one place and can be overridden by the caller through
:class:`ClientProfile`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Tuple

BASE_URL = "https://www.youtube.com"
API_URL = BASE_URL + "/youtubei/v1/"
SUGGEST_URL = "https://suggestqueries-clients6.youtube.com/complete/search"
RSS_URL = BASE_URL + "/feeds/videos.xml?channel_id=%s"
OEMBED_URL = BASE_URL + "/oembed?format=json&url=%s"

#: Public web API key that every browser receives. It is not a secret.
DEFAULT_API_KEY = "AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8"
#: Fallback web client version, used until the real one is learned from YouTube.
DEFAULT_CLIENT_VERSION = "2.20250101.00.00"

DESKTOP_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

#: Cookie that tells YouTube the EU consent dialog was already answered.
CONSENT_COOKIE = "SOCS=CAI"

#: Videos up to this length (in seconds) are treated as Shorts in search results.
SHORT_MAX_SECONDS = 181

KEY_PATTERN = re.compile(r'"INNERTUBE_API_KEY":"([^"]+)"')
VERSION_PATTERN = re.compile(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"')
VISITOR_PATTERN = re.compile(r'"VISITOR_DATA":"([^"]+)"')

VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")
CHANNEL_ID_PATTERN = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
PLAYLIST_ID_PATTERN = re.compile(r"^(?:PL|UU|LL|FL|OL|RD|VL)[A-Za-z0-9_-]{10,}$")

#: ``browse`` parameters that select a tab of a channel page.
CHANNEL_TABS: Dict[str, str] = {
    "home": "",
    "videos": "EgZ2aWRlb3PyBgQKAjoA",
    "shorts": "EgZzaG9ydHPyBgUKA5oBAA==",
    "streams": "EgdzdHJlYW1z8gYECgJ6AA==",
    "playlists": "EglwbGF5bGlzdHPyBgQKAkIA",
}


@dataclass(frozen=True)
class ClientProfile:
    """Describes how InnerPy introduces itself to YouTube.

    YouTube serves slightly different data (and different stream URLs) to
    different "clients": the website, the Android app, the iOS app, a TV, and
    so on. A profile bundles everything that identifies one of them.

    Attributes:
        name: InnerTube ``clientName`` (``"WEB"``, ``"IOS"``, ...).
        client_id: Numeric id sent in ``X-YouTube-Client-Name``.
        version: ``clientVersion``. ``""`` means "use the version learned from
            the website" (only meaningful for the web client).
        user_agent: ``User-Agent`` header for requests made with this profile.
            ``""`` keeps the transport default.
        extra: Additional fields merged into the request ``context.client``.
        api_key: API key to use. ``""`` means the session key.
    """

    name: str
    client_id: str
    version: str = ""
    user_agent: str = ""
    extra: Dict[str, object] = field(default_factory=dict)
    api_key: str = ""


CLIENTS: Dict[str, ClientProfile] = {
    "WEB": ClientProfile("WEB", "1"),
    "MWEB": ClientProfile(
        "MWEB",
        "2",
        version="2.20250101.00.00",
        user_agent=(
            "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
        ),
    ),
    "ANDROID_VR": ClientProfile(
        "ANDROID_VR",
        "28",
        version="1.60.19",
        user_agent=(
            "com.google.android.apps.youtube.vr.oculus/1.60.19 "
            "(Linux; U; Android 12L; eureka-user Build/SQ3A.220605.009.A1) gzip"
        ),
        extra={
            "deviceMake": "Oculus",
            "deviceModel": "Quest 3",
            "osName": "Android",
            "osVersion": "12L",
            "androidSdkVersion": 32,
        },
    ),
    "IOS": ClientProfile(
        "IOS",
        "5",
        version="20.10.4",
        user_agent="com.google.ios.youtube/20.10.4 (iPhone16,2; U; CPU iOS 18_3_2 like Mac OS X;)",
        extra={
            "deviceMake": "Apple",
            "deviceModel": "iPhone16,2",
            "osName": "iPhone",
            "osVersion": "18.3.2.22D82",
        },
    ),
    "ANDROID": ClientProfile(
        "ANDROID",
        "3",
        version="19.44.38",
        user_agent="com.google.android.youtube/19.44.38 (Linux; U; Android 11) gzip",
        extra={"osName": "Android", "osVersion": "11", "androidSdkVersion": 30},
    ),
    "TV_EMBEDDED": ClientProfile(
        "TVHTML5_SIMPLY_EMBEDDED_PLAYER",
        "85",
        version="2.0",
        user_agent="Mozilla/5.0 (PlayStation; PlayStation 4/12.00) AppleWebKit/605.1.15",
    ),
}

#: Player clients tried, in order, when asking for playable streams.
DEFAULT_PLAYER_CLIENTS: Tuple[str, ...] = ("ANDROID_VR", "IOS")
