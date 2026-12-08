# Search

```python
page = client.search("python tutorial")
```

## Kinds

`kind` decides what comes back:

| `kind` | Items | Notes |
| ------ | ----- | ----- |
| `"video"` (default) | `Video` | regular videos |
| `"channel"` | `Channel` | |
| `"playlist"` | `Playlist` | |
| `"short"` | `Video` with `is_short=True` | Shorts shelves, plus videos up to 181 s |
| `"all"` | mixed `Video`, `Channel`, `Playlist` | in YouTube's ranking order |

```python
for item in client.search("rick astley", kind="all"):
    print(type(item).__name__, getattr(item, "title", None) or item.name)
```

## Filters

```python
client.search(
    "documentary",
    sort="views",            # relevance | rating | date | views
    upload_date="year",      # hour | today | week | month | year
    duration="long",         # short (<4 min) | medium (4-20 min) | long (>20 min)
    features=["hd", "subtitles"],
)
```

Features: `hd`, `subtitles`, `creative_commons`, `3d`, `live`, `purchased`, `4k`,
`360`, `location`, `hdr`, `vr180`. Unknown values raise
[`InvalidInputError`](guide-errors.md). The encoding is explained in the
[`innerpy.filters`](api-reference.md) module docstring; you can build the raw
string yourself with `innerpy.filters.encode_search_params()`.

## Pagination

Every list result is a [`Page`](models.md#page). When `page.has_more` is true,
pass `page.continuation` to the matching `continue_*` method, using the same
`kind`:

```python
page = client.search("lofi", kind="video")
while page and len(collected) < 100:
    collected.extend(page)
    if not page.has_more:
        break
    page = client.continue_search(page.continuation, kind="video")
```

A page can legitimately be empty while `has_more` is still true; keep following
the token.

## Suggestions

```python
client.suggestions("lofi h")      # ['lofi hip hop', 'lofi hip hop radio', ...]
```

Suggestions use a different, lighter YouTube endpoint, so they are fast enough to
call while the user types (debounce them anyway).

## How it works

`search()` first requests the website's results page and reads the embedded data.
If that returns nothing, it calls the `search` API endpoint. Only when *both*
fail does it raise. If at least one of them answered and found nothing, the result
is an empty `Page`, which means "no results".

## Language and region

Titles, counts and dates follow the client's `language` and `region`:

```python
InnerPy(language="pt-BR", region="BR").search("musica")
```
