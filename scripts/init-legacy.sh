#!/usr/bin/env bash
[ -n "${BASH_VERSION:-}" ] || { echo "错误：请用 bash 执行本脚本，不要用 sh（如 dash）。" >&2; exit 1; }
set -euo pipefail
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
target=.
options=()
seen_target=0
end_of_options=0
for arg in ${@+"$@"}; do
    if [ "$end_of_options" -eq 0 ] && [ "$arg" = "--" ]; then
        end_of_options=1
    elif [ "$end_of_options" -eq 0 ] && [[ "$arg" == -* ]]; then
        options+=("$arg")
    elif [ "$seen_target" -eq 0 ]; then
        target="$arg"
        seen_target=1
    else
        echo "用法：$0 [目标目录] [--dry-run] [--install-hooks]（选项可写在目标前后，-- 后为目标）" >&2
        exit 1
    fi
done
exec python3 "$script_dir/sdlc.py" --root "$target" init legacy ${options[@]+"${options[@]}"}
