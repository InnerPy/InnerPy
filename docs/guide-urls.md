# Links and IDs

`innerpy.urls` answers "what is this text?" without touching the network.

```python
from innerpy import urls

urls.parse("https://youtu.be/dQw4w9WgXcQ?t=42")
# ParsedURL(kind='video', id='dQw4w9WgXcQ', url='', playlist_id='')

urls.parse("check this https://www.youtube.com/@YouTube out")
# ParsedURL(kind='handle', id='@YouTube', ...)
```

## What it recognises

| Input | `kind` |
| ----- | ------ |
| `watch?v=`, `youtu.be/`, `/shorts/`, `/embed/`, `/live/`, `/v/`, `/e/` links | `video` |
| the same links with `list=` | `video`, with `playlist_id` set |
| `/playlist?list=` | `playlist` |
| `/channel/UC...` | `channel` |
| `/@handle` or a bare `@handle` | `handle` |
| `/c/Name`, `/user/Name` | `channel_url` (normalised in `.url`, resolve with `client.resolve_url`) |
| a bare 11 character video ID | `video` |
| a bare `UC...` ID | `channel` |
| a bare `PL...`, `UU...`, `LL...`, `FL...`, `OL...`, `RD...` ID | `playlist` |

Hosts accepted: `youtube.com` and any subdomain (`m.`, `music.`, `www.`),
`youtube-nocookie.com`, and `youtu.be`. Anything else returns `None`.

## Helpers

```python
urls.video_id(text)      # str | None
urls.channel_id(text)    # str | None   (only for UC IDs and /channel/ links)
urls.playlist_id(text)   # str | None   (also works for watch links with list=)
list(urls.find_all(text))   # every link in a block of text
```

Trailing punctuation (`.,;:!?)]}>'"`) is stripped, so links pasted into a sentence
still work.

Every client method that takes a video, channel or playlist uses the same
parsing, so you can pass user input straight through.
