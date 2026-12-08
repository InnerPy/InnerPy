# Command line

`python -m innerpy` (or the `innerpy` command after `pip install`) is a small
tool to try the library and to produce JSON for scripts.

```text
innerpy [--language HL] [--region GL] <command> ...
```

| Command | Description |
| ------- | ----------- |
| `search QUERY [--kind video\|channel\|playlist\|short\|all] [--limit N]` | search YouTube |
| `suggest QUERY` | autocomplete suggestions, one per line |
| `video VIDEO` | video details |
| `streams VIDEO` | playable streams |
| `url VIDEO [--max-height N]` | the URL(s) to play a video: one URL, or `video:` and `audio:` lines |
| `comments VIDEO` | first page of comments |
| `channel CHANNEL` | channel information (`UC...` ID, `@handle` or link) |
| `playlist PLAYLIST` | a playlist and its first videos |
| `parse TEXT` | recognise a link or ID, with no network access |

Every command except `suggest` prints JSON on stdout. Failures print
`error: ...` on stderr and exit with status `1`.

```bash
python -m innerpy search "lofi hip hop" --kind video --limit 3
python -m innerpy --language pt-BR --region BR search "musica"
python -m innerpy streams https://youtu.be/dQw4w9WgXcQ | jq '.streaming.formats[].url'
vlc "$(python3 -m innerpy url dQw4w9WgXcQ)"             # when it prints a single URL
python -m innerpy parse "https://www.youtube.com/@YouTube"
```
