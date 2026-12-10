"""The exports of the ``trust`` domain, as the compiler aggregates them.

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

from .._schemas.trust.v1.trust import Acknowledgement as TrustJsonAcknowledgement
from .._schemas.trust.v1.trust import AcknowledgementProfiles as TrustJsonAcknowledgementProfiles
from .._schemas.trust.v1.trust import AcknowledgementProfilesAdcp as TrustJsonAcknowledgementProfilesAdcp
from .._schemas.trust.v1.trust import Agent as TrustJsonAgent
from .._schemas.trust.v1.trust import AgentProfiles as TrustJsonAgentProfiles
from .._schemas.trust.v1.trust import AgentProfilesAdcp as TrustJsonAgentProfilesAdcp
from .._schemas.trust.v1.trust import AuthoritativeLocationRedirect as AuthoritativeLocationRedirect
from .._schemas.trust.v1.trust import Domain as Domain
from .._schemas.trust.v1.trust import Grant as TrustJsonGrant
from .._schemas.trust.v1.trust import GrantedAgent as TrustJsonGrantedAgent
from .._schemas.trust.v1.trust import GrantProfiles as TrustJsonGrantProfiles
from .._schemas.trust.v1.trust import GrantProfilesAdcp as TrustJsonGrantProfilesAdcp
from .._schemas.trust.v1.trust import GrantSource as GrantSource
from .._schemas.trust.v1.trust import GrantSourceString as GrantSourceString
from .._schemas.trust.v1.trust import NamespacedToken as NamespacedToken
from .._schemas.trust.v1.trust import OpenProfiles as OpenProfiles
from .._schemas.trust.v1.trust import RecordProfiles as TrustJsonRecordProfiles
from .._schemas.trust.v1.trust import RecordProfilesAdcp as TrustJsonRecordProfilesAdcp
from .._schemas.trust.v1.trust import Role as Role
from .._schemas.trust.v1.trust import RoleString as RoleString
from .._schemas.trust.v1.trust import Scope as Scope
from .._schemas.trust.v1.trust import ScopeString as ScopeString
from .._schemas.trust.v1.trust import TrustJson as TrustJson
from .._schemas.trust.v1.trust import TrustRecord as TrustRecord
from .._schemas.trust.v1.trust_acknowledgements import (
    TrustJsonAcknowledgementsSubDocument as TrustJsonAcknowledgementsSubDocument,
)

__all__ = [
    'AuthoritativeLocationRedirect',
    'Domain',
    'GrantSource',
    'GrantSourceString',
    'NamespacedToken',
    'OpenProfiles',
    'Role',
    'RoleString',
    'Scope',
    'ScopeString',
    'TrustJson',
    'TrustJsonAcknowledgement',
    'TrustJsonAcknowledgementProfiles',
    'TrustJsonAcknowledgementProfilesAdcp',
    'TrustJsonAcknowledgementsSubDocument',
    'TrustJsonAgent',
    'TrustJsonAgentProfiles',
    'TrustJsonAgentProfilesAdcp',
    'TrustJsonGrant',
    'TrustJsonGrantProfiles',
    'TrustJsonGrantProfilesAdcp',
    'TrustJsonGrantedAgent',
    'TrustJsonRecordProfiles',
    'TrustJsonRecordProfilesAdcp',
    'TrustRecord',
]
