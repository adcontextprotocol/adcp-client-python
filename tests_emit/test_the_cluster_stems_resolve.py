"""Every cluster stem the re-emission closed resolves for a consumer (thread 221, option A).

`survey/cluster-decisions-applied.json` carries the 88 clusters' word -> subject rows, and
46 of them are the STEMS -- the families whose base the re-emission closed, the rows whose
decision reads ``EMITTER_DEFECT closed by the re-emission`` (`lfir`'s three:
``AuthorizedAgents``, ``CommittedMetrics``, ``ProductRefinementRequests``).  Before the
ruling, every one of those rows sat at an ``adcp.types.domains.*`` address, which a loader
answers for out of the ``_schemas`` tree: a true row that changes nothing a consumer can
import, which was the bead's alias-side defect in one sentence -- **the words resolved
nowhere.**

**THE RULING (the owner, board thread 221): option A, compat-root rows, ADDITIVE.**  A
stem word no layer serves gains ``adcp.types.<word>`` as a second spelling of its decided
subject, which is the shape ``AuthorizedAgents`` already carried on trunk; the writer
places the row at ``_adapter.py`` with no rule of its own, because the flat root is the one
reserved compat root the confinement never refuses.

**ADDITIVE HAS A MEASURED EDGE, and 13 of the 46 words sit on it.**  ``legacy_names``
already serves 13 stem words branch-precise -- ``AuthorizedAgents10`` is
``HostedAudioFormatDeclaration`` there, and ``CommittedMetrics1`` and
``ProductRefinementRequests2..4`` likewise -- and minting flat rows over those would put a
SECOND OBJECT at one word, the shape ``adcp-client-python-u1vy``'s confinement exists to
prevent.  The join's ``stems_owed_flat`` skips them, so they keep the object a consumer
can already import.  The remaining 33 are the mint, and this file grades all three facts:

1. :func:`test_every_stem_word_resolves_at_the_flat_root` -- the ruling's own promise,
   for the 13 served by another layer as much as for the 33 minted.
2. :func:`test_a_flat_stem_row_binds_the_decided_subject` -- a minted word IS the subject
   the decision names, by identity and never by a name compare, because "an alias is a
   name and never a second type".
3. :func:`test_the_flat_mint_stays_scoped_to_the_stems` -- the mint never generalized.
   The correlation table also carries 283 non-stem words whose rows sit at loader-answered
   addresses, and minting those flat was named "a flat-surface decision of its own"; a
   decided word whose flat row carries NO import demand is owed there only by the mint, so
   every such row must be a stem's.

**THE POPULATION IS DERIVED AND NO NAME IS LISTED HERE.**  The stems are read off the
correlation table by the marker ``survey/apply_cluster_decisions.py`` writes for a
re-checked ``EMITTER_DEFECT`` -- the same pattern-over-prose discipline that file's own
``_NODE`` and ``_SPLITS`` use -- so a stem a future re-emission closes joins this gate
with nothing edited.
"""

from __future__ import annotations

import csv
import importlib
import json
import pathlib

from nodeset import claimed

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: The correlation table and the join's table, both committed beside the instruments that
#: write them.
APPLIED = ROOT / "survey" / "cluster-decisions-applied.json"
TABLE = ROOT / "survey" / "adapter-surface-9.6.1.tsv"

#: The one sentence a stem row's decision carries.  A copied list of stems would go stale
#: on its own; the prefix re-reads the decision each run.
STEM_CLOSED = "EMITTER_DEFECT closed by the re-emission"


def applied() -> dict[str, dict[str, str]]:
    """The correlation table's word -> subject rows, as committed."""
    return json.loads(APPLIED.read_text(encoding="utf-8"))


def stems() -> dict[str, dict[str, str]]:
    """The stem rows: the clusters whose base the re-emission closed."""
    rows = {
        word: entry
        for word, entry in applied().items()
        if str(entry.get("why", "")).startswith(STEM_CLOSED)
    }
    claimed("cluster stems the correlation table carries", list(rows))
    return rows


def rows() -> list[dict[str, str]]:
    lines = [ln for ln in TABLE.read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def test_every_stem_word_resolves_at_the_flat_root() -> None:
    """Clause 1: the ruling's promise -- a consumer spelling the word gets an object.

    The 13 the ``legacy_names`` layer serves resolve through that layer; the 33 the mint
    served resolve through ``_adapter``; and no stem word is left resolving nowhere, which
    was the defect.
    """
    import adcp.types

    missing = [word for word in sorted(stems()) if not hasattr(adcp.types, word)]
    assert not missing, (
        f"{len(missing)} cluster-stem words resolve nowhere on adcp.types: {missing}. "
        "The correlation table decides them, so re-join the table and let "
        "survey/adapter_surface.py's stems_owed_flat owe them at the flat root."
    )


def test_a_flat_stem_row_binds_the_decided_subject() -> None:
    """Clause 2: a minted word is the subject the decision names -- identity, not a name.

    ``getattr`` through the lazy facade and the subject imported from its declaring module
    must be ONE object, which is what "an alias is a name and never a second type" says a
    compatibility spelling may be.  A name compare would pass a row pointing at a class
    that merely spells alike.
    """
    import adcp.types
    import adcp.types._adapter as adapter

    minted = [word for word in sorted(stems()) if word in adapter.__all__]
    claimed("stem words the flat root serves", minted)
    wrong: list[str] = []
    for word in minted:
        target = applied()[word]["target"]
        module, _, leaf = target.rpartition(".")
        subject = getattr(importlib.import_module(module), leaf)
        if getattr(adcp.types, word) is not subject:
            wrong.append(word)
    assert not wrong, (
        f"{len(wrong)} flat stem words do not resolve to the subject the correlation "
        f"table decided for them: {wrong}"
    )


def test_the_flat_mint_stays_scoped_to_the_stems() -> None:
    """Clause 3: only the stems mint -- the general flat surface was ruled a separate call.

    A decided word whose flat row carries no import demand (``pairs == 0``) reached the
    flat root by the MINT alone, because a demand-driven row records the files that ask.
    Every such word must be a stem: the 283 non-stem decided words whose rows sit at
    loader-answered addresses stay unbound at the flat root until the owner takes the
    flat-surface decision the thread named "a decision of its own".
    """
    decided = applied()
    stem_words = set(stems())
    owed_flat = [
        row["name"]
        for row in rows()
        if row["module"] == "adcp.types" and row["name"] in decided and row["pairs"] == "0"
    ]
    stray = [word for word in owed_flat if word not in stem_words]
    assert not stray, (
        f"{len(stray)} decided words that are NOT cluster stems minted flat rows with no "
        f"import demand: {stray}. Option A was scoped to the stems; the general flat "
        "surface is a separate ruling."
    )
