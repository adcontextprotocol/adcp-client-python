# STUB ONLY -- the runtime object is bound by the finder in
# `adcp/types/domains/__init__.py`, which this file does not touch and cannot.
#
# THE STAR LINE IS UNCONDITIONAL AND THE EXPLICIT LINES ARE WHAT IT MISSES.
# `import *` honours `__all__` where the module defines one and takes every public name
# where it does not -- so the star line always belongs, and gating it on `__all__` being
# non-empty dropped every RE-EXPORTED name from the modules that define none, taking the
# shipped count from 316 back up to 409 (ContextObject, Error, PropertyIdentifierTypes).
# The explicit names are the public names the counterpart DECLARES that `__all__` omits
# -- AccountReference1, AdcpVersionEnvelope, McpWebhookPayload, RequestSigning, Assets --
# all of which exist at runtime and which a star-only stub reported as missing.
#
# `tests_emit/test_the_domain_surface.py` re-derives this in BOTH directions every run:
# a stub that drifts from what `sys.modules` binds goes RED, not silent.
from adcp.types._schemas.core.async_response_data import *
from adcp.types._schemas.core.async_response_data import (
    AdCPAsyncResponseDataCompactTaskInputRequired as AdCPAsyncResponseDataCompactTaskInputRequired,
    AdCPAsyncResponseDataCompactTaskWorking as AdCPAsyncResponseDataCompactTaskWorking,
    AdCPAsyncResponseDataGetProductsResponse as AdCPAsyncResponseDataGetProductsResponse,
    AdCPAsyncResponseDataGetSignalsResponse as AdCPAsyncResponseDataGetSignalsResponse,
    AdCPAsyncResponseDataMediaBuyDeliveryWebhookResult as AdCPAsyncResponseDataMediaBuyDeliveryWebhookResult,
    AdCPAsyncResponseDataSubmitted as AdCPAsyncResponseDataSubmitted,
    AdcpAsyncResponseData as AdcpAsyncResponseData,
    Batch as Batch,
    BuildCreativeAsyncInputRequired as BuildCreativeAsyncInputRequired,
    BuildCreativeAsyncSubmitted as BuildCreativeAsyncSubmitted,
    BuildCreativeAsyncWorking as BuildCreativeAsyncWorking,
    BuildCreativeResponseError as BuildCreativeResponseError,
    BuildCreativeResponseStatusTaskId as BuildCreativeResponseStatusTaskId,
    BuildCreativeResponseSuccess as BuildCreativeResponseSuccess,
    ControlMediaBuyResponseCompleted as ControlMediaBuyResponseCompleted,
    ControlMediaBuyResponseFailed as ControlMediaBuyResponseFailed,
    ControlMediaBuyResponseSubmitted as ControlMediaBuyResponseSubmitted,
    CreateMediaBuyAsyncInputRequired as CreateMediaBuyAsyncInputRequired,
    CreateMediaBuyAsyncSubmitted as CreateMediaBuyAsyncSubmitted,
    CreateMediaBuyAsyncWorking as CreateMediaBuyAsyncWorking,
    CreateMediaBuyResponseError as CreateMediaBuyResponseError,
    CreateMediaBuyResponseStatusTaskId as CreateMediaBuyResponseStatusTaskId,
    CreateMediaBuyResponseSuccess as CreateMediaBuyResponseSuccess,
    DeclineProposalsResponseCompactTaskSubmitted as DeclineProposalsResponseCompactTaskSubmitted,
    DeclineProposalsResponseResults as DeclineProposalsResponseResults,
    Estimate as Estimate,
    GetCreativeFeaturesAsyncSubmitted as GetCreativeFeaturesAsyncSubmitted,
    GetCreativeFeaturesResponseCompleted as GetCreativeFeaturesResponseCompleted,
    GetCreativeFeaturesResponseError as GetCreativeFeaturesResponseError,
    GetCreativeFeaturesResponseStatusTaskId as GetCreativeFeaturesResponseStatusTaskId,
    GetProductsAsyncInputRequired as GetProductsAsyncInputRequired,
    GetProductsAsyncSubmitted as GetProductsAsyncSubmitted,
    GetProductsAsyncWorking as GetProductsAsyncWorking,
    GetSignalsAsyncSubmitted as GetSignalsAsyncSubmitted,
    GetSignalsAsyncWorking as GetSignalsAsyncWorking,
    MediaBuyCommitmentResponseCompleted as MediaBuyCommitmentResponseCompleted,
    MediaBuyCommitmentResponseFailed as MediaBuyCommitmentResponseFailed,
    MediaBuyCommitmentResponseSubmitted as MediaBuyCommitmentResponseSubmitted,
    MultiSuccess as MultiSuccess,
    RefineProposalsAsyncSubmitted as RefineProposalsAsyncSubmitted,
    RefineProposalsResponseCompactTaskSubmitted as RefineProposalsResponseCompactTaskSubmitted,
    RefineProposalsResponseCompleted as RefineProposalsResponseCompleted,
    Rejected as Rejected,
    RequestProposalsAsyncSubmitted as RequestProposalsAsyncSubmitted,
    RequestProposalsResponseCompactTaskSubmitted as RequestProposalsResponseCompactTaskSubmitted,
    RequestProposalsResponseProductsAvailableCompleted as RequestProposalsResponseProductsAvailableCompleted,
    RequestProposalsResponseProposedCompleted as RequestProposalsResponseProposedCompleted,
    RequestProposalsResponseRejectedCompleted as RequestProposalsResponseRejectedCompleted,
    Single as Single,
    SubmittedSubmitted as SubmittedSubmitted,
    SyncCatalogsAsyncInputRequired as SyncCatalogsAsyncInputRequired,
    SyncCatalogsAsyncSubmitted as SyncCatalogsAsyncSubmitted,
    SyncCatalogsAsyncWorking as SyncCatalogsAsyncWorking,
    SyncCatalogsResponseCompleted as SyncCatalogsResponseCompleted,
    SyncCatalogsResponseError as SyncCatalogsResponseError,
    SyncCatalogsResponseStatusTaskId as SyncCatalogsResponseStatusTaskId,
    SyncCreativesAsyncInputRequired as SyncCreativesAsyncInputRequired,
    SyncCreativesAsyncSubmitted as SyncCreativesAsyncSubmitted,
    SyncCreativesAsyncWorking as SyncCreativesAsyncWorking,
    SyncCreativesResponseError as SyncCreativesResponseError,
    SyncCreativesResponseStatusTaskId as SyncCreativesResponseStatusTaskId,
    SyncCreativesResponseSuccess as SyncCreativesResponseSuccess,
    UpdateMediaBuyAsyncInputRequired as UpdateMediaBuyAsyncInputRequired,
    UpdateMediaBuyAsyncSubmitted as UpdateMediaBuyAsyncSubmitted,
    UpdateMediaBuyAsyncWorking as UpdateMediaBuyAsyncWorking,
    UpdateMediaBuyResponseError as UpdateMediaBuyResponseError,
    UpdateMediaBuyResponseStatusTaskId as UpdateMediaBuyResponseStatusTaskId,
    UpdateMediaBuyResponseSuccess as UpdateMediaBuyResponseSuccess,
    Variant as Variant,
    VariantSuccess as VariantSuccess,
)
