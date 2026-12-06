# A paused `get_products` response cannot validate against its own response schema: `reason` and `suggestions` are forbidden on every status but `rejected`

## The problem

`media-buy/get-products-response.json` forbids `reason` and `suggestions` whenever `status` is
anything other than `"rejected"`. The clause was written to keep them off a **completed**
response. But `status` here is the full nine-value `enums/task-status.json`, so the guard also
hits `input-required` — the one state whose own published envelope,
`media-buy/get-products-async-response-input-required.json`, **declares both of those fields.**

Result: a seller who pauses a product search to ask the buyer a question emits a payload that
one document of the bundle publishes and another refuses.

## The use case

A buyer sends a brief with a $5k budget. The seller's floor is $20k, so instead of declining
outright it pauses and asks for a higher budget — that is what `input-required` is for, and
`get_products`'s own `async_response_schemas` publish the envelope for saying it:

```json
{"adcp_version": "3.2",
 "status": "input-required",
 "reason": "BUDGET_REQUIRED",
 "suggestions": ["Raise the budget floor to $20,000", "Widen the flight to Q2"],
 "partial_results": []}
```

`reason: "BUDGET_REQUIRED"` is not invented — `get-products-async-response-input-required.json`
is the only place in the bundle that defines the two reason codes:

```json
"reason": {"type": "string", "enum": ["CLARIFICATION_NEEDED", "BUDGET_REQUIRED"],
           "description": "Reason code indicating why input is needed"},
"suggestions": {"type": "array", "items": {"type": "string"},
                "description": "Suggested values or options for the required input"}
```

## What happens

| that payload asked of | answer |
|---|---|
| `media-buy/get-products-async-response-input-required.json` — the document `manifest.json` lists under `async_response_schemas` | **accepts** |
| `core/async-response-data.json` — the webhook union | **accepts** |
| `media-buy/get-products-response.json` — the document `manifest.json` names as `response_schema` | **REFUSES** |

Two refusals, from two independent clauses:

```json
// #/allOf/2  -- forbids reason/suggestions unless status is "rejected"
{"if":   {"properties": {"status": {"not": {"const": "rejected"}}}, "required": ["status"]},
 "then": {"not": {"anyOf": [{"required": ["reason"]}, {"required": ["suggestions"]}]}}}

// #/else/else/else  -- the "Standard response" arm, which every non-terminal status falls to
{"description": "Standard response: products[] MUST be present and cache_scope MUST declare …",
 "required": ["products", "cache_scope"]}
```

The second is why the payload would be refused even with no `reason` at all: a paused search
has no `products` yet, by definition.

## Why it is wrong rather than strict

The document's own property descriptions say what the guard is for:

> `reason`: *"Buyer-facing market explanation **required only on the GetProductsRejected
> arm**."*
> `suggestions`: *"Actionable alternatives **available only on the GetProductsRejected
> arm**."*

The intent is "not on a success". But `rejected` is a **commercial outcome** living in the
**lifecycle** enum, so `status != "rejected"` is true of `completed` *and* of `working`,
`input-required`, `submitted`, `auth-required`, `canceled` and `unknown`. One key is being
asked two questions, and the guard catches five states it was not aimed at.

And the bundle itself says those five are not this document's business —
`core/async-response-data.json`:

> *"**For completed/failed statuses, use the main task response schema. For rejected
> get_products outcomes and working/input-required/submitted statuses, use the status-specific
> schemas.**"*

So `#/allOf/2` is the response document legislating about states it delegates.

## Suggested fix

Name the statuses whose body this document defines, instead of the complement of one of them:

```diff
- {"if":   {"properties": {"status": {"not": {"const": "rejected"}}}, "required": ["status"]},
+ {"if":   {"properties": {"status": {"enum": ["completed", "failed"]}}, "required": ["status"]},
    "then": {"not": {"anyOf": [{"required": ["reason"]}, {"required": ["suggestions"]}]}}}
```

| payload | today | after |
|---|---|---|
| `input-required` + `reason` + `suggestions` | refused | **accepted** |
| `canceled` + `reason` | refused | **accepted** |
| `completed` + `reason` | refused | refused |
| the `rejected` arm | accepted | accepted |

Two notes on the shape of it:

- **Please don't fix it by adding `input-required` to the `not`.** That restates the bug with
  one more hole patched, and the next in-flight status walks into it. It matters more after 3.3
  than it did in 3.2 — see *3.3 widened the compact documents back* below.
- **Deleting the clause is not an alternative.** It is the only keyword in the document refusing
  `{"status": "completed", "products": [], "cache_scope": "public", "reason": "we declined"}` —
  a completed response wearing the rejection explanation.

And the second clause is a separate decision, which is why this is filed as one issue and not
two: scoping `#/allOf/2` still leaves `{"status": "input-required"}` refused by
`#/else/else/else`. If `async-response-data.json`'s sentence is the intent, the cleaner outcome
may be for this document to **narrow `status` to the four statuses it describes** — which is
what `request-proposals-response.json` did in 3.2 — and let `async_response_schemas` carry the
rest. Scoping one clause and leaving the other leaves the document saying the in-flight states
are its business for `required` and not for `reason`.

---

The rest of this is evidence, in case any of the above is contested.

## Who this reaches today

Every validating layer routes in-flight payloads to the per-status document, which is why a
three-release-old defect in the most-used discovery task has no report. The TypeScript SDK
(`@adcp/sdk`, ajv-backed, `responses: "warn"` on by default) does it in
`schema-validator.js:397`:

```js
function selectResponseVariant(payload) {
  if (status === "submitted")      return "submitted";
  if (status === "working")        return "working";
  if (status === "input-required") return "input-required";
  return "sync";                  // the response document
}
```

**But that covers three of the nine statuses.** `canceled`, `auth-required`, `unknown` and
`failed` route to the response document, and there the clause fires:

```
{"status": "canceled", "reason": "buyer aborted"}  ->  invalid: "reason cannot be set here"
```

That message is not ajv's — it comes from `expandNotErrors` (`schema-validator.js:119`), a
diagnostic expander written for exactly this `not: {anyOf: [{required: [k]}]}` idiom, which
turns ajv's `must NOT be valid` into a per-key sentence. The idiom was understood well enough to
get a pretty-printer; the scope was never revisited.

A generated SDK that routes by `manifest.tools[tool].response_schema` — the documented key —
hits the refusal on the `input-required` path too. That is how this was found.

## Why no test catches it

- **The compliance storyboards have no in-flight `get_products` step.** Across all 451 files of
  the 3.2.8 cache: 143 steps name `get-products-response.json`, 3 name the submitted envelope,
  and every one of the seven `input-required` mentions is prose. `get_products_async.yaml`
  forces the `submitted` arm and names the per-status document at all three of its steps.
  `async_response_schemas` is read by `scripts/build-schemas.cjs` and by no test.
- **The test named for this clause only builds `completed` and `rejected`.**
  `tests/rejection-arm-mutual-exclusion.test.cjs`'s single non-`rejected` witness is
  `{status: "completed", products: [], cache_scope: "public", reason}`, which already satisfies
  the `else` chain — so the over-breadth is invisible to it.
- **The one test that walks both response roots and status bodies scopes the subject out by
  design.** `tests/response-envelope-composition.test.cjs`, rule 4: *"The node's body-field
  declarations are reduced to `{}` unless they pin a discriminator, so the vectors grade how the
  node treats envelope fields, not body-field contents."* `reason` and `suggestions` are body
  fields. No test anywhere conjoins a per-status sibling with its response document.
- **The webhook union hides it.** `core/async-response-data.json` holds the response document
  and the per-status envelopes at sibling `anyOf` positions, so a consumer validating the union
  sees nothing wrong.

The request side of this seam has the same gap: #7403 §6 found that no storyboard grades a
legacy-to-compact field projection either.

## Version trace

The clause, the typed `rejected` arm, the compact tasks and the compact-task envelopes all
arrive in one release, and 3.3.0-rc.0 still carries the clause (at `#/allOf/1`):

| version | the `reason`/`suggestions` clause | `get-products-rejected` | compact tasks |
|---|---|---|---|
| 3.0 line | absent | absent | 0 |
| 3.1.0-rc.13 | absent | absent | 0 |
| 3.2.0-beta.0 | **present** | present | 3 |
| 3.2.7 | present | present | 3 |
| 3.3.0-rc.0 | present | present | 3 |

**The in-flight siblings are older than the clause by two minor versions.**
`diff media-buy/get-products-async-response-input-required.json` between 3.0.18 and 3.2.7 is
three `$ref` base rewrites and an `$id` removal — no keyword that constrains an instance
changed, and 3.3.0-rc.0's copy is the same again. That document was authored before `reason`
meant "market explanation" on this tool.

## 3.3 widened the compact documents back, which is why the fix's shape matters

In 3.2 the tasks that superseded `get_products` split the two axes it keeps on one key:

| document | its `status`, in 3.2 | its outcome axis |
|---|---|---|
| `list-products-response.json` | no `status` property at all | `outcome: [listed, unchanged]`, with a `discriminator` |
| `request-proposals-response.json` | `enum: ["completed", "submitted"]` | `outcome: [proposed, products_available, rejected]` |
| `decline-proposals-response.json` | `const: "submitted"` | `results[]` |
| `get-products-response.json` | the full nine-value enum | **`status` itself** |

In 3.3.0-rc.0 those narrow enums are gone: 23 of 25 `media-buy` response documents inherit the
nine-value enum and only 2 narrow. So the compact family is no longer protected by a narrow
`status` — it is protected by not carrying this guard. A guard keyed on the *complement* of one
status value is unsafe in any document that admits the full enum, and after 3.3 that is nearly
all of them.

## This ruling was already made at 3.1

#4897, *"spec: rename body-level status discriminator on check_governance and
report_plan_outcome (3.1 GA)"*, renamed two body-level `status` discriminators precisely because
they collided with the envelope's. #8553 states the principle in one line:

> *"From 3.1 on, `status` is the task status (`enums/task-status.json`). **The same key can't
> carry both meanings**, so the legacy value can't stay 'present and deprecated'."*

3.2 then added a commercial outcome, `rejected`, to `enums/task-status.json` itself — the same
collision, moved from the body into the shared enum. #8969 measured the broad version of it:
four different properties carry a response's outcome across 92 response documents, against the
envelope's own claim to be *"the single authoritative AdCP response state."* This report is what
that collision costs at one node.

RFC #6035, which the implementing PR closed, asked for something different from what was built:

> *"**`get_products` is already a `status`-discriminated union.**
> `GetProductsResponse | GetProductsAsyncWorking | GetProductsAsyncInputRequired |
> GetProductsAsyncSubmitted`, discriminated by the task-level `status` literal. **Adding a
> rejected arm extends an existing union** rather than introducing discrimination."*

That is a fifth branch of a union **over separate documents** — the shape the TS SDK's
`adcp.d.ts` already has for this tool. The PR instead wrote two `if`/`then` conjuncts into one
document's body, where `allOf` applies them to the other branches' statuses too.

## Two things the narrow fix does not close

- The response document's `suggestions` node is **narrower** than the envelope's:
  `maxItems: 20` and `items.minLength: 1`, against the envelope's unbounded
  `{"type": "string"}`.
- `partial_results`, `percentage` and `current_step` exist at the response document only as
  untyped `additionalProperties: true` passthroughs, so even where it admits an in-flight
  payload it type-checks none of its fields.

Both are the same underlying shape: the document admits nine statuses and describes four.

## Note on the two `reason`s

They are different subjects — a closed reason code on the paused envelope, free text up to 2,000
characters on the rejected arm — but their accepted sets are **nested, not disjoint**:
`{CLARIFICATION_NEEDED, BUDGET_REQUIRED}` is a subset of the root's `reason`. The root's node
already admits both, so there is no type conflict to resolve, and a consumer branching on
`status` to decide what the payload *is* is already branching before it interprets `reason`. If
the ambiguity is unwanted, draft-07 can state it without a rename: an
`if status == "input-required" then reason: {enum: [...]}` conjunct narrows the root's `reason`
per arm, which is strictly more information than the document carries today.

## Related

- **#9302** (mine, open) quotes this clause by pointer, as evidence that
  `async-response-data.json` cannot discriminate a `failed` webhook result. It does not mention
  `input-required` or the per-status envelope — so the clause is sighted and this defect is
  unreported.
- **#9044** (open, "for discussion, not merge") would dissolve the clause by construction —
  bodies-only files plus a generated `oneOf` with `discriminator: {propertyName: status}` —
  without citing this conflict as motivation.
- **#9220** (open) edits both `get-products-response.json` and
  `get-products-async-response-input-required.json`, and leaves the clause untouched.
- Provenance: commit `cac7e69fd` *"feat(media-buy): add get_products rejection outcome"*
  (2026-08-06), PR **#6127**, closing RFC **#6035**. The clause was in the branch's first commit.
- `get_products` is `"deprecated_in": "3.2.0"` with `"superseded_by": ["list_products",
  "request_proposals", "refine_proposals", "decline_proposals"]` — but
  `get-products-request.json` says *"existing get_products payloads remain valid throughout
  3.x"*, which is what makes this worth fixing rather than leaving to deprecation.
