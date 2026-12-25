#!/usr/bin/env bash
[ -n "${BASH_VERSION:-}" ] || { echo "错误：请用 bash 执行本脚本，不要用 sh（如 dash）。" >&2; exit 1; }
set -euo pipefail
root="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "当前目录不在 Git 仓库中，无法运行推送前检查。" >&2; exit 1; }
if [ ! -f "$root/scripts/sdlc.py" ] || [ ! -f "$root/scripts/pre_push.py" ]; then
    echo "当前仓库未接入 AI SDLC（缺少 scripts/sdlc.py 或 scripts/pre_push.py）；请先运行接入脚本，或移除该 hook。" >&2
    exit 1
fi
python3 "$root/scripts/pre_push.py"
exec python3 "$root/scripts/sdlc.py" --root "$root" check all
