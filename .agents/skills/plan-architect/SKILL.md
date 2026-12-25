---
name: plan-architect
description: 把已审阅的方案拆成可验证的小步骤实施计划（plan.md）。方案通过审阅后、开始写代码前使用
---

# 实施计划

产物位置：`docs/plan/<task>/plan.md`。

## 流程
1. 确认 `docs/spec/<task>/spec.md` 存在且已被审阅。
2. 运行 `python3 scripts/sdlc.py plan <task>` 创建草稿；已存在则原文修改。
3. 每个步骤写明：改动文件、先写的测试、完成判据。
4. 写明验证命令 `python3 scripts/sdlc.py check all` 与回退方式。
5. 涉及冻结区域（见 `.claude/frozen-zones.txt`）的步骤单独标注，需要额外审批。
6. 更新 `docs/tasks/<task>/progress.md`，等用户确认后才开始实现。
