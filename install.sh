#!/usr/bin/env bash
set -euo pipefail

for command in curl tar; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "Error: $command is required." >&2
    exit 1
  fi
done

destination="${WAYLINK_INSTALL_DIR:-${INSTAGRAPH_INSTALL_DIR:-$HOME/waylink}}"
bin_dir="${HOME}/.local/bin"
if [ -e "$bin_dir/waylink" ] || [ -L "$bin_dir/waylink" ]; then
  echo "Error: $bin_dir/waylink already exists; refusing to overwrite it." >&2
  exit 1
fi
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
destination="$PWD"
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv inside $destination/.local/bin..."
  mkdir -p .local/bin
  curl -fsSL https://astral.sh/uv/install.sh -o "$archive"
  UV_INSTALL_DIR="$PWD/.local/bin" UV_NO_MODIFY_PATH=1 sh "$archive"
fi
mkdir -p -- "$bin_dir"
ln -s -- "$destination/start.sh" "$bin_dir/waylink"
echo "Waylink installed at $destination."
echo "Type waylink to run the program."
case ":$PATH:" in
  *":$bin_dir:"*) ;;
  *) echo "Add $bin_dir to your PATH, then open a new terminal to use waylink." ;;
esac
rm -f -- "$archive"
trap - EXIT
