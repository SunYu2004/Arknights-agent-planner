# 修复第 1 轮 · v0.1.0

- **上次候选及审查记录**：候选 `edf8cd2e3cf8d0c257a29b2b4caab9c2e36e3498`（被测代码 `68926a9d9346e7bcd411e09445900721b71dafaf`），初审归档 [review-r1.md](review-r1.md)（Codex `gpt-6.3-astra`，5 项 P1 + 1 项 P2）
- **修复后被测代码提交**：`9798f2df53d5777602c15d180c1729fb5df99eb8`

| 问题编号 | 复现结果 | 处理或反驳依据 | 修改位置 | 回归测试及证据 |
| --- | --- | --- | --- | --- |
| R-006（P1 / REQ-06） | 已复现：`source` 含路径/UID 在覆盖冲突警告中被原样输出；`module`、未知练度键及非普通 `difficulty` 文本也存在原样回显风险 | **采纳修复**：内存中 `OperatorRecord.conflicts` 仍保留原始 `old_source`/`new_source`；对外报告与终端统一输出隐私安全的确定性摘要标签 `source#<sha256[:8]>`；`module`、未知键与非普通 `difficulty` 字符串不再回显原始值，仅报告精确字段路径与类型说明 | `arknights_planner/parser.py`（`_safe_source_tag`、第 273–296、346–354、660–677 行） | `tests/test_parser_and_contract.py::test_r006_source_and_arbitrary_unsupported_values_sanitized_in_report`；`evidence/unittest-output.txt` |
| R-007（P1 / REQ-01, 04） | 已复现：合法 `opers` 搭配 `groups: null` 或合法 `groups` 搭配 `opers: null` 均返回 `matched` | **采纳修复**：显式区分「键未出现」与「键存在但值为 `null`/非列表」，后者按冻结规划第 2 稿 §2.1 返回 `invalid_input` 并标明 `copilot: $.opers` 或 `copilot: $.groups` | `arknights_planner/parser.py`（第 382–425 行） | `tests/test_parser_and_contract.py::test_r007_explicit_null_opers_or_groups_is_invalid_input`；`evidence/unittest-output.txt` |
| R-008（P1 / REQ-02, 04） | 已复现：`req_level=50`、`own=true, level=50, elite=null` 返回了 `matched`，偏离冻结规划第 2 稿 §2.3 真值表 | **采纳修复（严格恢复冻结契约）**：移除未经负责人批准的跨阶省略推断，恢复第 2 稿 §2.3 真值表：`req_level > 0` 且 `op.elite is None` 时一律要求补录精英阶段（`needs_info`） | `arknights_planner/matcher.py`（第 168–186、214–223 行） | `tests/test_matching_and_logic.py::test_r008_unknown_elite_with_level_requirement_requires_elite_info`；`evidence/unittest-output.txt` |
| R-009（P1 / REQ-03, 04） | 已复现：个人表干员 `id="unregistered::B"` 与未登记干员 `B` 的字符串虚拟键碰撞，误报冲突 | **采纳修复**：引入带类型可排序键 `OpVertexKey(kind, value)`，严格隔离 `"real"`、`"unreg_id"`、`"unreg_name"` 三类命名空间，杜绝碰撞及失真 Hall 见证 | `arknights_planner/models.py`（`OpVertexKey`）、`arknights_planner/matcher.py`（全图顶点键与见证提取） | `tests/test_matching_and_logic.py::test_r009_real_id_cannot_collide_with_unregistered_virtual_key`；`evidence/unittest-output.txt` |
| R-010（P1 / REQ-03, 04） | 已复现：同组同干员同技能不同门槛（8 vs 9）且技能未知时，换序导致待补提示在「至少 8」与「至少 9」间漂移 | **采纳修复**：在 `EvaluatedEdge` 记录 `req_elite`/`req_level`/`req_skill_level`，并在 `_edge_quality_key` 中纳入完整门槛与 `reason` 做全序比较，确保换序不变且优先保留较低门槛 | `arknights_planner/models.py`（`EvaluatedEdge`）、`arknights_planner/matcher.py`（`_edge_quality_key`） | `tests/test_matching_and_logic.py::test_r010_duplicate_operator_different_thresholds_order_invariant_prefers_lower`；`evidence/unittest-output.txt` |
| R-011（P2 / REQ-01, 04） | 已复现：`actions: [NaN]` 在只读内存或文件 JSON 中均被 Python 默认 `json.loads` 放行 | **采纳修复**：文件解析通过 `json.loads(..., parse_constant=_reject_json_constant)` 拒绝 `NaN`/`Infinity`/`-Infinity`，并在 `parse_copilot`/`parse_roster` 增加 `_find_nonfinite_floats` 递归校验，统一转为 `invalid_input` | `arknights_planner/parser.py`（`_reject_json_constant`、`_find_nonfinite_floats`、`read_json_readonly`） | `tests/test_parser_and_contract.py::test_r011_nonstandard_json_nan_infinity_rejected_in_memory_and_files`、`tests/test_cli_and_safety.py::test_r011_file_nan_json_rejected_as_invalid_input` |

- **附带补齐（对照审查报告核对意见）**：
  - 在 `examples/` 补齐独立同名歧义共享容量冲突样例（`examples/copilot_ambiguous_conflict.json`、`examples/roster_ambiguous.json`），与冻结规划第 2 稿 §1 一致。
  - 在 `tests/test_cli_and_safety.py` 增补 Windows 大小写路径别名防覆盖测试，并在 `evidence/unittest-output.txt` 显式记录硬链接与 Windows 大小写分支已实际执行（`hardlink_executed=True, win_case_executed=True`；非管理员 Windows 符号链接未实测）。
- **范围变动**：无（全部修复严格在已批准的第 2 稿范围内，R-008 已严格恢复原冻结验收真值表）。
- **需负责人决定事项**：无。
- **尚未解决的问题**：无（5 项 P1 与 1 项 P2 均已修复并补齐回归测试）。
- **已用 / 剩余修复轮次**：已用 1 / 2 轮，剩余 1 轮（即将派发全新独立 GPT 复核线程 `review-r2`）。
