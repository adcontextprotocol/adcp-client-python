"""The reporting boundary canonicalises once per answer it returns, counted.

**A WORK COUNT AND NEVER A DURATION.** `adcp-client-python-ilzs` measured 396,681
`strict_reporting_json` calls over 1,029 distinct inputs in one reporting test file, and
**182,257 of them -- 45.9 % -- came from one statement whose result was discarded**:
`parse_reporting_json` ended by canonicalising its own parsed value purely to validate it.
So `_Canonicalizer.canonicalize` encoded each row, parsed those exact bytes back, encoded
the result again, and threw it away.

A duration cannot gate that. This box runs at load 48 and a timing assertion would be a
flake; a call count is invariant to machine load, which is what makes these assertions
worth having. Each one is written so that **reverting the repair reddens it**:

===========================================  ==========  =========
clause                                       before      after
===========================================  ==========  =========
`parse_reporting_json` canonicalisations     1 per call  **0**
`canonicalize` canonicalisations per row     3           **2**
===========================================  ==========  =========

And the behaviour the repair must not move is asserted beside the count, because a count
that falls because a check stopped firing is a regression wearing a saving's clothes:
every limit and every refusal still raises the SAME failure code on the SAME input, and
three of those checks have no other home in the parse path.
"""

from __future__ import annotations

import pytest

import adcp.reporting.materializer._json as boundary
from adcp.reporting.canonical_json import MAX_SAFE_INTEGER
from adcp.reporting.materializer import (
    ReportingVerificationLimits,
    enforce_reporting_json,
    parse_reporting_json,
    strict_reporting_json,
)
from adcp.reporting.materializer.verification import _Canonicalizer


@pytest.fixture()
def counted(monkeypatch):
    """Count calls to the canonical encoder, which is the unit row C is measured in."""
    calls: list[object] = []
    real = boundary.canonical_json_utf8_v1

    def counting(value):
        calls.append(value)
        return real(value)

    monkeypatch.setattr(boundary, "canonical_json_utf8_v1", counting)
    return calls


class _AlwaysValid:
    """A validator stub, so the count is the boundary's work and not jsonschema's."""

    def is_valid(self, value: object) -> bool:
        return True


def test_parsing_reporting_json_never_canonicalizes(counted) -> None:
    """ZERO, and this is the clause that reddens if the discarded encode comes back.

    `parse_reporting_json` validates the parsed form through
    :func:`enforce_reporting_json`, which walks and counts and never encodes. Restoring
    `strict_reporting_json(value, limits)` at the end of it puts this count at 1 per call.
    """
    parse_reporting_json(b'{"a":[1,2,{"b":"x"}],"c":null}')
    assert counted == [], (
        f"parsing canonicalized {len(counted)} time(s). The parse path validates through "
        "enforce_reporting_json; an encode here is work whose result nobody reads."
    )


def test_canonicalizing_rows_encodes_twice_per_row_and_not_three_times(counted) -> None:
    """Two per row: the row itself, and its order key. The third was the round trip.

    Both surviving encodes return bytes the caller keeps -- ``ordered[key] = encoded`` and
    the key it is stored under. The deleted third encoded the value parsed back out of the
    first one's bytes.
    """
    rows = [{"k": index, "amount": "1.00"} for index in range(10)]
    runtime = _Canonicalizer(("k",), (), _AlwaysValid(), boundary.DEFAULT_LIMITS)
    runtime.canonicalize(rows)
    assert len(counted) == 2 * len(rows), (
        f"canonicalized {len(counted)} times over {len(rows)} rows, which is "
        f"{len(counted) / len(rows)} per row rather than 2. Three per row is the "
        "encode/parse/re-encode/discard round trip returning."
    )


def test_encoding_one_value_still_canonicalizes_exactly_once(counted) -> None:
    """The repair must not move the cost of the call that DOES return bytes."""
    strict_reporting_json({"a": 1, "b": ["x"]})
    assert len(counted) == 1


#: Each input, the code it must raise, and the check that raises it. The last three have
#: no other home in the parse path, which is why the repair is a SPLIT and not a deletion:
#: the byte scan in `parse_reporting_json` bounds nesting depth and counts no items,
#: `json.loads` builds a lone surrogate from an escape without complaint, and it returns
#: Python's unbounded `int`.
REFUSALS: tuple[tuple[str, object, ReportingVerificationLimits, str], ...] = (
    (
        "a value over the byte ceiling",
        ["x" * 1000] * 1000,
        ReportingVerificationLimits(max_value_bytes=2000),
        "LIMIT_EXCEEDED",
    ),
    (
        "a structure past max_items",
        [[1, 2, 3], [4, 5, 6]],
        ReportingVerificationLimits(max_items=4),
        "LIMIT_EXCEEDED",
    ),
    (
        "a structure past max_depth",
        {"a": {"b": {"c": 1}}},
        ReportingVerificationLimits(max_depth=2),
        "LIMIT_EXCEEDED",
    ),
    ("a float", {"a": 1.5}, boundary.DEFAULT_LIMITS, "SOURCE_INVALID"),
    ("a tuple", {"a": (1, 2)}, boundary.DEFAULT_LIMITS, "SOURCE_INVALID"),
    ("a non-string key", {1: "a"}, boundary.DEFAULT_LIMITS, "SOURCE_INVALID"),
    ("a lone surrogate", {"a": "\ud800"}, boundary.DEFAULT_LIMITS, "SOURCE_INVALID"),
    (
        "an integer past MAX_SAFE_INTEGER",
        {"a": MAX_SAFE_INTEGER + 1},
        boundary.DEFAULT_LIMITS,
        "SOURCE_INVALID",
    ),
)


@pytest.mark.parametrize(
    ("what", "value", "limits", "code"),
    REFUSALS,
    ids=[row[0] for row in REFUSALS],
)
def test_the_walk_and_the_encode_refuse_the_same_input_with_the_same_code(
    what: str, value: object, limits: ReportingVerificationLimits, code: str
) -> None:
    """The behaviour clause: the same code on the same input, through either entry point.

    :func:`enforce_reporting_json` is what `parse_reporting_json` now calls, so a refusal
    it drops is a refusal the parse path loses. Both are asserted, because "the walk still
    raises" and "the encode still raises" are two claims.
    """
    with pytest.raises(Exception, match=code):
        enforce_reporting_json(value, limits)
    with pytest.raises(Exception, match=code):
        strict_reporting_json(value, limits)


@pytest.mark.parametrize(
    ("what", "payload", "code"),
    [
        ("a lone surrogate escape", b'{"a":"\\ud800"}', "SOURCE_INVALID"),
        ("an integer past MAX_SAFE_INTEGER", b'{"a":9007199254740992}', "SOURCE_INVALID"),
    ],
    ids=["a lone surrogate escape", "an integer past MAX_SAFE_INTEGER"],
)
def test_parsing_still_refuses_what_only_the_walk_can_see(
    what: str, payload: bytes, code: str
) -> None:
    """Two refusals that reach the parsed form and nothing else in the parse path.

    `payload.decode("utf-8")` refuses a surrogate encoded in the BYTES and `json.loads`
    builds one from an ESCAPE without complaint; `json.loads` also returns an unbounded
    `int`. Both of these payloads are well-formed JSON, so they survive every byte-level
    check and are refused only because the parsed value is walked.
    """
    with pytest.raises(Exception, match=code):
        parse_reporting_json(payload)


#: Values covering every branch of the byte accounting: the quote and the seven
#: two-character escapes, the remaining C0 controls at six bytes, the four UTF-8 widths,
#: both integer rails, the three constants, and the container separators.
EXACT: tuple[object, ...] = (
    "a",
    "",
    "\x00",
    "\x1f",
    "\n",
    "\t",
    "\b",
    "\f",
    "\r",
    "\\",
    '"',
    "é",
    "ࠀ",
    "\U0001f600",
    "mixed \n é \U0001f600 \x01 end",
    0,
    -1,
    MAX_SAFE_INTEGER,
    -MAX_SAFE_INTEGER,
    True,
    False,
    None,
    [],
    {},
    [1, 2, 3],
    {"b": 1, "a": 2, "c": 3},
    {"a": {"b": {"c": {"d": 1}}}},
    [[[["deep"]]]],
    {"\U0001f600": 1, "": 2},
)


def test_the_walk_returns_the_canonical_length_without_encoding() -> None:
    """The ceiling needs no encode, and this is why the deletion loses no check.

    :func:`enforce_reporting_json`'s accumulation is an EXACT model of the canonical
    length, so the ``len(result)`` ceiling in :func:`strict_reporting_json` is implied by
    the one the walk raises. Asserted over every branch of the accounting rather than
    argued: over 4,034 values including 4,000 random ones
    (``reports/row-c-predicate/probe_walk_models_encode.py``) the two disagree zero times.
    """
    wrong = [
        (value, enforce_reporting_json(value), len(strict_reporting_json(value)))
        for value in EXACT
        if enforce_reporting_json(value) != len(strict_reporting_json(value))
    ]
    assert not wrong, (
        "the walk's byte accounting is not the canonical length, so the ceiling it raises "
        f"is not the ceiling the encode raises: {wrong}"
    )
