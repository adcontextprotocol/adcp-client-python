# Releasing adcp

See [docs/releasing.md](docs/releasing.md) for the Release Please PR, GitHub
environment approval, and PyPI verification steps on `main`.

## Branches

Each branch carries one spec line. Draft-spec work stays out of stable
releases ([#1525](https://github.com/adcontextprotocol/adcp-client-python/issues/1525)).

| Branch | Carries | Releases |
| --- | --- | --- |
| `main` | Work against the latest ratified AdCP version (3.2.x today) | The current major (9.x), through release-please |
| `release/N.x` (`release/8.x`, `release/7.x`) | Fixes for an older major | Patch releases of that major, from the branch's own release workflow |
| `next` | SDK 10 on AdCP 3.3 (the 3.3.0 GA bundle, agent identity, Web Bot Auth) | Stable SDK 10 releases from `10.0.0` (after `10.0.0-beta.0` to `-beta.27` and `10.0.0-rc.1` to `-rc.9`), from its own release-please configuration, until the ratification merge (see [SDK 10.0.0 shipped from `next`](#sdk-1000-shipped-from-next)) |

Open a PR against the branch that carries the spec it implements. Code written
to an unratified spec (an open adcontextprotocol/adcp PR or a draft) targets
`next`, never `main`.

## Moving changes between branches

- **Fixes land on `main` first.** A maintainer then backports the fix to each
  `release/N.x` that needs it, as a cherry-pick PR
  (`git cherry-pick -x <sha>`) into that branch.
- **`next` takes `main` regularly**, so it doesn't drift. Merge `origin/main`
  into `next` with a true merge: push the merge to `next` directly, or merge
  the sync PR with **Create a merge commit**. Never squash or rebase a sync, or
  every later sync repeats the same conflicts. A forward-port PR (a cherry-pick
  onto `next`) also works for a single urgent fix.
- **Draft-only changes stay on `next`.** If a change is needed only by
  draft-spec code, it never goes to `main`.
- **At ratification, `next` merges into `main`**, and the next major releases
  from `main` (see [Ratification](#ratification)).
- **Labels mark PRs that need a port**: `backport release/8.x` (and so on, one
  per maintained line) and `forward-port next`. Add the label to the merged PR;
  whoever opens the port PR links it back and removes the label. A backport
  action can open the port PRs later; until then this is manual.

### Resolving `main` → `next` merge conflicts

`next` uses separate release files, so release automation conflicts are
limited:

- `CHANGELOG.md`, `release-please-config.json`, and
  `.release-please-manifest.json` belong to `main`. Take `main`'s version; on
  `next` nothing reads them except a test that accepts `main`'s version.
- `CHANGELOG.next.md`, `release-please-config.next.json`,
  `.release-please-manifest.next.json`, and
  `.github/workflows/release-please-next.yml` exist only on `next`. `main`
  never changes them.
- The `[project] version` line in `pyproject.toml` conflicts after both lines
  have released. Keep `next`'s version (`10.0.0` or later).

## Releasing from `next`

`next` has its own release-please setup. The files are separate from `main`'s
so that merges in either direction never change the other line's release flow:

- `.github/workflows/release-please-next.yml` runs on pushes to `next` only,
  with its own concurrency group and `target-branch: next`.
- `release-please-config.next.json` writes `CHANGELOG.next.md`, and since
  the SDK 10.0.0 GA commit its `adcp` package carries no prerelease keys, so
  `next` releases stable versions. `.release-please-manifest.next.json` holds
  `next`'s current version.
- The channel moved from alpha to beta with the AdCP 3.3.0-beta.0 adoption:
  the commit that switched it ends with `Release-As: 10.0.0-beta.0`, so the
  first SDK 10 release is `10.0.0-beta.0` (the earlier `10.0.0-alpha.0`
  proposal, #1533, was closed unreleased). Betas ran to `10.0.0-beta.27`.
- The channel moved from beta to rc ahead of AdCP 3.3 GA: the commit that
  switched it ends with `Release-As: 10.0.0-rc.1`, so the first SDK 10 release
  candidate is `10.0.0-rc.1` (PEP 440 `10.0.0rc1`). Every later release
  increments the rc number (`10.0.0-rc.2`, ...), whatever the commit type.
  Release candidates ran to `10.0.0-rc.9`. A `Release-As:` footer must
  survive the squash: paste it into the squash commit message when merging the
  PR that carries it.
- The channel moved from rc to stable for SDK 10.0.0 GA, once `next` pinned
  the AdCP 3.3.0 GA bundle: the commit that removed `versioning: prerelease`,
  `prerelease-type: rc`, and `prerelease: true` from the `adcp` package ends
  with `Release-As: 10.0.0`. Later releases are stable 10.x versions. A
  release PR that merges before that commit still proposes `10.0.0-rc.N`; don't
  merge one once the GA work has started.
- After release-please opens or updates the release PR, the workflow runs
  `scripts/normalize_pyproject_prerelease --release-prs --target-branch next`
  to rewrite `pyproject.toml` to PEP 440 (`10.0.0rc1`); a stable version such
  as `10.0.0` needs no rewrite, and the step leaves it unchanged. The
  normalizer accepts only `next`'s own release-please branches into `next`.
- When the release PR merges, release-please tags `v10.0.0` (or later),
  creates a GitHub release, and dispatches `release-publish.yml` with
  `--ref next`. That workflow waits for `next`'s CI at the release commit,
  then publishes to PyPI after the `release-publish` environment approval.
  The GitHub release is not a pre-release, and GitHub marks it Latest. On
  PyPI `10.0.0` is the newest stable release, so `pip install adcp` resolves
  to SDK 10; adopters who stay on SDK 9 pin `adcp>=9,<10`. The `10.0.0rcN`
  releases stay on PyPI as pre-releases.

- `next` releases two components, like `main`: `adcp` (`10.0.0-rc.N`) and
  its SDK 10 companion `adcp-reporting-storage` (`0.2.0-beta.N`, tags
  `adcp-reporting-storage-v0.2.0-beta.N`, changelog
  `packages/adcp-reporting-storage/CHANGELOG.next.md`). The root package
  excludes the storage path, so a storage-only commit never releases `adcp`.
  The storage line started with a storage-only commit ending in
  `Release-As: 0.2.0-beta.0`; keep storage changes out of a root `Release-As:`
  commit, or the storage package takes that version too. On `next` the storage
  package's `adcp` floor is the first `adcp` release of the storage contract it
  implements (`adcp>=10.0.0b24,<11` for contract 3), and its ceiling stays
  `<11`. At ratification the range narrows
  to `adcp>=10.0.0,<11` and the storage line continues from `main`.
- The companion gate (`scripts/check_companion_releases.py`, #1605, #1763)
  runs for every publish of either package, from `main` and from `next`. An
  `adcp` publish needs a published `adcp-reporting-storage` whose range
  accepts it **and that works with it**: the workflow installs the wheel it
  just built with that storage release into a private environment and runs
  `scripts/companion_smoke.py`, which refuses a pair whose storage contracts
  differ (`adcp.reporting.ledger.storage_contract` versus
  `adcp_reporting_storage.contract`) and round-trips ledger records on a
  PostgreSQL service. A storage publish is gated the same way against the
  oldest and the newest published `adcp` its own requirement accepts.
- A storage contract bump (#1947) changes both packages in one commit, so
  neither can publish first: the new `adcp` has no published storage of its
  contract, and the new storage's floor is that unpublished `adcp`. The storage
  gate covers this. While the storage floor is newer than every `adcp` on
  PyPI, it smokes the storage wheel with the `adcp` wheel built from the same
  release commit. That wheel is normally the floor. It may also be a later
  `adcp` the storage requirement accepts, when a later `adcp` release PR merged
  before any storage of the new contract published (10.6.1 before a contract 6
  storage): the gate then reads the floor's release tag and refuses unless the
  floor declares the storage contract the storage wheel implements, so the
  floor is still proven to be of that contract. Release in this order:
  1. Raise the storage floor to the first `adcp` version that declares the new
     contract, normally in the PR that bumps the contract. Raising it after
     the `adcp` release PR merges also works.
  2. Merge the `adcp` release PR. Its publish fails at the companion gate (no
     published storage implements the new contract); leave that run.
  3. Merge the storage release PR. Its publish smokes the storage wheel with
     that commit's `adcp` wheel and publishes the storage release.
  4. Re-run the failed `adcp` publish (`gh run rerun <run-id> --failed`), or
     let the next `adcp` release publish. The gate now finds the published
     storage of its contract and smokes the pair.

  Every publish, of either package, also waits for green branch CI at its
  release commit. When CI failed there, re-run the failed CI jobs; a publish
  still waiting picks the green run up, and one that already gave up is re-run
  with `gh run rerun <run-id> --failed`.

One-time setup: add `next` to the `release-publish` environment's deployment
branches (GitHub Settings → Environments). The PyPI Trusted Publisher needs no
change, because it is bound to the `release-publish.yml` file name and the
`release-publish` environment, not to a branch.

## SDK 10.0.0 shipped from `next`

[Ratification](#ratification) below merges `next` into `main` and releases the
new major from `main`. SDK 10.0.0 deviates from that: it ships from `next`, on
the AdCP 3.3.0 GA bundle, right after `@adcp/sdk` 17.0.0, and the
`next` → `main` ratification merge happens later. Until that merge:

- `next` releases stable SDK 10 versions (`10.0.0`, then `10.0.x` / `10.x`)
  through `release-please-next.yml`, and `main` keeps releasing stable 9.x
  versions through `release-please.yml`. Both publish through
  `release-publish.yml` and the `release-publish` environment.
- PyPI resolves `pip install adcp` to the highest stable version, SDK 10. A
  9.x release from `main` doesn't change that.
- GitHub marks each new non-prerelease release Latest by default (release-please
  passes no `make_latest`), so a 9.x release from `main` after 10.0.0 takes
  the Latest badge from SDK 10. Set it back on the SDK 10 release by hand, or
  add `"make-latest": false` to `main`'s `release-please-config.json` while
  this lasts.
- `adcp-reporting-storage` stays on its `0.2.0-beta.N` line from `next`. Its
  range (`adcp>=10.0.0b24,<11`) already accepts `10.0.0`.

What remains:

1. The ratification merge of `next` into `main` (steps below), adjusted for a
   major that already shipped: `main` must not propose `10.0.0` again (the
   `v10.0.0` tag exists, and PyPI refuses the files). Set `main`'s
   `.release-please-manifest.json` root to `next`'s newest release, from
   `.release-please-manifest.next.json`, in the merge, and use no
   `Release-As:` footer unless you pick a later version. `main`'s config is
   already on the stable channel. Fold `CHANGELOG.next.md` into
   `CHANGELOG.md`.
2. Create `release/9.x` from `main`, with its own release-please workflow
   like `release/8.x`'s, before the merge if the 9.x line still needs fixes.
3. Delete the next-only release files: `.github/workflows/release-please-next.yml`,
   `release-please-config.next.json`, `.release-please-manifest.next.json`,
   and `CHANGELOG.next.md`. Move the storage line to `main`, narrowing its
   range to `adcp>=10.0.0,<11`.

## Moving #1502 from `main` to `next` (one time)

#1502 added the experimental AdCP 3.3 identity code to `main`.
The revert PR removes it from `main` before `9.0.0-beta.4` (#1465) ships;
`next` already has the code. The trap: the next time `next` takes `main`, the
revert would come along and delete the identity code from `next`.

Right after the revert merges to `main`, and before anyone else merges `main`
into `next`, record the revert on `next` as merged without applying it:

```sh
git fetch origin
git switch next && git merge --ff-only origin/next
REVERT=$(git log origin/main --format=%H -1 --grep='^revert: move experimental AdCP 3.3 identity')
git merge --no-edit "$REVERT^"     # main up to just before the revert
git merge -s ours "$REVERT" -m "chore: record main's revert of #1502 as merged; next keeps the identity code"
git merge --no-edit origin/main    # the rest of main
git push origin next
```

The `-s ours` merge makes the revert an ancestor of `next` but keeps `next`'s
tree, so later syncs never apply it. Keep these merge commits: push directly
or merge with **Create a merge commit**.

Equivalent alternative: merge `origin/main` into `next` as usual, then
`git revert <REVERT>` on `next` (a revert of the revert). It gives the same
result but reports modify/delete conflicts wherever `next` has changed #1502's
files since, so prefer the `-s ours` sequence.

Use the same procedure for any later change that has to leave `main` but stay
on `next`.

## Ratification

When the draft spec that `next` tracks is ratified:

1. Merge `main` into `next` one last time and make sure `next`'s CI passes.
2. Update `next` to the ratified spec (`src/adcp/ADCP_VERSION`, schemas,
   generated types, and the identity code's experimental markers).
3. On `next`, delete `.github/workflows/release-please-next.yml`,
   `release-please-config.next.json`, `.release-please-manifest.next.json`,
   and `CHANGELOG.next.md`. Set `pyproject.toml`'s version back to `main`'s.
4. Narrow `packages/adcp-reporting-storage`'s `adcp` range to the new major
   (`adcp>=10.0.0,<11`, or the first 10 pre-release `main` will publish) and
   plan that package's adcp-10 release from `main`.
5. Pick `main`'s first version of the new major. Commit it on `next` as a
   conventional commit that ends with a `Release-As:` footer, for example
   `Release-As: 10.0.0` or `Release-As: 10.0.0-beta.0`, and update
   `release-please-config.json`'s channel to match (see `docs/releasing.md`).
   This must be the newest `Release-As:` commit. Release-please uses the
   newest footer it finds, so it overrides `next`'s earlier
   `Release-As: 10.0.0-rc.1`. For SDK 10, which already released `10.0.0`
   from `next`, follow [SDK 10.0.0 shipped from `next`](#sdk-1000-shipped-from-next)
   instead.
6. If the 9.x line still needs fixes, create `release/9.x` from `main`, with
   its own release-please workflow like `release/8.x`'s.
7. Open a PR from `next` into `main` and merge it with **Create a merge
   commit**, so `next`'s history (and the `-s ours` merges above) stays intact.
8. Reset `next` to `main` (or delete it and recreate it when the next draft
   spec starts).
