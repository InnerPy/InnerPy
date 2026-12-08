"""Internal parsers that turn raw InnerTube JSON into InnerPy models.

This package is an implementation detail. Nothing here is part of the public
API, and its functions may change in any release. Application code should use
:class:`innerpy.InnerPy` instead.

InnerTube responses are huge, deeply nested and change shape without notice.
The parsers therefore do not rely on fixed paths. They *search* the tree for
well known renderer names (``videoRenderer``, ``channelRenderer``, ...) and
read fields defensively, so a moved wrapper does not break them.
"""
