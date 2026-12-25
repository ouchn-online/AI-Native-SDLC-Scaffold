#!/usr/bin/env bash
[ -n "${BASH_VERSION:-}" ] || { echo "错误：请用 bash 执行本脚本，不要用 sh（如 dash）。" >&2; exit 1; }
set -euo pipefail
usage() { echo "用法：$0 <task> [base]（base 默认 main）"; }
if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
    usage >&2
    exit 1
fi
case "${1:-}" in
    -h|--help) usage; exit 0 ;;
esac
case "${2:-}" in
    -h|--help) usage; exit 0 ;;
esac
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
exec python3 "$root/scripts/ai_review.py" --root "$root" verify "--task=$1" "--base=${2:-main}"
