# 实现报告 · v0.1.0

- **基线提交**：`c8930fbd1134827138027f04573317ee82682e09`
- **冻结规划稿**：第 2 稿 [01-plan-v2.md](01-plan-v2.md)（提交 `e1a79a67bb2595482d0ca39b41d8f04820690e23`）
- **被测代码提交**：`68926a9d9346e7bcd411e09445900721b71dafaf`（后续仅追加本报告、用户说明、脱敏证据与看板文档，无任何代码/测试/配置变动）

| 需求 | 完成情况 | 关键文件和实现方法 | 规划偏差及原因 | 测试证据 |
| --- | --- | --- | --- | --- |
| REQ-01 | 已完成 | `arknights_planner/parser.py`：解析 `stage_name`、`difficulty`（显式 `1`/`"normal"`）、`opers` 与 `groups`；先类型校验（排除 `bool` 混入 `int`）再支持范围校验，精准定位字段路径。 | 无规划偏差。 | `tests/test_parser_and_contract.py`（`test_req01_*`、`test_r001_*`、`test_bool_rejected_in_integer_fields`）；`evidence/unittest-output.txt` |
| REQ-02 | 已完成 | `arknights_planner/parser.py`、`arknights_planner/matcher.py`：唯一 `id` 去重、支持同文件 `overrides` 局部字段/技能子键覆盖并保留冲突来源；`own` 三态分开；高精英阶段免检低阶等级（含 `req_elite=0` 且 `level>=req_level` 跨阶单调优化）；技能严格按指定序号核对；先汇总硬否决条件不以 `own=true` 门控。 | 细微增强：在 `req_elite=0, req_level>0` 且 `op.elite is None` 但已知 `op.level >= req_level` 时直接判满足（无论精 0/1/2 必成立），保持词典序比较完备。 | `tests/test_parser_and_contract.py`（`test_req02_*`）、`tests/test_matching_and_logic.py`（`test_req02_*`、`test_r003_*`）；`evidence/unittest-output.txt` |
| REQ-03 | 已完成 | `arknights_planner/matcher.py`：三层二分图匹配（G1 确定满足 / G2 SPFA 最小费用最大匹配 / G3 乐观含未支持）；规范键排序保证候选顺序打乱结果一致；同名歧义按真实候选 `id` 共享右侧容量；无解时提取可验证 Hall 冲突见证并校验 $|A|>|N(A)|$；任选组输出留人依据。 | 无规划偏差。 | `tests/test_matching_and_logic.py`（`test_req03_*`、`test_r002_*`）；`evidence/cli-examples.txt`（Case 1–4） |
| REQ-04 | 已完成 | `arknights_planner/matcher.py`、`arknights_planner/reporter.py`：严格输出 `matched` / `needs_info` / `not_satisfied` / `invalid_input` / `unsupported` 五态；逐位置依据、缺口、下一步建议；不阻塞已知可行解、不掩盖硬缺口。 | 无规划偏差。 | `tests/test_matching_and_logic.py`（`test_req03_req04_*`、`test_req04_*`）；`evidence/cli-examples.txt`（Case 1–3） |
| REQ-05 | 已完成 | `arknights_planner/parser.py`、`arknights_planner/matcher.py`、`arknights_planner/reporter.py`：`module` 非 `null`、`potential>=2`、未知练度键非 `null`、有技能门槛缺 `skill`、助战真值均保守判 `UNSUPPORTED` 并报精确路径；绝不自创替代；匹配态强制标注「阵容要求匹配，未验证通关」及未核对清单。 | 无规划偏差。 | `tests/test_parser_and_contract.py`（`test_r001_*`、`test_req05_*`）、`tests/test_matching_and_logic.py`（`test_req04_confirmed_*`、`test_req05_*`）；`evidence/cli-examples.txt`（Case 2、5） |
| REQ-06 | 已完成 | 根目录直置包 `arknights_planner/` 免安装运行；`__main__.py` 防覆盖护栏（`Path.resolve` + `os.path.samefile` 拒绝覆盖输入及别名）；`reporter.py` 彻底脱敏（仅角色名 + SHA-256 + 字节数 + 计数，零路径零文件名）；文本仅作数据不执行命令；新增 `.gitignore` 忽略 `__pycache__`。 | 补充说明：CLI 成功产出报告（含五态报告）返回退出码 `0`，参数错误或 `--json-out` 命中输入文件拒绝写入返回 `2`。 | `tests/test_cli_and_safety.py`（全 5 项测试）；`evidence/unittest-output.txt`、`evidence/cli-examples.txt`（SHA-256 前后一致） |

## 测试记录

- **运行环境**：Windows PowerShell，Python 3.10.5，纯标准库，清空 `PYTHONPATH`，离线无密钥。
- **单元测试**：
  - 命令：`python -B -m unittest discover -s tests -v`
  - 退出码：`0`
  - 结果：25 项全部通过（0 失败，0 跳过），耗时约 0.28s。
  - 脱敏证据：[evidence/unittest-output.txt](evidence/unittest-output.txt)
- **命令行示例与只读核验**：
  - 命令：从仓库根目录依次执行 `python -B -m arknights_planner check` 跑通 5 组虚构样例（丙技能 2 空白 / 8 / 7、双位争甲冲突、模组超范围），并比对全部 6 个输入样例运行前后的 SHA-256。
  - 退出码：均为 `0`；SHA-256 前后完全一致（`True`）。
  - 脱敏证据：[evidence/cli-examples.txt](evidence/cli-examples.txt)

## 未完成与风险

- **已知边界（按规划范围留待后续版本）**：
  1. 本版仅支持显式普通模式（`difficulty` 为 `1` 或 `"normal"`），省略或 `0`/`2`/`3` 均保守返回 `unsupported`；如实测常用 MAA 作业普遍省略 `difficulty`，后续小版本需经负责人批准后再调整。
  2. 未核对 `actions` 动作序列、部署费用、站位、技能轴与真实通关结果；匹配结果不代表必过。
  3. 首版未承诺求解全局最少待补字段数或全局最小基数冲突集（已保证可验证的 Hall 冲突见证与 G2 最小费用减少非必要追问）。
  4. 根目录执行 `python -m unittest` 在默认情况下会生成 `__pycache__`，已通过 `.gitignore` 防止污染工作区。
