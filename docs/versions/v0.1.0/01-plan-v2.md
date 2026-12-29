# 开发规划 · v0.1.0 · 第 2 稿

- **本版目标**：交付离线只读的普通关 MAA 作业阵容核对 CLI 工具（Python 3.10+ 标准库），锁定双输入 JSON 数据契约、练度比较真值表、三层二分图匹配与五态报告格式，完整覆盖 `REQ-01` ~ `REQ-06`。
- **规模与理由**：大版本（首次定义核心数据契约、支持矩阵与判定边界；已按 `workflow/RULES.md` 与实施企划第 6 节完成 Codex GPT 独立规划评议，本稿为吸收全部 5 项 P1 评议意见后的修订稿，保留第 1 稿 [01-plan.md](01-plan.md) 供追溯）。
- **基线提交**：`c8930fbd1134827138027f04573317ee82682e09`
- **前序草案与评议**：第 1 稿 `f9302367e300df717a95e37ae35ebee2e8e68807`（[01-plan.md](01-plan.md)）、独立评议归档 [plan-review.md](plan-review.md)
- **工作分支**：`version/v0.1.0`
- **范围外事项**：本阶段不写代码与测试；运行时不连游戏、不联网、不改原文件、不调用大模型、不解析 `actions` 费用/站位/技能轴、不处理突袭/模组/潜能/助战/自创替代、不承诺求全局最少补录字段或全局最小冲突集。

## 方案与取舍

### 1. 整体架构与免安装入口（修订 R-005、R-004）
采用单包四模块加 CLI 入口与 `unittest` 测试，直接置于仓库根目录（放弃 `src/` 布局），确保在干净 Python 3.10+ 环境中从仓库根目录**免安装、免 `PYTHONPATH`** 直接运行示例与全部测试：
- `arknights_planner/__init__.py`：版本常量与公共导出。
- `arknights_planner/__main__.py`：标准库 `argparse` CLI 入口（`python -m arknights_planner check <copilot.json> <roster.json> [--json-out <path>]`）；写入 `--json-out` 前必须校验不得与任一输入为同一文件或其别名（防覆盖护栏，见第 2.5 节）。
- `arknights_planner/models.py`：强类型 `dataclass` / `Enum`（五态枚举、边状态枚举、位置/候选/干员/问题/报告结构）。
- `arknights_planner/parser.py`：只读读取与 SHA-256 计算、严格类型校验（显式排除 `bool` 混入 `int`）、MAA 作业支持矩阵校验、个人表去重/同名索引与 `overrides` 局部覆盖及来源冲突保留。
- `arknights_planner/matcher.py`：先汇总硬否决条件的属性评估、同名歧义共享真实候选容量建图、三层二分图匹配（G1 确定 → G2 最小费用未知 → G3 乐观）、规范排序与可验证 Hall 冲突见证提取。
- `arknights_planner/reporter.py`：彻底脱敏输入摘要（仅角色名 + SHA-256 + 字节数 + 结构计数，不含路径与文件名）、中文可读摘要与机器可读 JSON 报告生成。
- `examples/`：全部虚构样例（第 1 节甲/乙/丙基础作业 + 空白/8/7 三份个人表、双位争甲冲突样例、含模组限制超范围样例、同名歧义与三坑争双同名样例）。
- `tests/`：标准库 `unittest`，仓库根目录执行 `python -m unittest discover -s tests` 直接通过，逐条映射 `REQ-01` ~ `REQ-06`。

### 2. 数据契约与支持矩阵（修订 R-001）

#### 2.1 普通关 MAA 作业 JSON 支持矩阵（互斥优先级明确）
校验顺序：**先结构与类型校验（`invalid_input`），再支持范围校验（`unsupported`）**，各分支严格互斥，无二义重叠：

| 字段路径 | 合法且受支持值 | 哨兵值（视为无要求） | `invalid_input` 条件 | `unsupported` 条件 |
| --- | --- | --- | --- | --- |
| `$.stage_name` | 非空字符串（去首尾空白） | 无（必填） | 缺失、`null`、空串、非 `str` | 无 |
| `$.difficulty` | 整数 `1` 或字符串 `"normal"`（大小写不敏感） | 无（保守不猜缺省值） | 类型非 `int`/`str` 且非 `null`（含 `bool`、列表、对象） | 键省略、`null`、`int` 但非 `1`（如 `0`/`2`/`3`）、`str` 但非 `"normal"`（标 `$.difficulty`） |
| `$.opers` | 列表（与 `groups` 不可同时为空）；每项为一个固定位置 | 省略或 `[]`（当 `groups` 非空时） | 非列表，或 `opers` 与 `groups` 均为空/省略 | 无 |
| `$.groups` | 列表；每项含非空 `opers` 列表（可选 `name`），每组占 1 位 | 省略或 `[]`（当 `opers` 非空时） | 非列表、元素非对象、任一组 `opers` 缺失/非列表/空列表 `[]`（标 `$.groups[i].opers`） | 无 |
| `...opers[k].name` / `.id` | `name` 必填非空字符串；可选 `id` 非空字符串 | `id` 可省略或 `null` | `name` 缺失/空串/非 `str`；`id` 非 `str`（且非 `null`）或空串 | 无 |
| `...opers[k].skill` | 整数 `1`、`2`、`3` | 仅在无有效 `skill_level` 门槛时允许省略或 `null`（记入 `unchecked`） | 非 `int`（含 `bool`）且非 `null`，或整数不在 `{1,2,3}`（如 `0`/`4`/`-1`） | 存在有效 `skill_level` 门槛（`1..10`）但 `skill` 省略或 `null`（拒绝默认猜技能 1） |
| `...opers[k].skill_usage` | 任意 JSON 标量（仅作只读数据，v0.1.0 不核对释放时机） | 省略或 `null` | 非标量（对象/列表） | 不阻塞，统一在 `unchecked` 标注未核对技能时机 |
| `...requirements` | 对象或省略/`null` | 省略、`null`、`{}` | 非对象（且非 `null`） | 见下表子字段 |
| `...requirements.elite` | 整数 `0`、`1`、`2` | 省略、`null`、`0`（待负责人确认 `0` 哨兵） | 非 `int`（含 `bool`）且非 `null`，或 `<0` / `>2` | 无 |
| `...requirements.level` | 正整数 `>= 1` | 省略、`null`、`0`（待负责人确认 `0` 哨兵） | 非 `int`（含 `bool`）且非 `null`，或 `<0` | 无 |
| `...requirements.skill_level` | 整数 `1..10`（8–10 为专一至专三） | 省略、`null`、`0`（待负责人确认 `0` 哨兵） | 非 `int`（含 `bool`）且非 `null`，或 `<0` / `>10` | 无 |
| `...requirements.module` | 仅支持无要求 | **仅省略或 `null`**（从严不猜 `0`/`""`/`false`/`[]`/`{}`） | 无 | 任何非 `null` 值（含 `0`、`""`、`false`、`[]`、`{}`、正整数、非空串/对象）→ 候选标 `UNSUPPORTED` 并报精确路径 |
| `...requirements.potential` | 仅支持无要求 | 省略、`null`、`0`、`1`（待负责人确认 `0` 哨兵） | 非 `int`（含 `bool`）且非 `null`，或 `<0` | `>= 2` → 候选标 `UNSUPPORTED` 并报精确路径 |
| `...requirements.<未知键>` | 仅支持无要求 | **仅省略或 `null`** | 无 | 任何非 `null` 值（含 `false`/`0`/`""`/`[]`/`{}`）→ 候选标 `UNSUPPORTED` 并报精确路径 |
| 助战字段（顶层或候选 `support`/`is_support`/`use_support`） | 仅支持关闭/无助战 | 省略、`null`、`false` | 非 `bool`（且非 `null`） | `true` → 顶层判 `unsupported` / 候选标 `UNSUPPORTED` 并报精确路径 |
| `$.actions` / `$.doc` | 仅作只读数据，不解析执行 | 可省略 | 仅校验 JSON 语法，不执行文本内容 | `unchecked` 明确列出未核对费用、站位、技能时机与 `actions` 中未列于顶层的干员 |

> **说明**：所有整数字段校验均显式检查 `type(v) is int`（或 `isinstance(v, int) and not isinstance(v, bool)`），彻底杜绝 Python 布尔值混入整数。

#### 2.2 个人手填阵容 JSON 契约与覆盖合并
- 结构：`{"schema_version": "0.1.0", "operators": [...], "overrides": [...]}`（`overrides` 可选）。
- 每条 `operators[i]`：
  - `id`（必填非空字符串，全表唯一；重复 `id` → `invalid_input`）
  - `name`（必填非空字符串；允许不同 `id` 同 `name`，供同名消歧与共享容量验证）
  - `own`：`true`（已拥有）/ `false`（明确未拥有）/ `null` 或省略（未核对）；其他类型 → `invalid_input`
  - `elite`：`0 | 1 | 2 | null`（省略为 `null`）；非法值或 `bool` → `invalid_input`
  - `level`：正整数 `>= 1` 或 `null`（省略为 `null`）；`<= 0` 或非整数/`bool` → `invalid_input`
  - `skills`：对象，键仅允许 `"1"`、`"2"`、`"3"`，值为 `1..10` 或 `null`（缺键视为 `null`）；非法键或越界值 → `invalid_input`
  - `source`（可选字符串，默认 `"manual"`）
- 局部覆盖（`overrides`）：按 `id` 定位基础条目（未命中基础 `id` 报 `invalid_input`）；**仅覆盖 `overrides` 中显式出现的字段**（`skills` 按子键粒度覆盖，不清空未提及技能）；覆盖值与原值不同时在内存中记录 `field_sources` 冲突来源（原值/原来源/新值/新来源），绝不写回原文件。
- 数据一致性提示：若 `own: false` 但填写了非空 `elite`/`level`/`skills`，判定按未拥有处理，并在 `issues` 中记录数据矛盾提醒。

#### 2.3 属性评估真值表：先汇总已知否决条件（修订 R-003）
设作业候选要求 `(req_elite, req_level, req_skill, req_skill_level)`（无要求时对应数值为 `0`），对某一真实干员条目 `op` 按**两步法**评估：

**第一步：独立收集全部已知硬否决条件（不以 `own is True` 门控）**
1. **明确未拥有**：`op.own is False` → 硬否决（未拥有；直接结束该候选的未知项追问，不追问其练度/技能）。
2. **已知精英/等级不足**（只要 `op.own is not False` 且 `req_elite > 0 or req_level > 0`）：
   - 若 `op.elite is not None` 且 `op.elite < req_elite` → 硬否决（精英阶段不足，即使 `own` 或 `level` 未知）。
   - 若 `req_level > 0` 且 `op.elite == req_elite` 且 `op.level is not None` 且 `op.level < req_level` → 硬否决（等级还差 `req_level - op.level` 级，即使 `own` 未知）。
3. **已知指定技能等级不足**（只要 `op.own is not False` 且 `req_skill_level > 0` 且 `req_skill in {1,2,3}`）：
   - 读取 `actual = op.skills.get(str(req_skill))`（绝不拿技能 1 替技能 2）。
   - 若 `actual is not None` 且 `actual < req_skill_level` → 硬否决（技能 `req_skill` 还差 `req_skill_level - actual` 级，即使 `own` 为 `null`！彻底消除 R-003 掩盖硬缺口问题）。

**第二步：按严格优先级裁定单候选边状态**
1. 若第一步收集到**任一硬否决** → **`UNSATISFIED`**（若该候选同时含未支持字段，仍在 `issues` 登记精确字段路径以防静默跳过）。
2. 否则，若该候选命中**任一未支持限制**（如 `module` 非 `null`、`potential >= 2`、未知键非 `null`、有技能门槛却缺 `skill`、助战为 `true`）→ **`UNSUPPORTED`**。
3. 否则，检查**未知/待补项**（仅针对作业明确要求的属性，未要求的属性绝不追问）：
   - `op` 未登记于个人表或 `op.own is None` → 缺失 `own`；
   - `req_elite > 0` 且 `req_level == 0` 且 `op.elite is None` → 缺失 `elite`；
   - `req_level > 0`：
     - 若 `op.elite is None` → 缺失 `elite`（提示：确认精英阶段高于要求时可免补低阶等级）；
     - 若 `op.elite > req_elite` → **精英与等级直接满足**（即使 `op.level is None` 或低于 `req_level`，不追问 `level`）；
     - 若 `op.elite == req_elite` 且 `op.level is None` → 缺失 `level`；
   - `req_skill_level > 0` 且 `op.skills.get(str(req_skill)) is None` → 缺失 `skill_<req_skill>_level`；
   - 若存在同名歧义（该候选通过 `name` 匹配到多个真实 `id`）→ 附加 `name_ambiguity` 缺失项。
   - 若存在任意缺失项 → **`UNKNOWN`**。
4. 否则 → **`SATISFIED`**。

#### 2.4 同名歧义共享容量建图、三层二分匹配与五态裁定（修订 R-002 与 Hall 见证）
- **顶点与边建模**：
  - 左侧顶点：所有位置 $S$（`opers` 每项 1 位 + `groups` 每组 1 位，共 $m$ 位）。
  - 右侧顶点：唯一干员身份：
    - 已登记干员使用其唯一 `id`；
    - 未登记干员使用规范化虚拟键 `unregistered::<normalized_name>`（确保双位争同一个未登记干员时仍共享容量 1，可检测冲突）。
  - **同名歧义处理（修订 R-002）**：当作业候选未提供 `id` 且其 `name` 在个人表中命中多个真实 `id`（集合 $C = \{id_1, \dots, id_k\}$）时，**不创建独立虚拟节点**，而是对该位置向 $C$ 中每个真实顶点 $id_j$ 分别按第 2.3 节评估边并**共享右侧真实干员容量**：
    - 某 $id_j$ 若自身硬否决 → `UNSATISFIED`；
    - 否则若含未支持限制 → `UNSUPPORTED`；
    - 否则（因未消歧）→ 至多为 **`UNKNOWN`**（记录 `name_ambiguity` 与候选 `id` 列表，绝不作为 `SATISFIED` 进入 G1）。
    - **反例验证**：个人表有 2 个同名「甲」（`op_a1`, `op_a2`），作业有 3 个固定位都只能选「甲」→ 右侧真实容量合计为 2，G1/G2/G3 最大匹配均 $\le 2 < 3$ → 精准判定 **`not_satisfied`**（至少缺 1 位），不再误报 `needs_info`；若仅 1–2 个位置选「甲」且无硬否决 → G1 不可解、G2 可解 → 判定 **`needs_info`**，提示补 `id` 消歧。
  - 若同一组内多次引用同一右侧顶点 `op_key`，取最优边状态（`SATISFIED > UNKNOWN > UNSUPPORTED > UNSATISFIED`）。
- **确定性保障**：构图前对各位置候选按规范键 `(edge_rank, operator_key, skill)` 排序，确保候选顺序变化既不改变可行性，也不改变确定性输出。
- **五态裁定顺序**：
  1. 解析/结构/类型校验失败 → **`invalid_input`**。
  2. 作业顶层命中未支持规则（如非显式普通 `difficulty`、顶层助战）→ **`unsupported`**。
  3. **第一层 G1（仅 `SATISFIED` 边）**：求最大二分匹配。若匹配数 $= m$ → **`matched`**（逐位置解释留人依据；同组未使用的未知/未支持候选不阻塞，记录于非阻塞提示；强制声明「阵容要求匹配，未验证通关」及未核对费用、站位、技能时机）。
  4. **第二层 G2（`SATISFIED` + `UNKNOWN` 边，不含 `UNSUPPORTED`）**：求**最小费用最大匹配**（`SATISFIED` 边代价 `0`，`UNKNOWN` 边代价 `1`，优先复用已确定干员减少无谓追问）。若匹配数 $= m$ → **`needs_info`**（仅针对落到 `UNKNOWN` 边的位置给出待补资料清单）。
  5. **第三层 G3（`SATISFIED` + `UNKNOWN` + `UNSUPPORTED` 边，仅排除 `UNSATISFIED`）**：求最大匹配。
     - 若匹配数 $< m$ → **`not_satisfied`**（证明即便忽略全部未知与未支持规则仍存在硬缺口！从最大匹配残余交错树提取**可验证的 Hall 冲突见证** $A \subseteq S$ 满足 $|A| > |N(A)|$，列出冲突位置集合、争用干员集合与缺口下界 $|A|-|N(A)|$，或列出零可行候选位置的具体练度差值；同时在 `issues` 保留所有命中的未支持字段，确保硬缺口不被无关未知项掩盖）。
     - 若匹配数 $= m$ → **`unsupported`**（无法脱离未支持规则独立证明有解，保守返回超出支持范围并列出关键未支持字段路径）。

#### 2.5 只读防覆盖与彻底脱敏约定（修订 R-004）
- **只读与防覆盖**：
  - 全程以只读模式打开两个输入 JSON，绝不原地写回。
  - 若传入 `--json-out <out>`，在写入前用 `Path.resolve()` 规范化路径，并在目标已存在时调用 `os.path.samefile()` 与 `copilot`、`roster` 路径逐一比对（覆盖相对路径、Windows 大小写差异、符号链接与硬链接别名）；只要指向任一输入文件即**拒绝写入并返回非零退出码**。
- **彻底脱敏**：
  - 报告 JSON 的 `inputs` 仅记录固定角色（`"copilot"`、`"roster"`）、内容 `sha256`、文件字节数及解析计数（`slot_count`、`roster_count`），**不保存任何绝对路径、相对路径或文件名**（防止文件名含账号/UID 泄露）。
  - 终端摘要与错误消息统一采用 `copilot: $.字段路径` / `roster: $.字段路径` 定位问题，不输出用户路径与用户名。
  - 作业中 `doc`、`name`、`actions` 等文本仅作数据，不拼接命令或执行求值。

#### 2.6 最小可运行示例（第 1 节虚构场景，批准后落地到 `examples/`）
- 作业 `examples/copilot_basic.json`：`stage_name: "TEST-1-1"`，`difficulty: 1`，`opers`: `[{"name": "甲"}, {"name": "丙", "skill": 2, "requirements": {"skill_level": 8}}]`，`groups`: `[{"name": "守门", "opers": [{"name": "甲"}, {"name": "乙"}]}]`。
- `examples/roster_unknown.json`（甲/乙满足，丙 `skills: {"2": null}`）→ `needs_info`（守门=乙、输出=甲、治疗=丙待补技能 2 等级）。
- `examples/roster_pass.json`（丙 `skills: {"2": 8}`）→ `matched`（「阵容要求匹配，未验证通关」）。
- `examples/roster_fail.json`（丙 `skills: {"2": 7}`）→ `not_satisfied`（「练度不足，丙的技能 2 还差 1 级」）。
- 根目录直接运行示例命令（无需安装）：
  `python -m arknights_planner check examples/copilot_basic.json examples/roster_unknown.json`

### 3. 替代方案、风险与回退
- **替代方案 1（贪心按顺序分配）**：会在「甲或乙 + 只能甲」上误报缺人 → **拒绝**，采用三层二分图匹配。
- **替代方案 2（`src/` 布局 + 可编辑安装）**：需要额外 `pip install -e .` 或 `PYTHONPATH`，违背干净根目录零配置运行 → **拒绝**，改用根目录直置 `arknights_planner/` 包。
- **替代方案 3（任一未支持候选即整作业一票否决）**：在任选组已有其他确定满足干员时会误拒可行解 → **保留三层放行（GPT 评议已确认认可）**，同时在非阻塞提示中明示未支持字段。
- **主要风险与缓解**：
  1. 真实 MAA 作业的 `difficulty` 缺省或 `0`/`3` 及哨兵值可能偏多，保守策略会返回 `unsupported` → 精准报告字段路径和原因，待后续小版本核验语义后再按需放宽。
  2. 同名歧义与真实干员共享容量时，若个人表漏登记一名额外同名干员，工具只能基于当前已登记表做容量判断 → 在冲突/待补说明中列出已匹配到的具体候选 `id`，便于玩家核对是否漏录。
- **回退策略**：全部改动位于 `version/v0.1.0` 分支，纯离线只读无外部状态或全局配置变更，随时可按 Git 提交回退。

### 4. 任务拆解（批准后执行）

| 任务 | 需求 | 步骤和依赖 | 验收方式 | 预期结果 |
| --- | --- | --- | --- | --- |
| T-01 | REQ-01, REQ-02, REQ-05 | 创建根目录包 `arknights_planner/`（`models.py`、`parser.py`）：双 JSON 只读解析、互斥校验与布尔排除、从严哨兵支持矩阵、个人表去重/同名索引与 `overrides` 覆盖合并保留来源（无前置依赖） | `unittest` 覆盖缺关卡、空组、`difficulty: null/0/2/3/bool`、`module: 0/[]/""/false`、未知键 `false`、重复 `id`、同名索引、覆盖保留来源 | 所有合法样例解析正确；`invalid_input` 与 `unsupported` 互斥清晰、字段路径精确 |
| T-02 | REQ-02, REQ-03, REQ-05 | 实现 `matcher.py`：先汇总已知硬否决（含 `own: null` + 技能不足反例）、精 2 未知等级过精 1 门槛、同名歧义共享真实候选容量、三层二分图匹配（G1/G2 最小费用/G3）、规范排序与可验证 Hall 冲突见证（依赖 T-01） | `unittest` 覆盖甲乙争用、双位争甲、三位争双同名甲、打乱候选顺序、`own: null` 硬否决不被掩盖、模组放行与拦截两类场景 | 所有匹配、冲突见证与顺序不变性断言全部通过 |
| T-03 | REQ-04, REQ-05, REQ-06 | 实现 `reporter.py` 与 `__main__.py`：五态报告 JSON、中文摘要、防覆盖护栏（同文件及路径/链接别名拒绝写入）、彻底脱敏（无路径/无文件名，仅角色+SHA-256）、未核对声明（依赖 T-02） | `unittest` + 根目录 CLI 端到端测试：第 1 节空白/8/7 三态、原文件 SHA-256 不变、`--json-out` 指向输入或别名时报错不写、断言报告无路径/文件名/账号串 | 三次结论精确符合第 1 节，匹配态声明「未验证通关」，只读与脱敏全部通过 |
| T-04 | REQ-01 ~ REQ-06 | 补充 `examples/` 虚构样例集与全量 `tests/` 回归集，撰写 `02-implementation.md`、`03-release-notes.md` 与脱敏证据，派发独立 GPT 代码审查（依赖 T-03） | 新环境从仓库根目录直接执行 CLI 示例与 `python -m unittest discover -s tests` | 免安装免密钥离线可复现，全量 `REQ-01` ~ `REQ-06` 通过且证据与候选提交一致 |

## 独立规划评议

已完成 1 次 Codex 提供商 `gpt-6.3-astra` 独立规划评议（针对第 1 稿提交 `f9302367e300df717a95e37ae35ebee2e8e68807`），评议原文与逐项处理意见完整归档于 [plan-review.md](plan-review.md)。
- **发现与采纳情况**：GPT 共提出 5 项 P1 问题（R-001 ~ R-005）及 1 项表述建议（可验证 Hall 冲突见证），经核实全部成立并已**全数采纳**落地到本第 2 稿；第 1 稿 [01-plan.md](01-plan.md) 原样保留。
- **技术分歧**：无模型间分歧；未证实的业务字段语义按规则留待负责人裁定。

## 请负责人决定

当前待批准稿次为 **v0.1.0 规划第 2 稿**（[01-plan-v2.md](01-plan-v2.md)）。请在批准开工前确认以下 4 项语义取舍：
1. **`difficulty` 字段**：是否认可仅接受显式普通模式 `1` 或 `"normal"`，并将省略/`null`/`0`/`2`/`3` 均保守判 `unsupported`？
2. **哨兵值矩阵**：是否认可 `elite`/`level`/`skill_level`/`potential` 将 `0` 视为无要求，而 `module` 仅将省略/`null` 视为无要求、未知键仅将 `null` 视为无要求？
3. **同组局部未支持候选**：当任选组内既有含未支持模组限制的候选、又有已确定满足的候选时，是否认可按三层匹配判 `matched`（并在非阻塞提示中标注该未支持字段）？
4. **个人表局部覆盖**：个人阵容 JSON 同文件使用 `operators` + 可选 `overrides`（局部覆盖并保留来源冲突）是否符合你的使用习惯？

- **当前状态**：**待批准**（未批准开工，禁止写代码、测试、装依赖、运行游戏、修改全局配置、合并或推送）。
