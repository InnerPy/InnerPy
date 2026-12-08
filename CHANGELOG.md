# Changelog

All notable changes to InnerPy are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project follows
[Semantic Versioning](https://semver.org/). See [Releases](docs/releases.md) for
how versions map to branches.

## [Unreleased]

Nothing yet.

## [1.0.1] - 2026-12-08

### Added

* `StreamingData.best_pair()` picks a video-only and an audio-only format to be
  played together, for the common case where YouTube offers no muxed format.
* `streams(prefer_muxed=...)`.
* `python -m innerpy url VIDEO` prints the URL(s) a player needs.

### Changed

* `streams()` now keeps trying further clients while an answer has only separate
  video and audio streams, and falls back to that answer when no client has a muxed
  format or HLS. Before, it returned such an answer immediately, which left
  `best_url()` empty even when another client had a muxed stream.
* The `ANDROID` client version was refreshed (19.44.38 to 20.10.38). This value
  has not been verified against the live service yet.
* `best_url()` documents that it returns `""` when only separate streams exist.

### Removed

* The `TV_EMBEDDED` client, which YouTube no longer serves.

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

[Unreleased]: https://github.com/InnerPy/InnerPy/compare/v1.0.1...HEAD
[1.0.1]: https://github.com/InnerPy/InnerPy/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/InnerPy/InnerPy/releases/tag/v1.0.0
