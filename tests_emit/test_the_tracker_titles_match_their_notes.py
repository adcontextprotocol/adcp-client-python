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

**THE THREE WERE READ ON 2026-11-21, AND TWO OF THEM NO CLAUSE CAN REACH.** Each now carries a
verdict, and the reason each is out of reach is a property of its SUBJECT rather than a gap in
the matcher:

* `0jxz` is **partly reached now**, by
  :func:`test_no_open_row_names_a_path_the_tree_no_longer_has`. It names ten repository paths;
  three it reports absent itself, and `docs/analysis/derive_defect_inventory.py` it does not,
  so the row stays listed on that one. A `stat` answers it.
* `35sq`'s claim is **a command's own behaviour**, which makes it the single row of 242 where
  running something is both cheap and decisive -- 60 s, one allowlisted script, a yes-or-no
  answer. Re-measured: the command still fails, but on `the following arguments are required:
  out` and not on the `was the run given --run?` the row quoted, so the row was re-titled.
  Still not worth a clause: the row spells its own invocation with a bracketed placeholder
  (`python -m survey causes [--since ]`), so a gate would have to guess what to strip, and
  guessing is what the policy below refuses.
* `p29r`'s claim is **a suite total** -- 16 failed against 16,239 passed. Two instruments
  could reach it and neither does. Rerunning the suite makes the gate pay the subject's whole
  cost every run, and `tests_emit` costs 28 minutes to enter cold because
  `pytest_sessionstart` builds the patched bundle. **Reading the report the suite already
  writes is the cheap option, and it is worse.** `pyproject.toml`'s `addopts` writes
  `test-results/junit.xml` and `test-results/report.json`, but measured 2026-11-21,
  `git ls-files test-results/` returns **0 files**: the directory is untracked and
  per-worktree, so those two hold whatever the lane last ran. In this worktree that is 1,470
  and 5,923 bytes -- my own ten-clause gate run, not a suite. A clause reading them would
  compare a suite total against a ten-test population and go green, which is the shape
  `adcp-client-python-ug82` names one level up: a cache hit and a correct answer are
  indistinguishable in a count.

So the blind spot narrows from 3 to 2, and both are now named by SUBJECT rather than by cost:

* `35sq`'s subject is **a command's exit behaviour**, and it needs the row to spell its own
  invocation runnably. It does not.
* `p29r`'s subject is **a full-suite total**, and it needs a TRACKED, DATED, WHOLE-SUITE
  record. This repository keeps none, which is a different defect with a different owner: not
  "the suite is slow" but "no durable artifact says what the suite last did". Until one
  exists, a clause here would grade the wrong population rather than refuse, and refusing is
  the better failure.

## A marker-free row is this gate's BOUNDARY, not a gap it can close

**NO MARKER CAN BRING ONE INTO REACH, and trying was the mistake worth recording.** Measured
on 2026-11-21: 60 of the 115 open P1 rows declare no marker in their own words, and 14 carry
no marker word anywhere at all. Every clause here skips them, so a green run says nothing
about their titles.

Writing a marker into nine of them does not fix that, for two reasons this file already
decided:

* :func:`_own_words` keeps DESCRIPTION and NOTES and cuts every other section, so a marker in
  a COMMENT is invisible -- deliberately, because a comment that quotes a marker is not the
  row declaring one;
* and `STANDS` is not in :data:`MOVED` at all. It AGREES with the title it sits under, which
  is the whole reason it is excluded.

The deeper point is the subject. **This gate grades a CONTRADICTION between a title and the
row's own notes.** A row whose title is merely unverified states no contradiction, so there is
nothing to catch. Marker-free rows need a reading each, and no clause substitutes for it. That
is a boundary to state, not a hole to patch, and `COVERAGE` says it.

## Running a row's own command: what would be allowed, and why it is not built

A row whose claim is a COUNT could in principle be checked by running the command it names
and comparing. **It was measured on 2026-11-20 over all 240 open rows and it reaches three of
them, so it is not built.** The population, narrowing at each step:

====  ==========================================================================
240   open rows
 61   name a tool anywhere in their own words
 11   of those 61 are a RUNNABLE INVOCATION rather than an English sentence that
      happens to start with a tool name.  The other 50 are prose: "pytest
      writes", "make a check into an input.", "find the schemas, we can
      deterministically find which classes are emitted", "./verify widening
      178/7/2384 -> 183/2/2384".  The command and its result share one line and
      there is nothing to separate.
  5   of those 11 name a path that is GONE -- `tests/test_emit.py`,
      `tests/test_approximation.py`, `tests/test_widening_corpus.py` and others
      that the `tests/` -> `tests_emit/` rename moved or deleted
  3   are a bare `pytest` or `./check` with no arguments at all (`ij3`, `rphk`,
      `xjs`), so there is no measurement to reproduce
====  ==========================================================================

And the text is damaged before it is parsed: `bd` reflows at 76 columns, so
`adcp-client-python-82m.30`'s invocation ends in a backslash with its target
`src/adcp/types/_schemas` on the next line. A gate that ran what it extracted would run a
mypy with no argument.

**THE POLICY IF IT WERE EVER BUILT, stated because "we measured it as useless" is not the
same as "we thought about what it would mean".** Bead text is written by every lane and by
the triage bot, so executing it is executing whatever anyone put in the tracker. That is an
injection surface with a shell on the other side of it, and the rules would be:

* an ALLOWLIST OF COMMANDS, never a denylist of characters: `make <target>` for targets the
  `Makefile` declares, `pytest <path>` under `tests/` or `tests_emit/`, `./check`, `./verify`,
  and nothing else. A new entry is a human decision, not a regex that got looser.
* `shell=False` with a parsed argv list, never a command string. No `shell=True` anywhere
  near this file.
* REFUSE rather than escape: any extracted text holding a shell metacharacter -- semicolon,
  pipe, ampersand, redirection, dollar, backtick, parenthesis, brace -- or a newline is
  reported as unparseable and the row is listed, not run. Escaping is how you end up trusting
  your own quoting.
* every path argument resolves inside the repository AND is tracked by `git`, so a row cannot
  point the run at `/etc` or at a sibling worktree.
* read-only intent and a hard timeout, because the longest honest command here is 1,012 s
  (`test_emit.py`'s double emit) and a gate that runs it is a gate nobody runs.

None of that is written, and on the figures above none of it should be. **The count stays
unchecked and `COVERAGE` says so.** What is checkable without any of this machinery is
whether the paths a row names still exist -- see
:func:`test_no_open_row_names_a_path_the_tree_no_longer_has`, which closes the `0jxz`-shaped
part of the blind spot with a `stat`.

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

**THE SAME DEFECT CAME BACK THROUGH A SECTION NOBODY ENUMERATED.** The fix above was a
DENYLIST of sections to skip, and `bd` also prints `RELATED` for the two-way link. Measured
2026-11-21: `6ry8`, `ahbe` and `x7d1` were each reported as relying on
`tests/test_type_guards.py`, which none of them mentions -- all three link to `rlju`, whose
re-titled headline says that file is gone, and the gate read it out of their RELATED section.
My own re-title is what made it visible.

A denylist of sections has to be complete and `bd` decides the list, so the rule is now an
ALLOWLIST: keep DESCRIPTION and NOTES, cut at every other column-0 header.
:data:`_A_SECTION_HEADER` and :data:`_ITS_OWN_SECTIONS` are that, and a twelfth section name
costs nothing.

**AND THERE IS A FIFTH CASE THIS GATE CANNOT FIX IN ITSELF: A ROW ABOUT THE TRACKER.** The
findings row for this work, `adcp-client-python-so8k`, was first written with twelve of the
stale paths listed and one marker phrase quoted, and both slow clauses convicted it -- once as
a drifted title, once as a row relying on a file that is gone. Neither verdict is wrong. **A
row that duplicates an instrument's output becomes an instance of what the instrument looks
for**, and no amount of care in the matcher changes that, because the duplicated text is
genuinely there.

Quoting was measured as a way out and refused: stripping double-quoted spans before the
search costs 0 of the 72 marked rows, so it looks free, and it does not reach this case at all
because `bd` reflows at 76 columns and a quoted span breaks across lines. Tolerating newlines
inside the span would let one unbalanced quote swallow the rest of a body and hide a real
marker, which trades a cosmetic false positive for a silent false negative.

So the rule is on the WRITER and it is cheap: a row reporting on the tracker carries the
COUNTS and points at the clause, because the clause's own failure message names every row and
every path on demand. `so8k` says so in its first paragraph. This is the same argument the
`emit-suite` target makes about its 493 -- an enumerated list is a second backlog -- arriving
one level up.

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

import functools
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The reach this gate claims, measured on `adcp-client-python-zfbq` before it was built.
#: Report it in every failure so no reader mistakes a green run for a clean tracker.
COVERAGE = (
    "8 of 11 drifted titles; the other 3 need a measurement, not a read. And of the 62 rows "
    "a marker reaches, 39 quote the claim their title used to make, so the other 23 are "
    "graded by the verdict-word test alone -- a re-titled figure acquits them only where "
    "there is a quote to compare it against. The gate does NOT check a row's count against "
    "the command that produced it: measured over 240 open rows, 11 name a runnable "
    "invocation at all, 5 of those 11 name a path that is gone, and 3 are a bare `pytest` or "
    "`./check` with no arguments -- so the clause would reach 3 rows. What it reaches "
    "instead is whether the paths a row names still resolve, which needs no subprocess. And a "
    "row that declares NO marker is this gate's BOUNDARY rather than a gap: 60 of 115 open P1 "
    "rows are in that state, no marker can be added to reach them because the subject is a "
    "contradiction between a title and its own notes, and each needs a reading"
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
#: **EMPTY, from 62, and the ratchet is spent rather than merely small.** Reading the P0 band
#: found 11 (`adcp-client-python-hmee`); reading the whole tracker through the declared marker
#: found 62. All 62 were re-measured across three lanes on 2026-11-20, each at trunk with its
#: verdict in the bead, and the last eleven came off at `608b47bd6`. The bound below is 0, so
#: a drifted row now reddens this gate with nowhere to be declared -- which is what the list
#: was for.
#:
#: Leave it empty. An entry here is an obligation a lane took on and has not discharged, never
#: an exemption, and the way to add one is to not need one.
DECLARED: dict[str, tuple[str, str]] = {}

#: **`SKIP` IS GONE, and this note is why rather than a silent deletion.** It held exactly one
#: row, `adcp-client-python-82m.42`, exempted because its title stated its own retraction in
#: words -- "(this row's description is retracted in its notes)" -- where the gate wanted one
#: of six verdict WORDS. That title was corrected on 2026-11-20 and now reads "REPRODUCES at
#: 352, and the note's 237 undercounts by dropping L2", so the row is acquitted TWICE by the
#: ordinary rule: it carries `REPRODUCES`, and :func:`_states_the_quoted_claim` answers
#: `False` because the title has moved off the claim its own note quotes. Measured both ways
#: before the frozenset came out.
#:
#: So the exemption outlived its reason, which is the shape a stale allowlist always takes. An
#: exemption list that may only shrink shrinks to nothing and is then deleted, not kept at
#: zero length for the next person to fill.

_ID = re.compile(r"adcp-client-python-[a-z0-9.]+")

#: Match a marker only in the DECLARED form a lane writes it in. The bare word is too loose:
#: measured over the open tracker, matching `RE-PIN` anywhere flagged ~100 rows, most of them
#: quoting the vocabulary or discussing another row, and a gate that names 100 rows names
#: none. The declared line is `RE-MEASURED <date> at <commit> -- <VERDICT>`.
_DECLARED: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"RE-MEASURED[^\n]{0,80}--\s*RE-PIN", re.IGNORECASE), "RE-PIN"),
    (re.compile(r"RE-MEASURED[^\n]{0,80}--\s*UNDECIDABLE", re.IGNORECASE), "UNDECIDABLE"),
    # `IN METHOD BY` is here because a row was missed, not to be generous. Pointing the loose
    # bare-word matcher at the whole tracker on 2026-11-20 found 76 rows against this tuple's
    # 70, and of the 6 in the gap exactly ONE was real: `adcp-client-python-0r46`, whose note
    # reads "SUPERSEDED IN METHOD by survey/structural_signature.py" and whose title still
    # carried the figure that method produced. The other 5 are the noise this tuple exists to
    # refuse -- `bcm2` and `zwon` use "undecidable" of a SUBJECT, `mgx` says "do not re-pin
    # without attributing each name", and `zfbq` quotes the whole vocabulary inside a `grep
    # -ioE` it ran. Measured: this spelling adds 1 row and 0 noise.
    (re.compile(r"SUPERSEDED\s+(?:BY|IN\s+METHOD\s+BY)", re.IGNORECASE), "SUPERSEDED"),
    (re.compile(r"retracted in its notes", re.IGNORECASE), "RETRACTED"),
)

#: Where the row stops speaking for itself and `bd show` starts printing OTHER rows. Every
#: one of these sections prints a related row's TITLE, and COMMENTS quote other rows and
#: quote markers to explain them, so a marker found past here belongs to somebody else.
#: Four of the 62 declared rows were convicted of exactly that; the docstring names them.
#: **AN ALLOWLIST, BECAUSE THE DENYLIST LEAKED.** This was a named tuple of the sections to
#: skip -- PARENT, CHILDREN, BLOCKS, DEPENDS ON, DISCOVERED, DISCOVERED FROM, COMMENTS -- and
#: it missed one. `bd show` prints a `RELATED` section for the two-way `↔` link, and 15 open
#: rows have one. Measured on 2026-11-21: `adcp-client-python-6ry8`, `ahbe` and `x7d1` were
#: each reported as relying on `tests/test_type_guards.py`, a path none of them mentions.
#: All three link to `rlju`, whose title says that file "is gone" -- so the gate read `rlju`'s
#: title out of their RELATED section and filed it against them.
#:
#: That is the SAME defect the docstring records for `82m`, arriving through a section nobody
#: enumerated, and my own re-title of `rlju` is what made it visible. A denylist of sections
#: is wrong in kind: it has to be complete, and `bd` decides the list. So the rule inverts --
#: the gate keeps the two sections a row states ITSELF in and cuts at every other header.
#:
#: The eleven headers `bd` prints across 242 open rows: DESCRIPTION 242, NOTES 146, COMMENTS
#: 87, PARENT 46, DISCOVERED FROM 24, RELATED 15, DEPENDS ON 12, BLOCKS 9, DISCOVERED 5,
#: ACCEPTANCE CRITERIA 3, CHILDREN 3. A twelfth costs nothing now.
_A_SECTION_HEADER = re.compile(r"^([A-Z][A-Z /]*[A-Z])$", re.MULTILINE)

#: The only two sections that are the row speaking about itself.
_ITS_OWN_SECTIONS = ("DESCRIPTION", "NOTES")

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

#: The top directories this repository owns, so a path the tracker names can be told from a
#: path belonging to somebody else's tree. Anything outside these is not this gate's business.
_OUR_TOPS = (
    "src/",
    "codegen/",
    "tests/",
    "tests_emit/",
    "survey/",
    "docs/",
    "patches/",
    "schemas/",
    "scripts/",
    ".github/",
)

#: A path a row's own words name. Anchored on :data:`_OUR_TOPS` and closed on a source suffix,
#: so a bare directory or a sentence about `src/adcp` is not a candidate.
_NAMES_A_PATH = re.compile(
    r"(?<![\w/.-])((?:"
    + "|".join(re.escape(top) for top in _OUR_TOPS)
    + r")[\w./-]*\.(?:py|tsv|json|toml|txt|md|xml|sh|cfg|yaml|yml))(?![\w/-])"
)

#: **A PATH `bd` ITSELF BROKE, not one the tree lost.** `bd show` reflows at 76 columns and
#: wraps mid-token, so a long name arrives elided or split. Measured over the 25 unresolvable
#: paths on 2026-11-20, TWO are this: `tests_emit/test_a_bundle_states_...it_is.py` carries
#: `bd`'s own ellipsis, and `schemas/cache/.provenance.json` lost its version to a line break.
#: Reporting either would be the gate reading its own instrument's damage as a finding, which
#: is the defect this file was built to stop one level up.
_WRAPPED = re.compile(r"\.\.\.|(?:^|/)\.")

#: **A PATH THE ROW ITSELF REPORTS AS ABSENT.** Read all 22 flagged rows on 2026-11-21 and the
#: gone path is usually not something the row RELIES on. Five shapes, and the first four are
#: benign:
#:
#: * the row SAYS it is absent -- `0jxz` lists "survey/probes/sitecustomize.py absent" under
#:   "WHAT IS MISSING FROM TRUNK"; `hsht` writes "does not exist in this tree"; `rlju` writes
#:   "deleted on purpose at 172014326";
#: * the row PROPOSES it -- `5xs` names `codegen/context.py` as a rename that "did NOT land"
#:   and `codegen/screen.py` as one that "would be a module the design does not name";
#: * it is UPSTREAM's file under a repo-relative spelling -- `9gl9` reads "their own
#:   src/adcp/types/_eager.py", which this tree replaced;
#: * it is on ANOTHER BRANCH the row names -- `0r46`'s "on dropin/9.6-b", `z2v7`'s "sdk/ecma
#:   already built";
#: * and the row relied on it and cannot say where it went, which is the only one worth a red.
#:
#: This pattern reaches the first, second and fourth by the row's own wording. Measured: it
#: takes the flagged set from 25 rows to 16, and every row it excuses states the absence in
#: the sentence that names the path. A row with SEVERAL paths keeps its red while ONE is
#: unexplained, which is why `0jxz` stays listed on
#: `docs/analysis/derive_defect_inventory.py` alone.
#:
#: The third shape -- upstream's tree under our spelling -- has no wording to key on and is
#: documented rather than excluded.
_SAYS_IT_IS_ABSENT = re.compile(
    r"absent|does not exist|is gone|are gone|was deleted|deleted on purpose|did NOT land|"
    r"would be a module|missing|not in the tree|no such file|does not carry|on dropin/|"
    r"on sdk/|already built|written and held",
    re.IGNORECASE,
)

#: How far either side of the path to look for that wording. The row states the absence in the
#: same sentence, and `bd` reflows at 76 columns, so two lines each way is the window.
_NEARBY = 160

#: **A REPOSITORY-WIDE RENAME IS A MOVE, NOT A LOSS, and the twin rule has to know each one.**
#: This repository renamed *arm* to *branch* through its own names, so
#: `tests/test_legacy_surface_names_every_arm.py` became
#: `tests/test_legacy_surface_names_every_branch.py` -- same directory, one word different.
#: Without this pair the gate filed that rename as an unrecoverable loss at
#: `adcp-client-python-aece` and `hh8d`, which is the exact confusion `CLAUDE.md` warns about:
#: SUBJECT-GONE-COUNT-STALE means re-pin, a real loss means something else, "and those look
#: identical in a count and opposite in consequence".
#:
#: **MEASURED, and `arm -> branch` is the only pair this repository needs.** I tested
#: `arm -> branch` and `arms -> branches` against every unexplained path the tracker names,
#: over the row's own directory plus `tests/`, `tests_emit/`, `src/adcp/types/`, `codegen/`
#: and `survey/`. One twin exists, the one above. Nothing else resolves, so nothing else is
#: added -- a speculative substitution would be a rule with no witness.
#:
#: **IT APPLIES TO PATHS AND NOTHING ELSE.** `CLAUDE.md` records what a blind sweep of this
#: word costs: 476 pairs, through an always-false `len(branches) != len(branches)`. *arm* is
#: still a document's own property name in places, so this substitution is confined to a
#: FILENAME and never reaches a schema key or an identifier.
#:
#: The boundary is `(?<![a-z])arm(?![a-z])` and not `\barm\b`, because `\b` does not fire
#: between `_` and `arm` -- my first measurement reported "no twin" for the one path that has
#: one, for exactly that reason. It leaves `warm`, `alarm` and `armature` alone.
_RENAMED_WORDS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<![a-z])arm(?![a-z])"), "branch"),
    (re.compile(r"(?<![a-z])arms(?![a-z])"), "branches"),
)

#: Where to look for a renamed twin: the path's own directory first, then the directories this
#: repository has actually moved test helpers between.
_TWIN_DIRS = ("", "tests_emit/", "tests/")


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


@functools.lru_cache(maxsize=1)
def _the_open_tracker() -> dict[str, str]:
    """Every open row's own block, read ONCE for every clause in this file.

    The read is 44 s for 240 rows and two clauses want it, so it is cached rather than paid
    twice. `lru_cache` and not a fixture because :func:`_shown` is also called directly by the
    clauses that assert on a literal.
    """
    return _shown(_open_rows())


def _own_words(text: str) -> str:
    """Return the row's DESCRIPTION and NOTES, and nothing another row wrote.

    Keyed on :data:`_ITS_OWN_SECTIONS` rather than on a list of sections to skip, because the
    skip list missed `RELATED` and convicted three rows of a related row's title.
    """
    parts = _A_SECTION_HEADER.split(text)
    # `re.split` with one group gives [before, header, body, header, body, ...], so the
    # headers are the odd indices and each body is the element after its own header.
    return "\n".join(
        parts[i + 1]
        for i in range(1, len(parts), 2)
        if parts[i] in _ITS_OWN_SECTIONS and i + 1 < len(parts)
    )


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

    asked = [row for row in _open_rows() if row not in DECLARED]
    # The cached read, so this clause and the path clause pay the 44 s once between them
    # rather than 44 s each. Filtered here instead of asked for narrowly, because DECLARED is
    # empty and a cache keyed on a shrinking subset would miss on the first difference.
    shown = {row: text for row, text in _the_open_tracker().items() if row in set(asked)}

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


@functools.lru_cache(maxsize=1)
def _tracked() -> frozenset[str]:
    """Every path `git` knows, which is what "the tree has this file" means here."""
    return frozenset(_git("ls-files").split())


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=False
    )
    return done.stdout


def _stale_paths(own: str) -> tuple[list[str], list[str]]:
    """Split the paths a row names into the RENAMED and the simply GONE.

    Returns `(moved, gone)`. A `tests/x.py` whose twin `tests_emit/x.py` exists is `moved` --
    one rename with many witnesses, and the repair is derivable. Anything else that resolves
    nowhere is `gone`, and a lane following that row cannot run its method at all.
    """
    tracked = _tracked()
    flat = " ".join(own.split())
    moved, gone = [], []
    for named in sorted({m.group(1) for m in _NAMES_A_PATH.finditer(flat)}):
        if _WRAPPED.search(named):
            continue
        if named in tracked or (ROOT / named).exists():
            continue
        at = flat.find(named)
        if _SAYS_IT_IS_ABSENT.search(flat[max(0, at - _NEARBY) : at + len(named) + _NEARBY]):
            continue
        (moved if _twin_of(named, tracked) else gone).append(named)
    return moved, gone


def _twin_of(named: str, tracked: frozenset[str]) -> str:
    """The path this one became, or the empty string if nothing derives it.

    Two moves this repository has actually made: `tests/` to `tests_emit/`, and the word
    *arm* to *branch* inside a filename. Both are derivable, so a row naming the old spelling
    owes a sweep rather than a reading.
    """
    folder, _, stem = named.rpartition("/")
    spellings = {stem}
    for pattern, word in _RENAMED_WORDS:
        spellings |= {pattern.sub(word, spelling) for spelling in spellings}
    spellings.discard(stem)

    candidates = []
    if named.startswith("tests/"):
        candidates.append("tests_emit/" + named[len("tests/") :])
    for spelling in sorted(spellings):
        candidates += [
            (folder + "/" if folder and prefix == "" else prefix) + spelling
            for prefix in _TWIN_DIRS
        ]
    return next((c for c in candidates if c != named and (c in tracked or (ROOT / c).exists())), "")


#: **THE RENAME, AS ONE CAUSE WITH MANY WITNESSES.** 67 open rows name a `tests/` path whose
#: `tests_emit/` twin exists, or a twin under the *arm* to *branch* rename.
#:
#: **ZERO, SWEPT ON 2026-11-21: 68 rows, 167 path strings, 78 fields.** The sweep rewrote
#: ONLY the exact stale path strings in each row's own description and notes, read raw from
#: `bd show --json` rather than from the 76-column display, so no reflow touched the prose.
#: One of the 167 was the *arm* rename and the rest were `tests/` to `tests_emit/`.
#:
#: **THE INVARIANT THAT MADE IT SAFE WAS A COUNT, NOT A ROUND TRIP.** My first guard
#: replaced the twins back and demanded the original, and it refused 5 rows -- `82m.33`,
#: `82m.42`, `yk1a`, `z2v7`, `zgoh` -- because each already named BOTH spellings, so
#: reversing turned the pre-existing twin into the stale path too. The guard was wrong, not
#: the edit. What holds instead: every old spelling is gone, every twin gained exactly the
#: count the old spelling had, and the length moved by exactly the substituted bytes.
#:
#: **AND *arm* WAS TREATED AS TWO WORDS.** The substitution reached a FILENAME whose twin
#: exists and nothing else, so a document's own `arm` property and every prose use of the
#: word are untouched -- measured after the sweep, `aece` still carries 0 bare-word `arm`
#: in prose because it never had one, and no row's prose was rewritten at all. A blind sweep
#: of this word has cost this program 476 pairs through an always-false comparison; this one
#: could not reach prose by construction.
#:
#: An enumerated list of these would be a
#: second backlog rather than a ratchet (the `emit-suite` target's own comment makes that
#: argument about its 493), so the bound is a COUNT and the failure message names the rows.
#: It may only come down, and it comes down in one sweep rather than row by row.
RENAME_WITNESSES = 0

#: **A PATH THE TREE LOST, where no twin is derivable AND the row does not say so.** 16 open
#: rows, measured 2026-11-21 and down from the 25 a trunk run reported. The 10 that came off
#: were instrument and not repair: :data:`_SAYS_IT_IS_ABSENT` excuses the rows that report
#: the absence themselves (`tn8v` among them, on its own words "written and held" -- NOT
#: because a running lane is about to create the file); the RELATED allowlist clears `6ry8`,
#: `ahbe` and `x7d1`, which were convicted of `rlju`'s title; and the *arm* twin clears
#: `aece` outright and one of `hh8d`'s two paths. All 15 carry one of the four verdicts:
#: `0hp7`, `0jxz`, `32yh`, `5l3g`, `82m.49`, `8cz3`, `9gl9`, `9q9`, `ehx2`, `hh8d`, `kunj`,
#: `q5g`, `qma6`, `ug82`, `xvk3`. Paths
#: -- `codegen/context.py`, `codegen/screen.py`, `src/adcp/types/_eager.py`,
#: `src/adcp/types/_forward_compat.py`, `scripts/post_generate_fixes.py`,
#: `survey/dropin_blocking.py` and the rest. This half is the expensive one: the row's METHOD
#: is unreproducible, so a lane cannot re-measure it even knowing it should.
UNRESOLVABLE_ROWS = 15


@pytest.mark.slow
def test_no_open_row_names_a_path_the_tree_no_longer_has() -> None:
    """A row whose own words name a file that is gone cannot be followed, whatever its count.

    **THIS IS THE HALF OF THE BLIND SPOT THAT CAN BE CLOSED WITHOUT RUNNING ANYTHING.**
    :data:`COVERAGE` records that 3 of the 11 drifted P0 titles need a measurement rather than
    a read, and one of the three -- `adcp-client-python-0jxz`, "a command that errors" -- is
    exactly this shape: 5 of the 10 paths it names resolve nowhere, including
    `survey/probes/run-the-behavioural-suite.sh` and `docs/analysis/derive_defect_inventory.py`.
    A `stat` answers that. No subprocess, no bead text reaching a shell, and no judgement
    about what the row's number should be.

    It does NOT grade the count, and it is not the clause that would. See
    :func:`test_the_gate_states_what_it_cannot_see` for why running a row's own command was
    measured and refused.

    A gone path is not automatically a defect -- a row may name a file precisely to say it was
    deleted -- so what a listed row owes is a sentence, not necessarily a new figure.
    """
    if shutil.which("bd") is None:
        pytest.skip("the tracker CLI is absent, so there is nothing to read")

    moved_rows, gone_rows = {}, {}
    for row, text in _the_open_tracker().items():
        moved, gone = _stale_paths(_own_words(text))
        if gone:
            gone_rows[row] = gone
        elif moved:
            moved_rows[row] = moved

    assert len(gone_rows) <= UNRESOLVABLE_ROWS, (
        f"{len(gone_rows)} open row(s) name a path the tree no longer has and no twin is "
        f"derivable, against a bound of {UNRESOLVABLE_ROWS}. The METHOD is unreproducible, so "
        "re-measuring the row is blocked until its own words say where the file went:\n"
        + "\n".join(f"  {row}: {', '.join(gone_rows[row])}" for row in sorted(gone_rows))
    )
    assert len(moved_rows) <= RENAME_WITNESSES, (
        f"{len(moved_rows)} open row(s) name a `tests/` path whose `tests_emit/` twin exists, "
        f"against a bound of {RENAME_WITNESSES}. This is ONE rename with many witnesses and "
        "the repair is derivable, so it comes down in a sweep:\n"
        + "\n".join(f"  {row}: {', '.join(moved_rows[row])}" for row in sorted(moved_rows))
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

    **THE BOUND IS 0 AND THAT IS THE WHOLE RATCHET SPENT**, 62 -> 0 across three lanes on
    2026-11-20. There is no headroom left, so a row that drifts from here reddens the clause
    above and has nowhere to be declared.
    """
    assert len(DECLARED) <= 0, (
        f"DECLARED holds {len(DECLARED)} rows and the bound is 0. The list may only shrink: "
        "re-title the row and delete its entry, never widen the bound. The 62 it was filed "
        "with are all discharged, so a new entry would be the first exemption this list has "
        "ever carried."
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


def test_a_path_split_separates_the_rename_from_a_real_loss_and_drops_bd_s_own_damage() -> None:
    """Hold :func:`_stale_paths`' three answers on a literal, with no tracker in the loop.

    The split decides what a reader is asked to do, so it has to be right in three ways: a
    `tests/` path with a twin is one sweep, a path with no twin blocks the row's method, and a
    name `bd` broke in its own 76-column reflow is not a finding at all. The last cost a
    correction: the first pass counted `tests_emit/test_a_bundle_states_...it_is.py` and
    `schemas/cache/.provenance.json` as lost files, and both are line-wrap damage.
    """
    moved, gone = _stale_paths(
        "the clause at tests/test_emit.py and the helper tests/compiled.py both moved, "
        "codegen/screen.py broke the walk, src/adcp/types/base.py is fine, "
        "tests_emit/test_a_bundle_states_...it_is.py and schemas/cache/.provenance.json are "
        "bd's own wrapping, and src/adcp is a directory rather than a path"
    )
    assert moved == ["tests/compiled.py", "tests/test_emit.py"], moved
    assert gone == ["codegen/screen.py"], gone
    assert not any("..." in p for p in moved + gone), "an elided name reached a verdict"
    assert "src/adcp/types/base.py" not in moved + gone, "a file that exists was reported"
    assert all("/." not in p for p in moved + gone), "a wrapped name reached a verdict"

    # The fourth answer: a row that REPORTS the absence owes nothing, and the wording is the
    # row's own. 9 of the 25 flagged rows are this, and `5xs` is the shape -- it names
    # `codegen/screen.py` only to refuse it.
    excused_moved, excused_gone = _stale_paths(
        "a new codegen/screen.py would be a module the design does not name, and "
        "survey/probes/sitecustomize.py absent from trunk"
    )
    assert excused_moved == [], excused_moved
    assert excused_gone == [], excused_gone


def test_a_related_rows_title_is_not_this_rows_words() -> None:
    """Hold the section ALLOWLIST at the shape that defeated the denylist.

    The skip list named seven sections and `bd` prints eleven. `RELATED` was missing, so
    `6ry8`, `ahbe` and `x7d1` were each reported as relying on `tests/test_type_guards.py` --
    a path none of them mentions, read out of `rlju`'s title under their RELATED section.
    The allowlist cannot acquire that hole, because a new section name is skipped by default.
    """
    shown = (
        "○ adcp-client-python-6ry8 · a title with no path in it   [P1 · OPEN]\n"
        "DESCRIPTION\n  this row names no file.\n"
        "NOTES\n  RE-MEASURED 2026-11-21 at 2f7cbf126 -- STANDS.\n"
        "RELATED\n"
        "  ↔ ○ adcp-client-python-rlju: only tests/test_type_guards.py is gone, deleted at"
        " 172014326\n"
        "ACCEPTANCE CRITERIA\n  a section invented after this clause was written.\n"
        "COMMENTS\n  Superseded by rebuild-plan.md §1.\n"
    )
    own = _own_words(shown)
    assert "this row names no file." in own, "the row's DESCRIPTION was cut away"
    assert "STANDS" in own, "the row's NOTES were cut away"
    assert "test_type_guards" not in own, "a RELATED row's title reached this row's words"
    assert "invented after" not in own, "an unknown section defaulted to included"
    assert "Superseded by" not in own, "a COMMENT reached this row's words"


def test_a_repository_wide_rename_is_a_move_and_not_a_loss() -> None:
    """Hold the `arm` to `branch` twin, and hold its boundary.

    `tests/test_legacy_surface_names_every_arm.py` became
    `tests/test_legacy_surface_names_every_branch.py`. Without the pair the gate filed a
    rename as an unrecoverable loss at `aece` and `hh8d` -- re-pin and real-loss confused,
    which `CLAUDE.md` says look identical in a count and opposite in consequence.

    The boundary matters as much as the pair. `CLAUDE.md` records that a blind sweep of this
    word cost 476 pairs, and *arm* is still a document's own property name, so the
    substitution reaches a FILENAME and never a schema key. `(?<![a-z])arm(?![a-z])` is what
    makes `warm` and `armature` safe, where `\\barm\\b` would not even fire after an
    underscore.
    """
    tracked = _tracked()
    assert _twin_of("tests/test_legacy_surface_names_every_arm.py", tracked) == (
        "tests/test_legacy_surface_names_every_branch.py"
    ), "the arm/branch twin is not derived"
    assert _twin_of("tests/test_emit.py", tracked) == "tests_emit/test_emit.py", (
        "the directory twin regressed"
    )
    assert _twin_of("codegen/screen.py", tracked) == "", "a path with no twin grew one"

    for safe in ("warm", "alarm", "armature", "armed"):
        assert all(pattern.sub(word, safe) == safe for pattern, word in _RENAMED_WORDS), (
            f"the substitution rewrote {safe!r}"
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
