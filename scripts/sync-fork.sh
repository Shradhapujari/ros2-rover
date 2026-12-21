#!/usr/bin/env bash
# Bring the fork's main level with the team's main and list local branches
# that have fallen behind. Fast-forward only: it never forces, rebases or
# touches any branch other than main, so it is safe to run at any time.
#
# Usage: scripts/sync-fork.sh
# Env:   UPSTREAM (default upstream), ORIGIN (default origin), BASE (default main)
# Exit:  0 synced, already level, or not a fork (no $UPSTREAM remote);
#        1 refused (diverged or uncommitted changes), or local main left alone
set -euo pipefail

UPSTREAM="${UPSTREAM:-upstream}"
ORIGIN="${ORIGIN:-origin}"
BASE="${BASE:-main}"
UP="$UPSTREAM/$BASE"

cd "$(git rev-parse --show-toplevel)"
# Working straight in the team repo (origin is the team repo, no upstream):
# there is no fork to sync.
if ! git remote get-url "$UPSTREAM" >/dev/null 2>&1; then
  echo "no $UPSTREAM remote: not a fork, nothing to sync"; exit 0
fi
git fetch -q --prune "$UPSTREAM"
git fetch -q --prune "$ORIGIN"

refuse() { echo "refused: $*" >&2; exit 1; }
ref() { git rev-parse -q --verify "$1" || true; }

# Check everything before changing anything.
fork_main="$(ref "refs/remotes/$ORIGIN/$BASE")"
if [ -n "$fork_main" ] && ! git merge-base --is-ancestor "$fork_main" "$UP"; then
  refuse "$ORIGIN/$BASE has commits that $UP does not. Sort it out by hand."
fi
local_main="$(ref "refs/heads/$BASE")"
on_main=0
[ "$(git branch --show-current)" = "$BASE" ] && on_main=1
if [ "$on_main" = 1 ] && [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  refuse "$BASE is checked out with uncommitted changes. Commit or stash them first."
fi

# Fork main on GitHub. A plain push is rejected unless it is a fast-forward.
if [ "$fork_main" = "$(git rev-parse "$UP")" ]; then
  echo "fork:  $ORIGIN/$BASE already level with $UP"
else
  git push -q "$ORIGIN" "refs/remotes/$UP:refs/heads/$BASE"
  echo "fork:  $ORIGIN/$BASE -> $(git rev-parse --short "$UP")"
fi

# Local main.
status=0
if [ -z "$local_main" ]; then
  echo "local: no $BASE branch, skipped"
elif ! git merge-base --is-ancestor "$local_main" "$UP"; then
  echo "local: $BASE has commits that $UP does not; left alone" >&2
  status=1
elif [ "$on_main" = 1 ]; then
  git merge -q --ff-only "$UP"
  echo "local: $BASE -> $(git rev-parse --short HEAD)"
elif grep -qx "branch refs/heads/$BASE" < <(git worktree list --porcelain); then
  echo "local: $BASE is checked out in another worktree; left alone" >&2
  status=1
else
  git fetch -q . "refs/remotes/$UP:refs/heads/$BASE"
  echo "local: $BASE -> $(git rev-parse --short "$BASE")"
fi

# Report only: rebasing a branch under review is the owner's call.
behind_any=0
while read -r branch; do
  [ "$branch" = "$BASE" ] && continue
  counts="$(git rev-list --left-right --count "$UP...$branch")"
  behind="${counts%%[[:space:]]*}"
  ahead="${counts##*[[:space:]]}"
  if [ "$behind" -gt 0 ]; then
    echo "behind $branch: $behind behind, $ahead ahead of $UP"
    behind_any=1
  fi
done < <(git for-each-ref --format='%(refname:short)' refs/heads)
if [ "$behind_any" = 1 ]; then
  echo "to catch one up: git switch <branch> && git rebase $UP"
else
  echo "branches: none behind $UP"
fi

exit "$status"
