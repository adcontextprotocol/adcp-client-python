# Six `*-async-response-working.json` documents are byte-identical apart from title and description

## What the bundle states

In bundle 3.2, six documents under `media-buy/` carry the same body. Strip `title`,
`description`, `examples`, `$comment`, `deprecated` and `$schema`, and they are
byte-identical:

- `media-buy/accept-proposal-async-response-working.json`
- `media-buy/buy-products-async-response-working.json`
- `media-buy/control-media-buy-async-response-working.json`
- `media-buy/decline-proposals-async-response-working.json`
- `media-buy/refine-proposals-async-response-working.json`
- `media-buy/request-proposals-async-response-working.json`

The whole difference between any two of them is four lines, and both keywords are
annotations:

```diff
- "description": "Bounded working progress payload for accept_proposal.",
- "title": "Accept Proposal - Working"
+ "description": "Bounded working progress payload for buy_products.",
+ "title": "Buy Products - Working"
```

No keyword that constrains an instance differs. A validator cannot tell the six apart, so
any instance one of them admits, all six admit.

## This is not the whole family, which is what makes it look unintended

`get-products-async-response-working.json` and `sync-catalogs-async-response-working.json`
keep bodies of their own throughout. So a per-operation working payload *can* differ, and
two of them do. These six do not.

## Version trace

Measured over the cached bundles:

| Version | Files | Distinct bodies | Largest identical group |
|---|---|---|---|
| 3.0 | 5 | 5 | 1 — every one distinct |
| 3.1 | 5 | 3 | 3 (`build-creative`, `create-media-buy`, `update-media-buy` converge) |
| 3.2.0-beta.0 → 3.2 | 11 | 4 | 6 |

The original five genuinely differed at 3.0 and three of them converged at 3.1. The six
above are different: they appear in the 3.2 line and are identical to one another from
their first release. They were not differentiated and later flattened — six copies arrived
at once.

## What it costs a generator

A code generator keyed on documents emits one type per document, so the six become six
public names for one shape. In the Python SDK they are `AcceptProposalWorking`,
`BuyProductsWorking`, `ControlMediaBuyWorking`, `DeclineProposalsWorking`,
`RefineProposalsWorking` and `RequestProposalsWorking` — six classes a consumer must choose
between with nothing in the schema to choose on.

It also makes "which document is this node restating?" unanswerable. A nested node whose
body equals one of the six equals all six, so a tool resolving a restatement to its source
document has no single answer. Across bundle 3.2 there are 14 such groups covering 44
documents, and 61 nested nodes land on an ambiguous key.

## Two readings, and either is fine to confirm

1. **The six are meant to be one subject.** Then one document states the shape and the six
   are aliases.
2. **The six are meant to differ** and the distinguishing keyword is missing — most likely
   a `const` on the task or operation name, which would also make them discriminable.

## Suggested shape if they are one subject

Keep a per-operation document so a caller still has a name to refer to, and state the
shared shape once:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Accept Proposal - Working",
  "description": "Bounded working progress payload for accept_proposal.",
  "allOf": [{ "$ref": "async-response-working.json" }]
}
```

That states the subject once, keeps each operation's name and prose, lets any one of them
diverge later by adding a keyword beside the `$ref`, and gives a generator a single type to
emit with six names bound to it.

## How to reproduce

```
strip = {"title", "description", "examples", "$comment", "deprecated", "$schema"}
# recursively drop those keys, then compare the six documents' bodies
```
