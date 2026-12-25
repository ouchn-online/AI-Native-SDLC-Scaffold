# DeepSeek Harness 项目规范

开始任务前先读 `.ai-sdlc/AGENTS.md` 和 `.ai-sdlc/config.json`；`AGENTS.md` 同样适用。规则以它们为准，本文件不重复。

## 技能（`.agents/skills/`）
`intent-capture`（需求）、`spec-architect`（方案）、`plan-architect`（计划）、`secure-api-design`（安全基线）、`adversarial-review`（评审）、`verifier-loop`（验证）、`test-first`（测试先行）、`root-cause-debug`（根因调试）、`code-intelligence`（老项目代码理解，有 `.codegraph/` 时优先用 CodeGraph）。

## 子代理（`.agents/agents/`）
`product-owner`、`architect`、`engineer`、`auditor`。把相互独立的工作交给子代理，保持主上下文简洁。

## 要点
- 老项目先读 `docs/context/project-context.md`，再改代码。
- 创建草稿：`python3 scripts/sdlc.py intent|spec|plan <task>`；完成前 `python3 scripts/sdlc.py verify <task> --base <base>` 或 `check all`，如实报告。
