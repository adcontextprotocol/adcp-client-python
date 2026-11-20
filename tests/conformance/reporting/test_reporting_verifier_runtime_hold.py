"""One installed contract derives its verification runtime once, counted.

`ReportingRevisionVerifier` is `@dataclass(frozen=True, slots=True)` and `_runtime()`
derives everything from its five fields. It was called from `__post_init__` and again from
every public entry point, with nothing held between them.

**MEASURED, 2026-11-20** (`adcp-client-python-ilzs`) over
`test_reporting_materializer_verification.py`: **502 `_runtime` calls over 83 verifier
instances, 6.0 per instance, and 0 of the 83 ever moved their three byte fields between
calls.** Each call re-parsed three byte fields, re-ran the golden-vector preamble and built
a `Draft202012Validator`, so the file built **502 validators for one distinct schema** and
spent 1.09 s of 19.62 s inside the method. That is the only provably loop-invariant input
in the module, and these are its work counts:

==========================================  ========  =======
clause                                      before    after
==========================================  ========  =======
validators built for one repeated contract  1 each    **1 total**
`_runtime` derivations per contract value    1 each    **1 total**
==========================================  ========  =======

A duration is not asserted anywhere here. The count is the claim.
"""

from __future__ import annotations

import pytest

import adcp.reporting.materializer.verification as verification
from adcp.reporting.materializer import ReportingVerificationLimits, reference_verifier


@pytest.fixture()
def built(monkeypatch):
    """Count `Draft202012Validator` constructions, which is what a derivation costs."""
    built: list[object] = []
    real = verification.Draft202012Validator

    def counting(schema, *args, **kwargs):
        built.append(schema)
        return real(schema, *args, **kwargs)

    #: `verification.py` calls `Draft202012Validator.check_schema` as a CLASS attribute, so
    #: a bare function in its place reddens the module. Forward it.
    counting.check_schema = real.check_schema
    monkeypatch.setattr(verification, "Draft202012Validator", counting)
    return built


@pytest.fixture(autouse=True)
def _empty_hold(monkeypatch):
    """Each test starts from an empty hold, so one test's entry is never another's answer."""
    monkeypatch.setattr(verification, "_HELD_RUNTIMES", {})


def test_one_contract_builds_one_validator_however_often_it_is_asked(built) -> None:
    """The work count, and the clause that reddens if the hold is removed.

    Twenty derivations of one contract value build one validator. Without the hold each
    `_runtime()` call builds its own, so this count becomes 21 -- one for the construction
    and one per call.
    """
    verifier = reference_verifier()
    before = len(built)
    for _ in range(20):
        verifier._runtime()
    assert len(built) - before == 0, (
        f"{len(built) - before} validators built for 20 derivations of one contract. "
        "The runtime is a function of five frozen fields; deriving it again builds a "
        "validator for a schema that cannot have changed."
    )
    assert len(built) <= 1, f"the construction itself built {len(built)} validators"


def test_the_same_runtime_object_answers_every_call() -> None:
    """Identity, not just a count: the hold returns the derivation, not a copy of it."""
    verifier = reference_verifier()
    first = verifier._runtime()
    assert verifier._runtime() is first
    #: And the held runtime still answers: no rows in, no rows out, and the contract's own
    #: control totals at zero rather than an empty tuple.
    rows, totals = verifier.canonicalize([])
    assert rows == ()
    assert [record.name for record in totals] == ["impressions", "spend"]


def test_two_verifiers_with_equal_contracts_share_one_derivation(built) -> None:
    """The key is the VALUE, so two equal contracts are one entry.

    This is also why the key is not `id(self)`: two instances at two addresses carry one
    contract, and one address can be reused by a later object once the first dies.
    """
    one = reference_verifier()
    two = reference_verifier()
    assert one is not two
    assert one._held() == two._held()
    assert one._runtime() is two._runtime()
    assert len(built) <= 1, f"{len(built)} validators built for two equal contracts"


def test_a_different_contract_derives_its_own_runtime(built) -> None:
    """And the hold does not over-reach: a contract that differs gets its own entry."""
    one = reference_verifier()
    #: The limits are a field `_runtime` reads, so a verifier that differs only in them is
    #: a different contract value and owes its own derivation.
    two = verification.ReportingRevisionVerifier(
        one.key,
        one.definition_bytes,
        one.schema_bytes,
        one.canonicalization_bytes,
        ReportingVerificationLimits(max_rows=50_000),
    )
    assert one._held() != two._held()
    assert one._runtime() is not two._runtime()
    assert len(built) == 2, f"{len(built)} validators for two distinct contracts, not 2"


def test_the_hold_key_is_every_field_so_there_is_no_hidden_input() -> None:
    """A derivation keyed on part of its input would serve a wrong answer to the rest.

    `_runtime` reads the key, the three byte blobs and the limits, and the class declares
    exactly those five fields. So the key being the whole field set is what makes the hold
    sound, and a sixth field arriving must join it.
    """
    import dataclasses

    verifier = reference_verifier()
    declared = tuple(f.name for f in dataclasses.fields(verifier))
    assert declared == (
        "key",
        "definition_bytes",
        "schema_bytes",
        "canonicalization_bytes",
        "limits",
    ), (
        f"the verifier's fields are {declared}; `_held` covers five of them, so a new "
        "field must be added to it or the hold acquires a hidden input"
    )
    assert len(verifier._held()) == len(declared)
    assert verifier._held() == tuple(getattr(verifier, name) for name in declared)


def test_a_refused_contract_is_never_held_and_raises_every_time() -> None:
    """The hold is written after the last check, so a refusal is not cached as success."""
    from adcp.reporting.materializer.contracts import ReportingWriterError

    good = reference_verifier()
    refused = (good.key, good.definition_bytes, good.schema_bytes, b'{"not":"the contract"}')
    for _ in range(2):
        with pytest.raises(ReportingWriterError, match="UNSUPPORTED_VERIFICATION"):
            verification.ReportingRevisionVerifier(*refused)
    #: The good contract IS held -- `reference_verifier` constructed one above -- so the
    #: claim is about the refused key and never about the hold being empty.
    assert [key for key in verification._HELD_RUNTIMES if key[3] == refused[3]] == [], (
        "a refused contract reached the hold, so the next construction carrying it would "
        "be served a runtime instead of the refusal"
    )
    assert len(verification._HELD_RUNTIMES) == 1
