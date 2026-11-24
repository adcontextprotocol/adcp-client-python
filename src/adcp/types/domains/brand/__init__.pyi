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
from adcp.types._schemas.brand import *
from adcp.types._schemas.brand import (
    AgenticCheckout as AgenticCheckout,
    AnimationSpeed as AnimationSpeed,
    AppliesToItem as AppliesToItem,
    Architecture as Architecture,
    AssetLibraryType as AssetLibraryType,
    AuthoritativeLocationRedirect as AuthoritativeLocationRedirect,
    AuthoritativeLocationRedirectRedirectReason as AuthoritativeLocationRedirectRedirectReason,
    Avatar as Avatar,
    Background as Background,
    BackgroundContrast as BackgroundContrast,
    Backgrounds as Backgrounds,
    BrandAgent as BrandAgent,
    BrandCanonicalDocument as BrandCanonicalDocument,
    BrandContact as BrandContact,
    BrandDiscoveryFontRoleFamily as BrandDiscoveryFontRoleFamily,
    BrandShapesUsage as BrandShapesUsage,
    CollectionsItem as CollectionsItem,
    ColorGuide as ColorGuide,
    ColorTemperature as ColorTemperature,
    Contrast as Contrast,
    CornerStyle as CornerStyle,
    DepthOfField as DepthOfField,
    DisclaimersItem as DisclaimersItem,
    FontFileStyle as FontFileStyle,
    Framing as Framing,
    GradientStyle as GradientStyle,
    GraphicElementType as GraphicElementType,
    HousePortfolio as HousePortfolio,
    HouseRedirect as HouseRedirect,
    HouseRedirectRedirectReason as HouseRedirectRedirectReason,
    IconographyStyle as IconographyStyle,
    IconographyUsage as IconographyUsage,
    Intensity as Intensity,
    Kind as Kind,
    KindSurface as KindSurface,
    LicenseType as LicenseType,
    LockupType as LockupType,
    LogoOrientation as LogoOrientation,
    LogoVariant as LogoVariant,
    MinimumSize as MinimumSize,
    MotionGuidelinesPacing as MotionGuidelinesPacing,
    Name as Name,
    Ordering as Ordering,
    Orientation as Orientation,
    Overlays as Overlays,
    PalettesItem as PalettesItem,
    People as People,
    PreferredPosition as PreferredPosition,
    ProductFocus as ProductFocus,
    Realism as Realism,
    Relationship as Relationship,
    Scale as Scale,
    Scope as Scope,
    ScopesItem as ScopesItem,
    Separator as Separator,
    SeparatorType as SeparatorType,
    Status as Status,
    Store as Store,
    StrokeStyle as StrokeStyle,
    StyleType as StyleType,
    Subject as Subject,
    Surface as Surface,
    TextEntrance as TextEntrance,
    TextTransform as TextTransform,
    Texture as Texture,
    TextureStyle as TextureStyle,
    Tone as Tone,
    TransitionStyle as TransitionStyle,
    TypeScale as TypeScale,
    TypesAllowedItem as TypesAllowedItem,
    Value as Value,
    VoiceSynthesis as VoiceSynthesis,
)
