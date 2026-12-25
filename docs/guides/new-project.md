# 新项目接入

依赖：Git、Bash、Python 3.10+。从脚手架目录执行：

```bash
bash scripts/init-new.sh /path/to/project --dry-run
bash scripts/init-new.sh /path/to/project
cd /path/to/project
```

安装自动补齐共享脚本、模板、规则与 CI，不自动提交或推送。已有文件保留，重复安装只补缺失文件。
编辑 `.ai-sdlc/config.json`，填写真实测试命令，如 `python3 -m unittest discover -s tests`。不要设置为调用 `make test`：新项目的默认 make test 会回调同一个检查，造成递归。
按项目需要配置 lint/security/build，并用 required_checks 声明必需检查。协作规则独立配置。

```bash
python3 scripts/sdlc.py doctor
python3 scripts/sdlc.py intent user-login
# 填写并审阅需求
python3 scripts/sdlc.py spec user-login
# 填写并审阅方案
python3 scripts/sdlc.py plan user-login
# 完成计划和实现
python3 scripts/sdlc.py check all
python3 scripts/sdlc.py status user-login
```

在 `docs/tasks/user-login/progress.md` 保存实际进度。模板创建不会运行 AI，也不会批准产物。
需要本地 hooks 时再执行 `bash /path/to/scaffold/scripts/init-new.sh /path/to/project --install-hooks`。
已有 hooks 与 hooksPath 都保留，安装输出会说明需要手动衔接的项目。
GitHub 项目 CI 首次运行前补齐所需语言环境和依赖安装；按需将该检查设为分支保护要求。

## 任务级验证与扩展

创建任务后填写 task.json，保留同任务的产物链接和验收 ID。有明确任务时，用 artifacts 与 verify 校验产物和当前工作树证据，不能仅凭 check all 通过就标记任务完成。默认 warn；启用 enforce 前先完成一次完整验证。详见[任务验证指南](task-verification.md)与[本地扩展指南](local-extensions.md)。

跨任务知识与来源变化检测见[项目知识指南](project-memory.md)，不使用该能力时原有任务兼容。
