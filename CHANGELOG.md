# Changelog

All notable changes to InnerPy are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project follows
[Semantic Versioning](https://semver.org/). See [Releases](docs/releases.md) for
how versions map to branches.

## [Unreleased]

Nothing yet.

## [1.0.0]

First release.

### Added

* `InnerPy` synchronous client and `AsyncInnerPy` asyncio client with identical methods.
* Search for videos, channels, playlists, Shorts or everything at once, with
  sort, upload date, duration and feature filters; continuation pages; search
  suggestions. Search tries the website first and the API second.
* Video details (title, description, counts, channel, related videos) and
  continuation of related videos.
* Playback: the `player` endpoint with selectable clients (`WEB`, `MWEB`,
  `ANDROID_VR`, `IOS`, `ANDROID`, `TV_EMBEDDED`) and `streams()`, which tries a
  list of clients in order and reports why each one failed. Parsed formats with
  helpers to pick muxed, audio-only and video-only streams.
* Captions: list tracks and download them.
* Comments (top and newest) and replies, reading both the legacy and the
  current view-model response shapes.
* Channels: info, Videos, Shorts, Live and Playlists tabs with continuation,
  `@handle` and legacy URL resolution, public RSS feed.
* Playlists with continuation.
* oEmbed lookup, `navigation/resolve_url`, and a raw `call()` for any endpoint.
* `innerpy.urls` to recognise video, playlist, channel and handle links and IDs.
* Immutable dataclass models with `to_dict()`.
* Pluggable `Transport` with retries, backoff, gzip, IPv4-first connections and
  proxy support, using only the standard library.
* Typed exception hierarchy rooted at `InnerPyError`.
* `python -m innerpy` command line tool.
* Documentation, offline test suite and GitHub Actions CI.

[Unreleased]: https://github.com/InnerPy/InnerPy/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/InnerPy/InnerPy/releases/tag/v1.0.0
