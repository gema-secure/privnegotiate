# 三场景 18 条自动化矩阵（2026-12-01）

本文件是 D8 首轮自动化证据索引。执行命令：

```bash
cd backend && ../.venv-py312/Scripts/python.exe -m pytest app/tests/test_preparation.py app/tests/test_scenario_matrix.py app/tests/test_api_flow.py app/tests/test_history_privacy.py -q
```

| # | 场景 | 用例 | 自动化证据 | 状态 |
|---|---|---|---|---|
| D1 | 点菜 | 普通可行 | `test_api_flow.py::test_multi_member_round_idempotency_and_finalize` | 已覆盖 |
| D2 | 点菜 | 辣/不辣软分歧 | `test_api_flow.py::test_stability_counter_only_advances_on_verified_repeat` | 已覆盖 |
| D3 | 点菜 | 本人不吃但可提供替代 | `test_api_flow.py::test_group_exclude_is_public_and_applies_to_every_member` | 已覆盖 |
| D4 | 点菜 | 硬条件使整体无解 | `test_api_flow.py::test_retry_or_review_reconfirm_does_not_advance_round` | 已覆盖（无解/复核路径） |
| D5 | 点菜 | 反馈后换菜 | `test_api_flow.py::test_confirmation_binds_rule_version_and_revision_invalidates` | 已覆盖（旧确认失效） |
| D6 | 点菜 | 预算修改使旧确认失效 | `test_api_flow.py::test_resubmitting_bottomline_replaces_public_group_exclude` | 已覆盖 |
| D7 | 寝室 | 空候选创建 | `test_preparation.py::test_dorm_can_start_empty_and_join_in_preparing` | 已覆盖 |
| D8 | 寝室 | “不能熬夜”澄清 | `test_preparation.py::test_requirements_parse_and_save_are_versioned` | 已覆盖（含解析降级） |
| D9 | 寝室 | 安静时间直接冲突 | `test_preparation.py::test_conflict_is_private_and_member_can_adjust` | 已覆盖 |
| D10 | 寝室 | 耳机/灯光替代达成协议 | `test_preparation.py::test_preference_and_ambiguity_conflicts_are_reported` | 已覆盖（替代建议已记录） |
| D11 | 寝室 | 跨午夜时间比较 | `test_preparation.py::test_conflict_is_private_and_member_can_adjust` | 已覆盖（分钟偏移） |
| D12 | 寝室 | 拒绝让步并保留异议结束 | `test_api_flow.py::test_initiator_stop_closes_with_concern` | 已覆盖 |
| D13 | 旅游 | “刺激项目”生成候选 | `test_scenario_matrix.py::test_travel_template_generation_marks_degraded` | 已覆盖（模板降级） |
| D14 | 旅游 | 刺激/轻松偏好分歧 | `test_scenario_matrix.py::test_travel_preference_conflict_is_private` | 已覆盖（preference） |
| D15 | 旅游 | 未知费用或地点待核实 | `test_scenario_matrix.py::test_travel_publish_blocks_unknown_cost` | 已覆盖 |
| D16 | 旅游 | 本人不参与与替代 | `test_scenario_matrix.py::test_travel_publish_known_drafts_creates_version` | 已覆盖（候选发布） |
| D17 | 旅游 | 模型超时转目录 | `test_scenario_matrix.py::test_travel_template_generation_marks_degraded` | 已覆盖（template_fallback） |
| D18 | 旅游 | 反馈后换项目并确认新版 | `test_scenario_matrix.py::test_travel_feedback_adjust_moves_to_adjusting` | 已覆盖（进入修订） |

## 权限与异常（附加）

| 用例 | 自动化证据 | 状态 |
|---|---|---|
| 组织者读不到他人原始需求 | `test_preparation.py::test_requirements_are_member_scoped_and_revoked_token_cannot_write` | 已覆盖 |
| 成员读不到他人冲突详情 | `test_preparation.py::test_conflict_is_private_and_member_can_adjust` | 已覆盖 |
| 跨协商令牌被拒绝 | `test_history_privacy.py::test_history_rejects_cross_negotiation_and_invalid_tokens` | 已覆盖 |
| 停用身份不可写入 | `test_preparation.py::test_requirements_are_member_scoped_and_revoked_token_cannot_write` | 已覆盖 |
| 双击不重复修改 | `test_preparation.py::test_requirement_write_is_idempotent_by_request_id` | 已覆盖 |
| 旧版本明确冲突 | `test_preparation.py::test_requirement_write_is_idempotent_by_request_id` | 已覆盖 |
| 候选变更不污染旧反馈 | `test_api_flow.py::test_confirmation_binds_rule_version_and_revision_invalidates` | 已覆盖（版本绑定） |
| 个人历史仅本人可见 | `test_history_privacy.py::test_history_only_returns_own_entries_and_is_no_store` | 已覆盖 |