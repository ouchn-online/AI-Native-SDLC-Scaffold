---
description: 运行项目配置的真实检查，如实报告结果；失败时先修实现，不要改测试来凑通过
---

按 `verifier-loop` 技能执行：

1. 运行 `python3 scripts/sdlc.py doctor` 确认检查命令已配置；未配置时停下并告知用户去填写 `.ai-sdlc/config.json`，不要自行编造命令。
2. 独立检查运行 `python3 scripts/sdlc.py check all`；有明确任务时再运行 `python3 scripts/sdlc.py artifacts <task>` 和 `python3 scripts/sdlc.py verify <task> --base <base>`，基准必须按实际分支选择。
3. 失败时诊断实现的根因并修复；除非测试本身与 spec 矛盾，否则不要修改测试断言。
4. 回复中附上实际命令、通过/失败状态和关键输出，不要只写“已通过”。
5. 若有进行中的任务，把验证证据写入 `docs/tasks/<任务名>/progress.md`。

任务状态为 incomplete、stale、failed 或 invalidated 时不得报告任务 verified。warn 的退出码 0 可能表示 incomplete，必须读取状态。
