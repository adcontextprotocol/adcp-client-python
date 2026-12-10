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
from adcp.types._schemas.brand.get_brand_identity_response import *
from adcp.types._schemas.brand.get_brand_identity_response import (
    Asset as Asset,
    AssetsItem as AssetsItem,
    AvailableFieldsItem as AvailableFieldsItem,
    CollectionsItem as CollectionsItem,
    Colors as Colors,
    FontRole2 as FontRole2,
    Fonts as Fonts,
    GetBrandIdentityError as GetBrandIdentityError,
    GetBrandIdentityResponse1 as GetBrandIdentityResponse1,
    GetBrandIdentityResponse2 as GetBrandIdentityResponse2,
    GetBrandIdentityResponseFontRoleFamily as GetBrandIdentityResponseFontRoleFamily,
    GetBrandIdentitySuccess as GetBrandIdentitySuccess,
    House as House,
    LogosItem as LogosItem,
    Rights as Rights,
    Tone as Tone,
    VoiceSynthesis as VoiceSynthesis,
)
