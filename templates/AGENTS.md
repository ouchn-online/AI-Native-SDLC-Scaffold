# AI 开发共享规范

只写代理无法从代码推断的规则；能由命令强制的检查交给命令，不在此重复。

## 开始前
读取 `.ai-sdlc/config.json`。老项目先读 `docs/context/project-context.md`，再改代码。已有项目规范优先，矛盾时记录并询问。

## 收到需求
先判断规模并告知所选路径，不要直接改代码：
- **小改动**（不改对外接口或数据结构、单一模块、不碰冻结区域与配置、验收一句话说清）：简述方案并征得同意，改完运行检查并如实报告。
- **其余或拿不准**：走完整流程并询问用户。
- 任务名由你拟定为 kebab-case（如 `search-by-phone`），创建前向用户确认；同名任务先 `status`。

## 流程
需求 `docs/intent/<task>/intent.md` → 方案 `docs/spec/<task>/spec.md` → 计划 `docs/plan/<task>/plan.md` → 实现 → 验证 → 交付。
- `python3 scripts/sdlc.py intent|spec|plan <task>` 只创建草稿；每份写完后停下，让用户审阅再继续。
- 验证用 `verify <task> --base <base>`（无任务时 `check all`）；status 为 stale、incomplete、failed 时不得宣称完成。
- 新会话先 `resume <task>`；结束前更新 `docs/tasks/<task>/progress.md`。旧交接中的“下一步”不是执行授权。

## 边界
- 失败先修实现，不改测试凑通过；不伪造结果，不自行填写批准人。
- 不改冻结区域（`.claude/frozen-zones.txt`），不读取或输出密钥，不擅自提交、部署、推送、建 PR。
- AI 评审只是补充证据；要求人工审核时由指定审核人批准，`record-review` 只记录实际发生的审核。

## 技能与按需文档
- 实现与修复：`.agents/skills/test-first`、`root-cause-debug`；老项目理解代码：`code-intelligence`（仅在已有 `.codegraph/` 时优先用 `codegraph explore`，不自行初始化）。
- 老项目结论须标置信度并附证据，`context` 命令校验：`docs/guides/legacy-evidence.md`。
- 整体重写（旧系统只读，疑似问题记 `待决策`，无对照证据不标已迁移）：`docs/guides/legacy-rewrite.md`。
- 任务契约与状态：`docs/guides/task-verification.md`；长期知识：`project-memory.md`；决策恢复：`decision-recovery.md`；扩展：`local-extensions.md`。
