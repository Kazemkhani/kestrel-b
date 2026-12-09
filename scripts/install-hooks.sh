#!/usr/bin/env bash
# Install a git pre-commit hook that runs scripts/guard.py.
#
# It writes .git/hooks/pre-commit and never sets core.hooksPath, so a global
# hooks folder (for example a machine-wide secret scan) keeps running. If a
# global core.hooksPath is set, git runs only that folder's hooks; then this
# hook is active only if the global pre-commit chains to .git/hooks/pre-commit.
# The script checks that and says plainly when the hook would not run.
set -u
ROOT="$(git rev-parse --show-toplevel)" || exit 1
GIT_DIR="$(git rev-parse --absolute-git-dir)" || exit 1
HOOK="$GIT_DIR/hooks/pre-commit"
mkdir -p "$GIT_DIR/hooks"
cat > "$HOOK" <<'HOOK_EOF'
#!/usr/bin/env bash
# Installed by scripts/install-hooks.sh: run the Silah guard before every commit.
ROOT="$(git rev-parse --show-toplevel)" || exit 1
cd "$ROOT" || exit 1
if command -v uv >/dev/null 2>&1; then
  uv run --quiet python scripts/guard.py || exit 1
else
  python3 scripts/guard.py || exit 1
fi
HOOK_EOF
chmod +x "$HOOK"

LOCAL_PATH="$(git config --local --get core.hooksPath || true)"
GLOBAL_PATH="$(git config --global --get core.hooksPath || true)"
if [ -n "$LOCAL_PATH" ] && [ "$LOCAL_PATH" != ".git/hooks" ] && [ "$LOCAL_PATH" != "$GIT_DIR/hooks" ]; then
  echo "HOOK NOT ACTIVE: this clone sets core.hooksPath to $LOCAL_PATH, so $HOOK never runs"
  exit 1
fi
if [ -z "$LOCAL_PATH" ] && [ -n "$GLOBAL_PATH" ]; then
  GLOBAL_HOOK="${GLOBAL_PATH/#\~/$HOME}/pre-commit"
  if [ ! -x "$GLOBAL_HOOK" ] || ! grep -q ".git/hooks/pre-commit" "$GLOBAL_HOOK"; then
    echo "HOOK NOT ACTIVE: global core.hooksPath ($GLOBAL_PATH) replaces .git/hooks and its pre-commit does not chain to it"
    exit 1
  fi
  echo "note: global core.hooksPath is set; its pre-commit chains to $HOOK"
fi
echo "HOOK INSTALLED"
