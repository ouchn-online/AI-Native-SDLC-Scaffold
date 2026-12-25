# Codex 项目规范

Codex 同时读取根目录 `AGENTS.md`。开始任务前先读 `.ai-sdlc/AGENTS.md` 和 `.ai-sdlc/config.json`，规则以它们为准，本文件不重复。

- 老项目先读 `docs/context/project-context.md`，再改代码。
- 流程与命令：`python3 scripts/sdlc.py intent|spec|plan <task>` 创建草稿，完成前运行 `python3 scripts/sdlc.py verify <task> --base <base>` 或 `check all`，如实报告输出。
- 实现与修复按 `.agents/skills/test-first`、`root-cause-debug` 步骤；老项目仅在已有 `.codegraph/` 时优先用 `codegraph explore`，没有则用 grep 与阅读，不自行初始化。
- 技能与角色见 `.agents/skills/` 和 `.agents/agents/`，可按其中步骤执行。
