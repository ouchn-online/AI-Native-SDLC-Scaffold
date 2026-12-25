#!/usr/bin/env bash
[ -n "${BASH_VERSION:-}" ] || { echo "错误：请用 bash 执行本脚本，不要用 sh（如 dash）。" >&2; exit 1; }
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "兼容入口：已收敛为 legacy 场景；协作规则请在 config.json 中设置。"
exec bash "$script_dir/init-legacy.sh" ${@+"$@"}
