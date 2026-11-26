# `test_cells.py`'s nine are a namespace-package resolution, not a missing symbol

**MEASURED on 2026-11-26 at trunk `50fb4aea6`.** Clearing the 11 `BuildFailure`s behind
`tests_emit/cells.py`'s `compile_probe` let those tests build for the first time, and all
nine of `test_cells.py`'s failures are now one newly-reached error:

```
E  ImportError: cannot import name 'RetryAfter' from 'adcp.types.constraints' (unknown location)
   /srv/ws/.adcp-cache/fresh-tree/661d4a9…/types/_schemas/core/error.py:11
```

## The explanation I proposed in the commit is wrong

`50fb4aea6`'s message says this is what `test_emit_product.py::_emit_probe` handles with
`install_run_aliases` — *"the probe's run emits its own alias module and the installed
`constraints.py` does not declare that word"*. **Both halves of that are false, and one
check each refutes them:**

| the claim | measured |
|---|---|
| the installed `constraints.py` lacks `RetryAfter` | `adcp.types.constraints.RetryAfter` resolves, from `/srv/ws/adcp-client-python/src/adcp/types/constraints.py` |
| the emitted tree lacks it | the cached tree's own `types/constraints.py` declares `RetryAfter` at module level — one match for `^RetryAfter` |

So the symbol exists on **both** sides and the import still fails.

## What `(unknown location)` means, and what it points at

Python says `(unknown location)` when the parent resolved to a **namespace package** — a
module assembled from directories with no `__init__.py` — so there is no single file to look
a name up in. Measured on the cached tree:

* its root holds exactly one entry, `types/`, and **no `adcp/`**;
* `types/__init__.py` **does not exist**, so `types` is a namespace package;
* `types/constraints.py` exists and is 28 KB.

So `adcp.types` is being assembled across the installed package and this tree, and
`adcp.types.constraints` is resolving to the namespace rather than to either file. The nine
failures are one path-assembly question about how `fresh.py` mounts its tree — `STORE =
CACHE_ROOT / "fresh-tree"` at `fresh.py:135` — and not about a symbol.

**And the cached tree is content-addressed and two days old** (written 2026-11-24 19:20,
while trunk has moved fourteen commits since), so whether the live tree reproduces this is
the first thing to establish rather than assume.

## Why this is recorded rather than repaired

`install_run_aliases` is the wrong tool: it installs a run's `Emitted.beside` modules, and
the name is already present in both trees. The repair is in how the probe tree is put on the
path, which is `fresh.py`'s machinery with six readers, and a guess there would be the
"second spelling" mistake another lane correctly refused to make on `fresh.SECOND`.

What is settled and worth keeping: the 11 refusals are gone, the kind changed, and the nine
are **one** cause rather than nine — so the next pass has a single question to answer, not a
file to re-read.
