#!/usr/bin/env bash
# Slim down a PyInstaller onedir bundle by:
#   1. Symlinking duplicate shared libraries (top-level → PyQt6/Qt6/lib/)
#   2. Removing unnecessary build artifacts and unused runtime files
#
# Usage: bash scripts/slim_bundle.sh <path-to-_internal-directory>
set -euo pipefail

INTERNAL_DIR="${1:?Usage: $0 <path-to-_internal-directory>}"

if [ ! -d "$INTERNAL_DIR" ]; then
  echo "ERROR: $INTERNAL_DIR is not a directory" >&2
  exit 1
fi

echo "Slimming bundle at: $INTERNAL_DIR"

# ------------------------------------------------------------------
# 1. Symlink duplicate shared libraries
# ------------------------------------------------------------------
# If a .so* file exists both at _internal/ top level AND under
# PyQt6/Qt6/lib/, keep the one in PyQt6/Qt6/lib/ and replace the
# top-level copy with a relative symlink. This avoids storing the
# same library twice.
if [ -d "$INTERNAL_DIR/PyQt6/Qt6/lib" ]; then
  for f in "$INTERNAL_DIR"/*.so*; do
    [ -e "$f" ] || continue
    [ -L "$f" ] && continue   # already a symlink, skip
    b=$(basename "$f")
    target="$INTERNAL_DIR/PyQt6/Qt6/lib/$b"
    if [ -e "$target" ]; then
      # Only symlink if the files are identical (same inode or same content)
      if cmp -s "$f" "$target"; then
        rm -f "$f"
        ln -s "PyQt6/Qt6/lib/$b" "$f"
        echo "  symlinked: $b -> PyQt6/Qt6/lib/$b"
      fi
    fi
  done
fi

# ------------------------------------------------------------------
# 2. Remove unnecessary build artifacts
# ------------------------------------------------------------------
# PyInstaller egg-info is not needed at runtime
rm -rf "$INTERNAL_DIR/bengal_download_manager.egg-info" 2>/dev/null || true

# Remove __pycache__ directories (regenerated at runtime)
find "$INTERNAL_DIR" -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true

# Remove .pyc files (regenerated at runtime)
find "$INTERNAL_DIR" -type f -name '*.pyc' -delete 2>/dev/null || true

# ------------------------------------------------------------------
# 3. Report
# ------------------------------------------------------------------
echo "Done. Bundle size:"
du -sh "$INTERNAL_DIR"
