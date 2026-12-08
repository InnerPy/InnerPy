"""Search filters and their encoding.

YouTube encodes search filters as a small protobuf message that is sent in the
``sp`` (website) or ``params`` (API) field. This module builds that message
without any protobuf dependency.

The message layout, as far as it is known, is::

    message SearchParams {
      optional int32 sort = 1;             // 0 relevance, 1 rating, 2 date, 3 views
      message Filters {
        optional int32 upload_date = 1;    // 1 hour, 2 today, 3 week, 4 month, 5 year
        optional int32 type = 2;           // 1 video, 2 channel, 3 playlist, 4 movie
        optional int32 duration = 3;       // 1 under 4 min, 2 over 20 min, 3 4-20 min
        optional bool hd = 4;
        optional bool subtitles = 5;
        optional bool creative_commons = 6;
        optional bool three_d = 7;
        optional bool live = 8;
        optional bool purchased = 9;
        optional bool four_k = 14;
        optional bool vr_360 = 15;
        optional bool location = 23;
        optional bool hdr = 25;
        optional bool vr_180 = 26;
      }
      optional Filters filters = 2;
    }
"""

from __future__ import annotations

import base64
from typing import Iterable, Optional

from .errors import InvalidInputError

SORTS = {"relevance": 0, "rating": 1, "date": 2, "views": 3}
UPLOAD_DATES = {"hour": 1, "today": 2, "week": 3, "month": 4, "year": 5}
TYPES = {"video": 1, "channel": 2, "playlist": 3, "movie": 4}
DURATIONS = {"short": 1, "long": 2, "medium": 3}
FEATURES = {
    "hd": 4,
    "subtitles": 5,
    "creative_commons": 6,
    "3d": 7,
    "live": 8,
    "purchased": 9,
    "4k": 14,
    "360": 15,
    "location": 23,
    "hdr": 25,
    "vr180": 26,
}


def _varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _field(number: int, value: int) -> bytes:
    return _varint(number << 3) + _varint(value)


def _choice(table: dict, value: Optional[str], label: str) -> Optional[int]:
    if value is None:
        return None
    if value not in table:
        raise InvalidInputError("unknown %s %r (expected one of: %s)" % (label, value, ", ".join(table)))
    return table[value]


def encode_search_params(
    kind: Optional[str] = None,
    sort: Optional[str] = None,
    upload_date: Optional[str] = None,
    duration: Optional[str] = None,
    features: Iterable[str] = (),
) -> str:
    """Encode search filters as the base64 string YouTube expects.

    Args:
        kind: ``"video"``, ``"channel"``, ``"playlist"``, ``"movie"`` or
            ``None`` for no type filter.
        sort: ``"relevance"``, ``"rating"``, ``"date"`` or ``"views"``.
        upload_date: ``"hour"``, ``"today"``, ``"week"``, ``"month"`` or ``"year"``.
        duration: ``"short"`` (under 4 min), ``"medium"`` (4-20 min) or
            ``"long"`` (over 20 min).
        features: Any of ``"hd"``, ``"subtitles"``, ``"creative_commons"``,
            ``"3d"``, ``"live"``, ``"purchased"``, ``"4k"``, ``"360"``,
            ``"location"``, ``"hdr"``, ``"vr180"``.

    Returns:
        The encoded string, or ``""`` when no filter was requested. It is
        *not* URL-quoted.

    Raises:
        InvalidInputError: If a value is not one of the accepted names.

    Example:
        >>> encode_search_params(kind="video")
        'EgIQAQ=='
    """
    sort_value = _choice(SORTS, sort, "sort")
    inner = b""
    date_value = _choice(UPLOAD_DATES, upload_date, "upload_date")
    if date_value is not None:
        inner += _field(1, date_value)
    type_value = _choice(TYPES, kind, "type")
    if type_value is not None:
        inner += _field(2, type_value)
    duration_value = _choice(DURATIONS, duration, "duration")
    if duration_value is not None:
        inner += _field(3, duration_value)
    for name in sorted({_feature(name) for name in features}):
        inner += _field(name, 1)
    message = b""
    if sort_value:
        message += _field(1, sort_value)
    if inner:
        message += _varint((2 << 3) | 2) + _varint(len(inner)) + inner
    if not message:
        return ""
    return base64.b64encode(message).decode("ascii")


def _feature(name: str) -> int:
    if name not in FEATURES:
        raise InvalidInputError("unknown feature %r (expected one of: %s)" % (name, ", ".join(FEATURES)))
    return FEATURES[name]
