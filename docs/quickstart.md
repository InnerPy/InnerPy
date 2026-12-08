# Quick start

```python
from innerpy import InnerPy

client = InnerPy()              # language="en", region="US" by default
```

Create **one** client and reuse it. It is thread-safe, and it remembers what it
learns from YouTube (API key, client version), which makes later calls faster.

## Search

```python
page = client.search("lofi hip hop")
for video in page:
    print(video.id, video.title, video.duration_text)

more = client.continue_search(page.continuation)   # next page
```

Results are immutable dataclasses. `page` also behaves like a list:
`len(page)`, `page[0]`, `for item in page`.

## Play a video

```python
answer = client.streams("dQw4w9WgXcQ")      # an ID or any YouTube link
streams = answer.streaming

print(streams.best_url())                   # a URL a simple player can open
print(streams.best_muxed(max_height=480))   # a Format object
print(streams.best_audio().url)             # audio only
```

`streams()` tries several player clients and raises
[`NoStreamError`](guide-errors.md) if none produced a usable stream.

## Video details

```python
details = client.video("dQw4w9WgXcQ")
print(details.video.title, details.views_text, details.likes_text)
print(details.description)
for related in details.related:
    print(" -", related.title)
```

## Comments

```python
comments = client.comments("dQw4w9WgXcQ", sort="top")
for comment in comments:
    print(comment.author.name, ":", comment.text)
    if comment.replies_continuation:
        replies = client.continue_comments(comment.replies_continuation)
```

## Channels and playlists

```python
tab = client.channel_videos("@YouTube")          # an ID, @handle or link
print(tab.info.name, tab.info.subscribers_text)
for video in tab.page:
    print(video.title)

playlist = client.playlist("PLxxxxxxxxxxxxxxxx")
print(playlist.info.title, len(playlist.page))
```

## Recognise what a user pasted

```python
from innerpy import urls

parsed = urls.parse("https://youtu.be/dQw4w9WgXcQ?t=5")
parsed.kind, parsed.id         # ('video', 'dQw4w9WgXcQ')
```

## Async

```python
import asyncio
from innerpy import AsyncInnerPy

async def main():
    async with AsyncInnerPy() as client:
        page, details = await asyncio.gather(
            client.search("lofi"), client.video("dQw4w9WgXcQ")
        )

asyncio.run(main())
```

## Handle errors

```python
import innerpy

try:
    client.streams("dQw4w9WgXcQ")
except innerpy.PlayabilityError as exc:      # private, removed, age-gated...
    print("cannot play:", exc.status, exc.reason)
except innerpy.NetworkError as exc:
    print("network problem:", exc)
except innerpy.InnerPyError as exc:          # anything else from InnerPy
    print("InnerPy failed:", exc)
```

## Where next?

* Every feature has a guide, listed in the [documentation index](README.md).
* Need something InnerPy does not wrap? Use [`client.call()`](api-reference.md).
