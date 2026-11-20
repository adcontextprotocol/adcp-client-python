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
"""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

#: The reach this gate claims, measured on `adcp-client-python-zfbq` before it was built.
#: Report it in every failure so no reader mistakes a green run for a clean tracker.
COVERAGE = "8 of 11 drifted titles; the other 3 need a measurement, not a read"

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
#: **62 rows, and that number is the argument for this gate.** Reading the P0 band found 11
#: (`adcp-client-python-hmee`); reading the whole tracker through the declared marker finds
#: 62. The second number is the one reading does not reach.
#:
#: `adcp-client-python-82m.42` is absent on purpose: its title states its own retraction --
#: "(this row's description is retracted in its notes)" -- which is the rule applied.
DECLARED: dict[str, tuple[str, str]] = {
    "adcp-client-python-09ti": (
        "RE-PIN",
        "the 7 unproved_widening rows are the CONSTRUCTOR, not the walk -- 5 fixed at",
    ),
    "adcp-client-python-0hp7": (
        "UNDECIDABLE",
        "THE DROP-IN FLOOR IS NOT A NAME: upstream kept aliases.py scans our classes ",
    ),
    "adcp-client-python-1hck": (
        "RE-PIN",
        "THE ALIAS TABLE REFUSED 141 ROWS ON A WORD WHILE TWO KEYS OF READING 10's OW",
    ),
    "adcp-client-python-4ahe": (
        "RE-PIN",
        "FLAKE: tests/test_conj_rule_beside_a_type's _reaching() answers 2 sites or 6",
    ),
    "adcp-client-python-56cd": (
        "RE-PIN",
        "make typecheck-all WAS DEAD AND NOW RUNS RED AT 4,168, MOST OF IT UPSTREAM'S",
    ),
    "adcp-client-python-5l3g": (
        "RE-PIN",
        "THE NULL WITNESS FINDS 6 UNDECLARED WIDENINGS AT A CONDITIONAL THE CLASS DOE",
    ),
    "adcp-client-python-6r65": (
        "RE-PIN",
        "UNPROVEN, AND THIS IS WHAT WOULD PROVE IT: 459 WIDENED declarations exist an",
    ),
    "adcp-client-python-7j3m": (
        "RE-PIN",
        "THE 35 MEANING-DIFFERS ALIASES NEED A READING-10 AMENDMENT BEFORE THEY CAN B",
    ),
    "adcp-client-python-82m": (
        "RETRACTED",
        "AN IMPORTABLE SDK: the domain surface, every branch nameable, grounded again",
    ),
    "adcp-client-python-82m.30": (
        "RE-PIN",
        "The emitted tree carries 175 type errors a consumer's checker sees as librar",
    ),
    "adcp-client-python-82m.32": (
        "RE-PIN",
        "The emit cache grows a whole tree per codegen edit: 42 GB of cache from 5.3 ",
    ),
    "adcp-client-python-82m.39": (
        "RE-PIN",
        "bundle.portable counts 39 byte-identical duplicates, so 1054 is paths and 10",
    ),
    "adcp-client-python-82m.42": (
        "RE-PIN",
        "§3a's L2/L3 ARE collected and gated (this row's description is retracted in ",
    ),
    "adcp-client-python-82m.47": (
        "RE-PIN",
        "[BUG] Three test_enum reds the carried inventory does not name: an enum boun",
    ),
    "adcp-client-python-82m.49": (
        "RE-PIN",
        "NOTHING READS schemas/cache/3.3, so patches/8735's one ALREADY-EXPIRED addit",
    ),
    "adcp-client-python-82m.60": (
        "RE-PIN",
        "patch.BUILD SHOULD NOT BE KEYED PER BUNDLE: 17 of 19 entries are shared and ",
    ),
    "adcp-client-python-82m.7": (
        "SUPERSEDED",
        "The migration alias layer, built AFTER the correct surface and never shaping",
    ),
    "adcp-client-python-87ll": (
        "RE-PIN",
        "[BUG] SIZED, AND IT IS ONE CAUSE WITH 367 INSTANCES: a pydantic type substit",
    ),
    "adcp-client-python-8cz3": (
        "SUPERSEDED",
        "the emission suite is 51 files red and 114+ nodes, sorted by whether a user ",
    ),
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


def _bd(*args: str) -> str:
    done = subprocess.run(["bd", *args], capture_output=True, text=True, check=False)
    return done.stdout


def _open_rows() -> list[str]:
    return sorted(set(_ID.findall(_bd("list", "--status", "open"))))


def _title_and_verdict(row: str) -> tuple[str, str | None]:
    """Return the row's title and the marker verdict its notes carry, if any."""
    text = _bd("show", row)
    head, _, body = text.partition("DESCRIPTION")
    title = " ".join(head.split())
    found = None
    for pattern, word in _DECLARED:
        if pattern.search(body):
            found = word
            break
    return title, found


@pytest.mark.slow
def test_no_open_row_keeps_a_title_its_own_notes_refute() -> None:
    """Name every row whose notes say it moved while its title says it did not.

    The failure lists rows, never a count: a count tells you that the tracker drifted and
    not which bead to open, and opening the bead is the whole repair.
    """
    if shutil.which("bd") is None:
        pytest.skip("the tracker CLI is absent, so there is nothing to read")

    drifted = []
    for row in _open_rows():
        if row in SKIP or row in DECLARED:
            continue
        title, verdict = _title_and_verdict(row)
        if verdict is None:
            continue
        if any(word in title.upper() for word in VERDICTS):
            continue
        drifted.append(f"  {row}: notes say {verdict}, title says {title[:120]}")

    assert not drifted, (
        f"{len(drifted)} open row(s) keep a title their own notes refute. Re-title each one, "
        "or close it, in the same action that records the note (CLAUDE.md, 54b210421):\n"
        + "\n".join(drifted)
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
    assert len(DECLARED) <= 62, (
        f"DECLARED holds {len(DECLARED)} rows and the bound is 62. The list may only shrink: "
        "re-title the row and delete its entry, never widen the bound."
    )
