# 企业集成扩展

项目接入只区分新项目与老项目。企业协作、冻结区域、部署审批与外部系统连接按需叠加。

- 审核要求：设置 collaboration.require_human_review 与 reviewers；维护者在 GitHub/GitLab 配置分支保护，脚手架不自动修改远端。
- 需求追溯：在 intent/spec/plan 中记录现有工单链接，不自动发送工单或消息。
- 部署关卡：.claude/hooks/deploy-gate.sh 是显式接入入口；未配置项目专门的审批校验脚本时返回失败，不提供通用 ServiceNow 状态映射。
- 告警：scripts/alert-to-intent.sh 只生成本地 Draft，不自动调用模型、推送或创建 PR。
- CI：templates/project-ci.yml 提供业务检查模板，先补齐项目语言运行环境与依赖安装，再启用。

本地 hooks 能被绕过；强制控制需要远端保护规则。所有外部连接都由项目维护者单独配置。
