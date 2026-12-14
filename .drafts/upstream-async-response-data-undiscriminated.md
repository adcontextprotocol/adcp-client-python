# `core/async-response-data.json` is a 42-branch `anyOf` a consumer cannot select a branch of

## What the bundle states

`core/async-response-data.json` composes 42 branches under `anyOf`. Every branch is a pure
reference — `{"$ref": …, "title": …, "description": …}` — and the 42 references name 42
distinct documents. The node states no `discriminator`.

Measured against bundle 3.3.0, asking each branch's own bundled validator what it requires
of `{}`:

| Property | Branches of 42 that require it |
|---|---|
| `status` | 41 |
| `task_id` | 11 |
| `cache_scope` | 2 |
| `products` | 1 |
| `reason` | 1 |
| `signals` | 1 |

**No property is required by all 42, and no branch requires nothing.** So there is no key a
consumer can read to decide which branch a payload belongs to, and the only remaining method
is to try the branches and keep one that validates.

## Why `status` is not the missing discriminator either

Two reasons, and the second is the one that matters.

First, the one branch of the 42 that does not require `status` is
`media-buy/media-buy-delivery-webhook-result.json`, which requires `media_buy_deliveries`,
`notification_type` and `reporting_period`. It is a delivery webhook result rather than a
task response envelope, so the union mixes two kinds of payload.

Second, and decisively: `status` is not unique across the branches. Classified by the
document each branch references, the 42 are

| Kind of document | Branches |
|---|---|
| A task's async-status payload (`*-async-response-{working,input-required,submitted}.json`) | 23 |
| A task's terminal response (`*-response.json`) | 14 |
| A generic task envelope (`core/compact-task-*.json`) | 3 |
| A task's rejection (`*-rejected.json`) | 1 |
| `media-buy/media-buy-delivery-webhook-result.json` | 1 |

so one `status` value spans a whole column. `submitted` names every one of the submitted
branches and the generic envelope, and `completed` names each of the 14 terminal responses
whose document does not pin another value. Even a `status` keyword complete across all 42
could not pick one branch.

## What a consumer observes

Selecting structurally lands a payload on a branch whose own document refuses it. The
reporter's fixture in adcp#9302 is a failed `create_media_buy` result:

```json
{"confirmed_at": null, "media_buy_id": "", "packages": [], "revision": 1, "status": "failed"}
```

The union root admits it, `media-buy/create-media-buy-response.json` admits it at its
success branch, and `media-buy/get-products-response.json` **refuses** it through an
`if`/`then` chain requiring `errors` on a failed response. A generated model cannot enforce
that chain, so a structural selector reaches `#/anyOf/0` — `get-products-response.json` —
and the consumer receives a `GetProductsResponse` for a `create_media_buy` task.

## The key exists, and it is in the parent document

`core/mcp-webhook-payload.json` states `task_type` and **requires** it. The envelope
therefore already carries the answer the union cannot state, and a consumer that reads it
can select correctly. That is what this SDK does
(`src/adcp/types/async_result_dispatch.py`): it derives `task_type` → branches from the
bundle's own task registry (`index.json`, `schemas[domain].tasks[task].response.$ref`) plus
the bundle's file-naming convention for a task's async-status and rejection documents, and
types the `result` by the envelope's statement rather than by the payload's structure.

A discriminator cannot be added to `core/async-response-data.json` as it stands, because
the key it would name is not in the instance the union grades — `task_type` is a sibling of
`result` on the envelope, not a member of it.

## Suggested direction

Either of these makes the union selectable, and both are breaking enough to want a major:

1. **Carry the task in the result.** Add a required property to every branch naming its
   task, which makes the `anyOf` a discriminated union and lets any validator select in one
   step.
2. **Split the field by task.** Replace `result` on the envelope with a mapping keyed by
   `task_type`, or make the envelope's own `oneOf` pair each `task_type` constant with the
   matching result document, so the existing required `task_type` becomes the
   discriminator it already is in practice.

Until then, every consumer of a webhook `result` reimplements the registry walk above, and a
consumer that does not reimplement it receives wrongly typed results in silence.

## Version trace

Reported against 3.3.0-rc.3 and still present in 3.3.0 GA, which is the bundle every figure
here was measured against. The union's rework is milestoned 4.0 in the adcp repo.
