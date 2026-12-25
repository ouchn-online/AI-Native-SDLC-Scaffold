---
name: code-intelligence
description: 老项目理解代码、梳理调用路径、列迁移清单或评估影响范围时使用；项目有 .codegraph/ 索引时优先用 CodeGraph
---

# 代码理解

1. 检查项目根目录是否有 `.codegraph/`。没有则用 grep 和阅读文件，**不要自行初始化**；建议用户按 `docs/guides/code-intelligence.md` 决定是否建立。
2. 有索引时，先用 `codegraph explore "<符号名或问题>"`（或 MCP 工具 `codegraph_explore`）取得相关源码与调用路径，再读文件细节。
3. 用于：填写 `project-context.md` 的模块关系与关键调用路径、列 `migration-inventory.md` 初稿、评估改动的调用方与影响面。
4. 写进 `project-context.md` 或迁移清单的结论按 `[已确认]`（附 证据：`文件:行号`）、`[推断]`、`[缺口]` 标记，并运行 `python3 scripts/sdlc.py context` 校验。
5. 图是线索，不是证据：动态分发、反射、MyBatis XML、定时任务和配置驱动的调用可能缺失。结论要回到源码核对；`保留` 项仍须用行为对照验证。
6. 索引可能过期。冻结参照版本或大量改动后，提醒用户重建；引用结果时注明索引对应的提交。
7. 旧系统保持只读；`.codegraph/` 不提交。
