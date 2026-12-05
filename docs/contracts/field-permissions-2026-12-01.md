# 字段权限表 2026-12-01

| 对象 / 字段 | 本人 | 其他成员 | 发起者 | 公共视图 | 服务端内部 |
|---|---|---|---|---|---|
| `Requirement` 全文、`value`、`share_scope` | 可见 | 不可见 | 仅自己的，组织者无特权 | 仅 `share_scope=shared` 的经确认投影，且不默认展示 | 可见，用于规则校验 |
| `Requirement.status/source` | 可见 | 不可见 | 仅自己的 | 不返回 | 可见 |
| `CandidateDraft` 未共享草稿 | 可见 | 不可见 | 不可见（含发起者） | 不返回 | 可见 |
| `CandidateDraft` 已共享草稿 | 可见 | 仅公共方案事实 | 可见 | 不返回草稿过程，仅发布后的候选 | 可见 |
| `CandidateDraft.source_note`、AI 来源过程 | 可见 | 不可见 | 仅共享事实 | 不返回 | 可见 |
| `Conflict` 的 `member_ids`、`rule_evidence.internal_*` | 仅本人关联部分 | 不可见 | 组织者无特权 | 不可见 | 可见 |
| `Conflict.issue_keys` | 本人相关可摘要展示 | 无关成员不可见 | 仅自己相关 | 不可见 | 可见 |
| `ProposalFeedback.reason`、`adjustment_request` | 可见 | 不可见 | 不可见 | 不返回 | 可见；仅聚合统计 |
| `ProposalFeedback.decision` | 可见 | 不可见 | 不可见 | 可按方案对外展示聚合的“接受/有异议/未确认”状态 | 可见 |
| `input_revision` | 可见 | 可见（公共粗粒度） | 可见 | 可见 | 可见 |
| `candidate_version/requirements_version` | 可见 | 可见 | 可见 | 可见 | 可见 |
| 个人历史 `/me/history` | 仅本人 | 不可见 | 仅自己的 | 不请求 | 按令牌+成员双重过滤 |
| 公共结果/分享图 | — | — | — | 仅公共组合、费用、版本、状态 | — |

## 鉴权规则

1. 身份只来自 `Authorization: Bearer <member_token>`；不信任 URL、查询参数或请求体里的 `member_id`。
2. 本人历史响应设置 `Cache-Control: no-store` 与 `Vary: Authorization`。
3. 未登录、无效/撤销/跨协商令牌返回 401；不得返回任何个人记录。
4. `/experience` 仅使用合成示例，不请求真实协商接口。
5. 公共方案页不请求 `/me/history`，不先下载全部成员记录再前端筛选。