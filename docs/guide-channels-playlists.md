# Channels and playlists

## Naming a channel

Every channel method accepts any of these:

* the channel ID: `UCxxxxxxxxxxxxxxxxxxxxxx`
* an `@handle`: `@YouTube`
* a channel link: `https://www.youtube.com/channel/UC...`, `https://www.youtube.com/@YouTube`
* a legacy link: `https://www.youtube.com/c/Name`, `https://www.youtube.com/user/Name`
* a `ChannelRef` or `ChannelInfo` you already have

Handles and legacy links need one extra request to be turned into an ID.
`client.resolve_channel_id(x)` does that step on its own, so you can cache the ID.

## Channel information

```python
info = client.channel("@YouTube")
info.name, info.handle, info.subscribers_text, info.description, info.banner
```

## Tabs

```python
videos    = client.channel_videos("@YouTube")      # Videos tab
shorts    = client.channel_shorts("@YouTube")      # Shorts tab
live      = client.channel_streams("@YouTube")     # Live tab
playlists = client.channel_playlists("@YouTube")   # Playlists tab
```

Each returns a [`ChannelPage`](models.md#channelpage): `.info` (the channel) and
`.page` (the first [`Page`](models.md#page) of that tab).

```python
tab = client.channel_videos("@YouTube")
page = tab.page
while True:
    for video in page:
        print(video.title, "-", video.channel.name)
    if not page.has_more:
        break
    page = client.continue_channel(page.continuation, kind="video", channel=tab.info)
```

`kind` for `continue_channel` is `"video"` for Videos and Live, `"short"` for
Shorts and `"playlist"` for Playlists. Pass `channel=` so videos can be labelled
with the channel's name: tab listings do not repeat it.

### The Videos tab never comes back empty

If YouTube returns nothing for the Videos tab, InnerPy falls back to the
channel's public RSS feed, which lists its latest uploads (about 15). That page
has no continuation.

## RSS

```python
page = client.rss("@YouTube")
```

The RSS feed is the most dependable way to get a channel's newest uploads. It
needs no session, includes the upload date (`published_text`) and an exact view
count, but is limited to about 15 videos.

## Playlists

```python
result = client.playlist("https://www.youtube.com/playlist?list=PLxxxxxxxxxxxxxxxx")
result.info.title, result.info.video_count_text, result.info.owner.name

page = result.page
while page.has_more:
    page = client.continue_playlist(page.continuation)
```

Pass a playlist ID or any link that carries `list=`. Private and deleted
playlists raise `NotFoundError`. Mixes and radio playlists (`RD...`) work as far
as YouTube serves them to anonymous clients.

## Resolving unknown URLs

```python
parsed = client.resolve_url("https://www.youtube.com/c/SomeLegacyName")
parsed.kind, parsed.id        # ('channel', 'UC...')
```
