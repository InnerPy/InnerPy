"""The asynchronous InnerPy client."""

from __future__ import annotations

import asyncio
import functools
from typing import Any, Callable

from .client import InnerPy

#: Public methods of :class:`InnerPy` that are mirrored as coroutines.
_METHODS = (
    "call",
    "search",
    "continue_search",
    "suggestions",
    "video",
    "continue_related",
    "oembed",
    "comments",
    "continue_comments",
    "player",
    "streams",
    "captions",
    "fetch_caption",
    "resolve_url",
    "resolve_channel_id",
    "channel",
    "channel_videos",
    "channel_shorts",
    "channel_streams",
    "channel_playlists",
    "continue_channel",
    "rss",
    "playlist",
    "continue_playlist",
)


def _make(name: str) -> Callable[..., Any]:
    sync = getattr(InnerPy, name)

    @functools.wraps(sync)
    async def method(self: "AsyncInnerPy", *args: Any, **kwargs: Any) -> Any:
        loop = asyncio.get_running_loop()
        call = functools.partial(getattr(self.client, name), *args, **kwargs)
        return await loop.run_in_executor(self.executor, call)

    method.__doc__ = (sync.__doc__ or "") + "\n\n        (Coroutine version of :meth:`InnerPy.%s`.)" % name
    return method


class AsyncInnerPy:
    """:class:`InnerPy` for ``asyncio``.

    It has exactly the same methods and arguments, but every method is a
    coroutine. The blocking work runs in a thread pool, so the event loop is
    never blocked and many requests can run at the same time.

    Args:
        executor: A :class:`concurrent.futures.Executor` to run requests in.
            ``None`` uses the event loop's default executor.
        **options: Passed to :class:`InnerPy` (``language``, ``region``,
            ``transport``, ``timeout``, ...).

    Example:
        >>> import asyncio
        >>> from innerpy import AsyncInnerPy
        >>> async def main():
        ...     async with AsyncInnerPy() as client:
        ...         page, details = await asyncio.gather(
        ...             client.search("lofi"), client.video("dQw4w9WgXcQ")
        ...         )
        >>> asyncio.run(main())
    """

    def __init__(self, executor: Any = None, **options: Any) -> None:
        self.client = InnerPy(**options)
        self.executor = executor

    async def __aenter__(self) -> "AsyncInnerPy":
        return self

    async def __aexit__(self, *exc_info: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Release resources. Safe to call more than once."""
        self.client.close()

    @property
    def session(self):
        """The shared :class:`innerpy.Session`."""
        return self.client.session

    def __repr__(self) -> str:
        return "AsyncInnerPy(%r)" % (self.client,)


for _name in _METHODS:
    setattr(AsyncInnerPy, _name, _make(_name))
del _name
