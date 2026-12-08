# InnerPy documentation

InnerPy is a complete, dependency-free Python client for YouTube's InnerTube
API. This is the documentation index.

## Getting started

1. [Installation](installation.md): pip, copying the package, supported Python versions.
2. [Quick start](quickstart.md): the 10 minute tour.
3. [Command line](cli.md): `python -m innerpy`.

## Guides

| Guide | Covers |
| ----- | ------ |
| [Search](guide-search.md) | kinds, filters, pagination, suggestions, Shorts |
| [Playing videos](guide-playback.md) | `video()`, `streams()`, formats, captions |
| [Channels and playlists](guide-channels-playlists.md) | tabs, handles, RSS, playlists |
| [Comments](guide-comments.md) | sorting, replies, pagination |
| [Links and IDs](guide-urls.md) | `innerpy.urls` |
| [Async usage](guide-async.md) | `AsyncInnerPy`, concurrency |
| [Handling errors](guide-errors.md) | the exception hierarchy and what to do |
| [Configuration](guide-configuration.md) | language, region, transport, proxy, retries |

## Reference

* [API reference](api-reference.md): every public class, method and function (generated).
* [Models](models.md): every field of every result type (generated).
* [Player clients](player-clients.md): which client to use and why.
* [Scope](scope.md): what InnerPy covers, and what it deliberately does not.

## For maintainers and integrators

* [Embedding InnerPy](embedding.md): shipping InnerPy inside an application, updating it, and reading its version.
* [Architecture](architecture.md): how the code is organised and why.
* [Testing](testing.md): the offline test suite and how to validate against real YouTube.
* [Releases](releases.md): the `dev` → `nightly` → `stable` model and versioning.
* [FAQ](faq.md)

## Conventions used in these docs

* Code samples assume `from innerpy import InnerPy` and `client = InnerPy()`.
* "Page" always means the paginated result type [`Page`](models.md#page).
* Anything not listed in the [API reference](api-reference.md), and everything
  in `innerpy.parsing`, is internal and may change in any release.
