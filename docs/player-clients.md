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
| `MWEB` | mobile website | web-style responses | URLs may be ciphered |
| `WEB` | desktop website | captions, web data | URLs are usually ciphered or throttled |

The default order for `streams()` is `("ANDROID_VR", "IOS")`:
`innerpy.DEFAULT_PLAYER_CLIENTS`.

## Observed status

This is what was observed in a real test on one home network on 2026-12-08, with
InnerPy 1.0.0. It is a snapshot, not a promise: results depend on the network, the
region and on YouTube's current rules.

| Client | Result |
| ------ | ------ |
| `IOS` | worked: playable, **separate** video and audio streams only (no muxed, no HLS) |
| `ANDROID_VR` | refused with "Sign in to confirm you're not a bot" (a network-address check) |
| `WEB`, `MWEB` | refused: "The page needs to be reloaded" (they want web-player proof data) |
| `ANDROID` | HTTP 400 with version 19.44.38, so the version was refreshed to 20.10.38 in 1.0.1 (not yet verified) |
| `TV_EMBEDDED` | refused: "YouTube is no longer supported in this application or device". Removed in 1.0.1 |

Practical consequence: **expect videos to come as separate video and audio
streams**, and plan for that. See [Playing videos](guide-playback.md#separate-video-and-audio).

## Choosing

* For **playback**, keep the default.
* For **captions**, use `WEB` (the default of `captions()`).
* For a video the defaults refuse (age-gated, "sign in to confirm"), try
  `clients=["ANDROID", "IOS", "ANDROID_VR"]` in a different order, or from another network.
  Success is not guaranteed.

```python
client.streams(video_id, clients=["IOS", "ANDROID", "ANDROID_VR"])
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
