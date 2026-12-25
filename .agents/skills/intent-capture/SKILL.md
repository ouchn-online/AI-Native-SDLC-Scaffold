---
name: intent-capture
description: 通过追问把原始想法整理成可验证的需求（intent.md）。开始新任务、需求含糊或讨论用户诉求时使用
---

# 需求捕获

产物位置：`docs/intent/<task>/intent.md`。任务名只能用小写字母、数字和单个连字符。

## 流程
1. 若草稿不存在，运行 `python3 scripts/sdlc.py intent <task>`；已存在则在原文上修改，不覆盖。
2. 老项目先读 `docs/context/project-context.md`（项目上下文），了解模块边界、测试基线和冻结区域，再提问；有 `.codegraph/` 时按 `code-intelligence` 技能查调用方与影响面。
3. 每次最多 3 个问题：
   - 解决什么问题，谁受影响，现在如何绕过？
   - 验收条件是什么，怎么验证？
   - 有哪些安全、性能、合规约束？
   - 本次明确不做什么？
4. 把答案写进 `intent.md`，验收条件必须可验证、可被测试覆盖。
5. 不填写批准人和批准结论；提示用户审阅后再进入方案阶段。
6. 更新 `docs/tasks/<task>/progress.md`。
