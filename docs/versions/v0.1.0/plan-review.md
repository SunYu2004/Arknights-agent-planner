# 规划评议归档与处理意见 · v0.1.0

> 本文件按 `workflow/RULES.md` 与 `workflow/roles/developer.md` 归档独立规划评议原文（一字未改），委派标识与处理意见均写在原文之外。

## 委派元数据（原文外记录）

| 字段 | 值 |
| --- | --- |
| 评议轮次 | 规划评议（大版本唯一一次，不计入开发后 2 轮修复上限） |
| 委派任务 ID | `node:delegated-task:command%3Amcp%3Ab9f03cb0-a739-4b24-83d3-bdfc7372205e%3Adelegate-task%3Av0.1.0-plan-review-r1` |
| 子线程 ID | `thread:delegated-task:command%3Amcp%3Ab9f03cb0-a739-4b24-83d3-bdfc7372205e%3Adelegate-task%3Av0.1.0-plan-review-r1` |
| 提供商 / 实际模型 | `codex` / `gpt-6.3-astra`（`reasoningEffort: medium`） |
| 隔离与权限 | `isolation: worktree`、`runtimeMode: approval-required`（Supervised）、`role: review` |
| 评议基线 | `c8930fbd1134827138027f04573317ee82682e09` |
| 评议目标 / 实测 HEAD | `f9302367e300df717a95e37ae35ebee2e8e68807`（第 1 稿 [01-plan.md](01-plan.md)） |
| 完成状态 | `completed`（结论：需修改） |

---

## GPT 独立评议原文（完整保留）

# 独立审查 · 规划 · v0.1.0

模型：Codex GPT-6.3-astra  
基线：`c8930fbd1134827138027f04573317ee82682e09`  
目标及实际 HEAD：`f9302367e300df717a95e37ae35ebee2e8e68807`  
范围：REQ-01～06，规划第 1 稿。**结论：需修改。**

## 独立验证

通过 `git rev-parse HEAD`、`git diff --name-only`、`Get-Content` 只读取证。规划阶段未运行实现测试。

| REQ | 独立场景与稿件核对 |
|---|---|
| 01、05 | 缺默认技能且有门槛应超范围，符合。难度缺省从严合理，哨兵待核实 |
| 02 | 精2未知等级满足精1等级50，符合 |
| 03 | 甲乙争用可解，双甲冲突可检出，歧义身份有漏洞 |
| 04 | 丙技能空白、8、7三态及未验证通关声明符合 |
| 06 | 根目录启动、脱敏及输出覆盖存在缺口 |

## 发现

以下行号均指 `01-plan.md`。

| 编号 | 级别／REQ | 反例、影响及最小修订 |
|---|---|---|
| R-001 | P1／01、05 | L28、37–39：`difficulty:null` 同时落入两态。模组 `[]`、未知键 `false` 无依据放行，可能误报匹配。明确类型优先级，未证实哨兵从严拒绝 |
| R-002 | P1／03、04 | L91：甲有两个同名身份，三位仅选甲，独立歧义节点可能误报待补。按真实候选 ID 建未知边，共享容量，至少缺一位 |
| R-003 | P1／02、04 | L62–83：拥有未知但技能2已知7、要求8，跳过技能比较会掩盖硬缺口。先汇总已知否决条件 |
| R-004 | P1／06 | L14、116：输出路径等于输入可能覆盖原件，文件名含账号会泄露。拒绝同一文件及别名，摘要仅存角色和哈希 |
| R-005 | P1／06 | L13–14、126：干净环境根目录无法直接导入 `src` 下包。给出免安装可运行入口 |

## 报告核对与复核

首次评议，无旧编号。建议保留三层匹配及独立可行解放行，L100 改为可验证的冲突见证，免承诺最小集。上述 P1 应在修订稿处理，未核实字段语义交负责人裁定。未批准开工。

---

## Gemini 处理意见与修订追踪（原文外记录）

第 1 稿（[01-plan.md](01-plan.md)）保持原样供追溯；全部修订落地至第 2 稿（[01-plan-v2.md](01-plan-v2.md)）。

| 编号 / 项 | 结论 | 理由与第 2 稿修订方式 | 是否存在分歧 |
| --- | --- | --- | --- |
| R-001（P1） | **采纳** | 第 1 稿确实存在 `difficulty: null` 同时命中两态的矛盾，以及将 `module: []` / 未知键 `false` 等未证实哨兵放行的风险。第 2 稿已明确互斥判定顺序：`difficulty` 省略或 `null` 归 `unsupported`，布尔或非 `int`/`str` 归 `invalid_input`，非 `1`/非 `"normal"` 归 `unsupported`；`module` 仅将省略/`null` 视为无要求，其余一切值（含 `0`/`""`/`false`/`[]`/`{}`）判 `UNSUPPORTED`；`requirements` 下其他未知键只要非 `null` 一律判 `UNSUPPORTED`。同时将 `elite`/`level`/`skill_level`/`potential` 的 `0` 哨兵列为待负责人核实项。 | 无分歧（未核实哨兵口径一并交负责人确认） |
| R-002（P1） | **采纳** | 反例成立：个人表有 2 个同名「甲」而作业有 3 个仅选「甲」位置时，若建独立歧义节点会掩盖鸽笼冲突、误报 `needs_info`。第 2 稿改为向所有匹配的真实候选 `id` 建边并共享右侧干员容量：单个候选若已硬不满足标 `UNSATISFIED`，命中未支持限制标 `UNSUPPORTED`，否则至多标 `UNKNOWN`（附 `name_ambiguity` 与候选 `id` 列表，绝不进 G1）。3 位争 2 名真实干员时 G3 匹配数 $\le 2 < 3$，精准返回 `not_satisfied`（至少缺 1 位）。 | 无分歧 |
| R-003（P1） | **采纳** | 反例成立：`own: null` 但已知 `skill_2 == 7 < 8` 时跳过练度比较会掩盖硬缺口，违反 REQ-04。第 2 稿改为先独立汇总全部已知否决条件：只要 `own is False`，或（在 `own is not False` 时）任一已知 `elite`/`level`/`skill_level` 明确低于门槛，即直接判 `UNSATISFIED`；不存在硬否决时再依次判定 `UNSUPPORTED` → `UNKNOWN` → `SATISFIED`。 | 无分歧 |
| R-004（P1） | **采纳** | 风险成立：若 `--json-out` 与输入同文件（含相对路径/大小写/符号链接/硬链接别名）会破坏只读约束；若摘要保留文件名，文件名含账号/UID 会泄露隐私。第 2 稿规定写入前用 `Path.resolve()` 与 `os.path.samefile()` 拒绝与任一输入同文件及别名；报告 `inputs` 与错误消息不再输出任何路径或文件名，仅保留固定角色名（`copilot` / `roster`）、`sha256`、字节大小与结构计数。 | 无分歧 |
| R-005（P1） | **采纳** | 风险成立：`src/` 布局在未安装包的干净环境从仓库根目录执行 `python -m arknights_planner` 或 `python -m unittest discover -s tests` 会触发导入失败。第 2 稿改为仓库根目录直置包 `arknights_planner/`（免安装、免 `PYTHONPATH`），保证从仓库根目录零配置直接运行示例与 `unittest`。 | 无分歧 |
| 附注：冲突见证表述 | **采纳** | 保留三层匹配（G1 → G2 → G3）与「独立可行解放行」设计；将第 1 稿 L100「提取最小 Hall 冲突集」修订为「提取可验证的 Hall 冲突见证 $A \subseteq S$（满足 $|A| > |N(A)|$，不承诺全局最小基数）」，消除验收口径歧义。 | 无分歧 |

### 留待负责人裁定的未决语义
本次评议全部 P1 发现均已达成一致并完成修订，无模型间技术分歧；以下产品语义约定按规则交负责人最终确认：
1. `difficulty` 省略或为 `0`/`3` 时，是否维持第 2 稿的保守拒绝（仅接受显式 `1` 或 `"normal"`）。
2. 哨兵值矩阵：`elite`/`level`/`skill_level`/`potential` 将 `0` 视为无要求，而 `module` 仅将省略/`null` 视为无要求、未知键仅将 `null` 视为无要求，是否认可。
3. 同组内某候选含未支持模组限制、另一候选已确定满足时，按三层匹配判 `matched`（并附非阻塞未支持提示）是否认可。
4. 个人表同文件 `overrides` 局部覆盖格式是否符合个人使用习惯。
