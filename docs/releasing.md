# Releasing adcp

Release Please opens or updates the release PR after a push to `main`. It uses the
release App credential so the release PR receives normal CI. The workflow
normalizes the proposed `pyproject.toml` prerelease version to PEP 440 (a
no-op for stable versions). Review and merge that PR once its required checks
and reviews pass.

Version-only bot release PRs, including betas, run interpreter compatibility
checks and verify the metadata in their built wheel and sdist.

SDK 9 is on the stable channel. The 9.0.0 GA commit removed the
`versioning: prerelease`, `prerelease-type: beta`, and `prerelease: true`
keys from the root package in `release-please-config.json` and ended with
`Release-As: 9.0.0`. Subsequent releases on `main` are stable 9.x versions.
SDK 10 releases are cut from `next`, including the stable `10.0.0`, until
`next` merges into `main`; see
[SDK 10.0.0 shipped from `next`](../RELEASING.md#sdk-1000-shipped-from-next).
While both lines release stable versions, a 9.x release from `main` takes
GitHub's Latest badge from SDK 10 unless it is set back by hand or
`release-please-config.json` sets `"make-latest": false`.

To choose an exact version, the squash commit that lands on `main` must
end its body with a `Release-As: X.Y.Z` footer. The repository squashes with
the branch commit messages as the default body, so check the final message in the merge dialog
before confirming; the PR title and description alone are not parsed.
After re-enabling a disabled Release Please workflow, run it once manually on
`main` to process the current head; subsequent main pushes start it automatically.

The public declaration naming in
[#1401](https://github.com/adcontextprotocol/adcp-client-python/issues/1401) is
resolved: `ProductFormatDeclaration` is a `Format` subclass that reads the root
rules of `core/product-format-declaration.json` on every validation. That keeps
the four things a public-name change had to preserve — the
`canonical_formats_only`/`v1_format_ref` mutual exclusion, credential-key
screening, the explicit legacy projection boundary, and a constructible,
`isinstance`-able type whose `params_as` reaches typed parameters. Typed
`params` attribute access lives on `LegacyProductFormatDeclaration`, the
generated branch union. Make any further public-name changes during beta and
document the migration.

On the merge, Release Please creates the tag and GitHub release, then starts
`release-publish.yml` on `main`. The publish workflow waits for successful CI on
the **exact release commit**, builds the sdist and wheel once, and checks both
with Twine. Its `release-publish` job waits for the environment reviewer. Brian
approves that job to publish the built files to PyPI via Trusted Publishing.
Verify the new version and both files at <https://pypi.org/project/adcp/>.

One-time setup:

- In GitHub Settings → Environments, configure `release-publish` with Brian as
  required reviewer and `main` as its deployment branch.
- In PyPI → adcp → Publishing, add a Trusted Publisher for owner
  `adcontextprotocol`, repository `adcp-client-python`, workflow
  `release-publish.yml`, and environment `release-publish`. The
  `adcp-reporting-storage` project needs the same (see below).
- Keep `IPR_APP_PRIVATE_KEY` in the `release` environment, with `main` and
  `next` as its deployment branches. `release-please.yml` and
  `release-please-next.yml` use it. `IPR_APP_ID` is an organization secret.
  The App needs repository contents and pull-request write access.

## adcp-reporting-storage

`packages/adcp-reporting-storage` is a second Release Please component
(`separate-pull-requests` is on, so it gets its own release PR) that stays on
the beta channel while `adcp` is stable. Its `adcp>=…,<10` floor must name a
published `adcp` release that contains the split (9.0.0 or later); move it
before merging the storage release PR. Its tags carry the component name
(`adcp-reporting-storage-v0.1.0-beta.1`); the root keeps bare `vX.Y.Z` tags.
Only commits that touch `packages/adcp-reporting-storage/` bump it, and the
root package lists that path in `exclude-paths` (Release Please otherwise hands
the root every commit), so a protocol fix in `adcp` does not release the storage
package and a storage fix does not release `adcp`. A commit touching both trees
counts for both. Keep storage changes out of a root `Release-As:` commit, or the
storage package takes that version too. To release only one package, put its
change in its own PR. Always squash-merge: the IPR policy maps each `main`
commit to the PR whose merge commit it is, and a rebase merge leaves earlier
commits with no such PR. Conventional-commit scopes are free text, but
`feat(reporting-storage):` keeps the two changelogs readable.

On a merge, `release-please.yml` queues `release-publish.yml` with
`package=adcp-reporting-storage`; the workflow builds that package's sdist and
wheel from `packages/adcp-reporting-storage` and publishes them through the same
`release-publish` environment approval. The storage wheel's `adcp` floor is
the first `adcp` release of the storage contract it implements
(`adcp_reporting_storage.contract`).
Both publishes run the companion gate (`scripts/check_companion_releases.py`):
the wheel just built is installed beside the published companion in a private
environment and `scripts/companion_smoke.py` must pass there, so a pair whose
storage contracts differ, or whose ledger does not round-trip on PostgreSQL,
never reaches PyPI (#1763).

A storage contract bump releases both packages from one change, and neither
side's companion is on PyPI yet. While the storage floor is newer than every
`adcp` on PyPI, the storage gate smokes the storage wheel with the `adcp` wheel
built from the same release commit, and refuses unless that wheel is the floor
(#1947). Release a contract bump in this order:

1. Merge the `adcp` release PR. Its publish fails at the companion gate,
   because no published storage implements the new contract.
2. Merge the storage release PR, whose floor is that `adcp` version, before any
   later `adcp` release PR. Its gate smokes it with the same-commit `adcp`
   wheel, and it publishes.
3. Re-run the failed `adcp` publish. The gate now finds the published storage
   of its contract.

[RELEASING.md](../RELEASING.md) has the full sequence for `next`.

One-time setup, before the first storage release:

- In PyPI, add a **pending** Trusted Publisher for a new project named
  `adcp-reporting-storage` (owner `adcontextprotocol`, repository
  `adcp-client-python`, workflow `release-publish.yml`, environment
  `release-publish`). A pending publisher creates the project on first upload;
  without it the publish job fails and the `adcp` release is unaffected.
- The first release PR bumps `0.1.0-beta.0` (the manifest's bootstrap value,
  never published) to `0.1.0-beta.1`. Check the PR's `pyproject.toml` version
  was normalized to `0.1.0b1` the same way the root is.

If publication fails, fix the cause and rerun `release-publish.yml` for the same
release SHA and tag. PyPI will reject files it has already accepted; check its
published file list before rerunning a partial upload. Do not create another
release PR to retry publication.
