---
description: 基于已审阅的方案生成实施计划（plan.md），拆成可验证的小步骤
argument-hint: <任务名>
---

任务名：$ARGUMENTS

按 `plan-architect` 技能执行：

1. 确认 `docs/spec/$ARGUMENTS/spec.md` 已存在且用户审阅过。
2. 运行 `python3 scripts/sdlc.py plan $ARGUMENTS` 创建草稿；已存在则在原文上修改。
3. 拆成小步骤：每步写明改动文件、先写的测试、完成判据。
4. 写明验证命令（`python3 scripts/sdlc.py check all`）和回退方式。
5. 计划涉及冻结区域时单独列出，标注需要额外审批，不要自行绕过。
6. 更新 `docs/tasks/$ARGUMENTS/progress.md`，等用户确认后再开始实现。
