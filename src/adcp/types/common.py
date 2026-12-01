"""The public path of the SHARED namespace: §1's one import path for a cross-domain type.

**NOT a domain, and that is the only way this file differs from its 23 siblings.**
Each of those is the public path of one domain; this is the public path of the
namespace §3a homes an entry in when no single domain contains it -- "an entry lives
in the NARROWEST namespace that contains every position referencing it ... from more
than one domain -> the shared namespace".  A value set or a structure the bundle
states in two domains' documents is ONE type, and publishing it from either domain
would be wrong about the other.

**THE OWNER'S RULING OF 2026-11-26, OPTION A** (``docs/plan/rebuild-plan.md`` §2):
the promotion applies, and an entry stated at a document ROOT moves like any other.
A word this module publishes was published from a domain module such as
``adcp.types.core`` before the ruling; the compatibility layer answers the old flat
spelling, and the object is unmoved -- the DECLARATION is still in the private module
of the document that is the entry's home.

The names are the compiler's, re-exported in one line from the aggregator it owns
outright and compares byte for byte, ``adcp.types._surface.common``.  This file is the
COMPOSITION: it declares nothing, lists nothing, and the object reached at a name here
is the class the private per-document module built.  Why the aggregator is a second
file rather than this one is in ``adcp.types``' own docstring and in the ruling
``codegen/emit.py``'s ``SURFACE`` carries.
"""

from ._surface.common import *  # noqa: F403
from ._surface.common import __all__ as __all__
