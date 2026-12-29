# 实现报告 · v0.1.0

- **基线提交**：`c8930fbd1134827138027f04573317ee82682e09`
- **冻结规划稿**：第 2 稿 [01-plan-v2.md](01-plan-v2.md)（提交 `e1a79a67bb2595482d0ca39b41d8f04820690e23`）
- **被测代码提交（第 3 轮特批修复后）**：`b06c4bc9537e911e9d81179011509566752b7df3`（审查与修复记录：[review-r1.md](review-r1.md) → [fixes-r1.md](fixes-r1.md) → [review-r2.md](review-r2.md) → [fixes-r2.md](fixes-r2.md) → [review-r3.md](review-r3.md) → 负责人特批 [fixes-r3.md](fixes-r3.md)；本提交之后仅追加报告、用户说明、脱敏证据与看板文档，无代码/测试/配置变动）

| 需求 | 完成情况 | 关键文件和实现方法 | 规划偏差及原因 | 测试证据 |
| --- | --- | --- | --- | --- |
| REQ-01 | 已完成 | `arknights_planner/parser.py`：解析 `stage_name`、`difficulty`（显式 `1`/`"normal"`）、`opers` 与 `groups`；区分键缺失与显式 `null`（R-007）；拒绝非标准 JSON 常量 `NaN`/`Infinity`（R-011）、孤立 UTF-16 代理字符（R-013）与超深嵌套 JSON（R-014，`MAX_JSON_DEPTH=128` + `RecursionError` 捕获）；排除 `bool` 混入 `int`。 | 无规划偏差。 | `tests/test_parser_and_contract.py`（`test_req01_*`、`test_r001_*`、`test_r007_*`、`test_r011_*`、`test_r014_*`）、`tests/test_cli_and_safety.py`（`test_r011_*`、`test_r014_*`）；`evidence/unittest-output.txt` |
| REQ-02 | 已完成 | `arknights_planner/parser.py`、`arknights_planner/matcher.py`：唯一 `id` 去重、同文件 `overrides` 局部字段/技能子键覆盖并在内存中保留冲突来源；严格校验显式 `skills: null` / `overrides: null` 为 `invalid_input`（R-012）；`own` 三态分开；高精英阶段免检低阶等级；未知精英阶段按冻结第 2 稿 §2.3 追问（R-008）；指定技能按序号核对；先汇总硬否决条件。 | 无规划偏差。 | `tests/test_parser_and_contract.py`（`test_req02_*`、`test_r012_*`）、`tests/test_matching_and_logic.py`（`test_req02_*`、`test_r003_*`、`test_r008_*`）；`evidence/unittest-output.txt` |
| REQ-03 | 已完成 | `arknights_planner/models.py`、`arknights_planner/matcher.py`：带类型顶点键 `OpVertexKey` 隔离真实 ID / 未登记名称 / 未登记 ID（R-009）；三层二分图匹配（G1 确定 / G2 SPFA 最小费用 / G3 乐观）；`_edge_quality_key` 纳入完整门槛与原因确保换序不变且优先较低门槛（R-010）；同名歧义共享真实候选容量；无解时提取可验证 Hall 冲突见证并校验 $|A|>|N(A)|$；任选组输出留人依据。 | 无规划偏差。 | `tests/test_matching_and_logic.py`（`test_req03_*`、`test_r002_*`、`test_r009_*`、`test_r010_*`）；`evidence/cli-examples.txt`（Case 1–4、6） |
| REQ-04 | 已完成 | `arknights_planner/matcher.py`、`arknights_planner/reporter.py`、`arknights_planner/parser.py`：严格输出五态报告，非法 `skills: null`、孤立代理字符与超深嵌套 JSON 均安全返回 `invalid_input`（R-012、R-013、R-014）；逐位置依据、缺口与下一步建议；不阻塞已知可行解、不掩盖硬缺口。 | 无规划偏差。 | `tests/test_matching_and_logic.py`（`test_req03_req04_*`、`test_req04_*`）、`tests/test_parser_and_contract.py`（`test_r012_*`、`test_r013_*`、`test_r014_*`）、`tests/test_cli_and_safety.py`（`test_r013_*`、`test_r014_*`）；`evidence/cli-examples.txt`（Case 1–3） |
| REQ-05 | 已完成 | `arknights_planner/parser.py`、`arknights_planner/matcher.py`、`arknights_planner/reporter.py`：`module` 非 `null`、`potential>=2`、未知练度键非 `null`、有技能门槛缺 `skill`、助战真值均保守判 `UNSUPPORTED` 并报精确路径；绝不自创替代；匹配态强制标注「阵容要求匹配，未验证通关」及未核对清单。 | 无规划偏差。 | `tests/test_parser_and_contract.py`（`test_r001_*`、`test_req05_*`）、`tests/test_matching_and_logic.py`（`test_req04_confirmed_*`、`test_req05_*`）；`evidence/cli-examples.txt`（Case 2、5） |
| REQ-06 | 已完成（R-015/R-016 P2 已获负责人延期） | 根目录直置包 `arknights_planner/` 免安装运行；`__main__.py` 防覆盖护栏（`Path.resolve` + `os.path.samefile` 拒绝覆盖输入及相对/大小写/硬链接别名）；`parser.py` 与 `matcher.py` 对输入路径/文件名、冲突来源（`source#<hash>`）、未支持值、业务校验未知/非法动态键名（`key#<hash>`）、被覆盖历史名称及业务标识中的路径/账号特征实施双通道脱敏，同时保持内部匹配身份不变，并防孤立代理字符与超深嵌套崩溃（R-006、R-013、R-014）；文本仅作数据不执行命令；`examples/` 含 8 份虚构样例。 | 补充说明：CLI 成功产出报告返回退出码 `0`，参数错误或 `--json-out` 命中输入文件拒绝写入返回 `2`；异常输入跨对象误放固定白名单词并触发 `1e400` 时的定位一致性（R-016）及含 `pass`/`uid` 子串英文标识误脱敏（R-015）已获负责人明确延期至后续版本。 | `tests/test_cli_and_safety.py`（全 9 项测试）、`tests/test_parser_and_contract.py`（`test_r006_*`、`test_r013_*`、`test_r014_*`）；`evidence/unittest-output.txt`、`evidence/cli-examples.txt` |

## 测试记录

- **运行环境**：Windows PowerShell，Python 3.10.5，纯标准库，清空 `PYTHONPATH`，离线无密钥。
- **单元测试**：
  - 命令：`python -B -m unittest discover -s tests -v`
  - 退出码：`0`
  - 结果：40 项全部通过（0 失败，0 跳过），输出干净无杂讯。
  - 分支执行确认：`hardlink_executed=True`、`win_case_executed=True`；非管理员 Windows 环境未实测符号链接。
  - 脱敏证据：[evidence/unittest-output.txt](evidence/unittest-output.txt)
- **命令行示例与只读核验**：
  - 命令：从仓库根目录执行 `python -B -m arknights_planner check` 跑通 6 组虚构样例（丙技能 2 空白 / 8 / 7、双位争甲冲突、模组超范围、三坑争双同名甲冲突），比对全部 8 个输入样例运行前后 SHA-256（均为 LF 字节，与 Git blob 一致）。
  - 退出码：均为 `0`；8 个输入文件运行前后 SHA-256 完全一致（`True`）。
  - 脱敏证据：[evidence/cli-examples.txt](evidence/cli-examples.txt)

## 未完成与风险

- **已知边界（按批准规划留待后续版本）**：
  1. 本版仅支持显式普通模式（`difficulty` 为 `1` 或 `"normal"`），省略或 `0`/`2`/`3` 均保守返回 `unsupported`。
  2. 未核对 `actions` 动作序列、部署费用、站位、技能轴与真实通关结果；匹配结果不代表必过。
  3. 首版不承诺求解全局最少待补字段数或全局最小基数冲突集（已保证可验证 Hall 冲突见证与 G2 最小费用减少非必要追问）。
  4. 非管理员 Windows 下未实测符号链接防覆盖，亦未在 Linux/macOS 或其他 Python 小版本上实测。
