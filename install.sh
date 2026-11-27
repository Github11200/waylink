#!/usr/bin/env bash
set -euo pipefail

for command in git uv; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "Error: $command is required." >&2
    if [ "$command" = uv ]; then
      echo "Install uv: https://docs.astral.sh/uv/getting-started/installation/" >&2
    fi
    exit 1
  fi
done

destination="${INSTAGRAPH_INSTALL_DIR:-$HOME/instagraph}"
if [ -e "$destination" ]; then
  echo "Error: $destination already exists. Choose another path with INSTAGRAPH_INSTALL_DIR." >&2
  exit 1
fi

git clone -- https://github.com/Github11200/instagraph.git "$destination"
cd -- "$destination"
echo "Instagraph installed at $destination. Starting the app..."
exec ./start.sh
