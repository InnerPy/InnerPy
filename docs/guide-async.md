# Async usage

`AsyncInnerPy` has exactly the same methods and arguments as `InnerPy`, but each
one is a coroutine.

```python
import asyncio
from innerpy import AsyncInnerPy

async def main():
    async with AsyncInnerPy(language="en", region="US") as client:
        page = await client.search("lofi")
        details, streams = await asyncio.gather(
            client.video(page[0].id),
            client.streams(page[0].id),
        )

asyncio.run(main())
```

## How it works

InnerPy is built on blocking standard-library networking. `AsyncInnerPy` runs each
call in a thread pool with `loop.run_in_executor`, so the event loop is never
blocked and several requests run at once. There is no extra dependency and no
separate code path to keep in sync: the async client wraps the synchronous one.

## Options

```python
from concurrent.futures import ThreadPoolExecutor

client = AsyncInnerPy(executor=ThreadPoolExecutor(max_workers=8), language="pt-BR")
```

* `executor`: where requests run. `None` uses the loop's default executor.
* Every other keyword goes to `InnerPy` (`language`, `region`, `transport`, `timeout`, ...).

The underlying synchronous client is available as `client.client`.

## Cancellation

Cancelling a task stops *waiting* for the result, but the request already running
in a worker thread finishes in the background. Its result is discarded. Use
`timeout=` on the client to bound how long that can take.

## Models are shared as they are

Results are immutable, so awaiting the same call from many tasks and passing the
results around is safe.
