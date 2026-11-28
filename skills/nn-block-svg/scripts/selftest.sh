#!/usr/bin/env bash
# Runs the nn-block-svg selftest in the document-skills environment (CJK fonts, Pillow, Chrome).
# Exit code 0 only when every example is green and every lesson check fires on its reproduction.
set -euo pipefail
cd "$(dirname "$0")"
# non-interactive agent shells often lack conda on PATH (seen: "exec: conda: 未找到")
command -v conda >/dev/null 2>&1 || export PATH="$HOME/miniconda3/bin:$PATH"
exec conda run -n document-skills python -B selftest.py "$@"   # -B: leave no __pycache__ in the skill
