---
description: 基于已审阅的需求生成方案（spec.md），写清影响范围、接口、风险和验证方式
argument-hint: <任务名>
---

任务名：$ARGUMENTS

按 `spec-architect` 技能执行：

1. 确认 `docs/intent/$ARGUMENTS/intent.md` 已存在且用户审阅过。
2. 运行 `python3 scripts/sdlc.py spec $ARGUMENTS` 创建草稿；草稿已存在则在原文上修改，不覆盖。
3. 读取需求，必要时用 `secure-api-design` 技能检查认证、输入校验、敏感数据和限流。
4. 写清：影响范围、接口与数据变化、风险、回退方式，以及每条验收条件对应的验证方法。简单任务可简写。
5. 老项目必须写出会触碰的现有模块，以及需要先补的行为测试。
6. 更新 `docs/tasks/$ARGUMENTS/progress.md`，提示用户审阅后再 `/plan-architect $ARGUMENTS`。
