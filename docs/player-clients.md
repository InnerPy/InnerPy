# Player clients

YouTube's `player` endpoint answers differently depending on which *client* asks:
the website, the Android app, the iOS app, a TV... Each client gets different
restrictions and different stream URLs. InnerPy models a client as a
[`ClientProfile`](api-reference.md#clientprofile) and ships these:

| Name | Identifies as | Usually gives | Notes |
| ---- | ------------- | ------------- | ----- |
| `ANDROID_VR` | Oculus Quest 3 YouTube app | direct muxed MP4 URLs | first choice; usually yields direct muxed URLs |
| `IOS` | iPhone YouTube app | direct URLs and an HLS manifest | second choice |
| `ANDROID` | Android YouTube app | direct URLs | may need extra tokens, depending on YouTube's current rules |
| `TV_EMBEDDED` | embedded TV player | some age-gated videos | |
| `MWEB` | mobile website | web-style responses | URLs may be ciphered |
| `WEB` | desktop website | captions, web data | URLs are usually ciphered or throttled |

The default order for `streams()` is `("ANDROID_VR", "IOS")`:
`innerpy.DEFAULT_PLAYER_CLIENTS`.

## Choosing

* For **playback**, keep the default.
* For **captions**, use `WEB` (the default of `captions()`).
* For a video the defaults refuse (age-gated, "sign in to confirm"), try
  `clients=["TV_EMBEDDED", "ANDROID", "MWEB"]`. Success is not guaranteed.

```python
client.streams(video_id, clients=["ANDROID_VR", "IOS", "TV_EMBEDDED"])
```

## Why versions matter

YouTube periodically stops answering old client versions. When `streams()` starts
failing for every video with `LOGIN_REQUIRED` or "update your app" style reasons,
the profile's `version` is the first suspect. Update InnerPy, or pass a
[custom profile](guide-configuration.md#custom-client-profiles) with a newer one.

## Honesty note

Which clients work changes over time and depends on region and network. InnerPy
cannot promise any particular client works forever. That is why `streams()`
reports one line per attempted client in `NoStreamError.attempts`: it makes the
failure diagnosable.
