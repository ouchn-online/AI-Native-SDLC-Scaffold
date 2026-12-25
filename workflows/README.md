# 共享工作流

两个接入场景共用：intent → spec → plan → implement → check → delivery。
确定性执行入口为 scripts/sdlc.py，任务交接通过 docs/tasks/<task>/progress.md。

AI 评审适配为 scripts/ai_review.py，目前支持 Claude CLI；使用单次独立调用，输出结构化报告。
并行智能体编排尚未作为可运行功能提供。需要多个评审视角时，可由所用开发工具显式启动，并把结果写回任务记录。
