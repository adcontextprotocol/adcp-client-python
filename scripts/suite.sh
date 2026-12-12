#!/usr/bin/env bash
# Run a suite and KEEP the run. pytest already writes the files; the only rule is that a
# run never overwrites another one, so the name carries the commit and the clock.
#
#   scripts/suite.sh harness
#   scripts/suite.sh emission
#   scripts/suite.sh sdk
#   scripts/suite.sh sdk tests/test_backward_compat.py      # a subset, still recorded
#
# `make suites-run` runs all three and prints the table, and that is the ONE command to
# reach for; this script is what it calls once per suite.
#
# Everything lands in test-results/runs/<UTC>-<sha>-<suite>.{txt,json,xml}.
# The history is `ls test-results/runs/`. There is no ledger and no index: the filenames
# are the index, and pytest's own --json-report holds every per-test outcome and duration.
#
# **THE `harness` BRANCH IS NAMED AND IS NOT THE DEFAULT, which is the repair of 2026-12-10.**
# `scripts/suites.py` reads a harness run by looking for the `verdicts over N graded pairs`
# line, and only `./verify` writes it. With no branch of its own, `suite.sh harness <path>`
# fell through to the pytest default, ran a pytest file instead, kept a `-harness` run with
# no such line, and `suites.py` DROPPED THE ROW -- so the table printed two suites of three
# and read as though the harness had not been run at all. A suite the runner does not know
# must not be answered by the default branch.
#
# **NO `pipefail` ON THE SUITE ITSELF.** A suite with failures exits non-zero, which is the
# normal case, and the caller running all three must not stop at the first one.
set -uo pipefail
cd "$(dirname "$0")/.."
eval "$(scripts/worktree_env.sh --export)"

suite="${1:?usage: suite.sh <harness|emission|sdk> [pytest args...]}"; shift || true
case "$suite" in
  harness | emission | sdk) ;;
  *)
    echo "suite.sh: unknown suite '$suite'. One of: harness, emission, sdk." >&2
    exit 2
    ;;
esac
# **ONE STAMP FOR A WHOLE `suites-run`, handed in through the environment.**  The harness
# rewrites `src/adcp/types/verify.json`, which is TRACKED, so after it runs the tree is
# modified and every suite behind it stamps itself `-dirty` -- over a clean checkout, and for
# a file the run itself wrote.  Measured 2026-12-11: the harness recorded clean and the
# emission and SDK runs recorded dirty in the same invocation, which reads as three runs of
# three different trees.  `make suites-run` exports `SUITE_STAMP` once, before any suite
# touches anything, so the three runs carry one commit and one verdict about the tree.
if [ -n "${SUITE_STAMP:-}" ]; then
  stamp="$SUITE_STAMP"
else
  stamp="$(date -u +%y%m%d-%H%M)-$(git rev-parse --short=9 HEAD)"
  [ -n "$(git status --porcelain)" ] && stamp="$stamp-dirty"
fi
out="test-results/runs/$stamp-$suite"
mkdir -p test-results/runs

case "$suite" in
  harness)
    # `./verify` and never pytest: the `verdicts over N graded pairs` line it writes is what
    # `scripts/suites.py` reads a harness run from, and nothing else emits it.
    ./verify 2>&1 | tee "$out.txt"
    ;;
  emission)
    make emit-suite 2>&1 | tee "$out.txt"
    # the per-subject reports the emission suite writes are the run; keep them with it
    cp -r test-results/emit/suite "$out.subjects" 2>/dev/null || true
    ;;
  *)
    # **THE SUITE'S SCRATCH LIVES IN THE WORKTREE, NOT ON THE SHARED `/tmp`.**  `/tmp` is a
    # tmpfs with a FIXED 1,048,576 inodes, and five test modules shell out to
    # `python -m build`, each writing 5,516 small schema files. Measured 2026-12-12: inodes
    # reached 97% with blocks at 24%, and nine tests failed with
    # `No space left on device` -- eight builds and one `write_text` of a 300-byte file.
    # `df -h` reads fine throughout, so the failure looks like a code regression and the
    # two-way diff attributes it to whatever is under test.
    #
    # **NOT INSIDE THE WORKTREE, AND NOT UNDER A GROUP-WRITABLE ANCESTOR.**  Two constraints
    # found by breaking the suite twice, and `$HOME` is where they both hold.
    #
    # Under `test-results/` it broke 64 tests that SCAN the repository: a build extracts the
    # package into its scratch, so `test_ci_scope.py`, `test_native_ci.py`,
    # `test_purchase_continuation.py` and `test_migrate_v3_to_v4.py` counted thousands of
    # Python files that are not the repository's.
    #
    # Under `/srv/ws` it broke 57 more, and that one is the SDK enforcing a real security
    # property rather than a quirk: `adcp.compat.sqlite_continuation_store` refuses a
    # database whose parent is group-writable or whose ANCESTOR is group-writable without the
    # sticky bit (`sqlite_continuation_store.py:457-470`). `/srv/ws` is `0o775` and not
    # sticky, so every store under it is refused; `/tmp` is `1777` AND sticky, which is why
    # the default location satisfied the check. `/home/claudeuser` is `0o750`.
    #
    # Each of those tests passes alone, which is how a path-shaped cause reads as flakiness.
    #
    # `--basetemp` EMPTIES the directory it is given, so this is a dedicated path keyed by
    # worktree and suite, never a real one. `TMPDIR` carries the same root to the build
    # subprocesses, which do not inherit pytest's notion of a temp root. The `chmod` is not
    # decoration: the default umask here yields `0o775`, which the check above refuses.
    basetemp="$HOME/.adcp-suite-scratch/$(basename "$(pwd)")/$suite"
    mkdir -p "$basetemp"
    chmod 700 "$HOME/.adcp-suite-scratch" "$HOME/.adcp-suite-scratch/$(basename "$(pwd)")" "$basetemp"
    TMPDIR="$basetemp" python -m pytest "${@:-tests/}" -q -p no:randomly -p no:cacheprovider \
      --basetemp="$basetemp" \
      --timeout=900 --timeout-method=thread -n 8 \
      --junitxml="$out.xml" --json-report --json-report-file="$out.json" \
      2>&1 | tee "$out.txt"
    ;;
esac
echo "kept: $out.*"
