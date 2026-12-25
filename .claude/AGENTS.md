# 脚手架开发规则

本项目提供新项目与老项目两个接入入口，共用安装、任务产物与验证逻辑。

- 项目文档以 README.md、docs/guides/new-project.md、docs/guides/legacy-project.md 为准。
- 安装到业务项目的共享规则源文件为 templates/AGENTS.md；不要在入口脚本维护重复规则。
- 脚手架自身验证：make test 和 make lint。业务项目命令从 .ai-sdlc/config.json 读取。
- 安装保留已有文件与 hooks，禁止自动提交、推送、部署或创建 PR。
- 任务统一使用 docs/intent、docs/spec、docs/plan 和 docs/tasks 下的进度记录。
- 新增行为用临时仓库集成测试验证；AI 适配用替身 CLI 测试，默认测试不调用真实模型。
- 修改共享脚本时同步检查 templates 中的业务项目 CI 与 Makefile 入口。
