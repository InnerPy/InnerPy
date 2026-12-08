# Comments

```python
page = client.comments("dQw4w9WgXcQ")               # top comments
page = client.comments("dQw4w9WgXcQ", sort="newest")
```

The first call makes two or three requests (watch page, comments, optionally the
sort menu). If you already have the [`VideoDetails`](models.md#videodetails),
pass it instead of the ID to save one:

```python
details = client.video(video_id)
comments = client.comments(details)
```

An empty page means comments are off for that video.

## Pagination

```python
while page:
    for comment in page:
        print(comment.author.name, comment.likes_text, comment.text)
    if not page.has_more:
        break
    page = client.continue_comments(page.continuation)
```

## Replies

A comment with replies has `reply_count > 0` and a `replies_continuation`:

```python
for comment in page:
    if comment.replies_continuation:
        replies = client.continue_comments(comment.replies_continuation)
        for reply in replies:
            print("   ", reply.author.name, reply.text)
```

Reply pages paginate the same way.

## Notes

* `likes_text` is YouTube's text ("1.2K"); an empty string means no likes.
* Comment data arrives in two shapes (older per-comment renderers and the
  current "view model" entities). InnerPy reads both, so a gradual rollout on
  YouTube's side does not break anything.
* Comments of live streams are chat and are not supported.
