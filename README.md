# InnerPy

**A complete, dependency-free Python client for YouTube's InnerTube API.**

InnerPy talks to the same internal API that YouTube's own apps use. With nothing
but the Python standard library it can search, read videos, channels, playlists
and comments, and obtain playable stream URLs.

```python
from innerpy import InnerPy

client = InnerPy()

page = client.search("lofi hip hop")
for video in page:
    print(video.title, "-", video.channel.name, video.duration_text)

answer = client.streams(page[0].id)        # tries several player clients
print(answer.streaming.best_url())         # a URL any media player can open
```

> InnerPy is an independent project. It is **not affiliated with, endorsed by or
> sponsored by YouTube or Google**. Read [the disclaimer](docs/faq.md#is-this-allowed)
> before using it.

## Why InnerPy

* **No dependencies.** Standard library only, so it installs and runs anywhere
  Python 3.8+ runs, including phones and embedded devices.
* **Complete.** Search (with filters), suggestions, video details, related videos,
  comments and replies, playable streams, captions, channels (videos, shorts,
  live, playlists), playlists, URL resolution, RSS and oEmbed.
* **Sync and async.** `InnerPy` for normal code, `AsyncInnerPy` for `asyncio`,
  with identical methods.
* **Typed, immutable results.** Every result is a frozen dataclass with a
  `to_dict()` method. Results are safe to cache and share between threads.
* **Resilient by design.** Pages are parsed by *searching* for known renderers
  instead of following fixed paths, search falls back from the website to the
  API, and streaming tries several player clients in order.
* **Built to be embedded.** The network layer is pluggable, nothing is global,
  and the version is readable without importing the package. See
  [Embedding InnerPy](docs/embedding.md).
* **Very well documented.** Every public name has a docstring, and there is a
  [guide](docs/README.md) for every feature.

## Install

```bash
pip install "git+https://github.com/InnerPy/InnerPy@stable"
```

Other branches work the same way (`@nightly`, `@dev`). See
[Installation](docs/installation.md) for every option, including copying the
package into your project.

## What can it do?

| You want to...                       | Use                                         |
| ------------------------------------ | ------------------------------------------- |
| Search videos, channels, playlists   | `client.search(query, kind=...)`            |
| Autocomplete a search box            | `client.suggestions(text)`                  |
| Read a video's title, description... | `client.video(id)`                          |
| Play a video                         | `client.streams(id)`                        |
| Read comments and replies            | `client.comments(id)`                       |
| Browse a channel                     | `client.channel_videos(channel)`            |
| Read a playlist                      | `client.playlist(id)`                       |
| Paste any link or `@handle`          | `innerpy.urls.parse(text)`                  |
| Call an endpoint InnerPy lacks       | `client.call("endpoint", {...})`            |

More in the [quick start](docs/quickstart.md).

## Command line

```bash
python -m innerpy search "lofi hip hop" --limit 5
python -m innerpy streams dQw4w9WgXcQ
python -m innerpy channel @YouTube
```

See [Command line](docs/cli.md).

## Documentation

Start at the [documentation index](docs/README.md). Highlights:

* [Quick start](docs/quickstart.md)
* [Playing videos](docs/guide-playback.md) and [player clients](docs/player-clients.md)
* [Handling errors](docs/guide-errors.md)
* [Embedding InnerPy in an application](docs/embedding.md)
* [API reference](docs/api-reference.md) and [models](docs/models.md)
* [Scope: what is and is not covered](docs/scope.md)
* [Releases and branches](docs/releases.md)

## Branches and releases

| Branch    | Purpose                                      | Stability |
| --------- | -------------------------------------------- | --------- |
| `dev`     | Active development                           | may break |
| `nightly` | Testing and validation of upcoming releases  | unstable  |
| `stable`  | Releases. This is the project's main branch. | stable    |

There is no `main` branch: `stable` is the default branch. Changes flow
`dev` → `nightly` → `stable`. Details in [Releases](docs/releases.md).

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first.
Security problems: see [SECURITY.md](SECURITY.md).

## License

InnerPy is free software, licensed under the **GNU General Public License,
version 3** (GPL-3.0-or-later). See [LICENSE](LICENSE).

Applications that include InnerPy must comply with the GPL. Using InnerPy as a
separately downloaded component, as described in
[Embedding InnerPy](docs/embedding.md), does not change that.
