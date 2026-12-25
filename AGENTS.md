# 脚手架开发规范

请读取 `.claude/AGENTS.md`。接入流程见 `docs/guides/new-project.md` 和 `docs/guides/legacy-project.md`。

新增任务验证和本地扩展操作以 `docs/guides/task-verification.md`、`docs/guides/local-extensions.md` 为准。

长期知识使用见 `docs/guides/project-memory.md`。有跨任务知识时先 memory search，再 show 核对来源与状态；不要用知识摘要代替真实验证。

决策演变与跨会话恢复见 `docs/guides/decision-recovery.md`。已知任务的新会话先 resume 重读当前事实；checkpoint 历史不替代验证，当前知识读 show，历史演变读 timeline。
