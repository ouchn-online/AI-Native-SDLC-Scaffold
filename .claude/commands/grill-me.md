---
description: 追问需求、挖掘边界情况，并把结果写入该任务的 intent.md。需求不清晰或要开始新任务时使用
argument-hint: <任务名>
---

任务名：$ARGUMENTS

按 `intent-capture` 技能执行：

1. 若 `docs/intent/$ARGUMENTS/intent.md` 不存在，先运行 `python3 scripts/sdlc.py intent $ARGUMENTS`。
2. 老项目（存在 `docs/context/project-context.md`）先读它，了解现有模块、测试基线和冻结区域。
3. 每次最多问 3 个问题，覆盖：要解决什么问题、谁受影响、验收条件如何验证、硬性约束（安全、性能、合规）、本次不做什么。
4. 把回答整理进 `intent.md`，验收条件必须可验证。
5. 不要填写批准人或批准结论，提示用户审阅后再进入 `/spec-architect $ARGUMENTS`。
6. 更新 `docs/tasks/$ARGUMENTS/progress.md`。
