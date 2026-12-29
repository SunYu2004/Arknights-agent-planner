# 修复第 2 轮 · v0.1.0

- **上次候选及审查记录**：候选 `d45997f65b78e99d818ed5209b348acbd7a0ea1a`（被测代码 `9798f2df53d5777602c15d180c1729fb5df99eb8`），第 1 次复核归档 [review-r2.md](review-r2.md)（Codex `gpt-6.3-astra`，R-007～R-011 已关闭；R-006 部分遗漏、新增 R-012 P1、R-013 P2）
- **修复后被测代码提交**：`1776898e873ff632db725f7624b2585887749b63`

| 问题编号 | 复现结果 | 处理或反驳依据 | 修改位置 | 回归测试及证据 |
| --- | --- | --- | --- | --- |
| R-006（P1 / REQ-06） | 已复现：动态键名 `requirements.{S}`、`skills.{S}` 与被覆盖历史名称 `name=S`（`S="C:/Users/UID123456/private.json"`）仍在 JSON 与中文摘要中出现 | **采纳彻底修复**：新增 `_is_safe_public_key` / `_safe_key_label` / `_child_key_path`，正常短标识符保留可读定位，含路径/符号/敏感词的动态键统一脱敏为 `key#<sha256[:8]>`（覆盖 `requirements`、`skills`、`overrides`、递归数值/代理路径及异常 `id` 提示）；`name` 覆盖冲突在内存中保留 `old_value` 原始历史值，对外报告仅输出「已由历史名称（`source#<hash>`，原值已脱敏省略）覆盖为当前名称」 | `arknights_planner/parser.py`（`_safe_hash8`、`_is_safe_public_key`、`_safe_key_label`、`_child_key_path`、`requirements`/`skills`/`overrides` 校验及冲突消息生成） | `tests/test_parser_and_contract.py::test_r006_dynamic_keys_and_overwritten_name_sanitized_in_json_and_text`、`test_r006_source_and_arbitrary_unsupported_values_sanitized_in_report`；`evidence/unittest-output.txt` |
| R-012（P1 / REQ-02, 04） | 已复现：`operators[0].skills: null` 与 `overrides[0].skills: null` 均被当作空对象/跳过而未报 `invalid_input` | **采纳修复**：严格区分字段缺失与显式 `null`：省略 `skills` 合法、`{"2": null}` 合法；显式 `skills: null` 或非对象在基础条目与覆盖条目中均返回 `invalid_input` 并精确标明 `roster: $.operators[i].skills` / `roster: $.overrides[j].skills`；同步收紧显式 `overrides: null` | `arknights_planner/parser.py`（`_validate_skills_dict`、`parse_roster` 基础条目与 `overrides` 分支） | `tests/test_parser_and_contract.py::test_r012_explicit_null_roster_skills_and_overrides_rejected`；`evidence/unittest-output.txt` |
| R-013（P2 / REQ-04, 06） | 已复现：JSON 中含转义孤立代理字符 `"\ud800"`（如 `source: "\ud800"` 或 `stage_name: "\ud800"`）时，UTF-8 严格编码触发未捕获 `UnicodeEncodeError` | **采纳双层加固**：1）在 `_find_invalid_json_primitives` 递归校验所有键与字符串值，发现孤立 UTF-16 代理字符（`0xD800..0xDFFF`）即返回 `invalid_input`（`code="invalid_unicode_surrogate"`）且不把非法 `stage_name` 写入报告；2）`_safe_hash8` 使用确定性 `surrogatepass` 编码确保哈希计算永不崩溃 | `arknights_planner/parser.py`（`_safe_hash8`、`_has_lone_surrogate`、`_find_invalid_json_primitives`、`stage_name` 防护） | `tests/test_parser_and_contract.py::test_r013_lone_surrogate_in_memory_returns_invalid_input_without_crash`、`tests/test_cli_and_safety.py::test_r013_file_escaped_lone_surrogate_cli_returns_clean_invalid_input` |

- **附带优化**：改用 Python `subprocess` 直接捕获 `unittest` 输出，消除 `evidence/unittest-output.txt` 中 PowerShell `RemoteException` 杂讯。
- **范围变动**：无（全部修复严格位于已批准的第 2 稿范围内）。
- **需负责人决定事项**：无。
- **尚未解决的问题**：无（R-006、R-012、R-013 均已修复并补齐双通道与文件入口回归测试）。
- **已用 / 剩余修复轮次**：已用 2 / 2 轮，剩余 0 轮（即将派发全新独立 GPT 复核线程 `review-r3`；若 `review-r3` 仍有未解阻塞项则按规则停止并交负责人裁定）。
