# 老项目：置信度、证据与行为对照

理解旧系统和证明新系统行为一致，是整体重写最容易出错的两处。本指南给出可由命令校验的做法。

## 1. 置信度标签与证据（`context`）

在 `docs/context/*.md`（项目上下文、迁移清单等）中，每条结论一行，带一个标签：

| 标签 | 含义 | 要求 |
|---|---|---|
| `[已确认]` | 代码或可验证产物里有直接证据 | 必须附 ``证据：`path/File.java:42` ``，文件须存在且行号有效 |
| `[推断]` | 由命名、模式推得 | 不得当作事实；证据可选 |
| `[缺口]` | 无法安全判定 | 汇总待人确认 |
| `[已决策]` | 人已决定 | 须写 `决策：决策人或来源` |

示例：

```markdown
- [已确认] 订单取消后库存立即回补。证据：`order-service/src/OrderService.java:118`
- [推断] 退款金额可能按支付渠道四舍五入。
- [缺口] 定时对账任务的触发条件不明。
- [已决策] 渠道 B 的重复回调保持旧行为。决策：张三 / 评审会 2026-11-20
```

```bash
python3 scripts/sdlc.py context                 # 校验标签与证据；伪造或失效的证据路径会失败
python3 scripts/sdlc.py context --gate cutover  # 切换放行：仍有 [缺口] 或迁移清单“待决策”即失败
```

切换检查读取 `docs/context/migration-inventory.md`，按迁移清单模板逐行检查。每条记录都要有唯一编号和完成状态，并在 `docs/context/*.md` 中有带同一编号的确认记录。修正或废弃还需填写理由和决策来源。示例如下。

```markdown
| API-003 | old/users | new/users | 修正 | 去掉旧前缀 | 请求响应对照 | 已验证 |
- [已确认] API-003 已核对。证据：`tests/test_users.py:42`
- [已决策] API-003 去掉旧前缀。决策：产品评审纪要第 3 项
```

证据指向旧系统源码时，旧系统需在本仓库内可读；在别的仓库时写 ``证据：`外部:仓库名@提交:路径` ``，并说明来源。校验只确认文件与行号存在，不能证明结论正确，审阅者仍须回到源码核对。有 `.codegraph/` 时，可用 [代码理解](code-intelligence.md) 加速取证。

## 2. 旧新系统行为对照（`golden`）

1. 复制并编辑 `docs/context/golden/cases.json`：

```json
{
  "cases": [
    {"id": "API-003-01", "method": "GET", "path": "/users/1",
     "headers": {"Authorization": "Bearer ${ENV:OLD_TOKEN}"}},
    {"id": "API-004-01", "method": "POST", "path": "/orders/preview", "safe": true,
     "body": {"sku": "A1", "qty": 2}}
  ],
  "ignore": ["$.data.updatedAt", "$.data.items[*].traceId"],
  "redact": ["$.data.items[*].address"],
  "headers": ["content-type"]
}
```

- 非 GET/HEAD/OPTIONS 必须显式写 `"safe": true`，表示该调用对测试环境无副作用。**只对测试环境或只读副本录制，不要直连生产。**
- 请求头里的凭证用 `${ENV:变量名}` 引用环境变量，不写进文件；录制结果只保存白名单响应头。
- `ignore` 用 `$.a.b`、`[*]`、`*` 路径排除时间戳、追踪号等非业务字段。

- `ignore` 在保存前删除字段。用 `redact` 将自定义敏感值替换为固定标记，仍可检测字段缺失。路径按响应体解析，响应头用 `headers.x-example`。建议使用小写响应头名。
- 内置规则按字段名遮盖口令、令牌、手机号、邮箱、身份证等。业务别名、动态键和自由文本需人工核对。请使用合成数据，避免在键名、用例 ID 或 URL 中使用个人信息。仅录制可解析的 JSON 对象、数组或空响应。
- 旧版本项目请将 `docs/context/golden/recordings/` 与 `.ai-sdlc/reports/` 加入忽略规则。已跟踪的文件和历史报告不会自动清理，升级前检查并妥善处理。旧版分文件基线需重新录制。

2. 录制旧系统，再对照新系统：

```bash
python3 scripts/sdlc.py golden record  --base-url https://old-test.example.com
python3 scripts/sdlc.py golden compare --base-url https://new-test.example.com
```

同一标签的所有用例成功后才替换 `docs/context/golden/recordings/<label>.json`。对比前检查批次摘要与用例配置，配置或脱敏路径变化需重录。摘要用于发现意外改动。对比时采用相同规则，脱敏字段的原值差异无法检出。终端及报告只显示差异路径。

`compare` 有未解释差异即返回非零，并写出 `.ai-sdlc/reports/golden-*.json`。差异要么修复新系统，要么在清单中改为 `修正` 并在 `docs/context/golden/accepted.json` 登记路径和理由（路径以 `$.body` 开头，如 `{"API-003-01": {"$.body.data.name": "清单 API-003 修正：去除脱敏前缀"}}`）。

数据库结果等非 HTTP 对象，导出为 JSON 后用 `golden diff <旧.json> <新.json> --ignore '$.updated_at'` 比较。

3. 旧系统缺少测试时，用 `docs/templates/parity-scenarios-template.md` 的 Gherkin 场景把录制固化为可读的对等规约。

## 限制

录制只覆盖你写下的用例；通过说明这些用例上行为一致，不等于整体等价。多步骤有状态流程、异步任务、并发行为需另设场景。录制内容可能含业务数据，提交前脱敏。
