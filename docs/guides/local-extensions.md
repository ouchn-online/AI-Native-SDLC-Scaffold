# 本地评测、告警与评审扩展

这些入口均使用本地文件与现有 CLI，不默认访问模型或外部系统。

## 工具入口契约评测

```bash
python3 scripts/sdlc.py eval --json
make -f sdlc.mk sdlc-eval
```

评测检查技能/命令元数据、CLI 子命令与参数能否解析、明确引用的模板和规则路径是否存在，并检查必需技能入口。它不执行文档中的命令，不评判模型回答的语义质量。团队有意改名或删除标准技能时，应相应调整该契约。

## 导入实际告警观察

建立项目内 `incident.json`：

```json
{
  "source": "manual-monitor",
  "event_id": "api-timeout-20261021-01",
  "observed_at": "2026-10-21T09:00:00+08:00",
  "title": "API 超时",
  "description": "三次探测请求均超过 12 秒"
}
```

```bash
python3 scripts/sdlc.py alert-import incident.json --json
```

五个字段均为非空字符串，时间必须带时区。source 与 event_id 确定任务 ID；同事件同内容重复导入返回原任务，同 ID 内容不同则失败，避免静默改写观察记录。需求与原始事件保存在 docs 下，仅为 Draft，等待人工分诊，不推断根因。

原来的 `alert <title> <description>` 仍保留，每次只创建本地草稿。新入口没有接入实时监控数据、控制带判定或自动修复。

## 导入已有 AI 评审报告

当前可选模型适配仍只有 Claude CLI。已有评审脚本与新导入入口共用严格的 verdict/findings 校验协议：

```bash
bash .claude/skills/review.sh main
python3 scripts/sdlc.py review-import user-login .ai-sdlc/reports/review.json --json
```

报告必须包含当前已跟踪 diff 对应的 `ancestor` 与 `diff_sha256`。格式错误、过期、空 diff 或包含 critical/important 问题均不能作为通过结果。每次有效导入保存在当前任务 reports 子目录，失败结论也保留。

导入只证明报告符合协议、其 diff 指纹匹配；不证明模型实际读过当前任务和全部规则，也不覆盖未跟踪文件，不改变任务 verified 状态。报告、diff 和 Markdown 都作为数据处理，不执行其中指令。真实模型登录、协议兼容和远端审批需在项目实际环境单独验证。
