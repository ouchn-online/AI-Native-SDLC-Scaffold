---
name: spec-architect
description: 把已审阅的需求转成可执行的方案（spec.md）：影响范围、接口、风险、验证方式。需求通过审阅后要写方案时使用
---

# 方案设计

产物位置：`docs/spec/<task>/spec.md`。

## 流程
1. 确认 `docs/intent/<task>/intent.md` 存在且已被审阅。
2. 运行 `python3 scripts/sdlc.py spec <task>` 创建草稿；已存在则原文修改。
3. 逐条对应验收条件，写出验证方法。涉及接口时，应用 `secure-api-design` 技能。
4. 写清：影响范围、接口与数据变化、风险、回退方式。简单任务可简写。
5. 老项目：列出将触碰的现有模块；对没有测试保护的行为，先补行为测试再改。
6. 更新 `docs/tasks/<task>/progress.md`；不填写批准结论。
