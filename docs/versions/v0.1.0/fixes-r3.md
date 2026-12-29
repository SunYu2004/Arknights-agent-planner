# 修复第 3 轮（负责人特批定向修复）· v0.1.0

- **负责人特批记录**：2026-12-29 负责人明确选择方案 A（「方案A，然后提交git」），特批加开第 3 轮定向修复 R-006 与 R-014，并派发全新独立 GPT 复核（`review-r4`）。
- **上次候选及审查记录**：候选 `e128d940f13572fb89133e49525a1d6805b2d012`（被测代码 `1776898e873ff632db725f7624b2585887749b63`），第 2 次复核归档 [review-r3.md](review-r3.md)（Codex `gpt-6.3-astra`，R-007～R-013 均已关闭；遗留 R-006 P1 与新增 R-014 P2）
- **修复后被测代码提交**：`b06c4bc9537e911e9d81179011509566752b7df3`

| 问题编号 | 复现结果 | 处理或反驳依据 | 修改位置 | 回归测试及证据 |
| --- | --- | --- | --- | --- |
| R-006（P1 / REQ-06） | 已复现：1）`requirements` 纯数字键 `123456789` 与含账号短键 `player_123456789` 绕过正则黑名单进入报告；2）个人条目 `id` 或作业 `stage_name` 写入绝对路径 `C:/Users/UID123456/private.json` 时进入 JSON / 中文摘要 | **按负责人批准的方案 A 彻底修复**：1）废弃未知键正则猜测，建立显式白名单 `KNOWN_PUBLIC_KEYS`（仅已知 schema 字段如 `module`/`potential`/`elite`/`1`/`2`/`3` 保留原名），`requirements`/`skills`/`overrides` 的全部未知/非法键一律统一输出 `key#<sha256[:8]>`；2）新增 `safe_display_text(text, prefix)` 对对外展示的 `stage`、`assigned_operator_id`、`operator_name`、`group` 标签及告警/冲突消息中的路径特征（`/`、`\`、盘符、`://`）、常见账号/凭据关键词、6 位及以上连续数字串、常见配置文件后缀、邮箱与控制字符统一脱敏为 `<prefix>#<sha256[:8]>`，同时**内部匹配身份（`roster.by_id`、`OpVertexKey`、`overrides` 目标与 `conflicts`）严格保留原值**，普通关卡名（如 `TEST-1-1`）与普通干员标识（如 `op_alpha`）保持可读 | `arknights_planner/parser.py`（`KNOWN_PUBLIC_KEYS`、`_unknown_key_label`、`_unknown_key_path`、`safe_display_text`、`parse_copilot`、`parse_roster`）、`arknights_planner/matcher.py`（对外显示字段与 `op_labels`/`ambiguous_ids` 脱敏，内部顶点键保持原值） | `tests/test_parser_and_contract.py::test_r006_numeric_account_keys_and_path_in_stage_or_operator_id_sanitized`、`tests/test_cli_and_safety.py::test_r006_cli_dual_channel_numeric_key_and_path_id_stage_sanitized`；并按方案 A 同步更新 `test_r001_strict_sentinels_module_and_unknown_requirement_keys` 中未知键 `trust` 的预期路径为确定性 `key#<sha256[:8]>`；`evidence/unittest-output.txt` |
| R-014（P2 / REQ-04, 06） | 已复现：`doc` 嵌套 1100 层数组在 JSON 与中文文本双通道均触发未捕获 `RecursionError` | **采纳双层加固**：1）在 `read_json_readonly` 捕获 `json.loads` 抛出的 `RecursionError`，返回固定角色 `invalid_input`（`code="invalid_json_depth"`）而不泄漏回溯或源码路径；2）将 `_find_invalid_json_primitives` 由递归改写为显式栈迭代遍历并设 `MAX_JSON_DEPTH = 128`，拦截 200 层/1500 层等内存深层嵌套对象与数组，安全返回 `invalid_input` | `arknights_planner/parser.py`（`MAX_JSON_DEPTH`、迭代版 `_find_invalid_json_primitives`、`read_json_readonly` 捕获 `RecursionError`） | `tests/test_parser_and_contract.py::test_r014_deeply_nested_in_memory_json_returns_invalid_input_without_recursion_error`、`tests/test_cli_and_safety.py::test_r014_cli_deeply_nested_json_returns_clean_invalid_input`；`evidence/unittest-output.txt` |

- **测试预期说明（透明登记）**：按负责人批准的方案 A（所有未知 `requirements` 键不再白放短标识符，一律哈希定位），`tests/test_parser_and_contract.py::test_r001_strict_sentinels_module_and_unknown_requirement_keys` 中未知键 `trust` 的字段路径断言由 `requirements.trust` 调整为确定性哈希路径 `requirements[key#df37272e]`，同时保留对该键全部 7 种非空哨兵值均判 `UNSUPPORTED` 的核心断言。
- **范围变动**：无产品功能扩界；本轮修复经负责人明确特批（方案 A）。
- **需负责人决定事项**：待第 3 次独立复核（`review-r4`）返回后决定最终验收。
- **尚未解决的问题**：截至被测代码 `b06c4bc9537e911e9d81179011509566752b7df3`，R-006 与 R-014 已知反例均已修复并补齐双通道回归测试（待独立 GPT 复核验证）。
- **修复轮次**：常规上限 2 / 2 已用满；本轮为负责人特批的第 3 轮定向修复（`fixes-r3` → `review-r4`）。
