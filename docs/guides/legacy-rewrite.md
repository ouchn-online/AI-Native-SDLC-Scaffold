# 老项目整体重写（迁移到新框架）

适用：把老项目整体重写到新版本的微服务脚手架，重写完成后一次性切换。目标通常是升级组件版本、梳理业务、增强安全、消除重复、提升性能。

重写不是原地重构：新旧是两套代码，不能靠"同一套测试前后都绿"证明没改坏，要把旧系统当作行为参照。

## 流程

1. **接入**（冻结参照版本后如使用 CodeGraph，在该版本上重建索引）：先按[老项目指南](legacy-project.md)接入，填写 `docs/context/project-context.md`，冻结旧系统的参照版本。
2. **目标约定**：复制 `docs/templates/target-scaffold-template.md` 为 `docs/context/target-scaffold.md` 并填写。目标仓库未定时先写已知部分，未填项让 AI 提问而不是猜。
3. **迁移清单**（旧仓库已建 CodeGraph 索引时，让 AI 用它定位调用方、列初稿，见[代码理解指南](code-intelligence.md)；清单仍须逐项由人确认）：复制 `docs/templates/migration-inventory-template.md` 为 `docs/context/migration-inventory.md`。让 AI 阅读旧代码列出初稿，人逐项确认处置；`修正`、`废弃`、`待决策` 必须由人决定。
4. **按任务推进**：以业务能力为单位建立任务（如 `rewrite-user-center`），沿用 intent → spec → plan → 实现 → verify。验收条件引用清单 ID，例如 AC 中写明覆盖 API-003、API-004。整体一次切换不等于一个任务做完，仍应拆成多个可验证的任务。
5. **行为对照**：`保留` 项用旧系统的请求响应、关键 SQL 结果作为金标准，用 `golden record/compare` 回放比对（用法见[置信度与行为对照](legacy-evidence.md)）；差异要么修复，要么在清单中改为 `修正` 并说明。
6. **切换方案**（放行前运行 `python3 scripts/sdlc.py context --gate cutover`，逐项检查完成状态、对照证据和决策记录）：复制 `docs/templates/cutover-plan-template.md` 为 `docs/context/cutover-plan.md`，放行条件满足前不切换。

## 目标与验证对应

| 目标 | 验证 |
|---|---|
| 组件版本低 | 依赖漏洞扫描配置为 `security` 检查（如 OWASP Dependency-Check、`npm audit`） |
| 安全增强 | 接口鉴权覆盖清单、敏感信息不入日志、静态扫描 |
| 重复多、质量差 | 重复率与复杂度阈值，迁移前后对比 |
| 性能低 | 关键接口压测，旧基线与新结果都留存 |
| 业务混乱 | 迁移清单的处置与理由，无遗留 `待决策` |

这些命令填入 `.ai-sdlc/config.json` 的 `commands`；扫描工具的选择与阈值由项目决定，脚手架不预设。

## 给 AI 的约束
- 按 `target-scaffold.md` 重写，不照搬旧代码结构；复用公共能力，不重复造轮子。
- 旧系统只读。
- 不顺手改业务语义；疑似 bug 记入清单 `待决策`，等人决定。
- 一项标为已迁移前，必须有对照或校验证据。
- 清单里还有 `待决策` 或未完成项时，不得宣称可以切换。
