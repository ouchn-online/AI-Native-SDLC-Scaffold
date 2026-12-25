#!/usr/bin/env bash
[ -n "${BASH_VERSION:-}" ] || { echo "错误：请用 bash 执行本脚本，不要用 sh（如 dash）。" >&2; exit 1; }
set -euo pipefail
root="$(git rev-parse --show-toplevel)"
gate="$root/.ai-sdlc/deploy-approval-check.sh"
if [ ! -f "$gate" ]; then
    echo "部署审批校验未配置：请由项目维护者接入 .ai-sdlc/deploy-approval-check.sh。" >&2
    exit 1
fi
exec bash "$gate" ${@+"$@"}
