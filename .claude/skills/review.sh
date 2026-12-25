#!/usr/bin/env bash
[ -n "${BASH_VERSION:-}" ] || { echo "错误：请用 bash 执行本脚本，不要用 sh（如 dash）。" >&2; exit 1; }
set -euo pipefail
if [ "$#" -gt 1 ]; then
    echo "用法：$0 [base]（默认 main）" >&2
    exit 1
fi
case "${1:-}" in
    -h|--help) echo "用法：$0 [base]（默认 main）"; exit 0 ;;
esac
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
exec python3 "$root/scripts/ai_review.py" --root "$root" review "--base=${1:-main}"
