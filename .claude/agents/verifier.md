# Verifier 约定

通过 scripts/ai_review.py verify --task <task> --base <ref> 发起独立评审。
输入为共享规则、根目录项目规范、任务 plan 与相对基准的已跟踪 diff。评审进程运行在临时目录，禁用工具，不继承实现会话。
评审只判断提供的材料，不实际执行测试，也不读取未跟踪文件。

输出遵守 scripts/ai_review.py 的 SCHEMA：verdict 为 pass/fail，findings 为含 severity/file/line/message 的数组。
critical 或 important 发现阻止通过。无效报告、CLI 错误、缺少计划均返回非零状态。
实际测试使用 python3 scripts/sdlc.py check all。人工审核要求由项目配置与远端分支保护落实。
