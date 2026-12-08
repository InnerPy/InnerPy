"""Command line interface: ``python -m innerpy``.

A small tool to try InnerPy from a terminal and to produce JSON for scripts.
Every sub-command prints JSON (or plain lines for ``suggest``) on stdout and
returns a non-zero exit code on failure.

Examples::

    python -m innerpy search "lofi hip hop" --kind video --limit 5
    python -m innerpy video dQw4w9WgXcQ
    python -m innerpy streams dQw4w9WgXcQ
    python -m innerpy url dQw4w9WgXcQ
    python -m innerpy channel @YouTube
    python -m innerpy parse "https://youtu.be/dQw4w9WgXcQ"
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, List, Optional

from . import __version__, urls
from .client import SEARCH_KINDS, InnerPy
from .errors import InnerPyError
from .models import Page


def _plain(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, Page):
        return value.to_dict()
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="innerpy", description="Talk to YouTube's InnerTube API.")
    parser.add_argument("--version", action="version", version="innerpy " + __version__)
    parser.add_argument("--language", default="en", help="interface language (hl), default: en")
    parser.add_argument("--region", default="US", help="content region (gl), default: US")
    sub = parser.add_subparsers(dest="command", required=True)

    search = sub.add_parser("search", help="search YouTube")
    search.add_argument("query")
    search.add_argument("--kind", choices=SEARCH_KINDS, default="video")
    search.add_argument("--limit", type=int, default=0, help="print only the first N items")

    sub.add_parser("suggest", help="autocomplete suggestions").add_argument("query")
    sub.add_parser("video", help="details of a video").add_argument("video")
    sub.add_parser("streams", help="playable streams of a video").add_argument("video")
    url = sub.add_parser("url", help="print the URL(s) a player needs to play a video")
    url.add_argument("video")
    url.add_argument("--max-height", type=int, default=720, help="height cap, default: 720")
    sub.add_parser("comments", help="first page of comments").add_argument("video")
    sub.add_parser("channel", help="channel information").add_argument("channel")
    sub.add_parser("playlist", help="a playlist and its first videos").add_argument("playlist")
    sub.add_parser("parse", help="recognise a link or ID without network").add_argument("text")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Run the command line tool. Returns the process exit code."""
    args = _build_parser().parse_args(argv)
    if args.command == "parse":
        parsed = urls.parse(args.text)
        print(json.dumps(parsed.__dict__ if parsed else None))
        return 0 if parsed else 1
    client = InnerPy(language=args.language, region=args.region)
    try:
        if args.command == "search":
            page = client.search(args.query, args.kind)
            result: Any = page.to_dict()
            if args.limit:
                result["items"] = result["items"][: args.limit]
        elif args.command == "suggest":
            for suggestion in client.suggestions(args.query):
                print(suggestion)
            return 0
        elif args.command == "video":
            result = client.video(args.video).to_dict()
        elif args.command == "streams":
            result = client.streams(args.video).to_dict()
        elif args.command == "url":
            streaming = client.streams(args.video).streaming
            single = streaming.best_url(args.max_height)
            pair = None if single else streaming.best_pair(args.max_height)
            if single:
                print(single)
            elif pair:
                print("video:", pair[0].url)
                print("audio:", pair[1].url)
            else:
                print("error: no playable URL was found", file=sys.stderr)
                return 1
            return 0
        elif args.command == "comments":
            result = client.comments(args.video).to_dict()
        elif args.command == "channel":
            result = client.channel(args.channel).to_dict()
        else:
            result = client.playlist(args.playlist).to_dict()
    except InnerPyError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    print(json.dumps(_plain(result), indent=2, ensure_ascii=False))
    return 0
