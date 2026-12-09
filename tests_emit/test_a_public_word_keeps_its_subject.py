"""A PUBLISHED WORD MAY BE RESPELLED. IT MAY NOT COME TO DENOTE A DIFFERENT NODE.

**THE DEFECT THIS GRADES IS THE ONE `CLAUDE.md` CALLS THE WORST AVAILABLE OUTCOME, AND
NOTHING IN THE REPOSITORY COULD SEE IT.** Measured 2026-12-09 over `claude/integrate-33`:

    a177b7bcc (pre-merge)   adcp.AgentDeployment  IS  DeploymentAgent
    7aaeb36a2 (HEAD)        adcp.AgentDeployment  IS  DeploymentPlatform

`core/deployment.json` is byte-identical between the two bundles, both branches are emitted
at both commits, and upstream's own `aliases.py:1201` reads `AgentDeployment = Deployment2`
in BOTH releases -- where `Deployment2` is the arm pinning `type: 'agent'` and requiring
`agent_url`. Only the compatibility row moved. *"A public word that changes meaning while
staying importable is the worst available outcome"*: nothing raised, every consumer kept
importing, and each one silently received the other branch of the union.

**AND EVERY GATE THERE WAS PASSED.** `adcp.__all__` read 769 names and 0 raise on both
sides and `adcp.types.__all__` 4,979 and 5 on both sides, because a word that resolves to
the wrong class still resolves. `tests/test_two_words_two_subjects.py` is the nearest
existing clause and **would not have caught it even unblocked**: its own screen is *"a
sibling is a PROPERTY, never a union branch"* -- added because six of its seven findings
were `oneOf` branch positions -- and `DeploymentAgent` beside `DeploymentPlatform` is
exactly a `oneOf` sibling. The screen that made that gate quiet is the screen that blinds
it to this.

## So the subject is the NODE, and the clauses ask the node

Every emitted class carries `__adcp_schema__`: the document and the JSON pointer the
compiler built it from. That pair is what a word MEANS, and it is invariant under every
rename `CLAUDE.md`'s mapping section permits -- so a word whose `(document, pointer)` moved
has changed meaning, and a word whose class NAME moved while its pointer held is a rename
and no consumer's problem. `survey/adapter_surface.py --public-subjects` is the reading and
`test-results/public-subjects/subjects.json` is its artefact; `--subjects-was` turns it into
a diff, which is how the 28 moves this lane repaired were counted.

## And the general claim is INJECTIVITY, not a list of words

`document+ordinal`'s own gate asserts a bijection -- `len(family) == len(branches) + 1`,
"one root plus its arms", one of theirs per one of ours -- and then scored every arm
independently, so nothing stopped two of their arms taking one branch of ours while a branch
of ours took none. **Measured over the 2026-12-08 primary join: 7 of 86 families bound
non-injectively, 113 rows.** `AgentDeployment` was one; `RequestProposalsResponse` bound all
FOUR arms to `...Submitted`. Clause 2 is that claim, read off the committed tables, and it
needs no join and no dump to run.
"""

from __future__ import annotations

import ast
import collections
import csv
import importlib
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: ``survey/`` on the path, which is the idiom every other clause over this instrument uses
#: (``tests_emit/test_the_join_three_way_split.py:41``): the module is a SIBLING imported by
#: a bare name, so a function-scope import resolves at runtime and not for mypy.
sys.path.insert(0, str(ROOT / "survey"))

import adapter_surface  # noqa: E402

#: The two committed collections, which are the two tables clause 2 reads.
TABLES = (
    ROOT / "survey" / "adapter-surface-9.6.1.tsv",
    ROOT / "survey" / "adapter-surface-10.2.1.tsv",
)

#: `survey/adapter_surface.main`'s bound verdicts. `BOUND-WITHOUT-A-KEY` is a NON-result --
#: no key reaches the word and the layer binds it on its own output -- so it is excluded from
#: clause 2 rather than graded by it: a circular binding is a different row's finding and
#: counting it here would report that row twice.
BOUND = "BOUND"

#: Every key that reaches :meth:`Join.ordinal`, including the prefixed spellings `how` carries
#: (`repin(document+ordinal)`, `upstream-source -> document+ordinal`). Clause 2 is about the
#: key and not about one invocation of it.
ORDINAL_KEY = re.compile(r"(^|[>(]\s?)document\+ordinal\)?$")

#: **THE WORDS THE REPAIR IS ABOUT, EACH PINNED BY THE DOCUMENT AND BY UPSTREAM'S OWN
#: STATEMENT** -- never by a table, which is the artefact the join generates and therefore the
#: circular verdict `CLAUDE.md` forbids as evidence. `core/deployment.json` states
#: `const: 'platform'` + required `platform` at `#/oneOf/0` and `const: 'agent'` + required
#: `agent_url` at `#/oneOf/1`; upstream binds `PlatformDeployment = Deployment1` and
#: `AgentDeployment = Deployment2` at `4ed0bce87:src/adcp/types/aliases.py:1172,1201` and
#: again at `5c78857d8^2:...:1290,1319`.
DENOTED = {
    "PlatformDeployment": ("core/deployment.json", "#/oneOf/0", "platform"),
    "AgentDeployment": ("core/deployment.json", "#/oneOf/1", "agent"),
    "Deployment1": ("core/deployment.json", "#/oneOf/0", "platform"),
    "Deployment2": ("core/deployment.json", "#/oneOf/1", "agent"),
}


def _rows(table: pathlib.Path) -> list[dict[str, str]]:
    lines = [line for line in table.read_text().splitlines() if not line.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def test_every_published_word_resolves() -> None:
    """Clause 0: the gate that already existed, kept because it is the cheap half.

    `CLAUDE.md`: *"the gate is 'does any live `__all__` name a word that RAISES'"*. Five of
    `adcp.types.__all__` do and they are a named subject (`trust/v1`), so this is a RATCHET
    on the count and a named set, not a demand for zero -- a sixth is a regression whatever
    the total.
    """
    known = {
        "AccountCapabilities",
        "AgentOnboarding",
        "GrantAbsentDetails",
        "TrustAgent",
        "TrustGrant",
    }
    raising: dict[str, list[str]] = {}
    for where in ("adcp", "adcp.types"):
        module = importlib.import_module(where)
        raising[where] = [w for w in module.__all__ if not hasattr(module, w)]
    assert raising["adcp"] == [], (
        f"adcp.__all__ advertises {len(raising['adcp'])} words that raise: "
        f"{sorted(raising['adcp'])[:8]}"
    )
    unexpected = sorted(set(raising["adcp.types"]) - known)
    assert not unexpected, (
        f"adcp.types.__all__ advertises {len(unexpected)} words that raise beyond the known "
        f"trust/v1 five: {unexpected[:8]}.  Run docs/adapter-surface-pipeline.md's phases "
        "3 and 4, then scripts/regenerate_facade.py"
    )


@pytest.mark.parametrize("table", TABLES, ids=lambda p: p.name)
def test_the_ordinal_key_binds_a_family_as_an_injection(table: pathlib.Path) -> None:
    """Clause 1: no two arms of one family may reach one class of ours.

    The key's own first gate is that their numbered family is OUR branch count plus the
    root, so the map arm -> branch is a bijection by the key's own premise and a collision is
    a self-contradiction rather than a judgement call. Read off the committed table, so this
    runs on a clean checkout with no dump, no bundle and no join.
    """
    families: dict[tuple[str, str], dict[str, str]] = collections.defaultdict(dict)
    for row in _rows(table):
        if row["verdict"] != BOUND or not ORDINAL_KEY.search(row["how"]):
            continue
        numbered = re.fullmatch(r"(.*?)(\d+)", row["word"] or "")
        if numbered:
            families[(row["document"], numbered.group(1))][row["word"]] = row["target"]
    collided = []
    for (document, stem), arms in sorted(families.items()):
        taken = collections.Counter(arms.values())
        for target, count in taken.items():
            if count > 1:
                words = sorted(w for w, t in arms.items() if t == target)
                collided.append(
                    f"{document}: {', '.join(words)} all denote "
                    f"{[t.rpartition('.')[2] for t in ast.literal_eval(target)]}"
                )
    assert not collided, (
        f"{table.name}: document+ordinal bound {len(collided)} branch(es) to several arms of "
        f"one family, over {len(families)} families -- the key's own gate says the family is "
        "one root plus its arms, so two words of theirs cannot denote one branch of ours:\n  "
        + "\n  ".join(collided)
    )


@pytest.mark.parametrize("word", sorted(DENOTED), ids=sorted(DENOTED))
def test_a_deployment_word_denotes_the_arm_the_document_states(word: str) -> None:
    """Clause 2: the four deployment words, graded against the DOCUMENT.

    The pointer AND the discriminator the node pins, because the pointer alone would pass on
    a tree that re-ordered the arms: what a consumer of `AgentDeployment` gets must be the
    class whose `type` is `agent`.
    """
    types = importlib.import_module("adcp.types")
    assert hasattr(types, word), f"adcp.types no longer binds {word}"
    held = getattr(types, word)
    document, pointer, discriminator = DENOTED[word]
    ref = getattr(held, "__adcp_schema__", None)
    assert ref is not None, f"adcp.types.{word} is {held!r}, which states no schema node"
    assert (ref.document, ref.pointer) == (document, pointer), (
        f"adcp.types.{word} denotes {ref.document}{ref.pointer} and the document states its "
        f"subject at {document}{pointer}.  Upstream binds this word to the arm pinning "
        f"type={discriminator!r}; a word that keeps importing while denoting the other arm of "
        "its union is the silent break this file exists for"
    )
    pinned = held.model_fields["type"].annotation
    assert discriminator in str(pinned), (
        f"adcp.types.{word} sits at {pointer} and pins type={pinned}, not {discriminator!r}"
    )


def test_the_subject_reading_has_an_artefact() -> None:
    """Clause 3: the instrument runs and writes where `CLAUDE.md` says artefacts go.

    *"A figure with no artifact is not a measurement."* The 28 subject moves this lane
    reports were read out of `test-results/public-subjects/subjects.json`, and a reading with
    no artefact cannot be checked by the next run -- which is the whole reason this is an
    instrument with an entry point rather than a figure in a commit message.
    """
    out = ROOT / "test-results" / "public-subjects" / "gate"
    report = adapter_surface.public_subjects(out)
    assert (out / "subjects.json").exists()
    held = json.loads((out / "subjects.json").read_text())
    assert held["words"] == report["words"] > 0
    assert held["by_kind"]["subject"] > 0, "no published word carries a schema node at all"
    moved = {
        key: value
        for key, value in held["subjects"].items()
        if value["kind"] == "subject" and key.endswith(("AgentDeployment", "Deployment2"))
    }
    assert moved, "the artefact records no deployment word, so clause 2 grades nothing here"
    for key, value in sorted(moved.items()):
        assert value["pointer"] == "#/oneOf/1", f"{key} denotes {value['pointer']}"
