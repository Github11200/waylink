#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [ -x "$PWD/.local/bin/uv" ]; then
  export PATH="$PWD/.local/bin:$PATH"
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "Error: uv is required. Install it from https://docs.astral.sh/uv/getting-started/installation/" >&2
  exit 1
fi

exec uv run instagraph
