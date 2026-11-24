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
from adcp.types._schemas.content_standards.get_media_buy_artifacts_response import *
from adcp.types._schemas.content_standards.get_media_buy_artifacts_response import (
    ArtifactsMediaBuyId as ArtifactsMediaBuyId,
    BrandContext as BrandContext,
    CollectionInfo as CollectionInfo,
    GetMediaBuyArtifactsResponse1 as GetMediaBuyArtifactsResponse1,
    GetMediaBuyArtifactsResponse2 as GetMediaBuyArtifactsResponse2,
    GetMediaBuyArtifactsResponseErrors as GetMediaBuyArtifactsResponseErrors,
    Item as Item,
    LocalVerdict as LocalVerdict,
    ObjBrandIdSkuId as ObjBrandIdSkuId,
)
