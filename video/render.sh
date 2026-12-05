#!/usr/bin/env bash
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
python="${PYTHON:-$here/../.venv/bin/python}"
if [[ ! -x "$python" ]] && ! command -v "$python" >/dev/null 2>&1; then
  python=python3
fi
exec "$python" "$here/render.py" "$@"
