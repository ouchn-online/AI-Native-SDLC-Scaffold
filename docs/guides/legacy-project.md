# 老项目接入

依赖：Git、Bash、Python 3.10+。目标必须是已有 Git 仓库根目录，支持 worktree。

```bash
bash scripts/init-legacy.sh /path/to/existing-project --dry-run
bash scripts/init-legacy.sh /path/to/existing-project
```

预览显示新增与保留清单，不执行项目代码、不读取密钥、不移动已有文档。已有 Makefile、README、AGENTS、CLAUDE、hooks 与 CI 文件保留。
若已有 AGENTS.md 或 CLAUDE.md，手动加入 `.ai-sdlc/AGENTS.md` 引用；检查输出会提醒。

接入后先填写 `docs/context/project-context.md`：模块关系、关键调用路径、已知历史约束、可复现测试基线。
配置 `.ai-sdlc/config.json` 的 commands，复用现有命令；只有在已确认现有 make test 不会回调脚手架时，才将它作为 test 命令。
重要区域按需加入 `.claude/frozen-zones.txt`，在改业务代码前补充行为测试。

结论标置信度、附证据并用 `context` 校验，行为对照用 `golden`，见[置信度与行为对照](legacy-evidence.md)。

可选：建立 CodeGraph 索引加速理解旧代码，见[代码理解指南](code-intelligence.md)；未建立不影响流程。

后续使用与新项目相同的 intent → spec → plan → implement → check → delivery 流程，参见 [新项目指南](new-project.md)。
既有 `docs/intent`、`docs/spec`、`docs/plan` 内容保留。旧 `docs/intent-spec` 合并文档可继续作为参考，但新任务使用统一的三个产物目录。
采用团队评审时，将 collaboration.require_human_review 设置为 true，填写 reviewers，配合现有分支保护和审批流程执行。该配置是协作约定，不自动配置远端权限。
部署审批与外部平台集成需要项目专门接入，脚手架不默认启用。

整体重写到新框架（升级版本、梳理业务、一次性切换）见[整体重写指南](legacy-rewrite.md)。

## 任务级验证与扩展

创建任务后填写 task.json，保留同任务的产物链接和验收 ID。有明确任务时，用 artifacts 与 verify 校验产物和当前工作树证据，不能仅凭 check all 通过就标记任务完成。默认 warn；启用 enforce 前先完成一次完整验证。详见[任务验证指南](task-verification.md)与[本地扩展指南](local-extensions.md)。

可把已确认的历史决策与约束沉淀为带来源的长期知识，操作见[项目知识指南](project-memory.md)；来源变化后必须重审，而不能把旧摘要当成当前事实。
