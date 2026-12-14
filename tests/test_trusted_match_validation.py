import pytest
from adcp.types.domains.trusted_match.provider_identity_match_response import (
    IdentityMatchResponseProviderRouter,
)
from adcp.types.domains.trusted_match.provider_registration import (
    TmpProviderRegistration,
    TmpProviderRegistration1,
    TmpProviderRegistration2,
)
from adcp.types.domains.trusted_match.publisher_tmpx_config import (
    PublisherTmpxMacroMapping,
)
from pydantic import TypeAdapter, ValidationError

from adcp.types.domains.trusted_match.identity_match_response import (
    IdentityMatchResponse,
)


def test_provider_registration_requires_identity_dimensions_when_identity_match_enabled():
    with pytest.raises(ValidationError) as refused:
        TypeAdapter(TmpProviderRegistration).validate_python(
            {
                "provider_id": "provider_1",
                "endpoint": "https://example.com",
                "identity_match": True,
            }
        )
    # `trusted-match/provider-registration.json`'s `then` requires BOTH, and the refusal is
    # read off the fields and the type rather than off the sentence: no document states an
    # error message, and the one pinned here was upstream's hand-written validator's.
    assert {(error["loc"], error["type"]) for error in refused.value.errors()} == {
        (("countries",), "required"),
        (("uid_types",), "required"),
    }


def test_provider_registration_admits_an_http_endpoint_the_prose_warns_about():
    """`endpoint` is `{"type": "string", "format": "uri"}`, and HTTPS is PROSE beside it.

    `trusted-match/provider-registration.json#/properties/endpoint` states a type
    word and a `format`; "MUST be HTTPS in production" lives in the same node's
    `description`, together with the reserved-range and IP-pinning rules no
    schema keyword can state either. A description constrains no instance, so a
    class refusing `http://` would be narrower than its document -- and both
    halves agree, the model and `strict_validate` admitting it.

    The operator obligation is real and is the adopter's: it is enforced where
    the connection is made, not where the registration is parsed. What stood
    here expected the refusal under upstream's hand-written validator sentence.
    """
    registration = {
        "provider_id": "provider_1",
        "endpoint": "http://example.com",
        "context_match": True,
    }
    parsed = TypeAdapter(TmpProviderRegistration).validate_python(registration)
    assert parsed.endpoint.scheme == "http"
    TmpProviderRegistration.strict_validate(registration)


@pytest.mark.parametrize("branch", [TmpProviderRegistration1, TmpProviderRegistration2])
def test_each_provider_registration_branch_carries_its_own_rules(branch):
    """Each branch states the identity-match requirement for itself.

    The subject is unchanged -- a helper class generated between the two branches must
    not cost branch 1 the statement that belongs to it -- and both of the mechanisms it
    used to read are gone, each for a reason already recorded:

    * ``_require_https_endpoint`` was upstream's hand-written field validator and has no
      successor, because the obligation is not a parse-time one. The clause above says
      so in full: it is the operator's, enforced where the connection is made. ``endpoint``
      is :class:`adcp.types._wire.WireAnyUrl`, which admits ``http://``, and
      ``strict_validate`` accepts such a registration -- asserted there, not here.
    * ``_require_identity_match_dimensions`` was a model validator and is now a RULE.
      ``codegen.lower.rules`` lowers the document's ``if``/``then`` to
      ``ConditionalRequired``, carried in ``_adcp_rules`` and evaluated by the single
      ``_enforce_adcp_rules`` validator every emitted class shares -- which is why a
      per-branch search for a NAMED validator finds nothing on a class that enforces the
      requirement.

    So this reads the rule rather than the decorator, and the requirement it names is the
    document's own: when ``identity_match`` is true, ``countries`` and ``uid_types`` are
    required.
    """
    from adcp.types._runtime import ConditionalRequired

    conditional = [rule for rule in branch._adcp_rules if isinstance(rule, ConditionalRequired)]
    assert conditional, (branch.__name__, [type(r).__name__ for r in branch._adcp_rules])
    assert any(
        rule.require == ("countries", "uid_types")
        and any(test.key == "identity_match" and test.allowed == (True,) for test in rule.when)
        for rule in conditional
    ), (branch.__name__, conditional)
    # The shared evaluator is what makes a rule binding, so a branch carrying the rule and
    # not the validator would enforce nothing.
    assert "_enforce_adcp_rules" in branch.__pydantic_decorators__.model_validators


def test_provider_registration_accepts_valid_identity_registration():
    registration = TypeAdapter(TmpProviderRegistration).validate_python(
        {
            "provider_id": "provider_1",
            "endpoint": "https://example.com",
            "identity_match": True,
            "countries": ["US"],
            "uid_types": ["uid2"],
        }
    )

    assert registration.provider_id == "provider_1"


def test_identity_match_response_rejects_invalid_tmpx_provider_ids():
    with pytest.raises(ValidationError, match="String should match pattern"):
        IdentityMatchResponse.model_validate(
            {
                "request_id": "request_1",
                "eligible_package_ids": [],
                "serve_window_sec": 60,
                "tmpx_providers": {
                    "bad provider!": {"chunks": [{"slot_id": "primary", "value": "abc"}]}
                },
            }
        )


def test_identity_match_response_accepts_valid_tmpx_provider_ids():
    response = IdentityMatchResponse.model_validate(
        {
            # `type` is the document's own required `const`; `status` is required one
            # level up by `core/protocol-envelope.json` (`#/allOf/1`), a 9-member enum
            # there, and "completed" is the member chosen for a served response.
            "type": "identity_match_response",
            "status": "completed",
            "request_id": "request_1",
            "eligible_package_ids": [],
            "serve_window_sec": 60,
            "tmpx_providers": {"provider_1": {"chunks": [{"slot_id": "primary", "value": "abc"}]}},
        }
    )

    assert response.tmpx_providers is not None
    assert "provider_1" in response.tmpx_providers


def test_provider_identity_match_response_accepts_tmpx_chunks():
    response = IdentityMatchResponseProviderRouter.model_validate(
        {
            # Same pair: `type` is this document's required `const`, `status` the
            # envelope's required 9-member enum one `allOf` up ("completed" chosen).
            "type": "identity_match_response",
            "status": "completed",
            "request_id": "request_1",
            "eligible_package_ids": [],
            "serve_window_sec": 60,
            "tmpx_chunks": [{"slot_id": "primary", "value": "abc"}],
        }
    )

    assert response.tmpx_chunks is not None
    assert response.tmpx_chunks[0].slot_id == "primary"


def test_publisher_tmpx_mapping_validates_provider_and_slot_keys():
    mapping = PublisherTmpxMacroMapping.model_validate(
        {"tmpx_macro_mapping": {"provider_1": {"primary": "PIN_TMPX_1"}}}
    )
    assert mapping.tmpx_macro_mapping["provider_1"]["primary"] == "PIN_TMPX_1"

    with pytest.raises(ValidationError, match="String should match pattern"):
        PublisherTmpxMacroMapping.model_validate(
            {"tmpx_macro_mapping": {"bad provider!": {"primary": "PIN_TMPX_1"}}}
        )

    with pytest.raises(ValidationError, match="String should match pattern"):
        PublisherTmpxMacroMapping.model_validate(
            {"tmpx_macro_mapping": {"provider_1": {"bad slot!": "PIN_TMPX_1"}}}
        )
