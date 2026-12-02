"""The exports of the SHARED namespace: §3a's cross-domain catalogue entries.

**NOT a domain.**  Every other aggregator beside this one holds the names of one
domain's documents; this one holds the names §3a homes in the namespace that contains
them all -- "an entry lives in the NARROWEST namespace that contains every position
referencing it ... from more than one domain -> the shared namespace".  A value set or
a structure the bundle states in two domains' documents is ONE type, and no single
domain can be its home without being wrong about the other.

**THE OWNER'S RULING OF 2026-11-26, OPTION A**: the promotion applies, and an entry
stated at a document ROOT moves like any other.  *"For the breaking half we have the
aliasing layer.  The emitted types surface is self-contained so no breaking changes
are possible there."*  So a word that used to be published from a domain module
(``adcp.types.core`` is the shape)
is published here instead, the compatibility layer answers the old spelling, and the
object is unmoved: the DECLARATION is still in the private module of the document that
is the entry's home, and the import below names it.

Every name here is the class, root model, enumeration or alias the entry's home
document compiles to, re-exported from the private module at that document's own path.
The object is the same one the runtime validates into -- ``isinstance`` against a
union branch imported from here is true.

**NOT the path a consumer writes.**  This file is the compiler's outright and is
compared byte for byte; ``adcp.types.common`` is the public path and composes it in
one line.
"""

from __future__ import annotations

from .._schemas.adagents import DelegationType as DelegationType
from .._schemas.collection.get_collection_list_request import ObjMaxResultsCursor as GetCollectionListRequestPagination
from .._schemas.compliance.comply_test_controller_request import PurgeKind as ComplyTestControllerRequestParamsPurgeKind
from .._schemas.content_standards.content_standards import CalibrationExemplars as ContentStandardsCalibrationExemplars
from .._schemas.core.account import CreditLimit as AccountCreditLimit
from .._schemas.core.account import ObjUrl as AccountGovernanceAgentsItem
from .._schemas.core.account import ObjUrlMessageExpiresAt as AccountSetup
from .._schemas.core.attribution_window import AttributionWindow as AttributionWindow
from .._schemas.core.brand_ref import DataSubjectContestation as BrandReferenceDataSubjectContestation
from .._schemas.core.canonical_metric_qualifier import CanonicalMetricQualifier as CanonicalMetricQualifier
from .._schemas.core.delivery_breakdown_controls import DeliveryBreakdownControls as DeliveryBreakdownControls
from .._schemas.core.delivery_metrics import Kind as DeliveryMetricsReachWindowKind
from .._schemas.core.delivery_metrics import ObjKindPeriod as DeliveryMetricsReachWindow
from .._schemas.core.error import Recovery as ErrorRecovery
from .._schemas.core.keyword_target import KeywordTarget as KeywordTarget
from .._schemas.core.media_buy import ObjCanceledAtCanceledByReason as MediaBuyCancellation
from .._schemas.core.missing_metric import ObjScopeMetricIdQualifier as ObjScopeMetricIdQualifier
from .._schemas.core.negative_keyword import NegativeKeyword as NegativeKeyword
from .._schemas.core.optimization_goal import OptimizationMetric as OptimizationGoalMetricMetric
from .._schemas.core.preview_renderer_metadata import RenderingOrigin as PreviewRendererMetadataRenderingOrigin
from .._schemas.core.principal_declarations import (
    WebhookSigningAlgorithm as AgentDeclarationsWebhookSigningAlgorithmsItem,
)
from .._schemas.core.product import (
    ConversionTrackingSupportedTargetsItem as ProductConversionTrackingSupportedTargetsItem,
)
from .._schemas.core.product_audience_evidence_requirements import (
    EvidencePresence as ProductAudienceEvidenceRequirementsEvidencePresence,
)
from .._schemas.core.product_audience_evidence_requirements import (
    RequirementMode as ProductAudienceEvidenceRequirementsRequirementMode,
)
from .._schemas.core.push_notification_config import Authentication as PushNotificationConfigAuthentication
from .._schemas.core.reporting_adjustment import ObjStartEnd as ReportingAdjustmentAccountingPeriod
from .._schemas.core.reporting_delivery_method import FileFormat as FileTransferFormat
from .._schemas.core.reporting_status_issue import (
    ReportingStatusSeverity as ReportingStatusIssueReportingStatusSeverity,
)
from .._schemas.core.signal_listing import ObjMinMax as SignalListingRange
from .._schemas.core.tasks_get_response import Details as TasksGetResponseErrorDetails
from .._schemas.core.tasks_get_response import ObjCodeMessageDetails as TasksGetResponseError
from .._schemas.core.tasks_get_response import ObjTimestampTypeData as TasksGetResponseHistoryItem
from .._schemas.core.tasks_get_response import Progress as TasksGetResponseProgress
from .._schemas.core.tasks_list_request import Filters as TasksListRequestFilters
from .._schemas.core.tasks_list_request import Sort as TasksListRequestSort
from .._schemas.core.tasks_list_request import SortField as TasksListRequestSortField
from .._schemas.core.tasks_list_response import Domain as TasksListResponseTasksItemDomain
from .._schemas.core.tasks_list_response import Item as TasksListResponseTasksItem
from .._schemas.core.tasks_list_response import (
    ObjMediaBuySignalsCreative as TasksListResponseQuerySummaryDomainBreakdown,
)
from .._schemas.core.tasks_list_response import QuerySummary as TasksListResponseQuerySummary
from .._schemas.core.tasks_list_response import SortApplied as TasksListResponseQuerySummarySortApplied
from .._schemas.core.verification_token_claims import (
    VerificationMode as AgenticAdvertisingOrgVerificationTokenClaimsVerificationTokenMode,
)
from .._schemas.core.wholesale_feed_event import WholesaleFeedEventType as WholesaleFeedEventEventType
from .._schemas.creative.list_creative_formats_response import (
    Item as ListCreativeFormatsResponseCreativeAgentCreativeAgentsItem,
)
from .._schemas.creative.list_creatives_response import (
    AssignmentIndicatorType as ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItemIndicatorTypesEvaluatedItem,
)
from .._schemas.creative.list_creatives_response import (
    ObjType as ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItemIndicatorsItem,
)
from .._schemas.enums.account_status import AccountStatus as AccountStatus
from .._schemas.enums.auth_scheme import AuthenticationScheme as AuthenticationScheme
from .._schemas.enums.canceled_by import CanceledBy as CanceledBy
from .._schemas.enums.co_branding_requirement import CoBrandingRequirement as CoBrandingRequirement
from .._schemas.enums.daast_version import DAASTVersion as DAASTVersion
from .._schemas.enums.day_of_week import DayOfWeek as DayOfWeek
from .._schemas.enums.delivery_recipient_cloud import DeliveryRecipientCloud as DeliveryRecipientCloud
from .._schemas.enums.history_entry_type import HistoryEntryType as HistoryEntryType
from .._schemas.enums.http_method import HTTPMethod as HTTPMethod
from .._schemas.enums.outcome_target_cost_strength import OutcomeTargetCostStrength as OutcomeTargetCostStrength
from .._schemas.enums.pricing_model import PricingModel as PricingModel
from .._schemas.enums.sort_direction import SortDirection as SortDirection
from .._schemas.enums.update_frequency import UpdateFrequency as UpdateFrequency
from .._schemas.formats.canonical.audio_hosted import AssetSource as CanonicalFormatHostedAudioAssetSource
from .._schemas.formats.canonical.audio_hosted import AudioChannels as CanonicalFormatHostedAudioAudioChannelsItem
from .._schemas.formats.canonical.video_hosted import VideoCodec as CanonicalFormatHostedVideoVideoCodecsItem
from .._schemas.media_buy.build_creative_response import (
    BuildCreativeSuccessPreviewPreviewsItemInput as BuildCreativeSuccessPreviewPreviewsItemInput,
)
from .._schemas.media_buy.change_term_constraints import Money as MediaBuyChangeTermConstraintsMoney
from .._schemas.media_buy.get_products_request import BuyingMode as GetProductsRequestBuyingMode
from .._schemas.media_buy.get_products_response import GetProductsUnchangedCacheScope as GetProductsUnchangedCacheScope
from .._schemas.protocol.get_adcp_capabilities_response import (
    DiscoveryMode as GetAdCPCapabilitiesResponseSignalsDiscoveryModesItem,
)
from .._schemas.protocol.get_adcp_capabilities_response import (
    ProtocolTransportType as GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpointPreferred,
)

__all__ = [
    'AccountCreditLimit',
    'AccountGovernanceAgentsItem',
    'AccountSetup',
    'AccountStatus',
    'AgentDeclarationsWebhookSigningAlgorithmsItem',
    'AgenticAdvertisingOrgVerificationTokenClaimsVerificationTokenMode',
    'AttributionWindow',
    'AuthenticationScheme',
    'BrandReferenceDataSubjectContestation',
    'BuildCreativeSuccessPreviewPreviewsItemInput',
    'CanceledBy',
    'CanonicalFormatHostedAudioAssetSource',
    'CanonicalFormatHostedAudioAudioChannelsItem',
    'CanonicalFormatHostedVideoVideoCodecsItem',
    'CanonicalMetricQualifier',
    'CoBrandingRequirement',
    'ComplyTestControllerRequestParamsPurgeKind',
    'ContentStandardsCalibrationExemplars',
    'DAASTVersion',
    'DayOfWeek',
    'DelegationType',
    'DeliveryBreakdownControls',
    'DeliveryMetricsReachWindow',
    'DeliveryMetricsReachWindowKind',
    'DeliveryRecipientCloud',
    'ErrorRecovery',
    'FileTransferFormat',
    'GetAdCPCapabilitiesResponseSignalsDiscoveryModesItem',
    'GetAdCPCapabilitiesResponseSponsoredIntelligenceEndpointPreferred',
    'GetCollectionListRequestPagination',
    'GetProductsRequestBuyingMode',
    'GetProductsUnchangedCacheScope',
    'HTTPMethod',
    'HistoryEntryType',
    'KeywordTarget',
    'ListCreativeFormatsResponseCreativeAgentCreativeAgentsItem',
    'ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItemIndicatorTypesEvaluatedItem',
    'ListCreativesResponseCreativesItemAssignmentsAssignedPackagesItemIndicatorsItem',
    'MediaBuyCancellation',
    'MediaBuyChangeTermConstraintsMoney',
    'NegativeKeyword',
    'ObjScopeMetricIdQualifier',
    'OptimizationGoalMetricMetric',
    'OutcomeTargetCostStrength',
    'PreviewRendererMetadataRenderingOrigin',
    'PricingModel',
    'ProductAudienceEvidenceRequirementsEvidencePresence',
    'ProductAudienceEvidenceRequirementsRequirementMode',
    'ProductConversionTrackingSupportedTargetsItem',
    'PushNotificationConfigAuthentication',
    'ReportingAdjustmentAccountingPeriod',
    'ReportingStatusIssueReportingStatusSeverity',
    'SignalListingRange',
    'SortDirection',
    'TasksGetResponseError',
    'TasksGetResponseErrorDetails',
    'TasksGetResponseHistoryItem',
    'TasksGetResponseProgress',
    'TasksListRequestFilters',
    'TasksListRequestSort',
    'TasksListRequestSortField',
    'TasksListResponseQuerySummary',
    'TasksListResponseQuerySummaryDomainBreakdown',
    'TasksListResponseQuerySummarySortApplied',
    'TasksListResponseTasksItem',
    'TasksListResponseTasksItemDomain',
    'UpdateFrequency',
    'WholesaleFeedEventEventType',
]
