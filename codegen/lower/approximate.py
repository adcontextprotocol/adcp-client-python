"""**The ONE place a widening is minted**, reading its rung off the cell.

``docs/plan/architecture.md`` section 2, "The handler's own obligation":
"``approximate(node, keyword)`` is to an approximation what ``Refusal``'s constructors
were to a kind: the ONE place a widening is minted, reading the rung off the cell
(section 3).  A handler never chooses a rung and never writes an attribution, for the
reason the reviews recorded for refusal kinds -- a decision made at the site that needs
it is a decision nobody can audit against the table that was supposed to hold it."

Section 3 states the four readings this function makes, and it makes no fifth:

* "the rung is ``cell(keyword, node.position).widens_to``, read by ``approximate`` and by
  nothing else";
* "a cell whose ``widens_to`` is ``None`` cannot be approximated, and a handler that asks
  for one is a ``BuildFailure`` -- the keyword states no fact, so a widening against it
  would be a declaration with nothing to declare";
* "a key with no row takes TOP, because an unrowed keyword's reach is unknown and TOP is
  the one rung that is safe without knowing it";
* the fourth reading was the ATTRIBUTION -- "``Ours`` at the cell's own address unless
  ``attribution.py`` holds an entry ... one lookup, no precedence to get wrong" -- and
  **it is gone, replaced by a typed :class:`adcp.types._base.Reason` the HANDLER passes.**

**WHY THE REASON IS THE HANDLER'S AND THE RUNG IS NOT, which looks like a contradiction of
the sentence above and is not.**  A rung is a fact about a KEYWORD: how far the annotation
falls when that keyword is dropped, which the cell already states, so a handler choosing
one could only choose the flattering answer.  A reason is a fact about the OBSTRUCTION, and
the obstruction is not a property of the keyword at all -- measured over the 1,223
declarations this tree carries, ``additionalProperties`` reaches two reasons and
``maxLength`` two, while ``minLength`` and ``maxLength`` share one.  So there is no table
for the reason to be read off: the site that could not carry the fact is the only thing
that knows WHY, and the enumeration is what keeps that from being prose.  What a handler
still may not do is INVENT one -- :func:`approximate` refuses a value off
:class:`adcp.types._base.Reason`, and the guide carries one section per member.

*The attribution's own registry (``codegen/attribution.py``) is untouched and still graded
by ``tests_emit/test_decision_set.py``: an upstream ISSUE reference keyed by site is a
different subject from why an annotation could not carry a fact, and it was only ever
reaching the artifact through the field this change deleted.*

**Why derived** (section 3 again): "a handler that chose its own rung would choose the one
that makes its own output look best, and nothing could audit it against the table that was
supposed to hold the decision.  A rung read off the table cannot say that, because the
table is where the decision that the keyword compiles was made."

**The FACT is the document's own, and section 9 is why**: "Never approximate on a keyword
the walk itself inserted.  An approximation must name something the document states, or
the document is blamed for the compiler's own rewriting" -- and the declaration then
cannot be checked, because ``harness.check_widening`` walks the declaration's own pointer
into the document, reads what the document states there, and finds nothing for the
keyword.  So ``fact`` is a parameter and the caller passes what the DOCUMENT states, never
a value the walk derived; :func:`approximate` cannot check that for the caller, which is
what that check is pointed at from the other side: a declaration naming a keyword the
document does not state at its pointer has no fact to put to a draw.

**Step 10 WAS the first caller and the handlers call :func:`declare` today.**  The step
before it had no production call site at all -- "the approximation, end to end, with no
cell widened" -- which is why ``tests/test_approximation.py`` exercises every arm here
directly, and that grading is worth keeping whatever the handlers do.  Section 14 step 10
widened the cells; the READING of how much this function now mints is ``./check``'s third
line, and ``tests/test_the_declared_backlog.py`` is the set equality against the tree.
:func:`declare` is :func:`approximate` plus the ACCUMULATION section 2 describes:
"a refusal is absorbing, an approximation is additive", and on this tree the accumulator
is :attr:`codegen.compiler.Module.approximations`.  Minting stays in one function and the
append stays in one function beside it, so no handler spells either.
"""

from __future__ import annotations

from adcp.types._base import Reason, SchemaRef
from codegen import ir, keywords
from codegen.compiler import Module, schema_ref
from codegen.keywords import Position, Rung
from codegen.refusal import BuildFailure


def rung_for(keyword: str, position: Position) -> Rung:
    """Which rung dropping ``keyword`` at ``position`` takes.  The cell's answer.

    A key with NO ROW takes :attr:`Rung.TOP`, which is the semantics document's section 7:
    "``Any`` and not a narrower rung, because an unrowed keyword's reach is unknown:
    draft-07 ignores it, so the document may be narrower than ``Any`` and can never be
    wider, and ``Any`` is the one rung that is safe without knowing what the keyword does."

    A cell whose ``widens_to`` is ``None`` raises, and the exception is a
    :class:`codegen.refusal.BuildFailure` rather than a refusal because it is a defect in
    the COMPILER: the cell says the keyword states no fact about an instance, so a handler
    asking to widen against it has asked for a declaration with nothing to declare -- an
    obligation ``harness.check_widening`` could never discharge, because there is no fact
    at that pointer for it to draw against.
    """
    answer = keywords.cell(keyword, position)
    if answer is None:
        return Rung.TOP
    if answer.widens_to is None:
        raise BuildFailure(
            f"{keyword!r} at {position} compiles to {answer.effect} and states no fact "
            "about an instance, so its cell carries no rung and there is nothing for a "
            "widening to drop (architecture section 3).  A handler that cannot render "
            "this keyword has nothing to declare: either the cell is wrong, or the "
            "handler is widening against the wrong keyword"
        )
    return answer.widens_to


def approximate(
    ref: SchemaRef,
    keyword: str,
    position: Position,
    fact: object,
    reason: Reason,
    *,
    kind: str = ir.WIDENED,
) -> ir.Approximation:
    """The declaration for one fact an annotation does not carry.

    ``ref`` is the node's own address, built by ``compiler.schema_ref`` -- the one
    function that spells a pointer the way ``__adcp_schema__`` spells it.  **One spelling
    and one producer**, which is what lets the verifier pair a declaration with a class by
    comparing a pointer to a pointer: a class carries ``SchemaRef(document, "#/properties/x")``
    and a declaration inside it carries a pointer under that prefix, so containment is a
    prefix test on one spelling rather than a reconciliation of two.

    ``fact`` is what the DOCUMENT states for ``keyword`` at that pointer, in the document's
    own spelling (section 2, and section 9's "never approximate on a keyword the walk
    itself inserted").

    ``kind`` defaults to ``WIDENED`` because that is every row's answer but one: section 2
    gives ``UNDERDETERMINED`` one instance, "a union whose branches section 4's dispatch
    cannot separate", and section 6 of the architecture document has the union handler
    declare it at the union's own pointer.  A default and not a required argument, because
    the one caller that needs the other value is naming a specific row and every other
    caller would be restating the common case.

    **AND THAT INSTANCE IS THE ``anyOf`` HALF OF IT ONLY** (corrected 2026-11-16).  The
    union handler passed ``UNDERDETERMINED`` for both combinators and so overrode this
    default at 16 ``oneOf`` sites where the default was RIGHT: ``oneOf`` is "exactly one
    branch matches", an inseparable union is one where some instance matches two, and the
    emitted ``A | B`` admits that instance where the document refuses it -- a widening, and
    one a draw can see.  ``anyOf`` is "at least one", which ``A | B`` admits exactly, and
    there the only fact dropped is WHICH branch an overlapping payload becomes.
    ``lower/union.py`` carries the derivation; this default is now what a ``oneOf`` gets by
    not being overridden.
    """
    if kind not in ir.KINDS:
        raise BuildFailure(
            f"{kind!r} is not one of the kinds of approximation, {ir.KINDS}: "
            "a kind nothing in section 8 grades would be a figure with no reader"
        )
    if reason not in Reason.__members__.values():
        raise BuildFailure(
            f"{reason!r} is not one of the reasons an approximation can have, "
            f"{[r.value for r in Reason]}: a reason off the enumeration is the free-text "
            "note the enumeration replaced, and the guide has no section naming it"
        )
    return ir.Approximation(
        document=ref.document,
        pointer=ref.pointer,
        keyword=keyword,
        kind=kind,
        rung=rung_for(keyword, position).value,
        fact=fact,
        reason=reason.value,
    )


def declare(
    mod: Module,
    pointer: str,
    keyword: str,
    position: Position,
    fact: object,
    reason: Reason,
    *,
    kind: str = ir.WIDENED,
) -> None:
    """Mint the declaration for ``keyword`` at ``pointer`` and ACCUMULATE it on ``mod``.

    The one call a handler makes, so that the two halves of section 2's rule stay in one
    place each: :func:`approximate` is "the ONE place a widening is minted" and this is
    the one place one is accumulated.  A handler that appended to
    :attr:`codegen.compiler.Module.approximations` itself would be a second accumulator,
    and the document order section 6 depends on -- "the parser built each node's children
    in document order, and concatenation preserves it" -- would then be a property of
    every handler rather than of the walk.

    ``pointer`` is the NODE's own pointer, spelled through
    :func:`codegen.compiler.schema_ref` exactly as ``__adcp_schema__`` spells it, which is
    what lets ``render.declared_at`` pair a declaration with a class by a prefix test on
    one spelling.

    Returns nothing: an approximation is LOCAL and additive (section 2), so there is no
    value for a caller to propagate and a handler goes on to answer for its node.
    """
    mod.approximations.append(
        approximate(
            schema_ref(mod.document, pointer), keyword, position, fact, reason, kind=kind
        )
    )
