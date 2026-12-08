# Testing

## Running the suite

```bash
python -m unittest discover -s tests -t tests
```

No third-party tools are needed, and no network access. The suite runs in about a
second.

## What the tests cover

| File | Covers |
| ---- | ------ |
| `test_basics.py` | link parsing, search filters, helpers, session learning, IPv4 ordering |
| `test_transport.py` | the real transport against a local HTTP server: retries, backoff, 429, 404, gzip, cookies |
| `test_search.py` | every search kind, fallback from page to API, empty results, Shorts, suggestions |
| `test_playback.py` | formats, direct/throttled/ciphered streams, client fallback, captions |
| `test_content.py` | video details, both comment shapes, channels, tabs, RSS, playlists, async and CLI |

## Fixtures are hand-written, not recordings

`tests/support.py` contains small InnerTube responses written by hand to follow the
shapes YouTube uses (`videoRenderer`, `lockupViewModel`, `commentEntityPayload`...).
They prove the parsers read those shapes correctly, handle missing fields, and
that fallbacks behave. They do **not** prove YouTube still sends those shapes today.

That second question can only be answered against the real service, which is
unreliable for CI (it blocks datacenter addresses, changes constantly, and
depends on region).

## Live smoke test

Before a release, run the commands below from a normal home or mobile network and
check that they succeed and look right:

```bash
python -m innerpy search "lofi hip hop" --limit 3
python -m innerpy suggest "lofi h"
python -m innerpy video dQw4w9WgXcQ
python -m innerpy streams dQw4w9WgXcQ
python -m innerpy url dQw4w9WgXcQ
python -m innerpy comments dQw4w9WgXcQ
python -m innerpy channel @YouTube
python -m innerpy playlist PLxxxxxxxxxxxxxxxx
```

When one of them fails because YouTube changed something:

1. Save the raw response: `client.call("next", {"videoId": "..."})` returns it.
2. Strip it to the smallest part that shows the new shape, remove anything personal.
3. Add it to `tests/support.py` as a fixture, with a failing test.
4. Fix the parser, and keep both shapes working when the old one still appears.

## Writing a test

Use the fake transport from `tests/support.py`:

```python
from support import make_client, search_response, VIDEO_RENDERER, page_html

client, transport = make_client(("/results", page_html(search_response([VIDEO_RENDERER]))))
page = client.search("anything")
assert page[0].id == "aaaaaaaaaaa"
assert "search_query=anything" in transport.calls[0]["url"]
```

Each route is `(matcher, response)`. The matcher is a URL substring or a function
`(url, body) -> bool`; the response is bytes, a string, a JSON-able object, an
exception to raise, or a function `(url, body) -> response`. `transport.calls` records
every request (URL, JSON body, headers, timeout).
