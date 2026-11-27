#!/usr/bin/env bash
set -euo pipefail

for command in curl tar; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "Error: $command is required." >&2
    exit 1
  fi
done

destination="${WAYLINK_INSTALL_DIR:-${INSTAGRAPH_INSTALL_DIR:-$HOME/waylink}}"
if [ -e "$destination" ]; then
  echo "Error: $destination already exists. Choose another path with WAYLINK_INSTALL_DIR." >&2
  exit 1
fi

archive="$(mktemp "${TMPDIR:-/tmp}/waylink.XXXXXXXX")"
trap 'rm -f -- "$archive"' EXIT
curl -fsSL https://github.com/Github11200/waylink/archive/refs/heads/main.tar.gz -o "$archive"
mkdir -p -- "$(dirname -- "$destination")"
mkdir -- "$destination"
tar -xzf "$archive" --strip-components=1 -C "$destination"
cd -- "$destination"
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv inside $destination/.local/bin..."
  mkdir -p .local/bin
  curl -fsSL https://astral.sh/uv/install.sh -o "$archive"
  UV_INSTALL_DIR="$PWD/.local/bin" UV_NO_MODIFY_PATH=1 sh "$archive"
fi
echo "Waylink installed at $destination. Starting the app..."
rm -f -- "$archive"
trap - EXIT
exec ./start.sh
