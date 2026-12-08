"""A generator that writes a file nobody can parse does not return success.

**MEASURED on 2026-12-02, twice in one session.** ``codegen/__main__.py`` wrote
``src/adcp/types/__init__.py`` from a routing table that routed nothing::

    facade: src/adcp/types/__init__.py advertises 4921 words as a literal __all__
    facade: 0 words routed to 0 owning modules, 0 naming a module of ours, 0 spelled
            otherwise there

and the file it wrote was not Python::

    File "src/adcp/types/__init__.py", line 5161
        _RENAMED_COUNTERPARTS = {
        ^^^^^^^^^^^^^^^^^^^^^
    IndentationError: expected an indented block after 'if' statement on line 5152

Line 5152 is ``if TYPE_CHECKING:`` and line 5153 is where
``codegen.facade.literal_stub_imports`` writes one import per routed word. With nothing
routed the block has no body, so the compound statement is empty and the module does not
parse. **After that ``adcp.types`` cannot be imported at all**, which is what made it
expensive: every downstream step failed as something ELSE -- a stale-alias ``ImportError``
first, then a missing ``_searched``, then the unparseable module -- and it cost three
diagnostic cycles before anyone read line 5152.

**AND THE ROUTING WAS EMPTY FOR A REASON NOTHING RAISED ON.** ``facade.owners`` skips every
candidate whose consult raises ``ImportError``, deliberately -- *"a consult that raises is
one word's refusal and not the run's"* -- so an alias layer left stale against a freshly
emitted tree (``_adapter.py``, ``legacy_names.py``) refuses not one candidate but all of
them, and the table comes back empty with no exception anywhere.

**WHY THIS IS GRADED ON THE ARTIFACT AND NOT ON A COUNT.** A clause asserting "the routing
holds N rows" is a sum, and CLAUDE.md's standing lesson is that a sum cannot see one bad
word -- an ``__all__`` held at 8,203 ``BOUND`` shipped a public surface with a word that
raised. So the question asked here is the only one that matters about generated text: does
Python parse what the renderer produced. Each degenerate table below is rendered and the
OUTPUT is parsed, so a construct nobody thought of is caught by the same clause as the one
that was measured.
"""

from __future__ import annotations

import ast

import pytest

from codegen import facade

#: A routing table that routes nothing, which is the shape measured above. Every field is
#: empty, so there is no word to write into ``_OWNED``, none into the
#: ``if TYPE_CHECKING:`` block, and none for ``_SPELLED`` or ``_NAMES_A_MODULE``.
EMPTY = facade.Table(
    owned={},
    spelled={},
    names_a_module={},
    refused={},
    publisher_routed=frozenset(),
)

#: **THE SECOND PATH TO THE SAME IndentationError, and the one the routing gate cannot
#: see.** A word routed by a PUBLISHER is reached by ``_PUBLISHER_ROUTED`` and has no
#: ``_OWNED`` row and no import, so this table routes something -- the refusal below does
#: not fire -- and the ``if TYPE_CHECKING:`` block is still empty. It is why the repair is
#: two things and not one: the renderer must have a valid empty body of its own.
PUBLISHER_ONLY = facade.Table(
    owned={},
    spelled={},
    names_a_module={},
    refused={},
    publisher_routed=frozenset({"registry", "error_narrowing"}),
)

#: A routing that routes one word the ordinary way: the smallest table that exercises an
#: ``_OWNED`` row, a ``_SPELLED`` row and an import line together.
ONE_WORD = facade.Table(
    owned={"adcp.types._schemas.core.product": ("Product", "ProductRef")},
    spelled={"ProductRef": "ProductReference"},
    names_a_module={"accept_proposal_request": "adcp.types._schemas.media_buy.accept_proposal"},
    refused={"Nothing": "a str that no module of adcp.types binds under a name of its own"},
    publisher_routed=frozenset({"registry"}),
)

#: Every table a caller could hand :func:`codegen.facade.module`, degenerate first. The
#: contract graded over all of them is ONE sentence: the call either REFUSES or returns text
#: ``ast.parse`` accepts. Never a third outcome, which is what the measured run did.
TABLES = {
    "routes nothing at all": EMPTY,
    "a publisher route and no import": PUBLISHER_ONLY,
    "one owned word": ONE_WORD,
    "an owned word and no module word": facade.Table(
        owned={"adcp.types._schemas.core.product": ("Product",)},
        spelled={},
        names_a_module={},
        refused={},
        publisher_routed=frozenset(),
    ),
    "a module word and nothing owned": facade.Table(
        owned={},
        spelled={},
        names_a_module={"product": "adcp.types._schemas.core.product"},
        refused={},
        publisher_routed=frozenset(),
    ),
}

#: What :func:`codegen.facade.published` would have handed the measured run, in miniature.
WORDS = ("Product", "ProductRef", "accept_proposal_request", "registry")


def test_an_empty_routing_is_refused_before_anything_is_rendered() -> None:
    """The measured shape -- words advertised, nothing routed -- raises instead of returning.

    This is the clause that fails on the code that wrote the broken file: that code returned
    a string, ``codegen/__main__.py`` wrote it, and the run printed two ``facade:`` lines and
    exited 0.
    """
    with pytest.raises(ValueError) as raised:
        facade.module(WORDS, EMPTY)
    said = str(raised.value)
    assert "routes NOTHING" in said
    # The count is in the message because it is what an operator sees first in the two
    # ``facade:`` lines, and the asymmetry (many advertised, none routed) is the symptom.
    assert str(len(WORDS)) in said


def test_the_refusal_names_the_cause_and_the_order_that_repairs_it() -> None:
    """A refusal that does not say what to do leaves the three diagnostic cycles in place.

    The cause is an ordering one: ``owners`` consults the alias layer, a stale layer raises
    ``ImportError`` for every candidate, and the table comes back empty. So the message owes
    the layer by FILENAME and the documented order by step, including the circularity that a
    ``--package`` run performs this step before the alias layer it reads is rebuilt.
    """
    with pytest.raises(ValueError) as raised:
        facade.module(WORDS, EMPTY)
    said = str(raised.value)
    for named in ("_adapter.py", "legacy_names.py", "ImportError"):
        assert named in said, f"the refusal does not name {named}"
    for step in ("adapter_surface.py --write", "emit_legacy_names", "regenerate_facade.py"):
        assert step in said, f"the refusal does not name the {step} step"
    assert "--package" in said and "before" in said.lower(), "the circularity is not named"


@pytest.mark.parametrize("described", sorted(TABLES))
def test_whatever_the_renderer_produces_is_parseable_python(described: str) -> None:
    """Every table either refuses or renders text ``ast.parse`` accepts. No third outcome.

    **GRADED ON THE ARTIFACT**, which is the whole point of the clause: the measured defect
    was not a wrong count, it was 5,000 correct lines and one empty suite body. Parsing the
    rendered text is the only question that sees that, and it sees a construct nobody
    thought of as well as the one that was measured.
    """
    try:
        text = facade.module(WORDS, TABLES[described])
    except ValueError:
        return  # a refusal is the other admissible answer, graded by the clauses above
    try:
        ast.parse(text)
    except SyntaxError as broken:
        line = text.splitlines()[broken.lineno - 1] if broken.lineno else ""
        pytest.fail(
            f"the facade rendered from {described!r} does not parse: "
            f"{type(broken).__name__} at line {broken.lineno}, {broken.msg} -- {line.strip()!r}"
        )


def test_the_type_checking_block_always_has_a_body() -> None:
    """The construct that broke, asked of the rendered text directly.

    ``ast.parse`` above would catch it, and this clause is what says WHICH construct when it
    does: the line after ``if TYPE_CHECKING:`` has to be an indented statement, and a blank
    line or a comment is not one.
    """
    text = facade.module(WORDS, PUBLISHER_ONLY)
    lines = text.splitlines()
    opened = [n for n, line in enumerate(lines) if line.rstrip() == "if TYPE_CHECKING:"]
    assert len(opened) == 1, f"the template opens `if TYPE_CHECKING:` {len(opened)} times"
    body = lines[opened[0] + 1]
    assert body.startswith(" "), f"`if TYPE_CHECKING:` is followed by {body!r}, not a body"
    assert body.strip() and not body.lstrip().startswith("#"), (
        f"`if TYPE_CHECKING:` is followed by {body!r}, which is not a statement -- a comment "
        "leaves the compound statement as empty as a blank line does"
    )


def test_the_empty_stub_block_is_a_suite_on_its_own() -> None:
    """:func:`codegen.facade.literal_stub_imports` answers a BODY for an empty table.

    Asked of the renderer rather than of the whole file so the repair is located: the three
    other rendered literals stand where a module-level assignment goes and an empty one of
    those still parses, and this is the only one that is a suite.
    """
    block = facade.literal_stub_imports(EMPTY)
    assert block.strip(), "the empty answer is still empty"
    ast.parse("if True:\n" + block)  # raises IndentationError on an empty or dedented answer


def test_an_unparseable_rendering_is_refused_and_says_which_line() -> None:
    """The second gate, asked of text the first gate cannot reach.

    A template whose sentinel sits under a compound statement is the shape that broke; this
    stands in for the NEXT one by rendering through a template that opens a suite the
    renderer leaves empty. The gate owes a line number and the offending line, because the
    measured cost was three cycles spent not knowing which line to read.
    """
    text = facade.TEMPLATE.replace(
        facade.COUNTERPARTS_SENTINEL, "if TYPE_CHECKING:\n" + facade.COUNTERPARTS_SENTINEL
    )
    with pytest.raises(ValueError) as raised:
        facade._refuse_an_unparseable_facade(
            text.replace(facade.SENTINEL, "__all__: list[str] = []")
            .replace(facade.WHERE_SENTINEL, "_OWNED: dict[str, tuple[str, ...]] = {}")
            .replace(facade.STUB_SENTINEL, "    pass")
            .replace(facade.COUNTERPARTS_SENTINEL, "_RENAMED_COUNTERPARTS = {}")
        )
    said = str(raised.value)
    assert "does not parse" in said
    assert "IndentationError" in said
    assert "_RENAMED_COUNTERPARTS" in said, "the refusal does not quote the offending line"


def test_the_committed_facade_parses() -> None:
    """The artifact in the repository, read from disk.

    The gates above are about what a future run writes. This is the one line that says the
    file a consumer imports today is not the broken one, and it is cheap enough to keep.
    """
    import pathlib

    committed = (
        pathlib.Path(facade.__file__).resolve().parents[1]
        / "src"
        / "adcp"
        / "types"
        / facade.MODULE
    )
    ast.parse(committed.read_text())
