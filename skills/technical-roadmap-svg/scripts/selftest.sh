#!/usr/bin/env bash
# 验证环境与安装：对 examples/*.json 逐个生成并渲染，再对示例 SVG 做结构检查。任一失败退出码 1。
# 用法: scripts/selftest.sh          可用环境变量 PYTHON 指定 Python 解释器
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
py="${PYTHON:-}"
if [ -z "$py" ]; then
  if [ -x "$HOME/miniconda3/envs/document-skills/bin/python" ]; then py="$HOME/miniconda3/envs/document-skills/bin/python"
  else py=python3; fi
fi
out="$(mktemp -d)"; trap 'rm -rf "$out"' EXIT
rc=0
"$py" -c "import PIL" 2>/dev/null || { echo "FAIL 当前 Python 没有 Pillow: $py"; exit 1; }
for f in "$here"/examples/*.json; do
  name="$(basename "$f" .json)"
  if "$py" "$here/scripts/roadmap.py" build "$f" -o "$out" --render 2 > "$out/$name.log" 2>&1; then
    echo "OK   $name"
  else
    echo "FAIL $name"; tail -5 "$out/$name.log" | sed 's/^/     /'; rc=1
  fi
done
"$py" "$here/scripts/roadmap.py" check "$here/examples/urban_traffic_roadmap.svg" | tail -1
exit $rc
