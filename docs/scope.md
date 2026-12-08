# Scope

InnerPy's goal is to offer everything **anonymous** InnerTube access can do, behind
a stable, documented Python API. This page lists what is covered in 1.0.0, and what
is deliberately left out.

## Covered

| Area | Methods |
| ---- | ------- |
| Search | `search`, `continue_search`, `suggestions` (videos, channels, playlists, Shorts, all; sort, date, duration and feature filters) |
| Videos | `video`, `continue_related`, `oembed` |
| Playback | `player`, `streams` (five clients), `captions`, `fetch_caption` |
| Comments | `comments`, `continue_comments` (top/newest, replies) |
| Channels | `channel`, `channel_videos`, `channel_shorts`, `channel_streams`, `channel_playlists`, `continue_channel`, `rss`, `resolve_channel_id` |
| Playlists | `playlist`, `continue_playlist` |
| Links | `resolve_url`, `innerpy.urls` |
| Anything else | `call(endpoint, body, client)` |

## Not covered, on purpose

* **Signature deciphering and `n` transformation.** They require running YouTube's
  JavaScript player. InnerPy stays pure Python and dependency-free; it reports
  such formats (`needs_decipher`, `is_throttled`) so an application can hand the
  video to a tool that runs the JavaScript.
* **Downloading files.** InnerPy returns URLs; moving bytes is up to the
  application. (Downloaded URLs may need a `Range` header and the client's
  `User-Agent`.)
* **Anything that needs an account.** Sign-in, subscriptions, history, likes,
  playlists of the signed-in user, comment posting. InnerPy is anonymous.
* **Proof-of-origin (PO) tokens and bot attestation.** If YouTube starts
  requiring them for a client, that client stops working until a solution that
  fits a pure-Python library exists.
* **Live chat and live stream playback beyond the HLS manifest URL.**

## Not yet covered

These are possible with anonymous access and are candidates for later releases.
Until then, `client.call()` reaches them.

* YouTube Music (`WEB_REMIX`) search and browse
* Hashtag pages, trending/explore shelves
* Chapters, transcripts as structured data, cards and end screens
* Channel "About" extras (join date, links, total views)
* Community posts

Requests for new coverage are welcome: see [CONTRIBUTING](../CONTRIBUTING.md).

## Stability promise

* The names in [`innerpy.__all__`](api-reference.md) follow [Semantic Versioning](https://semver.org/):
  no breaking change without a new major version.
* *What YouTube returns* is outside InnerPy's control. Fixes for YouTube changes
  are released as patch versions, as fast as possible.
* `innerpy.parsing` and names starting with `_` are internal.
