---
name: verifier-loop
description: 准备报告任务完成、修复后需要验证证据，或已有验证后又修改了代码或产物时使用
---

# 验证循环

核心：真实检查通过与任务证据仍有效，都必须有当前结果。

1. 运行 `python3 scripts/sdlc.py doctor`。检查命令未配置时，请维护者填写 `.ai-sdlc/config.json`，不编造通过结果。
2. 独立业务检查运行 `python3 scripts/sdlc.py check all`。失败、缺失或超时均为未通过；除非测试与 spec 矛盾并说明原因，否则修实现，不削弱测试断言；失败原因不明时按 `root-cause-debug` 技能找根因，不要猜着改。
3. 有明确任务时，读取 `docs/tasks/<task>/task.json`，运行 `python3 scripts/sdlc.py artifacts <task>`。补齐同任务链接、验收 ID、变更范围和检查映射；旧任务缺元数据时先预览 `python3 scripts/sdlc.py task-init <task> --dry-run`。
4. 运行 `python3 scripts/sdlc.py analyze <task> --base <base>`，处理 orphan-ac 与 dangling-reference（产物与代码漂移）；警告需说明。
5. 先完成进度记录，再运行 `python3 scripts/sdlc.py verify <task> --base <base> --json`。base 使用本次任务的实际基准，新仓库无提交时显式用 empty-tree；不猜测缺失分支。
6. 阅读状态字段。只有 verified 表示当前任务满足本地检查；warn 下 incomplete 即使退出码为 0，也不能当成 verified。stale、invalidated、failed 或 running 均须处理后重跑。
7. 再用 `python3 scripts/sdlc.py status <task> --json` 核对证据新鲜度。intent、代码、规则或配置在验证后变化，都必须重新校验；文件存在或 Markdown 写着“已批准”不能代替证据。
8. 汇报实际命令、状态和关键输出。人工审核只能记录已经发生的反馈，不能由 AI 自行批准；本地 verified 不代表已经合并或部署。

详见 `docs/guides/task-verification.md`。部分暂存时本地验证工作树，CI 对实际提交重跑。被 Git 忽略的非显式输入、环境变量和外部服务状态不在通用快照内。
