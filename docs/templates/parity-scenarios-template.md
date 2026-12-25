# 行为对等场景：[能力名称]

旧系统没有测试时，先用场景固定**现有行为**，再重写。每个场景对应迁移清单的一个 ID；预期结果必须来自旧系统的实际运行（录制），不要凭想象。

```gherkin
Feature: [能力名称]
  # 对应迁移清单 ID：API-001

  Scenario: [正常路径]
    Given 旧系统数据状态为 [前置数据]
    When 调用 [接口] 参数为 [参数]
    Then 响应状态与关键字段与录制 `docs/context/golden/recordings/old/<用例ID>.json` 一致

  Scenario: [边界或失败路径]
    When 调用 [接口] 参数为 [非法参数]
    Then 返回与旧系统相同的错误码与错误结构
```

场景与 `docs/context/golden/cases.json` 的用例 id 一一对应；旧系统与新系统的差异要么修复，要么在清单中改为 `修正`，并在 `accepted.json` 写明理由。
