# 版本验收 · v0.1.0

- **分支**：`version/v0.1.0`
- **基线提交**：`c8930fbd1134827138027f04573317ee82682e09`
- **冻结规划稿**：第 2 稿 [01-plan-v2.md](01-plan-v2.md)（提交 `e1a79a67bb2595482d0ca39b41d8f04820690e23`）
- **负责人批准依据**：
  - 2026-12-28 16:24 负责人明确批准 v0.1.0 第 2 稿及 4 项推荐语义，授权实现、测试、报告、用户说明并委派独立 GPT 审查；
  - 2026-12-29 09:13 负责人明确选择方案 A，特批加开第 3 轮定向修复 R-006、R-014 并派发独立复核；
  - 2026-12-29 09:22 负责人明确选择方案 1，同意将两项无隐私泄露的 P2 微瑕（R-015、R-016）延期至后续版本并生成正式验收单。
- **被测代码提交**：`b06c4bc9537e911e9d81179011509566752b7df3`
- **最后独立复核候选提交**：`77ff98c9cb5057480519556b16b4a17ee6c4ca53`（之后仅提交审查归档、文档精确化、验收单与看板，经 `git diff --name-only b06c4bc..HEAD` 核验零代码/测试/依赖/构建配置变动）
- **最后 GPT 独立审查任务与结论**：
  - 任务 ID：`node:delegated-task:command%3Amcp%3Aff647f51-aa8e-41d8-861e-da9aa3311f58%3Adelegate-task%3Av0.1.0-code-review-r4`
  - 提供商 / 模型：`codex` / `gpt-6.3-astra`（`reasoningEffort: medium`，独立 worktree，`approval-required`）
  - 归档文件：[review-r4.md](review-r4.md)
  - 结论：**0 个 P0、0 个 P1**；REQ-01～05 全部通过，R-006～R-014 全部已解决；仅余 R-015（P2）、R-016（P2），均无隐私泄露，现已获负责人明确延期。

## 一分钟试用

在仓库根目录（`E:\workspace\arknights-planner`）打开终端，直接运行以下三条命令（纯离线、只读、免安装、无需密钥），依次体验「丙的技能 2」从空白 → `8` → `7` 的三态变化：

1. **空白（预期：`needs_info` / 待补资料）**
   ```powershell
   python -m arknights_planner check examples/copilot_basic.json examples/roster_unknown.json
   ```
   - 正常应看到：守门位选 **乙**（说明将甲留给固定位避免重复占用）、固定位选 **甲**，仅追问补充 **丙的技能 2 等级**。
2. **改为 8（预期：`matched` / 匹配（未验证通关））**
   ```powershell
   python -m arknights_planner check examples/copilot_basic.json examples/roster_pass.json
   ```
   - 正常应看到：「阵容要求匹配，未验证通关」，并附带未核对费用、站位、朝向、技能时机与通关结果的显式声明。
3. **改为 7（预期：`not_satisfied` / 明确不满足）**
   ```powershell
   python -m arknights_planner check examples/copilot_basic.json examples/roster_fail.json
   ```
   - 正常应看到：「练度不足，丙的技能 2 还差 1 级」。
4. **失败或异常恢复**：本工具全程只读输入文件，不会修改任何游戏或本地原文件；若命令报错或不符合预期，直接检查是否在仓库根目录且为 Python 3.10+ 环境，无需清理任何状态即可重试或直接退回验收。

## 逐项核对

| 需求 | 已实现 | 实际测试 | 独立验证 | 遗留风险及证据 |
| --- | --- | --- | --- | --- |
| REQ-01 | 解析 `stage_name`、显式普通 `difficulty`（`1`/`"normal"`）、`opers` 与 `groups`；拒绝空组、显式 `null` 列表、布尔混入整数、`NaN`/`Infinity`、孤立代理字符与超深嵌套 JSON | `test_parser_and_contract.py` + `test_cli_and_safety.py`（40 项全通过，退出码 `0`） | GPT `review-r4` 独立复核**通过** | 仅支持显式普通模式，省略/`0`/`2`/`3` 均保守判 `unsupported`（按规划）；证据：[unittest-output.txt](evidence/unittest-output.txt) |
| REQ-02 | 唯一 `id` 去重、局部 `overrides` 覆盖并在内存中保留来源冲突、`own` 三态分开、高精英免检低阶等级、未知精英追问、按技能序号严格隔离、先汇总硬否决 | `test_parser_and_contract.py` + `test_matching_and_logic.py` 全通过 | GPT `review-r4` 独立复核**通过** | 无阻塞遗留；证据：[unittest-output.txt](evidence/unittest-output.txt) |
| REQ-03 | 三层二分图匹配（G1 确定 → G2 SPFA 最小费用 → G3 乐观）、类型化顶点键防碰撞、候选换序不变、同名歧义共享真实容量、无解输出可验证 Hall 冲突见证与留人说明 | `test_matching_and_logic.py` + 6 组 CLI 示例全通过 | GPT `review-r4` 独立复核**通过** | 首版不承诺求全局最小基数冲突集（按规划）；证据：[cli-examples.txt](evidence/cli-examples.txt) |
| REQ-04 | 严格输出五态报告、逐位置依据/缺口/下一步建议、确定可行解不被无关未知阻塞、硬缺口不被无关未知掩盖、超深 JSON 安全返回 `invalid_input` | `test_matching_and_logic.py` + `test_cli_and_safety.py` + 3 态 CLI 示例全通过 | GPT `review-r4` 独立复核**通过** | 无阻塞遗留；证据：[cli-examples.txt](evidence/cli-examples.txt) |
| REQ-05 | 保守拦截 `module` 非空、`potential>=2`、未知练度键、有技能门槛缺 `skill` 及助战真值并报精确路径；绝不自创替代；匹配态显式声明未验证通关与 6 项未核对范围 | `test_parser_and_contract.py` + `test_matching_and_logic.py` + Case 5 CLI 示例全通过 | GPT `review-r4` 独立复核**通过** | 未核对 `actions` 费用、站位、技能时机与通关结果（按规划）；证据：[cli-examples.txt](evidence/cli-examples.txt) |
| REQ-06 | 根目录直置包免安装运行、纯标准库零密钥、`--json-out` 同文件/路径/大小写/硬链接防覆盖护栏、8 份样例前后 SHA-256 一致、路径/文件名/来源/未知键/账号特征双通道脱敏 | 40 项 `unittest`（`hardlink_executed=True`、`win_case_executed=True`）+ 8 份输入 SHA-256 一致 | GPT `review-r4` 确认 R-006/R-014 全部已解决，仅余 R-015/R-016 两项无隐私泄露 P2 | 未覆盖项：非管理员 Windows 符号链接、Linux/macOS 及其他 Python 小版本；延期项：R-015、R-016（见下方决策） |

## 决策

- **未解决问题与明确延期依据**：
  - **P0 / P1**：**无（0 项）**。
  - **R-015（P2 / REQ-06，已获负责人明确延期至后续版本）**：对外业务标识敏感词正则按子串匹配，导致 `PASS-1`、`op_compass`、`op_guiding` 等含 `pass`/`uid` 子串的普通英文标识被误替换为哈希标签；不影响匹配正确性，无隐私泄露。
  - **R-016（P2 / REQ-06，已获负责人明确延期至后续版本）**：异常输入将已知 schema 白名单词（如 `module`、`name`）放进错误对象位置并填入 `1e400` 时，通用校验与业务校验对同一非法字段分别输出白名单词与 `key#<hash>`；仅涉及固定白名单词，无任意账号或路径泄露。
- **是否建议接受**：**建议接受**。全部 6 项需求均有可复现测试与脱敏证据支撑，核心代码经四轮独立跨模型审查实现 **0 P0 / 0 P1**，仅余两项无安全与功能风险的 P2 微瑕且已获负责人明确延期。
- **负责人最终验收决定**：**已接受**。
  - **原话**：`通过，合并并推送，注意写版本声明`
  - **时间**：2026-12-29 09:25
  - **目标候选**：`77ff98c9cb5057480519556b16b4a17ee6c4ca53`（被测代码 `b06c4bc9537e911e9d81179011509566752b7df3`，之后无任何代码、测试、依赖或构建配置变动）
- **版本声明**：已写入根目录 [CHANGELOG.md](../../../CHANGELOG.md) 与附注标签 `v0.1.0`，明确离线只读定位、未验证通关声明及延期 P2 项（R-015、R-016）。
- **合并记录**：已按授权执行本地 `--no-ff` 合并 `version/v0.1.0` 至 `main`。
- **标签记录**：已按授权在 `main` 合并提交上创建附注标签 `v0.1.0`。
- **推送记录**：已按授权非强制推送 `main`、`version/v0.1.0` 及标签 `v0.1.0` 至 `origin`（未推送临时 `t3/review-*` 分支，未开启下一版）。
