"""A bead whose notes refute its own title reddens here.

`CLAUDE.md` at 54b210421 states the rule: a note that refutes a row's headline figure must
re-title or close the row in the same action that records the note. This file enforces it.

Why the rule needs a gate: the audit at `adcp-client-python-hmee` read all 17 open P0 rows
and found **11 of them refuted by their own notes**. A lane writes what it measures into the
notes, the title keeps the figure the row was filed with, and the title is what gets handed
out. Two P0s went to a lane under a stale title in one session -- `adcp-client-python-09ti`
under a cause its notes had closed twice, and `adcp-client-python-5c8t` at 172 failures its
notes had already recorded as 30.

## What this gate covers, and what it does not

`adcp-client-python-zfbq` measures the reach before this file exists: of the 11 drifted
titles, **8 carry a marker that settles the contradiction** and **3 do not**. The 3 are
`0jxz`, `35sq` and `p29r`, and each needs a measurement rather than a read -- a grep of
`README.md`, a command that errors, a suite that runs 16 failures against a claimed 420. This
gate reads the tracker and nothing else, so it cannot see them.

**So this gate covers 8 of 11. It is not a completeness check.** A check that looks total and
is not is the failure this rule exists to stop, so the number sits in :data:`COVERAGE` and in
every failure message. Audit the rows with no marker by reading them.

## What it reads

One marker line per row, in the form lanes already write:

    RE-MEASURED <date> at <commit> -- STANDS | RE-PIN | UNDECIDABLE

plus `SUPERSEDED` and `retracted`. `STANDS` agrees with its title and passes. The other three
say the row moved, so the title owes one of the four verdicts
(`adcp-client-python-d5yd`'s vocabulary) or a re-pinned figure.

## Two things it got wrong, and the measurement that found each

**IT CONVICTED FOUR ROWS OF WORDS THAT ARE NOT THEIRS.** `bd show` prints the row, then
PARENT, CHILDREN, BLOCKS, DEPENDS ON, DISCOVERED and COMMENTS -- and every relationship
section prints the OTHER row's title. The gate partitioned on the word `DESCRIPTION` and
searched everything after it, so a marker in a child's title convicted the parent. Measured
over all 62 declared rows, scoping the search to the row's own DESCRIPTION and NOTES moves
exactly four verdicts, and all four are this defect:

===========================  ======================================================
`adcp-client-python-82m`      its CHILDREN listing prints `82m.42`'s title, which
                              states `82m.42`'s own retraction.  `82m`'s own marker
                              reads `-- STANDS`.
`adcp-client-python-q5g`      its PARENT listing prints the same `82m.42` title.
`adcp-client-python-kurb`     three COMMENTS say "Superseded by rebuild-plan.md §1",
                              "Superseded by 639134c75" -- prose about a document and
                              a commit, not a marker about the row.
`adcp-client-python-t7va`     one COMMENT says two figures "are superseded by" a
                              later measurement.
===========================  ======================================================

COMMENTS are out of scope for the same reason: a comment that QUOTES a marker to explain it
is not the row declaring one. :func:`_own_words` is the scope, and the gate reads the two
sections a row states itself in.

**IT ASKED FOR A WORD WHERE THE RULE ASKS FOR A FIGURE.** `CLAUDE.md`'s rule is that a note
refuting a row's HEADLINE FIGURE must re-title the row. The gate tested a proxy -- does the
title carry one of six verdict words -- and `adcp-client-python-09ti` is where the proxy
broke: its notes carry a `RE-PIN` that a LATER note in the same row spends ("THE CONSTRUCTOR
CAUSE IS FIXED. 85a7ab3b9"), its title carries that later measurement, and the title names no
verdict word. The gate read the first marker, stopped before the note that spent it, and
reported a current title as drifted.

So the gate now asks the thing instead of the proxy. The band writes `The claim as written:
<headline>` into every note it re-pins, which is the row's own statement of what the headline
WAS, so :func:`_states_the_quoted_claim` compares the title against it. Measured over the 62:
**39 rows quote a claim, and 18 of those still state it in the title.** A title that has moved
off the quoted claim has been re-titled, which is the rule satisfied -- whether its NEW figure
was measured is a different question with a different owner, and this gate does not ask it.
"""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

#: The reach this gate claims, measured on `adcp-client-python-zfbq` before it was built.
#: Report it in every failure so no reader mistakes a green run for a clean tracker.
COVERAGE = (
    "8 of 11 drifted titles; the other 3 need a measurement, not a read. And of the 62 rows "
    "a marker reaches, 39 quote the claim their title used to make, so the other 23 are "
    "graded by the verdict-word test alone -- a re-titled figure acquits them only where "
    "there is a quote to compare it against"
)

#: A marker verdict that says the row moved. `STANDS` is absent on purpose: it agrees with
#: the title it sits under.
MOVED = ("RE-PIN", "UNDECIDABLE", "SUPERSEDED", "RETRACTED")

#: The four verdicts a moved row's title may carry, from `adcp-client-python-d5yd`.
VERDICTS = (
    "REPRODUCES",
    "DOES NOT REPRODUCE",
    "SUBJECT-GONE-COUNT-STALE",
    "INSTRUMENT-CANNOT-ANSWER",
    "RE-PIN",
    "SUPERSEDED",
)

#: **EVERY ROW WHOSE NOTES DECLARE A VERDICT ITS TITLE DOES NOT CARRY, named one by one.**
#: This is a ratchet and it may only SHRINK: re-title a row and delete its entry in the same
#: commit, which is what makes the list obligations rather than exemptions.
#: :func:`test_the_declared_list_only_shrinks` holds the bound, so a drifted row that is not
#: here is a FAILURE and never a new entry.
#:
#: Each entry names the row, the verdict its own notes declare, and the headline its title
#: still asserts, because a count tells nobody which bead to open.
#:
#: **43 rows, down from the 62 this list was filed with, and the figure is the argument for
#: this gate.** Reading the P0 band found 11 (`adcp-client-python-hmee`); reading the whole
#: tracker through the declared marker found 62. The second number is the one reading does not
#: reach. **Nineteen came off on 2026-11-20**, each re-measured at trunk `605259b74` with its
#: verdict in the bead: `09ti`, `0hp7`, `1hck`, `4ahe`, `82m`, then `56cd`, `6r65`, `82m.30`,
#: `82m.32`, `82m.39`, then `5l3g`, `7j3m`, `82m.42`, `82m.47`, `82m.49`, `82m.60`, `82m.7`,
#: `87ll` and `8cz3`.
#:
#: **THREE ROWS THE SCOPE FIX ACQUITS ARE STILL LISTED, deliberately.** `q5g`, `kurb` and
#: `t7va` are the same false positive as `82m` -- the docstring measures all four -- so the
#: gate no longer flags them and their entries are inert. They stay because two sibling lanes
#: hold those rows and are re-measuring them now; the lane that re-titles a row is the lane
#: that deletes its entry, and deleting another lane's entry here would clobber that.
#:
#: `adcp-client-python-82m.42` stays in :data:`SKIP`: its title states its own retraction --
#: "(this row's description is retracted in its notes)" -- which is the rule applied, and its
#: re-measured headline keeps the clause.
DECLARED: dict[str, tuple[str, str]] = {
    "adcp-client-python-9ob": (
        "RE-PIN",
        "maxProperties is dropped at 2 mapping sites because Rules.dropped has four p",
    ),
    "adcp-client-python-c2z": (
        "UNDECIDABLE",
        "§3a step 2 is still literally false at 493 union-branch positions: no seam d",
    ),
    "adcp-client-python-cez": (
        "RE-PIN",
        "GATE RESIDUE 1 of 3: the 141 SLF001 are the renderer's UNION INSTALL, not te",
    ),
    "adcp-client-python-dpu": (
        "RE-PIN",
        "The 18 nested-object conditions: one key, and a clause reads a SCALAR [● P1 ",
    ),
    "adcp-client-python-e6y": (
        "UNDECIDABLE",
        "106 pairs where the bundle states the subject and no class of ours agrees [●",
    ),
    "adcp-client-python-f9b": (
        "RE-PIN",
        "Reading 2's conditional proving value: four unproved `if` declarations in tw",
    ),
    "adcp-client-python-flh8": (
        "RE-PIN",
        "PRE-EXISTING RED: test_the_non_pass_pairs_are_named_and_attributed declares ",
    ),
    "adcp-client-python-hmee": (
        "SUPERSEDED",
        "BEAD AUDIT at 4cd7992db: 11 of 17 open P0 titles were refuted by their own n",
    ),
    "adcp-client-python-hsht": (
        "SUPERSEDED",
        "the null-drop marker is on 37 properties whose document ADMITS null, and dro",
    ),
    "adcp-client-python-hzio.12": (
        "UNDECIDABLE",
        "THE FIRST RUN AFTER ANY codegen/ EDIT COLLECTS THE FOUR LAYERS THREE TIMES -",
    ),
    "adcp-client-python-ifqp": (
        "RE-PIN",
        "287 pairs have a conditional the refuses-check could put no value to: the re",
    ),
    "adcp-client-python-ij3": (
        "UNDECIDABLE",
        "Four more pre-existing reds, A/B'd at a98e3741 and at 6791a4a1 with byte-ide",
    ),
    "adcp-client-python-jsq": (
        "RE-PIN",
        "The 13 anyOf declarations: 'at least one of these arrays is non-empty' is Re",
    ),
    "adcp-client-python-jt6r": (
        "RE-PIN",
        "a DISTRIBUTED branch is paired with the union's node, so 60 branch classes a",
    ),
    "adcp-client-python-k1xy": (
        "UNDECIDABLE",
        "[BUG] a conjunct's anyOf emits branch classes and no base: adagents.json#/on",
    ),
    "adcp-client-python-kot7": (
        "RE-PIN",
        "STATUS_READ_FAILED masks the specific reconciliation code at ~60 tests [● P1",
    ),
    "adcp-client-python-kp5x": (
        "RE-PIN",
        "[BUG] test_a_presence_rule_beside_a_conjoined_type is green ONLY in a warm p",
    ),
    "adcp-client-python-kunj": (
        "RE-PIN",
        "[BUG] PRE-EXISTING RED, A/B'd AT TRUNK: test_a_hoisted_storage_reference_res",
    ),
    "adcp-client-python-kurb": (
        "SUPERSEDED",
        "the surface failures in the SDK suite: which are stale pins and which are a ",
    ),
    "adcp-client-python-lfir": (
        "RE-PIN",
        "25 OF 81 DISCRIMINATED UNIONS HAVE NO CLASS AT THE NODE: the document names ",
    ),
    "adcp-client-python-njeh": (
        "RE-PIN",
        "UNPROVEN SUSPECT, AND THE CENSUS FIGURE NEEDS RE-KEYING: 44 bucket-C rows wh",
    ),
    "adcp-client-python-nn3": (
        "RE-PIN",
        "UPSTREAM: three documents state no `examples` and no generator can produce o",
    ),
    "adcp-client-python-ou83": (
        "UNDECIDABLE",
        "MODULE-SCOPE REACHABILITY IS STRUCTURALLY BLIND TO A PEP 562 LAZY FACADE, AN",
    ),
    "adcp-client-python-p4o": (
        "RE-PIN",
        "The 22 `contains` conditions: one key, and the clause vocabulary has no QUAN",
    ),
    "adcp-client-python-plr6": (
        "RE-PIN",
        "72 FLAT WORDS WITH A SUBJECT AND NO WORD, after qma6's 79 pairs: 37 are an i",
    ),
    "adcp-client-python-ps1h": (
        "UNDECIDABLE",
        "BUNDLE 3.3's RESIDUE once the loop is gone: 5 primary refusals over 5 keywor",
    ),
    "adcp-client-python-q5g": (
        "RETRACTED",
        "[bug] §3a's RULE screen is read ONE STEP deep, so 26 structures over 88 posi",
    ),
    "adcp-client-python-qma6": (
        "UNDECIDABLE",
        "THE PROBE'S 2,626-ROW NODE-KEYED MAP MUST BECOME ALIAS STATEMENTS: 1,696 res",
    ),
    "adcp-client-python-qzx.5": (
        "RE-PIN",
        "Reading 1, reds 2-3 of 8: media-buy/{buy-products,request-proposals}-request",
    ),
    "adcp-client-python-qzx.7": (
        "RE-PIN",
        "Reading 1, red 5 of 8: protocol/get-adcp-capabilities-response# -- the oblig",
    ),
    "adcp-client-python-rphk": (
        "RE-PIN",
        "AN ABSENT manifest.json MAKES EMISSION IMPOSSIBLE, AND THAT IS MY DEFECT: a ",
    ),
    "adcp-client-python-rqjo": (
        "RE-PIN",
        "FOUR OF UPSTREAM'S HAND-WRITTEN BEHAVIOUR MODULES HAVE THEIR PATH SERVED BY ",
    ),
    "adcp-client-python-s8z2": (
        "UNDECIDABLE",
        "pytest tests_emit collection fails INTERMITTENTLY on a dirty src tree, not s",
    ),
    "adcp-client-python-t7va": (
        "SUPERSEDED",
        "Four duplicate class names come from a restated document, and the census osc",
    ),
    "adcp-client-python-vapu": (
        "UNDECIDABLE",
        "_adapter.py HAS DRIFTED FROM ITS OWN GENERATOR: a fresh run moves ~60 rows n",
    ),
    "adcp-client-python-w4gx": (
        "RE-PIN",
        "test_a_presence_rule_beside_a_conjoined_type_hangs_on_the_types_own_annotati",
    ),
    "adcp-client-python-w5yx": (
        "UNDECIDABLE",
        "THE 554 DIFFERENCE CLASSES ARE THE RULINGS THE DROP-IN NEEDS, and 738 mechan",
    ),
    "adcp-client-python-wprv": (
        "RE-PIN",
        "[BUG] CARRIED REDS FROM f4cb0582f, filed and not narrowed: 3 in test_dump_ex",
    ),
    "adcp-client-python-xr0m": (
        "RE-PIN",
        "ONLY TWO OF THE FOUR BUNDLES ARE UPSTREAM'S: 3.2 and 3.3 are fork builds, so",
    ),
    "adcp-client-python-ycfa": (
        "RE-PIN",
        "[BUG] 48 union pointers emit branch classes and NOTHING at the union's own p",
    ),
    "adcp-client-python-yk1a": (
        "RE-PIN",
        "[BUG] 3 CARRIED REDS in tests/test_enum.py at 22a3afe6b, and 'the committed ",
    ),
    "adcp-client-python-z2v7": (
        "RE-PIN",
        "[BUG] Three shipped sites and two tests assert that a document ADMITS a valu",
    ),
    "adcp-client-python-zgoh": (
        "RE-PIN",
        "tests/test_prose_resolves.py is RED at trunk on 3 nodes: the flat namespace'",
    ),
}

SKIP = frozenset({"adcp-client-python-82m.42"})

_ID = re.compile(r"adcp-client-python-[a-z0-9.]+")

#: Match a marker only in the DECLARED form a lane writes it in. The bare word is too loose:
#: measured over the open tracker, matching `RE-PIN` anywhere flagged ~100 rows, most of them
#: quoting the vocabulary or discussing another row, and a gate that names 100 rows names
#: none. The declared line is `RE-MEASURED <date> at <commit> -- <VERDICT>`.
_DECLARED: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"RE-MEASURED[^\n]{0,80}--\s*RE-PIN", re.IGNORECASE), "RE-PIN"),
    (re.compile(r"RE-MEASURED[^\n]{0,80}--\s*UNDECIDABLE", re.IGNORECASE), "UNDECIDABLE"),
    (re.compile(r"SUPERSEDED BY", re.IGNORECASE), "SUPERSEDED"),
    (re.compile(r"retracted in its notes", re.IGNORECASE), "RETRACTED"),
)

#: Where the row stops speaking for itself and `bd show` starts printing OTHER rows. Every
#: one of these sections prints a related row's TITLE, and COMMENTS quote other rows and
#: quote markers to explain them, so a marker found past here belongs to somebody else.
#: Four of the 62 declared rows were convicted of exactly that; the docstring names them.
_PAST_ITS_OWN_WORDS = re.compile(
    r"^(PARENT|CHILDREN|BLOCKS|BLOCKED BY|DEPENDS ON|DISCOVERED|DISCOVERED FROM|COMMENTS)$",
    re.MULTILINE,
)

#: The headline a re-pinning note quotes back, which is the row's own statement of what its
#: title USED to say. `The claim as written: <headline>. Method and the whole band's figures:
#: FINDINGS-backlog.md.` is the form, so the trailing sentence is not part of the claim.
_QUOTED_CLAIM = re.compile(
    r"claim as written:\s*(.+?)(?:\.\s*Method\b|$)", re.IGNORECASE | re.DOTALL
)

#: How much of the quoted claim must appear in the title. `bd` reflows both at 76 columns, so
#: whitespace is normalised away first; the prefix is what survives a title that adds a
#: verdict in front of an otherwise unchanged headline.
_CLAIM_PREFIX = 70


def _bd(*args: str) -> str:
    done = subprocess.run(["bd", *args], capture_output=True, text=True, check=False)
    return done.stdout


def _open_rows() -> list[str]:
    return sorted(set(_ID.findall(_bd("list", "--status", "open"))))


#: How many rows to ask `bd show` for at once. **MEASURED, because this clause ran out of
#: time once.** One `bd show` is 0.42 s and 239 open rows one at a time is ~96 s, and the
#: clause timed out at the 300 s budget `pyproject.toml` sets, during a six-way parallel
#: per-file run of `tests_emit`. Asking 40 at a time is 53 s for the same 239 rows, which is
#: the whole fix: the clause is slow BY CONSTRUCTION -- it reads every open row -- so the
#: repair is fewer subprocesses and never a wider timeout.
_BATCH = 40

#: Where one row's block ends and the next begins in a batched `bd show`. The status glyph
#: sits at column 0 for the row asked for and is INDENTED for every related row a listing
#: prints, so the anchor separates rows and never cuts inside one. Verified over a 40-row
#: batch: 40 blocks, 40 DESCRIPTION sections.
_ROW_STARTS = re.compile(r"^(?=[^\s] adcp-client-python-)", re.MULTILINE)


def _shown(rows: list[str]) -> dict[str, str]:
    """Return each row's `bd show` block, read in batches of :data:`_BATCH`."""
    out: dict[str, str] = {}
    for start in range(0, len(rows), _BATCH):
        batch = rows[start : start + _BATCH]
        for block in _ROW_STARTS.split(_bd("show", *batch)):
            named = _ID.match(block.partition(" ")[2].lstrip()) or _ID.search(block[:200])
            if named is not None and named.group(0) in batch:
                out[named.group(0)] = block
    return out


def _own_words(text: str) -> str:
    """Return the row's DESCRIPTION and NOTES, and nothing another row wrote."""
    _, _, body = text.partition("DESCRIPTION")
    return _PAST_ITS_OWN_WORDS.split(body)[0]


def _states_the_quoted_claim(title: str, own: str) -> bool | None:
    """Does the title still assert the headline this row's own note quotes back?

    Three answers, and the third is why this is not a bool. `True` is drift: the note says
    the figure moved and the title still carries it. `False` ACQUITS -- the title has moved
    off the quoted claim, which is the rule satisfied. `None` is **no quote to compare
    against**, and it acquits nothing: the row falls back to the verdict-word test, which is
    all this gate had before. Returning `False` there would acquit the 23 of 62 rows whose
    notes quote no claim, turning a fix into a hole.
    """
    found = _QUOTED_CLAIM.search(own)
    if found is None:
        return None
    claim = " ".join(found.group(1).split()).lower()
    if not claim:
        return None
    return claim[:_CLAIM_PREFIX] in " ".join(title.split()).lower()


def _title_and_verdict(text: str) -> tuple[str, str | None, bool | None]:
    """Return the row's title, the marker verdict its own notes carry, and whether the title
    still states the claim those notes quote back."""
    head, _, _ = text.partition("DESCRIPTION")
    title = " ".join(head.split())
    own = _own_words(text)
    found = None
    for pattern, word in _DECLARED:
        if pattern.search(own):
            found = word
            break
    return title, found, _states_the_quoted_claim(title, own)


@pytest.mark.slow
def test_no_open_row_keeps_a_title_its_own_notes_refute() -> None:
    """Name every row whose notes say it moved while its title says it did not.

    The failure lists rows, never a count: a count tells you that the tracker drifted and
    not which bead to open, and opening the bead is the whole repair.
    """
    if shutil.which("bd") is None:
        pytest.skip("the tracker CLI is absent, so there is nothing to read")

    asked = [row for row in _open_rows() if row not in SKIP and row not in DECLARED]
    shown = _shown(asked)

    unread = [row for row in asked if row not in shown]
    drifted = []
    for row, text in shown.items():
        title, verdict, states_the_claim = _title_and_verdict(text)
        if verdict is None:
            continue
        if any(word in title.upper() for word in VERDICTS):
            continue
        if states_the_claim is False:
            continue
        drifted.append(f"  {row}: notes say {verdict}, title says {title[:120]}")

    assert not unread, (
        f"{len(unread)} of {len(asked)} open row(s) came back from a batched `bd show` with no "
        "block of their own, so this run graded fewer rows than it asked for and a green "
        "result would be a silent gap rather than a clean tracker:\n"
        + "\n".join(f"  {row}" for row in unread)
    )
    assert not drifted, (
        f"{len(drifted)} open row(s) keep a title their own notes refute. Re-title each one, "
        "or close it, in the same action that records the note (CLAUDE.md, 54b210421):\n"
        + "\n".join(sorted(drifted))
        + f"\n\nThis gate covers {COVERAGE}. A green run means no MARKED row contradicts its "
        "title; it does not mean the tracker is clean."
    )


def test_the_gate_states_what_it_cannot_see() -> None:
    """Hold the coverage claim to the measurement that produced it.

    A reader who takes this gate for a completeness check draws the wrong conclusion from
    green, which is the failure the rule it enforces exists to stop. So the reach is a
    constant, it names both halves, and the failure message above repeats it.
    """
    assert "8 of 11" in COVERAGE, "the reach moved; re-measure it before changing the claim"
    assert "measurement" in COVERAGE, (
        "the coverage claim no longer says what the gate cannot see, so a green run reads as "
        "a clean tracker"
    )


def test_the_declared_list_only_shrinks() -> None:
    """Hold :data:`DECLARED` to a bound that may only come down.

    A drifted row that is absent from the list fails the gate above. A drifted row that is
    present owes a re-title, and the entry comes off in the same commit. Raise this bound and
    the ratchet stops ratcheting, which `review-ratchet-allowlists` refuses by name.
    """
    assert len(DECLARED) <= 43, (
        f"DECLARED holds {len(DECLARED)} rows and the bound is 43. The list may only shrink: "
        "re-title the row and delete its entry, never widen the bound."
    )


def test_a_marker_in_another_rows_title_convicts_nobody() -> None:
    """Hold the scope fix at the shape that produced the four false positives.

    `bd show` prints a row, then its relations, and every relation prints the OTHER row's
    title. Four of the 62 were convicted of a child's, a parent's or a quoted marker; the
    docstring names them. This is that output shape with no measurement in it, so the clause
    runs without the tracker CLI.
    """
    shown = (
        "adcp-client-python-aaaa [EPIC] · a goal with no figure in it   [P1 · OPEN]\n"
        "DESCRIPTION\n"
        "  RE-MEASURED 2026-11-20 at 605259b74 -- STANDS. nothing here moved.\n"
        "\nCHILDREN\n"
        "  adcp-client-python-bbbb: a residue (this row's description is retracted in its "
        "notes)\n"
        "\nCOMMENTS\n"
        "  Superseded by rebuild-plan.md §1, which is prose about a document.\n"
    )
    own = _own_words(shown)
    assert "retracted in its notes" not in own, "a child's title is inside the row's own words"
    assert "Superseded by" not in own, "a comment is inside the row's own words"
    assert "STANDS" in own, "the scope cut away the row's own marker"
    assert not any(pattern.search(own) for pattern, _ in _DECLARED), (
        "the row declares no moved marker and the gate still finds one"
    )


def test_a_title_that_moved_off_the_quoted_claim_is_acquitted_and_a_silent_row_is_not() -> None:
    """Hold both answers of :func:`_states_the_quoted_claim`, including the `None` that is
    not an acquittal.

    `adcp-client-python-09ti` is the row the word test convicted: its notes quote the claim
    its title no longer makes. The third clause is the hole the fix nearly opened -- a row
    quoting no claim must fall back to the word test rather than go free.
    """
    quoted = (
        "  RE-MEASURED 2026-11-17 at 870aa806d -- RE-PIN. the widening column reads 176/6.\n"
        "  The claim as written: 6 of the 294 new conditional declarations are "
        "unproved_widening: 4 at a pointer harness._steps cannot walk. Method and the whole "
        "band's figures: FINDINGS-backlog.md.\n"
    )
    moved_on = "adcp-client-python-09ti · the 7 unproved_widening rows are the CONSTRUCTOR"
    still_there = (
        "adcp-client-python-09ti · 6 of the 294 new conditional declarations are "
        "unproved_widening: 4 at a pointer harness._steps cannot walk"
    )

    assert _states_the_quoted_claim(moved_on, quoted) is False, "a re-titled row owes nothing"
    assert _states_the_quoted_claim(still_there, quoted) is True, "an unmoved title is drift"
    assert _states_the_quoted_claim(moved_on, "  RE-PIN and no quote at all.\n") is None, (
        "a row that quotes no claim must fall back to the verdict-word test, not be acquitted"
    )


def test_a_batched_show_gives_each_row_its_own_block() -> None:
    """Hold the split that makes the batched read safe.

    The clause reads every open row, so it is slow by construction and it timed out once at
    `pyproject.toml`'s 300 s. Batching is the repair -- 53 s for 239 rows against ~96 s one
    at a time -- and a split that cut inside a row would hand the gate another row's words,
    which is the defect this file just fixed. So the anchor is asserted on `bd`'s own output
    shape: the status glyph at column 0 for the row asked for, indented for every related
    row a listing prints.
    """
    shown = (
        "○ adcp-client-python-aaaa [EPIC] · a goal   [P1 · OPEN]\n"
        "DESCRIPTION\n  nothing moved.\n"
        "\nCHILDREN\n"
        "  ↳ ○ adcp-client-python-cccc: a child whose title mentions nothing\n"
        "✓ adcp-client-python-bbbb · a second row   [P2 · CLOSED]\n"
        "DESCRIPTION\n  RE-MEASURED 2026-11-20 at 605259b74 -- RE-PIN. it moved.\n"
    )
    blocks = [b for b in _ROW_STARTS.split(shown) if b.strip()]
    assert len(blocks) == 2, f"the split gave {len(blocks)} blocks for 2 rows: {blocks}"
    assert "adcp-client-python-cccc" in blocks[0], "an indented child started a new block"
    assert "RE-PIN" not in blocks[0], "the second row's marker leaked into the first"
    assert "RE-PIN" in blocks[1], "the second row lost its own marker"
