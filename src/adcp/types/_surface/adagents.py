"""The exports of the ``adagents`` domain, as the compiler aggregates them.

Every name here is the class, root model, enumeration or alias the schema document
of that name compiles to, re-exported from the private module at the document's own
path.  The object is the same one the runtime validates into -- ``isinstance``
against a union branch imported from here is true.

Generated from the compiler's own record of what it exported: every document ROOT,
every union BRANCH and every type ALIAS the documents of this domain declare.  A
document added upstream appears here with nothing edited.

**NOT the path a consumer writes.**  This file is the compiler's outright and is
compared byte for byte, so that the domain's PUBLIC module can compose it in one
line and serve a hand-written name set beside it where the domain's word is also a
word upstream kept machinery under.  The public module is the one import path for
every name here.
"""

from __future__ import annotations

from .._schemas.adagents import AdCPAgentsAuthorization as AdCPAgentsAuthorization
from .._schemas.adagents import AgentPlacement as AgentPlacement
from .._schemas.adagents import AudioDaast as AudioDaast
from .._schemas.adagents import AudioHosted as AudioHosted
from .._schemas.adagents import AudioVast as AudioVast
from .._schemas.adagents import AuthoritativeLocation as AuthoritativeLocation
from .._schemas.adagents import AuthorizedAgents as AuthorizedAgents
from .._schemas.adagents import (
    AuthorizedAgentsItem as AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem,
)
from .._schemas.adagents import Collections as Collections
from .._schemas.adagents import CommunityFormatRegistry as CommunityFormatRegistry
from .._schemas.adagents import Contact as AdCPAgentsAuthorizationCommunityFormatRegistryContact
from .._schemas.adagents import CoordinatedPlacements as CoordinatedPlacements
from .._schemas.adagents import Custom as Custom
from .._schemas.adagents import DelegationType as DelegationType
from .._schemas.adagents import DisplayTag as DisplayTag
from .._schemas.adagents import Formats as Formats
from .._schemas.adagents import FormatsItem as AdCPAgentsAuthorizationCommunityFormatRegistryFormatsItem
from .._schemas.adagents import Html5 as Html5
from .._schemas.adagents import Image as Image
from .._schemas.adagents import ImageCarousel as ImageCarousel
from .._schemas.adagents import InlineProperties as InlineProperties
from .._schemas.adagents import NativeInFeed as NativeInFeed
from .._schemas.adagents import Placements as Placements
from .._schemas.adagents import PlacementTagsValue as AdCPAgentsAuthorizationCommunityFormatRegistryPlacementTagsValue
from .._schemas.adagents import Properties as Properties
from .._schemas.adagents import (
    PropertyFeaturesItem as AdCPAgentsAuthorizationCommunityFormatRegistryPropertyFeaturesItem,
)
from .._schemas.adagents import PropertyIds as PropertyIds
from .._schemas.adagents import PropertyTags as PropertyTags
from .._schemas.adagents import PublisherProperties as PublisherProperties
from .._schemas.adagents import (
    Reason as AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItemReason,
)
from .._schemas.adagents import ResponsiveCreative as ResponsiveCreative
from .._schemas.adagents import (
    RevokedPublisherDomainsItem as AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem,
)
from .._schemas.adagents import SellerRenderedStatefulDisplay as SellerRenderedStatefulDisplay
from .._schemas.adagents import SignalIds as SignalIds
from .._schemas.adagents import Signals as Signals
from .._schemas.adagents import SignalTags as SignalTags
from .._schemas.adagents import SignalTagsValue as SignalTagsValue
from .._schemas.adagents import SponsoredPlacement as SponsoredPlacement
from .._schemas.adagents import VideoHosted as VideoHosted
from .._schemas.adagents import VideoVast as VideoVast

__all__ = [
    'AdCPAgentsAuthorization',
    'AdCPAgentsAuthorizationCommunityFormatRegistryAuthorizedAgentsItem',
    'AdCPAgentsAuthorizationCommunityFormatRegistryContact',
    'AdCPAgentsAuthorizationCommunityFormatRegistryFormatsItem',
    'AdCPAgentsAuthorizationCommunityFormatRegistryPlacementTagsValue',
    'AdCPAgentsAuthorizationCommunityFormatRegistryPropertyFeaturesItem',
    'AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItem',
    'AdCPAgentsAuthorizationCommunityFormatRegistryRevokedPublisherDomainsItemReason',
    'AgentPlacement',
    'AudioDaast',
    'AudioHosted',
    'AudioVast',
    'AuthoritativeLocation',
    'AuthorizedAgents',
    'Collections',
    'CommunityFormatRegistry',
    'CoordinatedPlacements',
    'Custom',
    'DelegationType',
    'DisplayTag',
    'Formats',
    'Html5',
    'Image',
    'ImageCarousel',
    'InlineProperties',
    'NativeInFeed',
    'Placements',
    'Properties',
    'PropertyIds',
    'PropertyTags',
    'PublisherProperties',
    'ResponsiveCreative',
    'SellerRenderedStatefulDisplay',
    'SignalIds',
    'SignalTags',
    'SignalTagsValue',
    'Signals',
    'SponsoredPlacement',
    'VideoHosted',
    'VideoVast',
]
