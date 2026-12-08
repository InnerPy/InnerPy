# Architecture

```text
src/innerpy/
├── __init__.py        public API (everything in __all__)
├── _version.py        the version, the only place it is written
├── client.py          InnerPy: all endpoints, built on the layers below
├── aio.py             AsyncInnerPy: wraps InnerPy with run_in_executor
├── cli.py, __main__.py  python -m innerpy
├── session.py         what is learned from YouTube (key, version, visitor id)
├── transport.py       HTTP: Transport protocol + UrllibTransport (retries, gzip, IPv4)
├── constants.py       URLs, client profiles, channel tab params
├── filters.py         search filter protobuf encoder
├── urls.py            link and ID recognition (no network)
├── models.py          frozen dataclasses returned to callers
├── errors.py          exception hierarchy
└── parsing/           internal: JSON -> models
    ├── walk.py        tree search helpers and the generic collector
    ├── renderers.py   video, channel, playlist, short renderers
    ├── watch.py       the "next" (watch page) response
    ├── player.py      the "player" response and formats
    ├── channel.py     channel and playlist "browse" responses
    └── comments.py    both comment shapes
```

## Layers

```text
 InnerPy / AsyncInnerPy      public methods, validation, fallbacks
        │
        ├── parsing.*         raw JSON  →  models      (pure functions, no I/O)
        ├── Session           key, version, visitor id (thread-safe state)
        └── Transport         bytes in, bytes out      (the only code that does I/O)
```

Only `Transport` touches the network. Everything else is a pure function of its
input, which is why the test suite needs no network (see [Testing](testing.md)).

## Design decisions

**Search the tree, do not follow paths.** InnerTube responses are huge and their
wrappers change without notice, but the leaf renderers (`videoRenderer`,
`channelRenderer`, `playlistRenderer`...) are stable. `parsing.walk.collect()`
walks the whole response once, in document order, and collects those nodes plus
the continuation token. Page layout changes therefore rarely break parsing, and
mixed results (`kind="all"`) keep YouTube's ranking order for free.

**Two shapes, one model.** YouTube migrates features gradually: a video can come
as a `videoRenderer` or as a `lockupViewModel`, a comment as a `commentRenderer`
or as view-model entities. Each shape has a small adapter that fills the same
dataclass, so users never see the difference.

**Routes and fallbacks.** Search tries the website page, then the API. Streaming
tries several player clients. The Videos tab falls back to RSS. Video details fall
back to oEmbed. Each fallback is independent, and the *last* error is reported
only when every route failed.

**Immutable results.** Models are frozen dataclasses with tuples instead of lists.
They are hashable-friendly, safe across threads and cacheable. `to_dict()` gives
JSON-friendly data and includes computed fields.

**Nothing global.** No module-level state and no monkeypatching. Two clients
with different languages, transports or sessions never interfere. (Early versions
of similar code patched `socket.getaddrinfo` globally for IPv4; InnerPy uses its
own connection class instead.)

**Standard library only.** `urllib`, `json`, `dataclasses`, `asyncio`. This keeps
InnerPy installable on constrained platforms and trivially vendorable.

**Async by wrapping.** One implementation of every method, in the synchronous
client; `AsyncInnerPy` generates coroutine versions of the public methods. The two
can never drift apart, and a test checks that every wrapped name exists.

## Adding an endpoint

1. Write the parser in `parsing/` as a pure function of the JSON. Reuse
   `walk.collect()` when the response contains standard renderers.
2. Add the model to `models.py` and export it in `__init__.py`.
3. Add the method to `InnerPy`, with a full docstring (Args, Returns, Raises, Example).
4. Add its name to `_METHODS` in `aio.py`.
5. Add fixtures and tests (`tests/support.py`, `tests/test_*.py`).
6. Run `python scripts/gen_api_docs.py` and commit the regenerated docs.
7. Add a guide section and a `CHANGELOG.md` entry.
