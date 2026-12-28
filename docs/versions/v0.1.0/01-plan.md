# 开发规划 · v0.1.0 · 第 1 稿

- **本版目标**：交付离线只读的普通关 MAA 作业阵容核对 CLI 工具（Python 3.10+ 标准库），锁定双输入 JSON 数据契约、练度比较真值表、三层二分图匹配与五态报告格式，完整覆盖 `REQ-01` ~ `REQ-06`。
- **规模与理由**：大版本（首次定义核心数据契约、支持矩阵与判定边界；按 `workflow/RULES.md` 与实施企划第 6 节先提交草案并委派独立 GPT 评议一次，经负责人批准后再开发）。
- **基线提交**：`c8930fbd1134827138027f04573317ee82682e09`
- **工作分支**：`version/v0.1.0`
- **范围外事项**：不写业务代码与测试（本阶段仅规划）；运行时不连游戏、不联网、不改原文件、不调用大模型、不解析 `actions` 费用/站位/技能轴、不处理突袭/模组/潜能/助战/自创替代、不承诺求全局最少补录字段。

## 方案与取舍

### 1. 整体架构与文件规划（批准后创建）
采用单包四模块加 CLI 入口与 `unittest` 测试，不拆多服务：
- `src/arknights_planner/__init__.py`：版本常量与公共导出。
- `src/arknights_planner/__main__.py`：标准库 `argparse` CLI 入口（`python -m arknights_planner check <copilot.json> <roster.json> [--json-out <path>]`）。
- `src/arknights_planner/models.py`：强类型 `dataclass` / `Enum`（五态枚举、边状态枚举、位置/候选/干员/问题/报告结构）。
- `src/arknights_planner/parser.py`：只读读取与 SHA-256 摘要、JSON 校验、MAA 作业支持矩阵校验、个人表去重/消歧与 `overrides` 局部覆盖及来源冲突保留。
- `src/arknights_planner/matcher.py`：属性真值表评估、三层二分图匹配（确定满足 → 允许未知 → 乐观含未支持）、最小费用最大匹配（降低非必要追问）、Hall 最小冲突集归因。
- `src/arknights_planner/reporter.py`：脱敏处理（仅保留文件名基名，剥离绝对路径）、中文可读摘要与机器可读 JSON 报告生成。
- `examples/`：全部虚构样例（第 1 节甲/乙/丙基础作业 + 空白/8/7 三份个人表、双位争甲冲突样例、含模组限制超范围样例、同名歧义样例）。
- `tests/`：标准库 `unittest`，按 `REQ-01` ~ `REQ-06` 与边界矩阵分文件覆盖。

### 2. 数据契约与支持矩阵（核心锁定项）

#### 2.1 普通关 MAA 作业 JSON 支持矩阵
| 字段路径 | 受支持值 | 哨兵值（视为无要求） | 拒绝/超出范围判定 |
| --- | --- | --- | --- |
| `$.stage_name` | 非空字符串（去首尾空白） | 无（必填） | 缺失、空串、非字符串 → `invalid_input` |
| `$.difficulty` | 显式普通模式：整数 `1` 或字符串 `"normal"`（大小写不敏感） | 无（v0.1.0 保守不猜省略值） | 省略、`null`、`0`、`2`（突袭）、`3`（混合/未确认普通专属）、其他值 → `unsupported`（标 `$.difficulty`）；非 int/str → `invalid_input` |
| `$.opers` | 列表（与 `groups` 不可同时为空）；每项为一个固定位置 | 省略或 `[]`（当 `groups` 非空时） | 非列表或两者皆空 → `invalid_input` |
| `$.groups` | 列表；每项含非空 `opers` 列表（可选 `name`），每组占 1 位 | 省略或 `[]`（当 `opers` 非空时） | 任一组 `opers` 缺失或空列表 `[]` → `invalid_input`（标 `$.groups[i].opers`） |
| `...opers[k].name` / `.id` | `name` 必填非空字符串；可选 `id` 非空字符串 | `id` 可省略 | `name` 缺失/空串/非字符串 → `invalid_input` |
| `...opers[k].skill` | 整数 `1`、`2`、`3` | 仅在无 `skill_level` 门槛时允许省略/`null`（记入 `unchecked`） | 非法整数/类型（如 `0`、`4`、字符串）→ `invalid_input`；存在有效 `skill_level` 门槛但 `skill` 省略/`null` → `unsupported`（拒绝默认猜技能 1） |
| `...opers[k].skill_usage` | 任意标量（仅作只读数据，v0.1.0 不核对释放时机） | 省略/`null` | 不阻塞，统一在 `unchecked` 标注未核对技能时机 |
| `...requirements.elite` | 整数 `0`、`1`、`2` | 省略、`null`、`0` | 负数、`>2`、布尔/非整数 → `invalid_input` |
| `...requirements.level` | 正整数 `>= 1` | 省略、`null`、`0` | 负数、布尔/非整数 → `invalid_input` |
| `...requirements.skill_level` | 整数 `1..10`（8-10 对应专一至专三） | 省略、`null`、`0` | 负数、`>10`、布尔/非整数 → `invalid_input` |
| `...requirements.module` | 仅支持无要求 | 省略、`null`、`0`、`""`、`false`、`{}`、`[]` | 任何非空/非零有效值 → 该候选标 `UNSUPPORTED`（标精确字段路径，绝不静默跳过） |
| `...requirements.potential` | 仅支持无要求 | 省略、`null`、`0`、`1` | `>= 2` → 该候选标 `UNSUPPORTED`；`< 0`/非整数 → `invalid_input` |
| `...requirements.<其他未知键>` | 仅支持无要求 | 省略、`null`、`0`、`""`、`false`、`{}`、`[]` | 任何非空/非零有效值 → 该候选标 `UNSUPPORTED`（防止静默跳过新限制） |
| 助战字段（如 `support`/`is_support`/`use_support`） | 仅支持 `false`/`null`/省略 | 省略、`null`、`false` | 真值或非空值 → `UNSUPPORTED`（标精确字段路径） |
| `$.actions` / `$.doc` | 仅作只读数据，不解析执行 | 可省略 | 不执行文本内容；`unchecked` 明确列出未核对费用、站位、技能时机与 `actions` 中未列于顶层的干员 |

> **说明**：JSON 中布尔值在 Python 中是 `int` 子类，解析器须显式排除 `isinstance(v, bool)` 混入整数校验。

#### 2.2 个人手填阵容 JSON 契约与覆盖合并
- 结构：`{"schema_version": "0.1.0", "operators": [...], "overrides": [...]}`（`overrides` 可选）。
- 每条 `operators[i]`：
  - `id`（必填非空字符串，全表唯一；重复 `id` → `invalid_input`）
  - `name`（必填非空字符串；允许不同 `id` 同 `name`，供消歧机制验证）
  - `own`：`true`（已拥有）/ `false`（明确未拥有）/ `null` 或省略（未核对）
  - `elite`：`0 | 1 | 2 | null`（省略为 `null`）
  - `level`：正整数 `>= 1` 或 `null`（省略为 `null`）
  - `skills`：对象，键仅允许 `"1"`、`"2"`、`"3"`，值为 `1..10` 或 `null`（缺键视为 `null`）
  - `source`（可选字符串，默认 `"manual"`）
- 局部覆盖（`overrides`）：按 `id` 定位基础条目（未命中基础 `id` 时报 `invalid_input`）；**仅覆盖 `overrides` 中显式出现的字段**（`skills` 按子键粒度覆盖，不清空其他技能等级）；当覆盖值与原值不同时，在内存中保留 `field_sources` 冲突记录（含原值、原来源、新值、新来源），不修改磁盘文件。
- 数据一致性提示：若 `own: false` 但同时填写了非空 `elite`/`level`/`skills`，判定仍按未拥有处理，并在 `issues` 记录告警。

#### 2.3 精英阶段、等级与技能比较真值表
设作业候选要求 `(req_elite, req_level, req_skill, req_skill_level)`（无要求时对应数值为 `0`），对已解析到唯一干员 `op`：
1. **拥有状态**：
   - `op.own is False` → `UNSATISFIED`（明确未拥有，不追问练度/技能）。
   - 未登记于个人表或 `op.own is None` → `UNKNOWN`（追问是否拥有；若作业有练度/技能要求，同时列明拥有后需核对的属性）。
2. **精英与等级比较**（仅当 `op.own is True`）：
   - `req_elite == 0` 且 `req_level == 0` → `SATISFIED`（不追问 `elite` 与 `level`）。
   - `req_elite > 0` 且 `req_level == 0`：
     - `op.elite is None` → `UNKNOWN`（缺 `elite`）
     - `op.elite >= req_elite` → `SATISFIED`
     - `op.elite < req_elite` → `UNSATISFIED`（精英阶段不足）
   - `req_level > 0`（无论 `req_elite` 为 `0`/`1`/`2`）：
     - `op.elite is None` → `UNKNOWN`（先补 `elite`；若高阶可免看低阶等级）
     - `op.elite > req_elite` → **`SATISFIED`**（即使 `op.level` 为 `None` 或小于 `req_level`，不误套低阶段等级门槛）
     - `op.elite < req_elite` → `UNSATISFIED`（即使 `op.level` 未知也已确定不足）
     - `op.elite == req_elite`：
       - `op.level is None` → `UNKNOWN`（缺 `level`）
       - `op.level >= req_level` → `SATISFIED`
       - `op.level < req_level` → `UNSATISFIED`（还差 `req_level - op.level` 级）
3. **指定技能等级比较**（仅当 `op.own is True` 且 `req_skill_level > 0`）：
   - 读取 `op.skills.get(str(req_skill))`（绝不拿其他技能替代）。
   - `None` → `UNKNOWN`（缺技能 `req_skill` 等级）。
   - `>= req_skill_level` → `SATISFIED`。
   - `< req_skill_level` → `UNSATISFIED`（技能 `req_skill` 还差 `req_skill_level - actual` 级）。
4. **单候选综合边状态优先级**：
   - 若存在任意硬不满足（`own: false`、精英/等级/技能明确低于要求）→ `UNSATISFIED`（如该候选同时含未支持字段，仍在 `issues` 登记该字段路径以防静默跳过）。
   - 否则若存在未支持限制（如 `module`、`potential >= 2`、有技能门槛却缺 `skill`）→ `UNSUPPORTED`。
   - 否则若存在名称歧义或未知属性 → `UNKNOWN`。
   - 否则 → `SATISFIED`。

#### 2.4 三层二分图匹配、确定性与五态裁定
- **顶点建模**：
  - 左侧顶点：所有位置 $S$（`opers` 每项 1 位 + `groups` 每组 1 位，共 $m$ 位）。
  - 右侧顶点：唯一干员身份（已登记用 `id`；未登记用规范化虚拟键 `unregistered::<name>`，确保两个位置同时要求同一个未登记干员时仍能发现争用冲突；同名歧义候选不绑定具体 `id`，记为独立未消歧项，若无其他确定解则要求补资料消歧）。
  - 若同一组内多次出现同一干员（如不同技能选项），取该 `(slot, op)` 对的最优边状态（`SATISFIED > UNKNOWN > UNSUPPORTED > UNSATISFIED`）。
- **确定性保障**：构图前对各位置候选按规范键 `(edge_rank, operator_key, skill)` 排序，确保候选顺序打乱既不改变可行性，也不改变最终确定性输出。
- **五态裁定顺序**：
  1. 解析/结构校验失败 → **`invalid_input`**。
  2. 作业顶层命中未支持规则（如非普通 `difficulty`、顶层助战）→ **`unsupported`**。
  3. **第一层 G1（仅 `SATISFIED` 边）**：求最大二分匹配。若匹配数 $= m$ → **`matched`**（记录逐位置分配与留人依据；同组未使用的未知/未支持候选不阻塞，记入 `unchecked`/非阻塞提示；强制声明未验证费用、站位、技能时机与通关）。
  4. **第二层 G2（`SATISFIED` + `UNKNOWN` 边，不含 `UNSUPPORTED`）**：求**最小费用最大匹配**（`SATISFIED` 边代价 `0`，`UNKNOWN` 边代价 `1`，尽量复用已确定干员以减少无谓追问）。若匹配数 $= m$ → **`needs_info`**（仅针对匹配中落到 `UNKNOWN` 边的位置给出待补资料清单）。
  5. **第三层 G3（`SATISFIED` + `UNKNOWN` + `UNSUPPORTED` 边，仅排除 `UNSATISFIED`）**：求最大匹配。
     - 若匹配数 $< m$ → **`not_satisfied`**（证明即使忽略所有未知与未支持项仍存在硬缺口！通过交错树提取最小 Hall 冲突集 $A$，精准说明哪些位置争用哪几名干员及至少缺几位，或哪些位置无任何可行候选及练度差值；同时在 `issues` 保留所有命中的未支持字段，避免无关未知项掩盖硬缺口）。
     - 若匹配数 $= m$ → **`unsupported`**（无法脱离未支持规则证明有解，保守返回超出支持范围并列出关键未支持字段路径）。

#### 2.5 最小可运行示例（第 1 节虚构场景，批准后落地到 `examples/`）
- 作业 `example_copilot.json`：`stage_name: "TEST-1-1"`，`difficulty: 1`，`opers`: `[{"name": "甲"}, {"name": "丙", "skill": 2, "requirements": {"skill_level": 8}}]`，`groups`: `[{"name": "守门", "opers": [{"name": "甲"}, {"name": "乙"}]}]`。
- 个人表 `roster_unknown.json`（甲/乙满足，丙 `skills: {"2": null}`）→ `needs_info`（守门=乙，输出=甲，治疗=丙待补技能 2 等级）。
- 个人表 `roster_pass.json`（丙 `skills: {"2": 8}`）→ `matched`（「阵容要求匹配，未验证通关」）。
- 个人表 `roster_fail.json`（丙 `skills: {"2": 7}`）→ `not_satisfied`（「练度不足，丙的技能 2 还差 1 级」）。

### 3. 替代方案、风险与回退
- **替代方案 1（贪心按位置顺序分配）**：实现简单但会在「甲或乙 + 只能甲」上误报缺人，且依赖顺序 → **拒绝**，采用二分图匹配。
- **替代方案 2（`difficulty` 省略时默认当普通关）**：兼容更多手写精简 JSON，但存在把未标注突袭作业误当普通关的风险 → **第 1 稿保守拒绝省略值**，待 GPT 评议与负责人裁定。
- **替代方案 3（把未支持字段当作全作业一票否决，而非在 G1 证明有解时放行）**：更简单，但若某任选组有「甲（需模组）」和「乙（无模组且已满足）」，一票否决会无视乙已经独立凑齐阵容的事实；三层图（G1 → G2 → G3）兼顾「可独立证明有解则不误拒」与「无法独立证明时保守报 `unsupported`」。
- **主要风险与缓解**：
  1. 真实 MAA JSON 字段变体（如 `difficulty` 位掩码 `0`/`3` 或 `skill` 默认值习惯）可能触发较多 `unsupported` → 明确原因与字段路径，后续小版本在核验语义后再放宽。
  2. 同名歧义干员若出现在多个位置时的冲突计算容易误判 → 仅对唯一身份做冲突归因，歧义条目明确要求补 `id`。
  3. 路径泄露风险 → 报告统一只存 `Path(p).name` + 文件 SHA-256，并在 `unittest` 中断言输出不含用户主目录或绝对路径分隔符模式。
- **回退策略**：v0.1.0 为全新离线子包，全部改动隔离在 `version/v0.1.0` 分支，无外部状态或全局配置变更，随时可按提交回退。

### 4. 任务拆解（批准后执行）

| 任务 | 需求 | 步骤和依赖 | 验收方式 | 预期结果 |
| --- | --- | --- | --- | --- |
| T-01 | REQ-01, REQ-02 | 创建包骨架与 `models.py`、`parser.py`：实现双 JSON 只读解析、布尔排除校验、支持矩阵、个人表去重/消歧与 `overrides` 覆盖合并（无前置依赖） | `unittest` 测试合法解析、缺关卡、空组、非普通难度、重复 `id`、同名歧义、覆盖合并保留来源 | 所有合法样例解析正确，非法与超范围输入精准给出原因及字段路径 |
| T-02 | REQ-02, REQ-03, REQ-05 | 实现 `matcher.py`：精英/等级/技能真值表、三层二分图匹配（G1 确定 / G2 最小费用未知 / G3 乐观）、规范排序与 Hall 冲突集归因（依赖 T-01） | `unittest` 覆盖精 2 Lv1 过精 1 Lv50、技能 1 不替技能 2、甲乙争用、双位争甲、打乱候选顺序、模组限制放行/拦截两类场景 | 所有匹配、冲突归因与顺序不变性断言全部通过 |
| T-03 | REQ-04, REQ-05, REQ-06 | 实现 `reporter.py` 与 `__main__.py`：五态报告 JSON 生成、中文摘要渲染、脱敏输入摘要、只读保证与文本仅作数据隔离（依赖 T-02） | `unittest` 与 CLI 端到端测试：运行第 1 节空白/8/7 三态样例、校验原文件 SHA-256 不变、校验无绝对路径/账号信息、校验未核对声明 | 三次结果精确匹配第 1 节期望，匹配态明确标注「未验证通关」，原文件零修改 |
| T-04 | REQ-01 ~ REQ-06 | 编写 `examples/` 虚构样例集、完整 `tests/` 回归集，生成实现报告 `02-implementation.md`、用户说明 `03-release-notes.md` 与脱敏测试证据，派发独立 GPT 审查（依赖 T-03） | 从仓库根目录一键执行 CLI 示例与 `python -m unittest discover -s tests`，核对全量证据 | 全部 `REQ-01` ~ `REQ-06` 测试通过且零密钥/离线可复现 |

## 独立规划评议

第 1 稿提交后将按 `workflow/RULES.md` 委派 Codex 提供商的 GPT 进行一次独立规划评议，评议原文归档至 `docs/versions/v0.1.0/plan-review.md`，逐项回应并产出修订稿（第 2 稿）。

## 请负责人决定

- 当前为 **第 1 稿（规划评议前草案）**，尚未进入批准环节。待 GPT 独立规划评议完成并提交修订稿后，请负责人重点裁定：
  1. `difficulty` 省略或为 `0`/`3` 时，是否保持保守拒绝（仅接受显式普通模式 `1` / `"normal"`）。
  2. 任选组中若某候选项含未支持模组限制，但同组另一候选项已确定满足时，是否允许判定为 `matched`（并在非阻塞提示中标注该未支持字段）。
  3. 个人表同文件 `overrides` 覆盖方案与最小虚构样例契约是否符合使用习惯。
- **当前状态**：规划中（待提交草案并委派 GPT 评议），未批准开工。
