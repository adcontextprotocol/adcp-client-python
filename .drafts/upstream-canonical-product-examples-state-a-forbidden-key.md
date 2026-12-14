# Three published canonical product examples state `capability_id`, which their own schema forbids

## What the bundle states

`core/product-format-declaration.json` carries six inline members under `allOf`. The fifth
of them is a prohibition and says why in its own `$comment`:

```json
{
  "$comment": "Canonical-format product declarations use format_option_id; capability_id belongs only to creative-agent build capabilities.",
  "not": { "required": ["capability_id"] }
}
```

So a `ProductFormatDeclaration` stating `capability_id` is refused, whatever else it
carries. The identifier a declaration is meant to use is `format_option_id`, which the same
document states at its root: *"Stable identifier for this declaration within its namespace.
REQUIRED when a product contains multiple declarations with the same `format_kind` and
SHOULD be set on every entry."*

## What the published examples state

`static/examples/products/canonical/*.json` is 14 example products. Three of them state
`capability_id` on a declaration, and the value in every case is the kind of token
`format_option_id`'s own examples list:

| Example product | Declarations refused | `capability_id` values |
|---|---|---|
| `meta_reels_us.json` | 1 | `meta_reels` |
| `nytimes_homepage_mrec.json` | 3 | `nytimes_homepage_image`, `nytimes_homepage_html5`, `nytimes_homepage_3p_tag` |
| `nytimes_homepage_takeover_custom.json` | 1 | `nytimes_homepage_takeover_premium` |

**Five declarations in total.** Checked by handing each declaration to the bundle's own
validator for `core/product-format-declaration.json`, so the refusal is the document's and
not an SDK's reading of it. Each error is the same:

```
{...} should not be valid under {'required': ['capability_id']}
```

None of the three states `format_option_id` at all, so the identifier is not merely
duplicated under the wrong key — it is only under the wrong key.

## This is not new in 3.3

The prohibition is present in every bundle checked:

| Bundle | `allOf` forbids `capability_id` |
|---|---|
| 3.2 | yes |
| 3.3.0-rc.0 | yes |
| 3.3.0-rc.3 | yes |
| 3.3.0 | yes |

So the examples have never been admitted by the schema they illustrate. What changed is
only who notices: a generated model cannot enforce a `not` keyword, so an SDK that types
these examples through its generated classes accepted them silently. One that lowers the
prohibition to a constructor rule refuses them, and the three examples are where it shows.

## Why it matters beyond the examples

The examples are the reference a seller copies when authoring a canonical product. A seller
who follows `nytimes_homepage_mrec.json` publishes three declarations that every conformant
validator refuses, and the failure appears at the buyer rather than at authoring time.

The two keys also mean different things, so this is not a spelling question. `capability_id`
names a creative agent's build capability and `format_option_id` names a declaration within a
product's namespace; a consumer that reads one for the other resolves against the wrong
registry.

## Suggested direction

Rename the key in the three examples, which is what the `$comment` already prescribes:

```diff
-  "capability_id": "nytimes_homepage_image",
+  "format_option_id": "nytimes_homepage_image",
```

`nytimes_homepage_mrec.json` carries three declarations sharing no `format_kind`, and
`format_option_id` is the identifier its own document says SHOULD be on every entry, so the
rename also satisfies the clause the examples were presumably trying to illustrate.

Worth checking the same prohibition against the TypeScript SDK's vendored copies of these
fixtures, which carry the key too.
