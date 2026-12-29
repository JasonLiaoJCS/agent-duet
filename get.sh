#!/usr/bin/env sh
# Agent Duet: download (or update) and install in one step.
#   curl -fsSL https://raw.githubusercontent.com/JasonLiaoJCS/agent-duet/main/get.sh | sh
# Options after "sh -s --", for example:  ... | sh -s -- --default-mode work
set -e
DIR="${AGENT_DUET_DIR:-$HOME/agent-duet}"
command -v git >/dev/null 2>&1 || { echo "git is needed. Install git, then run this again." >&2; exit 1; }
if [ -d "$DIR/.git" ]; then
  echo "Updating $DIR ..."
  origin=$(git -C "$DIR" remote get-url origin)
  changes=$(git -C "$DIR" status --porcelain --untracked-files=normal)
  if ! printf '%s\n' "$origin" | grep -Eiq '^(https://github[.]com/|git@github[.]com:|ssh://git@github[.]com/)JasonLiaoJCS/agent-duet([.]git)?/?$' ||
     [ "$(git -C "$DIR" branch --show-current)" != main ] || [ -n "$changes" ]; then
    echo "Expected a clean Agent Duet main checkout. Set AGENT_DUET_DIR to a fresh directory." >&2
    exit 1
  fi
  git -C "$DIR" pull --ff-only origin main
  local_sha=$(git -C "$DIR" rev-parse HEAD)
  upstream_sha=$(git -C "$DIR" rev-parse FETCH_HEAD)
  if [ "$local_sha" != "$upstream_sha" ]; then
    echo "Local commits differ from the official release. Nothing was installed." >&2
    exit 1
  fi
else
  echo "Downloading Agent Duet to $DIR ..."
  git clone --depth 1 https://github.com/JasonLiaoJCS/agent-duet.git "$DIR"
fi
# 4.0 defaults to --auto-update on. Omitting it preserves a previous opt-out.
# Read the sign-in question from the terminal even though this script arrived through a pipe.
if (: < /dev/tty) 2>/dev/null; then
  sh "$DIR/agent-duet/install.sh" "$@" < /dev/tty
else
  sh "$DIR/agent-duet/install.sh" --no-login-prompt "$@"
fi
