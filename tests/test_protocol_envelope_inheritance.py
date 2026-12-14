"""Every response branch carries the root ``allOf`` protocol envelope (#1136).

Each AdCP response schema composes ``core/protocol-envelope.json`` at its root
via ``allOf``, so ``status``, ``task_id``, ``message``, ``context_id``,
``replayed``, ``timestamp``, ``push_notification_config``,
``governance_context``, ``context``, ``payload`` and ``adcp_error`` are part of
every response's contract — on the success branch, the error branch and the
submitted branch alike. The code generator used to attach
:class:`ProtocolEnvelope` only to the ``status: submitted`` branch, leaving
those fields untyped on the rest: a
seller that set one wrote a pydantic extra and a buyer that read one got an
``AttributeError``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from adcp._version import _read_packaged_version
from adcp.types import ProtocolEnvelope
from adcp.types import aliases as aliases_module
from adcp.validation.version import resolve_bundle_key

_ENVELOPE_FIELDS = frozenset(ProtocolEnvelope.model_fields)


def _schema_dir() -> Path:
    return Path("schemas") / "cache" / resolve_bundle_key(_read_packaged_version())


def _public_response_classes() -> list[tuple[str, type[BaseModel]]]:
    """Public ``*SuccessResponse`` / ``*ErrorResponse`` aliases that are classes.

    Non-discriminated ``oneOf`` responses also expose bare union aliases, which
    are ``types.UnionType`` rather than classes; those are out of scope here.
    """
    found: list[tuple[str, type[BaseModel]]] = []
    for name in sorted(dir(aliases_module)):
        if name.startswith("_") or not name.endswith(("SuccessResponse", "ErrorResponse")):
            continue
        obj = getattr(aliases_module, name)
        if isinstance(obj, type) and issubclass(obj, BaseModel):
            found.append((name, obj))
    return found


def test_public_response_aliases_inherit_protocol_envelope() -> None:
    """The alias surface adopters import must carry the envelope."""
    classes = _public_response_classes()
    assert len(classes) > 20, "expected the full public response-alias surface"

    missing = [name for name, obj in classes if not issubclass(obj, ProtocolEnvelope)]
    assert missing == [], "response aliases missing the ProtocolEnvelope base: " + ", ".join(
        missing
    )


def test_public_response_aliases_declare_every_envelope_field() -> None:
    """Envelope fields are declared fields, never ``extra`` bags."""
    for name, obj in _public_response_classes():
        assert _ENVELOPE_FIELDS <= set(obj.model_fields), name


@pytest.mark.parametrize(
    "relative",
    [
        "account/get_account_financials_response.py",
        "account/sync_accounts_response.py",
        "brand/acquire_rights_response.py",
        "brand/get_brand_identity_response.py",
        "brand/get_rights_response.py",
        "brand/update_rights_response.py",
        "content_standards/calibrate_content_response.py",
        "content_standards/get_content_standards_response.py",
        "content_standards/get_media_buy_artifacts_response.py",
        "content_standards/validate_content_delivery_response.py",
        "creative/get_creative_features_response.py",
        "creative/preview_creative_response.py",
        "creative/sync_creatives_response.py",
        "media_buy/build_creative_response.py",
        "media_buy/create_media_buy_response.py",
        "media_buy/log_event_response.py",
        "media_buy/provide_performance_feedback_response.py",
        "media_buy/sync_audiences_response.py",
        "media_buy/sync_catalogs_response.py",
        "media_buy/sync_event_sources_response.py",
        "media_buy/update_media_buy_response.py",
        "signals/activate_signal_response.py",
    ],
)
def test_generated_branches_match_their_root_schema_composition(relative: str) -> None:
    """Every emitted branch mirrors whether its ROOT schema composes the envelope.

    The branches are read off the union BASE's own ``_branch_models``, not off a
    ``<Base><n>`` name pattern. Section 4 emits no positional name, so the old
    regex matched nothing and the count assertion below compared 0 against the
    schema's ``oneOf`` length -- which is the one way this test could fail
    without saying anything about an envelope.
    """
    import importlib

    module_name = "adcp.types.domains." + relative.removesuffix(".py").replace("/", ".")
    module = importlib.import_module(module_name)

    schema_path = _schema_dir() / Path(relative).with_suffix(".json").as_posix().replace("_", "-")
    schema = json.loads(schema_path.read_text())
    root_refs = [part.get("$ref", "") for part in schema.get("allOf", []) if isinstance(part, dict)]
    root_composes_envelope = any(ref.endswith("core/protocol-envelope.json") for ref in root_refs)
    assert root_composes_envelope, f"{relative}: fixture assumes a root protocol envelope"

    # **THE ROOT IS THE CLASS STAMPED AT ``#``, not the first word of ``__all__``.** This
    # read ``module.__all__[0]``, which is a position in a sorted list and names the
    # document's root only by luck: for
    # ``content_standards/get-media-buy-artifacts-response.json`` it answers
    # ``ArtifactsMediaBuyId`` and for ``validate-content-delivery-response.json``
    # ``ResultsSummary`` -- inner classes that declare no branches, so the assertion below
    # reported "declares no branches" about a class that never had any. The compiler
    # stamps every class with its node, and the root's pointer is ``#``.
    roots = [
        obj
        for obj in (getattr(module, word) for word in module.__all__)
        if isinstance(obj, type) and getattr(obj, "__adcp_schema__", None) is not None
        if obj.__adcp_schema__.pointer == "#"
    ]
    assert len(roots) == 1, f"{relative}: {len(roots)} classes stand at the document root"
    base = roots[0]
    branches = list(base.__dict__.get("_branch_models") or ())
    assert branches, f"{relative}: {base.__name__} declares no branches"
    assert len(branches) == len(schema["oneOf"]), (
        f"{relative}: branch count drifted from the schema"
    )
    for branch in branches:
        assert issubclass(branch, ProtocolEnvelope), f"{relative}: {branch.__name__}"


def test_error_branch_can_carry_envelope_state() -> None:
    """The error branch of a ``oneOf`` is an envelope too, not a bare payload."""
    from adcp.types.aliases import CreateMediaBuyErrorResponse

    #: **`failed` AND NOT `rejected`, and the document now says which.**
    #:
    #: The branch is titled CreateMediaBuyError and
    #: media-buy/create-media-buy-response.json states
    #: `status: {const: "failed"}` there, patched by adcp-client-python-ejmg. The
    #: bundle's own distinction is the reading: brand/acquire-rights-response.json
    #: carries AcquireRightsRejected beside AcquireRightsError. This clause asserted
    #: `rejected` while the schema left the field open to all nine TaskStatus
    #: members, so it encoded a guess the document had not made; the class was right
    #: throughout.
    payload = {
        "errors": [{"code": "INVALID_BUDGET", "message": "too low"}],
        "status": "failed",
        "task_id": "task_1",
        "replayed": True,
    }
    error = CreateMediaBuyErrorResponse.model_validate(payload)
    #: **GRADED THROUGH `strict_validate`, which is the surface that carries the wire
    #: rule.** The owner's ruling: a test asserting a validation rule against a bare
    #: constructor or a bare dump is asking the wrong object. So the document's own
    #: screen is put to the payload here, and the value the patch REMOVED is refused
    #: by it -- which is what makes this a reading of the schema and not of the class.
    CreateMediaBuyErrorResponse.strict_validate(payload)
    try:
        CreateMediaBuyErrorResponse.strict_validate({**payload, "status": "rejected"})
    except Exception:  # noqa: BLE001 -- any refusal is the claim; the shape is not
        pass
    else:  # pragma: no cover - the line above is the claim
        raise AssertionError(
            "strict_validate admits status 'rejected' at a branch whose document pins "
            "'failed'"
        )
    assert error.status == "failed"
    assert error.task_id == "task_1"
    assert error.replayed is True
    assert error.model_extra == {}


def test_replayed_and_status_round_trip_as_declared_fields() -> None:
    """Idempotency rule 4: a replayed response sets ``replayed`` on the envelope."""
    from adcp.types.aliases import SyncCreativesSuccessResponse

    # `status` is required and NOT defaulted here. The success branch of
    # `creative/sync-creatives-response.json` states no `status` of its own, so
    # the field is the envelope's -- the full `TaskStatus` enum one `allOf` up --
    # and the decision index is explicit that a multi-member `enum` gets no
    # default. Only a `const` may default to the value it pins.
    response = SyncCreativesSuccessResponse.model_validate(
        {"creatives": [], "status": "completed"}
    )
    # `replayed` follows the same rule the comment preceding this states for `status`, and
    # for the same reason: `core/protocol-envelope.json` states `default: false` on a node
    # admitting BOTH booleans, so rendering it puts a value on the wire the responder never
    # chose. Absent until set, which is what 3.2 requires anyway -- it pins the
    # property to `const: true`.
    assert response.replayed is None
    assert response.model_extra == {}

    response.replayed = True
    dumped = response.model_dump(mode="json")
    assert dumped["replayed"] is True
    # ``status`` is required on every task response envelope and now serializes
    # from a declared field rather than being dropped.
    assert dumped["status"] == "completed"

    reparsed = SyncCreativesSuccessResponse.model_validate(dumped)
    assert reparsed.replayed is True
    assert reparsed.model_extra == {}


def test_envelope_state_used_to_land_in_extra() -> None:
    """Pin the exact regression: envelope keys are not ``extra`` any more."""
    from adcp.types.aliases import LogEventSuccessResponse

    response = LogEventSuccessResponse.model_validate(
        {
            "events_received": 0,
            "events_processed": 0,
            "status": "completed",
            "replayed": True,
            "context_id": "ctx_1",
        }
    )
    assert response.model_extra == {}
    assert response.context_id == "ctx_1"


# ---- what used to follow, and where its two subjects went --------------------------
#
# Seven clauses graded ``adcp.types.canonical_creative`` here: its
# ``CanonicalBoundaryModel`` extra policy, its deleted ``.pyi`` stub and its
# clone-versus-subclass ancestry. That module is declared UNRESOLVABLE-UPSTREAM and
# names nothing in this tree, so the clauses went with their subject rather than being
# re-pointed at a class that does not exist.
#
# Upstream 10.2.1 rewrote one of them: ``status`` at a success branch is the envelope's
# full ``TaskStatus`` and only its DEFAULT is ``completed``, not a
# ``Literal['completed']`` that refuses terminal results the document admits
# (adcp#9302). That claim survives, graded where upstream's own docstring already
# points -- ``tests/test_async_result_dispatch.py``, which puts each terminal status to
# the emitted model. Here a keyless union's branch carries a DERIVED discriminator, so
# the question this file answers is the parent's: hand the payload to
# ``UpdateMediaBuyResponse`` and the branch that comes back is the document's.
