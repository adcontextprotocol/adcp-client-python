#!/usr/bin/env bash
#
# Give this worktree a Python environment of its own, so a child process imports this
# tree and not another lane's.
#
# Nine worktrees share one `.venv` by symlink, and its editable `.pth` names ONE of them.
# `pyproject.toml`'s `pythonpath = [".", "src"]` fixes the in-process half of a pytest run.
# It cannot reach a child process: `python -I` ignores `PYTHONPATH` and rebuilds `sys.path`
# from `site-packages`, so an isolated child resolves `adcp` through that `.pth` alone.
# `tests_emit/test_a_child_imports_this_worktree.py` is the guard, and
# `docs/plan/worktree-environment.md` is the reason.
#
# This script writes ONLY under its own environment root, which is outside every
# repository. It refuses to run if the path it is about to write is shared. Do not reach
# for `make bootstrap` instead: that runs `uv run`, which syncs the shared environment and
# repoints the `.pth` for all nine lanes at once.
#
# Usage:
#   scripts/worktree_env.sh            # create or refresh, then print the path
#   eval "$(scripts/worktree_env.sh --export)"   # and put it in this shell
#
set -euo pipefail

usage() {
	cat <<'EOF'
Create this worktree's private Python environment and print its path.

  scripts/worktree_env.sh [--export]

  --export   print `export` lines instead of the bare path, for `eval`
  --path     print the path IF the environment already exists, and create nothing.
             Exits 1 when there is none. For a Makefile, which must ask the question
             on every invocation and must not pay for an answer or cause one.

Environment:
  ADCP_WORKTREE_ENVS       where environments live  (default $XDG_DATA_HOME/adcp-worktree-envs)
  UV_PROJECT_ENVIRONMENT   use this exact path instead of the derived one
EOF
}

EXPORT_ONLY=0
PATH_ONLY=0
case "${1-}" in
-h | --help)
	usage
	exit 0
	;;
--export) EXPORT_ONLY=1 ;;
--path) PATH_ONLY=1 ;;
"") ;;
*)
	printf 'worktree_env.sh: unknown argument %s\n\n' "$1" >&2
	usage >&2
	exit 2
	;;
esac

die() {
	printf 'worktree_env.sh: %s\n' "$1" >&2
	exit 1
}

# ---------------------------------------------------------------------------
# Which worktree am I in, and which environment does it borrow from?
# ---------------------------------------------------------------------------
# Derive the worktree from this script's own location rather than from `$PWD`, so the
# script answers for the tree it is part of however it is invoked.
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
WORKTREE=$(git -C "$SCRIPT_DIR" rev-parse --show-toplevel) ||
	die "$SCRIPT_DIR is not in a git worktree"
WORKTREE=$(realpath "$WORKTREE")

[ -f "$WORKTREE/pyproject.toml" ] ||
	die "$WORKTREE has no pyproject.toml, so it is not this project's checkout"

# The private environment carries this worktree's SOURCE and borrows the shared
# environment's third-party packages read-only. That is the whole trade: the source tree is
# what the defect is about, and a second copy of the dependencies costs 1.4 GB per lane.
SHARED=${ADCP_SHARED_VENV:-$WORKTREE/.venv}
[ -x "$SHARED/bin/python" ] ||
	die "no interpreter at $SHARED/bin/python; set ADCP_SHARED_VENV to an environment that has one"
# Do NOT resolve this interpreter's symlink. `$SHARED/bin/python` points at the
# uv-managed CPython it was built from, and an interpreter invoked through that target
# reports the BASE installation's site-packages -- which holds none of this project's
# dependencies. The unresolved path is what makes `sys.prefix` the shared environment.
SHARED_PYTHON="$SHARED/bin/python"
SHARED_SITE_PACKAGES=$("$SHARED_PYTHON" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
[ -d "$SHARED_SITE_PACKAGES" ] ||
	die "$SHARED_PYTHON reports site-packages at $SHARED_SITE_PACKAGES, which does not exist"
# Resolve the DIRECTORY, which is a different act from resolving the interpreter above.
# `$WORKTREE/.venv` is a symlink to the shared environment, so an unresolved path records
# the borrow as this worktree's own and breaks when the symlink goes. The `.pth` should
# name where the packages actually are.
SHARED_SITE_PACKAGES=$(realpath "$SHARED_SITE_PACKAGES")

# ---------------------------------------------------------------------------
# Where the environment goes, and the refusal that keeps it off a shared path
# ---------------------------------------------------------------------------
# Name it after the worktree AND a digest of its absolute path. Two worktrees with the
# same basename in different parents are different lanes, and a basename alone collides.
ENVS_ROOT=${ADCP_WORKTREE_ENVS:-${XDG_DATA_HOME:-$HOME/.local/share}/adcp-worktree-envs}
LANE="$(basename "$WORKTREE")-$(printf %s "$WORKTREE" | sha256sum | cut -c1-12)"
TARGET=$(realpath -m "${UV_PROJECT_ENVIRONMENT:-$ENVS_ROOT/$LANE}")

# **`--path` ANSWERS AND RETURNS, creating nothing.**  The Makefile has to ask "does this
# worktree have its own interpreter" on every single invocation, so the answer must be free
# and must not have a side effect: a `$(shell ...)` that CREATED an environment would run a
# uv sync during `make help`.  Everything above this point is string work plus one `git
# rev-parse`; the interpreter probes, the refusals and the sync are all below it.
#
# It exits 1 when there is no environment, which is what lets a Makefile fall back with
# `||` instead of parsing output.  It does NOT create one, because a lane that has not run
# this script should keep the shared interpreter and the red guard clause that says so --
# silently conjuring an environment would hide the very defect
# `tests_emit/test_a_child_imports_this_worktree.py` exists to report.
if [ "$PATH_ONLY" = 1 ]; then
	[ -x "$TARGET/bin/python" ] || exit 1
	printf '%s\n' "$TARGET"
	exit 0
fi

# `realpath -m` always answers with an absolute path, so the only shapes left to refuse are
# the roots an environment must never be written directly into.
case "$TARGET" in
/ | /home | /srv | /usr | /tmp | /var) die "refusing to write an environment at $TARGET" ;;
esac

# Refuse any path inside a repository. A `.venv` inside a worktree is reachable from every
# other worktree through the shared `.pth`, and an environment inside the git common dir
# travels with the repository -- both are the failure this script exists to end.
refuse_if_inside() {
	local parent=$1 why=$2
	[ -n "$parent" ] || return 0
	parent=$(realpath -m "$parent")
	case "$TARGET/" in
	"$parent"/*) die "refusing to write to $TARGET: it is inside $parent ($why)" ;;
	esac
	[ "$TARGET" != "$parent" ] || die "refusing to write to $TARGET ($why)"
}

while read -r _ root; do
	[ -n "$root" ] && refuse_if_inside "$root" "a git worktree"
done < <(git -C "$WORKTREE" worktree list --porcelain | grep '^worktree ')

refuse_if_inside "$(git -C "$WORKTREE" rev-parse --path-format=absolute --git-common-dir)" "the git common dir"
refuse_if_inside "$SHARED_SITE_PACKAGES" "the shared environment's site-packages"
refuse_if_inside "$(realpath -m "$SHARED")" "the shared environment"

# ---------------------------------------------------------------------------
# Create it, idempotently
# ---------------------------------------------------------------------------
# Build it with the SHARED interpreter, so the private environment is the same Python
# minor version as the site-packages it borrows. Compiled extensions are version-tagged and
# a mismatch fails at import, late and confusingly.
CREATED=reused
if [ ! -x "$TARGET/bin/python" ]; then
	mkdir -p "$(dirname "$TARGET")"
	"$SHARED_PYTHON" -m venv --without-pip "$TARGET"
	CREATED=created
fi

PRIVATE_PYTHON="$TARGET/bin/python"
PRIVATE_SITE_PACKAGES=$("$PRIVATE_PYTHON" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
mkdir -p "$PRIVATE_SITE_PACKAGES"

# One `.pth`, rewritten every run, so the file is a function of this worktree and running
# twice changes nothing. `site` appends each path line in order, which is why this
# worktree's trees come first and the borrowed site-packages comes last.
#
# The shared site-packages goes on as a PLAIN PATH ENTRY and is never handed to
# `site.addsitedir`. `.pth` files execute only in directories that `site` scans, so the
# shared `__editable__.adcp-*.pth` naming another lane is read by nothing here. That is
# what makes the borrow safe rather than a longer way to reach the same sibling.
PTH="$PRIVATE_SITE_PACKAGES/_adcp_this_worktree.pth"
{
	printf '%s\n' "$WORKTREE/src"
	printf '%s\n' "$WORKTREE"
	for extra in "$WORKTREE"/packages/*/src; do
		[ -d "$extra" ] && printf '%s\n' "$extra"
	done
	printf '%s\n' "$SHARED_SITE_PACKAGES"
	# The shared environment's EXECUTABLE `.pth` lines, which are hooks and not paths --
	# `a1_coverage.pth` is how a child process starts measuring coverage. Dropping them
	# silently would be a new silent failure, so carry them, after the path lines so the
	# modules they import resolve. `_virtualenv` is excluded: this environment has its own.
	cat "$SHARED_SITE_PACKAGES"/*.pth 2>/dev/null |
		grep '^import ' | grep -v '^import _virtualenv$' || true
} >"$PTH.tmp"
mv -f "$PTH.tmp" "$PTH"

# ---------------------------------------------------------------------------
# Verify by measurement, in the shape the guard uses
# ---------------------------------------------------------------------------
# `-I` because that is the hard case: it drops `PYTHONPATH` and the user site directory and
# leaves site-packages as the only thing that decides.
SEEN=$("$PRIVATE_PYTHON" -I -c 'import adcp; print(adcp.__file__)') ||
	die "the environment at $TARGET cannot import adcp at all"
case "$SEEN" in
"$WORKTREE"/*) ;;
*) die "a child of $PRIVATE_PYTHON imports $SEEN, which is not under $WORKTREE" ;;
esac

COMPILER=$("$PRIVATE_PYTHON" -I -c 'import codegen; print(codegen.__file__)') ||
	die "the environment at $TARGET cannot import codegen at all"
case "$COMPILER" in
"$WORKTREE"/*) ;;
*) die "a child of $PRIVATE_PYTHON imports $COMPILER, which is not under $WORKTREE" ;;
esac

if [ "$EXPORT_ONLY" = 1 ]; then
	printf 'export UV_PROJECT_ENVIRONMENT=%s\n' "$TARGET"
	printf 'export VIRTUAL_ENV=%s\n' "$TARGET"
	printf 'export PATH=%s/bin:$PATH\n' "$TARGET"
	exit 0
fi

cat >&2 <<EOF
worktree  $WORKTREE
borrows   $SHARED_SITE_PACKAGES  (read-only, third-party packages)
adcp      $SEEN
codegen   $COMPILER
status    $CREATED

Grade through it:  $PRIVATE_PYTHON -m pytest <node id>
In this shell:     eval "\$(scripts/worktree_env.sh --export)"
EOF
printf '%s\n' "$TARGET"
