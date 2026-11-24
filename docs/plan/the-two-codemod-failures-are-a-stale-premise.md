# The two codemod failures: the test says `brand` no longer splits, and it does

**MEASURED on 2026-11-24 at trunk `c8087636c`.** `tests/test_migrate_v3_to_v4.py`'s last two
failures — `test_apply_renames_deep_generated_poc_imports` and
`test_dry_run_reports_import_path_renames_without_writing` — are **one stale premise, and the
codemod is behaving correctly.**

## What the test expects, and what happens

```
import adcp.types.generated_poc.brand as brand_mod     expected -> adcp.types.domains.brand
                                                       actual   -> unchanged, flagged
x = adcp.types.domains.core.product.Product            rewritten, as expected
```

The deep attribute path is rewritten. The bare-stem `import … as` is not.

## Why the codemod is right

`adcp.types.generated_poc.brand` is the one documented SPLIT STEM. `v3_to_v4.py`'s own note:
a root discovery schema whose basename collided with a task-schema directory *"split into
`<stem>_discovery` (its own classes) and `<stem>` (the aggregator)"*, and
`_is_split_reference` refuses to rename exactly that shape because the codemod cannot know
which half the consumer meant. Measured:

```python
>>> v3_to_v4._is_split_reference(".brand")
True
>>> v3_to_v4._split_halves("brand")
('adcp.types.domains.brand_discovery', 'adcp.types.domains.brand')
```

So it emits a `flag_private` finding and leaves the line alone — which is the stated contract
for an ambiguous reference, and better than guessing.

## The test's own docstring is the stale part

It reads, verbatim:

> *"`brand` no longer splits. `_split_halves` asks the installed SDK for
> `adcp.types.domains.<stem>_discovery` and **this emission ships no `_discovery` module at
> all**: `brand.json` compiles to the `__init__` of the `adcp.types.domains.brand` PACKAGE
> and the domain's other documents are its submodules. So no reference is left unplaceable
> and nothing is flagged private."*

**That premise is false against this tree**, and the check is one import:

```python
>>> import adcp.types.domains.brand_discovery      # imports
>>> import adcp.types.domains.brand                # imports
```

Both halves ship. So `brand` splits again, `_split_halves` finds both, and the codemod
flags — exactly as it is written to. The test was correct when no `_discovery` module
existed and has not been re-measured since one came back.

## What is owed

Not a codemod change. The two clauses need their expectation moved to today's behaviour:
the bare-stem `.brand` line is FLAGGED and the deep paths are renamed, with the docstring
saying that `brand_discovery` ships rather than that it does not. The assertions
`[f for f in report.flagged if f.kind == "flag_private"] == []` and the
`DEEP_IMPORTS_RENAMED` fixture both encode the false premise and both have to move together.

It is left here rather than rewritten blind because the fixture is a multi-line acceptance
file for issue #1417 and the two clauses share it — and because a test whose premise about
the tree is wrong should be corrected by someone reading the fixture, not by pattern-matching
its expected output to whatever the code now produces. That is how a test stops grading
anything.
