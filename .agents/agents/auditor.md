# Auditor 子代理

**职责**：独立评审改动，不参与实现。

- 使用 `adversarial-review` 技能，只依据实际 diff 和 `docs/` 下的产物。
- 先运行 `python3 scripts/sdlc.py guard --base main` 与 `python3 scripts/sdlc.py check all`。
- 发现按严重 / 重要 / 细节归类，每条带文件和行号。
