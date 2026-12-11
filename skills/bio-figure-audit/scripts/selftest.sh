#!/usr/bin/env bash
# Runs the bio-figure-audit synthetic self-test suite.
# Pass --which-python to print the detected Python interpreter containing cv2 + skimage + scipy + matplotlib.
set -euo pipefail
cd "$(dirname "$0")"

find_python() {
  local candidates=()
  if [[ -n "${BIO_AUDIT_PYTHON:-}" ]]; then
    candidates+=("$BIO_AUDIT_PYTHON")
  fi
  [[ -x "$HOME/.venvs/bio-figure-audit/bin/python" ]] && candidates+=("$HOME/.venvs/bio-figure-audit/bin/python")
  command -v python3 >/dev/null 2>&1 && candidates+=("$(command -v python3)")
  for base in "$HOME/miniconda3" "$HOME/anaconda3" "$HOME/mambaforge" "/opt/conda"; do
    [[ -x "$base/bin/python" ]] && candidates+=("$base/bin/python")
    if [[ -d "$base/envs" ]]; then
      for py in "$base"/envs/*/bin/python; do
        [[ -x "$py" ]] && candidates+=("$py")
      done
    fi
  done

  for py in "${candidates[@]}"; do
    if "$py" -c "import cv2, numpy, scipy, skimage, matplotlib" >/dev/null 2>&1; then
      echo "$py"
      return 0
    fi
  done
  return 1
}

PY="$(find_python || true)"
if [[ -z "$PY" ]]; then
  echo "ERROR: No Python interpreter with cv2, numpy, scipy, scikit-image, matplotlib found." >&2
  echo "Install dependencies via:" >&2
  echo "  python3 -m venv ~/.venvs/bio-figure-audit && ~/.venvs/bio-figure-audit/bin/pip install -r \"$(cd .. && pwd)/requirements.txt\"" >&2
  echo "Or set BIO_AUDIT_PYTHON=/path/to/python." >&2
  exit 1
fi

if [[ "${1:-}" == "--which-python" ]]; then
  echo "$PY"
  exit 0
fi

exec "$PY" -B selftest.py "$@"
