# The two unexamined failures: both are the code, and neither is the decision

Two of the SDK suite's seventeen failures had no owner. Both were read against the decision
index first, then the document through `_refuse_at`, then the class. **Both are code
defects, and in both cases a recorded decision is what makes them defects rather than
opinions.** Neither is a stale test.

Read at trunk `2d557e2c8` under this worktree's private environment from
`scripts/worktree_env.sh`. No repair is applied; the diffs below are for the owning lanes.

---

## Failure 1 — `frequency_cap`: the class accepts the null, remembers it, then erases it

`tests/test_rc3_media_buy_runtime.py::test_the_store_patch_shape_drops_unset_and_keeps_explicit_nulls`
→ `assert cleared["frequency_cap"] is None` → `KeyError: 'frequency_cap'`

### The document and the pointer

Found through the field's own `__adcp_schema__`, not by searching for the word:
`UpdateMediaBuyRequest.__adcp_schema__` is
`SchemaRef(document='media-buy/update-media-buy-request.json', pointer='#')`, so the node is
**`media-buy/update-media-buy-request.json#/properties/frequency_cap`**.

### What the document states there

```json
{"anyOf": [{"$ref": ".../core/media-buy-frequency-cap.json"}, {"type": "null"}]}
```

and its description, verbatim: *"Replace the hard MediaBuy-level frequency cap; **null
removes it**."* The document's `required` is `['idempotency_key', 'account',
'media_buy_id']`, so the property is optional.

Through `_refuse_at`, which resolves the conjunction including the top-level `allOf` over
`core/version-envelope.json`:

| payload | document's answer |
|---|---|
| `frequency_cap: null` | **admits** |
| `frequency_cap` omitted | **admits** |

So the node admits `null` and absence as two legal payloads, and the document's own
description gives them **different meanings**: absent is "leave it alone", null is "remove
it". That is the brief's deciding question answered — null is meaningful here.

### What the class does

The marker was read through the predicates and never from the `exclude_if` identity, which
`CLAUDE.md` warns is one object shared by two opposite facts:

| reading | value |
|---|---|
| `omits_null` (`OmittedNotNull`: null refused) | `False` |
| `omits_none` (`OmittedWhenNone`: null admitted, dump omits `None`) | **`True`** |

`OmittedWhenNone` is the correct marker: the document does admit `null`. The validation half
behaves:

```
strict_validate({..., "frequency_cap": None})  ->  ACCEPTED
model_fields_set contains "frequency_cap"      ->  True
```

The serialisation half then erases it, under **every** dump setting, including the exact
kwargs the caller asks for:

| dump call | key present |
|---|---|
| `model_dump(mode="json", exclude_unset=True, exclude_none=False, by_alias=False)` | **False** |
| `model_dump(mode="json", exclude_unset=True)` | False |
| `model_dump(mode="json")` | False |

The cause is the field-level `exclude_if=_is_absent`, which pydantic 2.13.5 applies
unconditionally — `exclude_none=False` does not override it.

### Which side is wrong

**The code.** And the caller is already correct:
`adcp/decisioning/handler.py:_to_store_dict` asks for exactly the right thing and documents
why — *"Explicit nulls survive where the schema admits `null`... the two states are
different commands and `exclude_unset` is what tells them apart."* The type layer defeats
its own caller.

This is the shape `CLAUDE.md` names: where a check reports a decision as a failure, the
defect is the missing **declaration**, never the decision. Decision index line 245 reads
*"Serialisation keys on `required`... an optional one is omitted whatever its type
admits."* That rule is right in general and has **no exception for a node whose document
gives `null` a meaning**, and this node is one. The missing exception is the defect — the
test is asserting a command the document defines.

### The repair, one line

`OmittedNotNull` keeps `exclude_if=_is_absent`, because there `None` genuinely is absence.
`OmittedWhenNone` must not, because there `None` is a value the caller supplied:

```diff
-#: both markers share one exclusion object
-exclude_if=_is_absent
+#: OmittedWhenNone only: let exclude_none/exclude_unset decide, so a null the caller
+#: SUPPLIED survives while a field never mentioned stays absent.
+# (no exclude_if on a field where omits_none(field) is True)
```

The default path is unchanged: `AdCPBaseModel.model_dump` already defaults
`exclude_none=True`, so an unsupplied `None` is still omitted. Owning lane: whichever holds
the emitter and `src/adcp/types/_base.py`.

---

## Failure 2 — the server stamps `completed` on an errors-only response the document pins to `failed`

`tests/test_account_v3_wire.py::test_sync_creatives_authorization_required_can_name_publisher_identity`

Its assertion text is not in the run log because the failure is in the call, not an assert:

```
ValidationError: 4 validation errors for SyncCreativesResponse
  creatives  #/oneOf/0 (SyncCreativesSuccess): Field required
  status     #/oneOf/1 (SyncCreativesError): Input should be 'failed'   [input 'completed']
  task_id    #/oneOf/2 (SyncCreativesResponseSubmitted): Field required
  status     #/oneOf/2: Input should be 'submitted'                     [input 'completed']
```

### The document and the pointer

**`creative/sync-creatives-response.json#/oneOf/1`** (`SyncCreativesError`). The published
document states only `required: ['errors']` there and no `status`. The applied schema adds
it, and the addition is **ours**: `patches/ejmg`, entry
`creative/sync-creatives-response.json` `/oneOf/1`, keyword `allOf`, value
`[{"properties": {"status": {"type": "string", "const": "failed"}}}]`.

That entry is a recorded decision with its defect, its ask
(`adcontextprotocol/adcp#ejmg`), and a `why_this_value` naming four sibling precedents. Its
stated defect: the envelope requires `status` on every branch, the union pins it on some
branches and leaves the rest to a nine-member enum, so *"a developer building this branch
must name one of nine members and the document says which one at none of them."* Across the
set: **16 additions over 8 documents, 10 pinning `completed` and 6 pinning `failed`.**

### What the document states, and what the class does

| | document | class |
|---|---|---|
| `#/oneOf/0` success | requires `creatives`, `status` pinned `completed` | `SyncCreativesSuccess` the same |
| `#/oneOf/1` error | requires `errors`, `status` pinned **`failed`** | `SyncCreativesError.status: Literal['failed']` |
| `#/oneOf/2` submitted | requires `status`, `task_id`; `status` pinned `submitted` | the same |

So the class matches the document exactly. Asked directly:

| payload | `_refuse_at` (document) | `strict_validate` |
|---|---|---|
| `{status: "failed", errors: [...]}` | **admits** | **accepts** |
| `{status: "completed", errors: [...]}` | refuses, `const 'failed'` | refuses |

### Which side is wrong

**The code, and not the test** — which is the opposite of what the symptom suggests.

The test does not hand-write `completed`. It calls `_with_envelope`, which applies the
server's own `adcp.server.mcp_tools._normalize_response_envelope`, and its docstring says
why: hand-writing the key *"is a category error that only parsed while the envelope's half
of the conjunction was dropped."* The test is grading the path a buyer's bytes travel.

That normaliser stamps the status without ever reading `errors`
(`src/adcp/server/mcp_tools.py:165-171`):

```python
if uses_task_status_envelope(method_name) and "status" not in result and "task_id" not in result:
    if not (is_sync_media_buy_success and not _is_adcp_31_or_newer(adcp_version)):
        result["status"] = "completed"
```

So the SDK's own server path emits `{"errors": [...], "status": "completed"}` for an
errors-only response — a payload the document refuses at **six** error branches that
`patches/ejmg` pinned to `failed`:

```
creative/get-creative-features-response.json#/oneOf/1
creative/sync-creatives-response.json#/oneOf/1
media-buy/build-creative-response.json#/oneOf/4
media-buy/create-media-buy-response.json#/oneOf/1
media-buy/sync-audiences-response.json#/oneOf/1
media-buy/update-media-buy-response.json#/oneOf/1
```

The normaliser predates `ejmg`. The patch set narrowed the document and the envelope default
was not brought along with it, which is the whole defect.

### The repair, one line

```diff
-        result["status"] = "completed"
+        result["status"] = "failed" if result.get("errors") else "completed"
```

That is minimal and correct for the six branches above, because each pairs `required:
['errors']` with `const: 'failed'` and no success branch in the set requires `errors`.
**Whether it generalises to every task-status method is the owning lane's call**, since each
union names its own success key; the six documents are the measured population.

### One thing the test should still change, and it is not the failure

The test grades through `TypeAdapter(SyncCreativesResponse).validate_python`, a bare
adapter, where the brief and `CLAUDE.md` both say wire behaviour is `strict_validate`'s
question. Here the two agree — `strict_validate` refuses the same payload for the same
reason — so the verdict stands either way. The instrument should still move, so the next
reader is asking the right object.

---

## Summary

| failure | document and pointer | which side | repair |
|---|---|---|---|
| 1 | `media-buy/update-media-buy-request.json#/properties/frequency_cap` — `anyOf` with `{"type":"null"}`, *"null removes it"* | **the code**: `OmittedWhenNone`'s `exclude_if` erases a supplied null | drop `exclude_if` where `omits_none(field)` |
| 2 | `creative/sync-creatives-response.json#/oneOf/1` — `patches/ejmg` pins `status: "failed"` | **the code**: `_normalize_response_envelope` stamps `completed` without reading `errors` | `"failed" if result.get("errors") else "completed"` |

Neither failure is a decision reported as a defect, and neither is a stale test. In failure
1 the decision (index line 245) is sound and lacks an exception the document demands; in
failure 2 the decision (`patches/ejmg`) is sound and the server was never updated to it.
