"""Static public-import contract for the collision-safe brand identity type."""

from adcp import BrandIdentity as RootBrandIdentity
from adcp.types import BrandIdentity
from adcp.types.aliases import BrandIdentity as AliasBrandIdentity
from adcp.types.brand import BrandDiscoveryBrand

root: RootBrandIdentity = RootBrandIdentity.model_construct()
typed: BrandIdentity = root
alias: AliasBrandIdentity = typed
declared: BrandDiscoveryBrand = typed

assert isinstance(alias, BrandIdentity)
assert isinstance(declared, BrandIdentity)
