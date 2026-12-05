# 契约目录（2026-12-01）

本目录由成员 A 维护，是前端 mock、联调与验收的接口真源。与《两人分工与功能迭代方案-2026-11-30》冲突时，以方案为准；本文件与实现冲突时，先改契约再改实现，并同步 `backend/app/tests/snapshots/openapi.json`。

## 文件

| 文件 | 内容 | 维护人 |
|---|---|---|
| `api-2026-12-01.md` | 新增/扩展接口、字段、错误码、版本与幂等规则 | A |
| `field-permissions-2026-12-01.md` | 公共、本人、组织者、服务端内部字段权限表 | A |
| `examples/2026-12-01/` | 可直接用于前端 mock 的 JSON 样例 | A |

## 当前实现状态

- 已实现：`POST /negotiations` 的 `scenario=dining|dorm|travel`、`candidate_source=provided|elicited|ai`、空候选进入 `PREPARING`；`GET/POST /me/requirements`、`POST /me/requirements/parse`；`GET/POST /candidate-drafts`；`POST /candidates/publish`；`GET /me/conflicts`、`POST /me/conflicts/{cid}/responses`；`POST /me/proposal-feedback`；公共与本人视图扩展字段。
- 已接入可选 LLM 路径：需求解析与寝室/旅游候选生成在 `LLM_TEXT_ENABLED=true` 且配置密钥时调用真实模型；未配置、超时或输出不合法时如实降级为 `source=template`、`degraded=true`。
- 2026-12-01 已在本地使用 DeepSeek `deepseek-chat` 完成真实调用：`text`、`bottomline_parse`、`requirements_parse` 通过；寝室候选生成本地接口返回 5 条 `source=ai` 草稿。证据见 `evidence/maas/2026-12-01.json` 与 `evidence/maas/2026-12-01-endpoints.json`；`vision`/OCR 未验证（未提供真实菜单截图）。
- `proposal-feedback` 的接受动作复用现有确认逻辑；调整/拒绝会记录反馈、使旧确认失效并要求本人重新保存需求，重新校验与下一轮沿用现有轮次机制；v2 专门生成链路仍待 D6–D7 完整验收。
- 新增场景适配层：已确认需求会在保存和候选发布时投影为求解器约束（数值条件和不满足候选按本人排除），发布候选时重编译。
- 旧场景键 `outing`、`team_building`、`generic` 保留兼容，不作为本轮三场景交付证据。

## 变更纪律

1. 新增字段优先保持兼容；删除字段、修改枚举或字段含义时，先改本目录与 OpenAPI 快照，再通知 B 适配。
2. 所有新增写接口都要求 `request_id` 与 `expected_input_revision`；重复 `request_id` 会短路返回当前结果，旧版本返回 `409 STALE_INPUT`。
3. 契约中的私密字段只能通过本人鉴权接口返回，公共接口不得出现。