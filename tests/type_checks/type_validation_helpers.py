"""Strict adopter fields and cached union validation use supported public imports."""

from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel
from typing_extensions import assert_type

from adcp.types import (
    CanonicalFormatKindStr,
    ImageFormatDeclaration,
    VendorPricingOption,
    VendorPricingOptionUnion,
    require_canonical_format_kind,
    validate_union,
)


#: **THE BRANCH AND NOT THE UNION PARENT** (``adcp-client-python-nuai``, category (a)).
#: This read ``class StrictFormat(Format)``, and ``adcp.types.Format`` is
#: ``ProductFormatDeclaration`` -- the union PARENT, whose 16 branches declare
#: ``format_kind`` and ``params`` and which declares neither itself.  A subclass of a
#: dispatching parent also never dispatches (``_dispatching()`` reads ``cls.__dict__``), so
#: the construction below produced an object with no ``params`` at all: measured, it
#: SUCCEEDED and ``params`` was dropped silently, because ``Format`` carries
#: ``extra="ignore"``.  Subclassing the branch gives the narrowing a field to narrow.
class StrictFormat(ImageFormatDeclaration):
    format_kind: CanonicalFormatKindStr


class StrictKinds(BaseModel):
    format_kind: CanonicalFormatKindStr | None = None
    format_kinds: list[CanonicalFormatKindStr]


SupportedKind = Annotated[
    str, AfterValidator(require_canonical_format_kind(["image", "future_kind"]))
]


class SellerKinds(BaseModel):
    format_kind: SupportedKind


#: ``model_validate`` and not a keyword call, because ``params`` is a MODEL on the branch
#: and ``{}`` is a payload: the runtime fills the branch's defaults from it, and handing a
#: payload to the model is the documented path for one.  A keyword call would owe a
#: constructed ``ImageFormatParams`` here, which is a different fixture's subject.
strict = StrictFormat.model_validate({"format_kind": "image", "params": {}})
assert_type(strict.format_kind, str)
kinds = StrictKinds(format_kinds=["image"])
assert_type(kinds.format_kind, str | None)
assert_type(kinds.format_kinds, list[str])
assert_type(validate_union(StrictFormat, {"format_kind": "image", "params": {}}), StrictFormat)

price = validate_union(
    VendorPricingOption,
    {"pricing_option_id": "price-1", "model": "cpm", "cpm": 2.0, "currency": "USD"},
)
same_price = validate_union(VendorPricingOptionUnion, price)
assert_type(same_price, Any)
