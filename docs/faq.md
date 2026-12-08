# FAQ

## Is this allowed?

InnerPy uses YouTube's *unofficial, undocumented* internal API. It is not an
official Google product, it is not covered by any API agreement, and using it may
conflict with YouTube's Terms of Service. You are responsible for how you use it:
respect rate limits, do not use it to circumvent paid features or access controls,
and do not use it for mass scraping. InnerPy only does anonymous requests that a web
browser also makes. If you need guaranteed, supported access, use the official
[YouTube Data API](https://developers.google.com/youtube/v3).

## Will it keep working?

Not forever without maintenance. YouTube changes its internal formats and its client
requirements with no notice. InnerPy is built to absorb the common changes (see
[Architecture](architecture.md)), and fixes ship as patch releases. Keep it updated:
that is why [updatable embedding](embedding.md) is a first-class use case.

## Why does `streams()` raise `NoStreamError`?

Every player client returned the video as playable but only with ciphered or throttled
URLs. Read `error.attempts` to see why each client failed. See
[Handling errors](guide-errors.md) and [Player clients](player-clients.md). A tool that
runs YouTube's JavaScript can handle those videos.

## `best_url()` is empty. Is something broken?

Probably not. YouTube often offers only separate video and audio streams. Use
`best_pair()`, or `python -m innerpy url VIDEO`. See
[Separate video and audio](guide-playback.md#separate-video-and-audio).

## Why does it say `LOGIN_REQUIRED` or "Sign in to confirm you're not a bot"?

YouTube treats the network address or the client as suspicious. It is common on
datacenter and VPN addresses. Try another network, another [player
client](player-clients.md), or wait.

## Can I log in?

No. InnerPy is anonymous by design. See [Scope](scope.md).

## Can I download videos with it?

InnerPy gives you the stream URLs. Downloading them is a plain HTTP download, which
the standard library can do. Only streams without a signature cipher are returned
(`Format.is_direct`).

## Why are counts text ("1.2M views") and not numbers?

That is what YouTube sends in most responses. Converting "1.2M" to 1,200,000 would
invent precision. Exact counts exist only in a few places, for example
`PlayerResponse.view_count`.

## Is it thread-safe?

Yes. Share one `InnerPy` per application. Results are immutable.

## Does it work offline / in tests?

Inject a fake [`Transport`](guide-configuration.md#custom-transport). The project's own
test suite does exactly that.

## Which Python versions?

3.8 to 3.13. No dependencies.

## It broke after a YouTube change. What now?

1. Update to the latest [`stable`](releases.md); a fix may already be out.
2. Try `nightly`.
3. Open an issue with the failing call and, if you can, a trimmed sample of the
   response (see [Testing](testing.md#live-smoke-test)). Remove anything personal.
