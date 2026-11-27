#!/usr/bin/env bash
# Run a suite and KEEP the run. pytest already writes the files; the only rule is that a
# run never overwrites another one, so the name carries the commit and the clock.
#
#   scripts/suite.sh sdk
#   scripts/suite.sh emission
#   scripts/suite.sh sdk tests/test_backward_compat.py      # a subset, still recorded
#
# Everything lands in test-results/runs/<UTC>-<sha>-<suite>.{txt,json,xml}.
# The history is `ls test-results/runs/`. There is no ledger and no index: the filenames
# are the index, and pytest's own --json-report holds every per-test outcome and duration.
set -euo pipefail
cd "$(dirname "$0")/.."
eval "$(scripts/worktree_env.sh --export)"

suite="${1:?usage: suite.sh <sdk|emission> [pytest args...]}"; shift || true
stamp="$(date -u +%y%m%d-%H%M)-$(git rev-parse --short=9 HEAD)"
[ -n "$(git status --porcelain)" ] && stamp="$stamp-dirty"
out="test-results/runs/$stamp-$suite"
mkdir -p test-results/runs

case "$suite" in
  emission)
    make emit-suite 2>&1 | tee "$out.txt"
    # the per-subject reports the emission suite writes are the run; keep them with it
    cp -r test-results/emit/suite "$out.subjects" 2>/dev/null || true
    ;;
  *)
    python -m pytest "${@:-tests/}" -q -p no:randomly -p no:cacheprovider \
      --timeout=900 --timeout-method=thread -n 8 \
      --junitxml="$out.xml" --json-report --json-report-file="$out.json" \
      2>&1 | tee "$out.txt"
    ;;
esac
echo "kept: $out.*"
