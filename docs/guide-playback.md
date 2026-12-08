# Playing videos

Two calls matter: [`video()`](#video-details) for *information* and
[`streams()`](#streams) for *playback*.

## Video details

```python
details = client.video("dQw4w9WgXcQ")     # ID or any watch/short/embed link
```

Returns a [`VideoDetails`](models.md#videodetails): title, channel (with
subscriber text and avatar), description, view and like text, the first page of
related videos and the token for comments.

If YouTube's `next` endpoint fails, InnerPy falls back to oEmbed and returns the
title and channel only. If even that fails it raises `NotFoundError`.

```python
more = client.continue_related(details.related.continuation)
```

## Streams

```python
answer = client.streams("dQw4w9WgXcQ")
streams = answer.streaming
```

`streams()` walks through a list of [player clients](player-clients.md) (default:
`ANDROID_VR`, then `IOS`) and returns the first [`PlayerResponse`](models.md#playerresponse)
that is playable and has a **muxed** format (video and audio in one file) or an HLS
manifest. If no client has either, it returns the first answer that has separate
video and audio streams (`prefer_muxed=False` returns the first usable answer
without looking further).

### Picking a stream

| You want | Call |
| -------- | ---- |
| One URL for a simple player | `streams.best_url(max_height=720)` (empty if there is no muxed format or HLS) |
| Separate video and audio to play together | `streams.best_pair(max_height=720)` |
| Best video + audio in one file | `streams.best_muxed(max_height=480)` |
| Audio only | `streams.best_audio()` |
| Video only (to pair with audio) | `streams.video_only()` |
| Everything | `streams.all_formats` |

`best_url()` picks, in order: the best direct muxed format not taller than
`max_height`; YouTube's HLS manifest (live streams and some videos); the smallest
direct muxed format.

Each [`Format`](models.md#format) tells you `height`, `fps`, `bitrate`,
`container`, `video_codec`, `audio_codec`, `content_length` and more.

### Separate video and audio

YouTube often offers **no** muxed format at all. `best_url()` then returns `""`, and
the video comes as two streams you have to play together:

```python
streams = client.streams(video_id).streaming
url = streams.best_url()
if url:
    play(url)
else:
    video, audio = streams.best_pair(max_height=720)      # Format objects
    play_together(video.url, audio.url)
```

Players that accept two inputs:

```bash
vlc "$VIDEO_URL" --input-slave="$AUDIO_URL"
mpv "$VIDEO_URL" --audio-file="$AUDIO_URL"
ffmpeg -i "$VIDEO_URL" -i "$AUDIO_URL" -c copy output.mp4
```

The `url` command of the CLI prints what to use: one line with the URL, or two lines
(`video:` and `audio:`). A player that can only open a single URL (many embedded
media frameworks) cannot use the pair directly; merge the two into one file first,
or use a tool that can produce a muxed stream.

### Direct URLs and ciphers

A format is **direct** when its URL can be played as it is. InnerPy does not run
YouTube's JavaScript, so it cannot:

* decipher formats that arrive as `signatureCipher` (`Format.needs_decipher`), or
* transform the `n` parameter (`Format.is_throttled`: such URLs are slow).

By default only direct formats are considered (`require_direct=True`). Pass
`require_direct=False` to get everything YouTube returned. A tool that runs
YouTube's JavaScript, such as yt-dlp, is the natural fallback when `streams()`
raises [`NoStreamError`](guide-errors.md).

### Expiry

URLs expire. `streams.expires_in_seconds` says when (usually about six hours).
Do not store them; ask again.

### Playback can fail for good reasons

```python
try:
    answer = client.streams(video_id)
except innerpy.PlayabilityError as exc:
    # every client gave the same refusal: private, removed, age-gated, region locked...
    show(exc.reason)
except innerpy.NoStreamError as exc:
    # playable, but no usable stream. exc.attempts has one line per client
    fall_back_to_another_tool(exc.attempts)
```

### One client only

```python
response = client.player(video_id, client="IOS")
if response.playable:
    ...
else:
    print(response.status, response.reason)
```

`player()` never raises because a video is unplayable; it just reports it.

## Captions

```python
tracks = client.captions("dQw4w9WgXcQ")
english = next(t for t in tracks if t.language_code == "en")
vtt = client.fetch_caption(english, fmt="vtt")       # or json3, srv3, ttml
```

Captions use the `WEB` client by default because mobile clients often omit them.
YouTube may require proof-of-origin tokens for some web requests; when it does,
`captions()` returns an empty list.

## Thumbnails

`Video.thumbnail_url` is the best listed thumbnail, or the standard medium
thumbnail of that video when the listing had none. Other sizes follow the usual
pattern `https://i.ytimg.com/vi/<id>/<name>.jpg` with `mqdefault`, `hqdefault`,
`sddefault` or `maxresdefault`.
