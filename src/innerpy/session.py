"""Session state shared by every request of a client."""

from __future__ import annotations

import threading
from typing import Dict, Optional

from .constants import (
    DEFAULT_API_KEY,
    DEFAULT_CLIENT_VERSION,
    KEY_PATTERN,
    VERSION_PATTERN,
    VISITOR_PATTERN,
    ClientProfile,
)


class Session:
    """Holds what InnerPy learns about YouTube while it runs.

    Browsers receive an API key, a client version and a "visitor id" inside the
    HTML of every page. InnerPy starts with built-in defaults and replaces them
    as soon as it sees a real page, so requests stay valid when YouTube rolls
    out a new web client.

    The class is thread-safe.

    Attributes:
        language: Interface language (``hl``), for example ``"en"`` or ``"pt-BR"``.
        region: Content region (``gl``), for example ``"US"`` or ``"BR"``.
        api_key: Current web API key.
        client_version: Current web client version.
        visitor_data: Opaque visitor id, empty until learned.
        learned: ``True`` once a real page was parsed.
    """

    def __init__(
        self,
        language: str = "en",
        region: str = "US",
        api_key: Optional[str] = None,
        client_version: Optional[str] = None,
        visitor_data: str = "",
    ) -> None:
        self.language = language
        self.region = region
        self.api_key = api_key or DEFAULT_API_KEY
        self.client_version = client_version or DEFAULT_CLIENT_VERSION
        self.visitor_data = visitor_data
        self.learned = bool(api_key and client_version)
        self._lock = threading.Lock()

    def learn(self, html: str) -> bool:
        """Read the key, version and visitor id out of a YouTube page.

        Args:
            html: The page source.

        Returns:
            ``True`` if both the key and the version were found.
        """
        key = KEY_PATTERN.search(html)
        version = VERSION_PATTERN.search(html)
        visitor = VISITOR_PATTERN.search(html)
        with self._lock:
            if visitor:
                self.visitor_data = visitor.group(1)
            if key and version:
                self.api_key = key.group(1)
                self.client_version = version.group(1)
                self.learned = True
        return bool(key and version)

    def context(self, profile: ClientProfile) -> Dict[str, object]:
        """Build the ``context.client`` object for a request."""
        with self._lock:
            client: Dict[str, object] = {
                "clientName": profile.name,
                "clientVersion": profile.version or self.client_version,
                "hl": self.language,
                "gl": self.region,
            }
            client.update(profile.extra)
            if self.visitor_data:
                client["visitorData"] = self.visitor_data
            return client

    def key_for(self, profile: ClientProfile) -> str:
        """Return the API key to use with *profile*."""
        return profile.api_key or self.api_key
