# 明日方舟关卡规划 Agent：前期规划

> 版本：2026-12-28 · 服务器：国服 · 使用范围：个人自用
> 本文档用于交给开发统筹（t3code）拆分任务。第 2 节中的事实均已实际核实，第 8 节列出尚未验证的假设。

## 1. 目标与范围

**一句话目标**：输入一个关卡和我自己的干员练度，自动生成一份能过关的打法，交给 MAA 执行；失败后根据结果修改打法重试。

**与现有工具的区别**：社区作业默认你拥有作业里的干员，MAA 只负责照着执行。本项目按"我手上有什么"来规划打法。

**第一阶段范围（MVP）**
- 只做普通活动关和主线普通关：无特殊玩法，或特殊机制可以忽略。
- 目标是过关，三星优先，不追求少人。
- 允许用真实游戏试错：每次尝试几分钟，几次以内收敛就算合格。

**明确不做（后续阶段再考虑）**
- 少人解、高难（危机合约、突袭高难）。
- 战斗模拟器。
- 集成战略、保全派驻、生息演算等特殊模式。
- 依赖装置、地形互动或复杂敌人机制的关卡。

## 2. 已核实的数据与工具

### 2.1 关卡数据：ArknightsGameData（拆包）

- 仓库：`https://github.com/Kengxxiao/ArknightsGameData`，国服数据在 `zh_CN/gamedata/`。2026-12-23 仍在更新。
- 原始文件地址前缀：`https://raw.githubusercontent.com/Kengxxiao/ArknightsGameData/master/zh_CN/gamedata/`
- 查找关卡文件：在 `excel/stage_table.json` 的 `stages[stageId].levelId` 中查到路径，再拼成 `levels/<levelId 小写>.json`。
  - 例：`act56side_ex01`（DS-EX-1 坏巫婆）对应 `levels/activities/act56side/level_act56side_ex01.json`。
- 关卡文件中已确认存在的字段：

| 字段 | 内容 |
|---|---|
| `options` | 部署上限 `characterLimit`、初始费用 `initialCost`、费用上限 `maxCost`、回费间隔 `costIncreaseTime`、目标点耐久 `maxLifePoint` |
| `mapData.map` + `mapData.tiles` | 二维格子索引加格子定义：`tileKey`（road/wall/forbidden/start/end/floor/活动特殊格）、`heightType`（LOWLAND/HIGHLAND）、`buildableType`（MELEE/RANGED/NONE） |
| `routes` | 每条路线的 `motionMode`（WALK/FLY）、起点、终点，以及 `checkpoints`（MOVE 到某格，或 WAIT_FOR_SECONDS 等待 N 秒） |
| `waves[].fragments[].actions[]` | 出怪动作：`key`（敌人 ID）、`count`、`interval`、`preDelay`、`routeIndex`、`hiddenGroup`（例如 `raid` 表示只在突袭出现） |
| `enemyDbRefs` | 本关用到的敌人 ID 和等级，属性在 `levels/enemydata/enemy_database.json` |
| `runes` / `globalBuffs` | 关卡全局效果，例如突袭的属性倍率 |

- **坐标注意**：`routes` 中的 `row` 从下往上计数，`mapData.map[0]` 是最上面一行。转换公式：`map 下标 = 高度 - 1 - row`。
- 干员相关表（均已确认存在）：`excel/character_table.json`（职业、费用、阻挡数、再部署时间、各阶段属性）、`excel/skill_table.json`、`excel/range_table.json`（攻击范围格子）、`excel/uniequip_table.json`（模组）。

### 2.2 实例验证：DS-EX-1 坏巫婆

从关卡文件解析出的出怪时间线，与 PRTS 文字情报一致：

| 时间 | 敌人 | 路线 | 备注 |
|---|---|---|---|
| 0s | 巫师A ×2 | 0、1（左、右门） | 出场后原地等 9 秒 |
| 3s | 巫师E ×2 | 2、3 | |
| 6s | 巫师end ×2 | 4、5 | `hiddenGroup=raid`，只在突袭出现 |

时间只是各级 `preDelay` 加总的近似值，见第 8 节第 2 条。

### 2.3 PRTS Wiki

- 关卡页源码可以直接拿：`https://prts.wiki/index.php?title=<页面名>&action=raw`。
- 能提供：关卡参数、敌人数量、文字情报（出怪提示）、特殊地形效果数值，以及敌人技能说明（"敌方情报pro"子页）。
- 不能提供：格子数据、路线、波次时间线。
- **定位**：辅助材料。用于给 LLM 提供特殊机制的文字说明，并与拆包数据互相校验。

### 2.4 坐标可视化：map.ark-nights.com

- 地址：`https://map.ark-nights.com/areas`。在设置中把"坐标展示"选为"MAA"，看到的就是 MAA 作业使用的坐标。
- **用途**：人工核对"拆包坐标 → MAA 坐标"的转换是否正确。

### 2.5 执行层：MAA（MaaAssistantArknights）

**作业格式**（文档：`https://docs.maa.plus/zh-cn/protocol/copilot-schema.html`）
- 顶层：`stage_name`（可以填 stageId 或 levelId）、`opers`、`groups`、`actions`、`minimum_required`、`difficulty`（1 普通，2 突袭）。
- `opers`：`name`、`skill`（1 到 3）、`skill_usage`（0 手动、1 好了就用、2 用 N 次）、`requirements`（精英化、等级、技能等级、模组）。
- `actions` 常用类型：`Deploy`（必须填 `location` [x,y] 和 `direction`）、`Skill`、`Retreat`、`SpeedUp`、`BulletTime`、`SkillDaemon`（部署完挂机）。
- 触发条件（同时满足才执行）：`kills` 击杀数、`costs` 费用、`cost_changes`、`cooling`、`elapsed_time`（需要先 `ResetStopwatch`）；另有 `pre_delay`、`post_delay`、`timeout`。
- **限制**：没有"按游戏内时间触发"，时间线只能用击杀数、费用、计时器来近似。规划层输出的时间线要转换成这些条件。

**调用方式**（文档：`https://docs.maa.plus/zh-cn/protocol/integration.html`）
- C 接口 `AsstAppendTask(handle, type, params)`，有官方 Python 绑定。
- `Copilot` 任务：参数 `filename`（作业路径），可选 `formation`（自动编队）、`support_unit_usage`（助战）。
- `OperBox` 任务：识别干员 box。

**结果反馈**（文档：`https://docs.maa.plus/zh-cn/protocol/callback-schema.html`）
- `OperBox` 输出：`id`、`name`、`own`、`elite`、`level`、`potential`、`rarity`。**不含技能等级、专精、模组**，需要手动补充。
- `Copilot` **没有专门的胜负或星级回调**，只有任务链完成或出错。判断胜负、星级、漏怪数，需要自己截图识别结算画面。这一项是第 8 节中风险最高的点。

### 2.6 帧级执行工具链（2026-12-28 核实）

用户截图（B 站 Kelin__ 的攻略视频）里的悬浮窗是 **ArknightsCostBarRuler（费用条尺子）**：`00:00:25/30` 表示"分:秒:帧"，每秒 30 帧。社区的帧级工具链由以下几个项目组成，全部靠**截图 + 键鼠输入**实现，不读内存，不注入客户端。

| 项目 | 作用 | 语言 / 状态 |
|---|---|---|
| [ArknightsCostBarRuler](https://github.com/ZeroAd-06/ArknightsCostBarRuler) | 观察费用条变化，测出当前**绝对逻辑帧**；在 `ws://127.0.0.1:2606` 提供 WebSocket 推送和 HTTP 快照 | Rust，220★，2026-07 更新 |
| [Arknights Frame Assistant (AFA)](https://github.com/CloudTracey/arknights-frame-assistant) | 热键实现暂停、恢复、逐帧（33ms）、暂停中开技能和撤退 | AutoHotkey，488★，2026-12 仍在更新 |
| [Arknightsframecomputer (AFC)](https://github.com/meijian07/Arknightsframecomputer) | 打轴器，用 Markdown 记录帧时间轴 | Python，9★ |
| [arknights-operation-replicator](https://github.com/mtdxmtdx/arknights-operation-replicator) | **帧级作业执行器**：读取尺子的帧号，调用 AFA 暂停，在暂停状态下部署，执行到指定绝对帧的动作 | Rust，6★，v0.3.0，AGPL-3.0，2026-11 更新 |

**replicator 的关键事实**（来自其 README、CONTEXT.md 和 docs/decisions）
- 作业格式是 **MAA Copilot schema 的超集**：每个 action 多一个 `frame` 字段（绝对逻辑帧），另有顶层 `frame_replicator` 块；MAA 原有的 `kills`、`costs` 等触发条件会被忽略。现成的 MAA 作业补上帧号就能用。
- 执行流程：提前 8 帧暂停 → 逐帧推进到目标帧 → 执行动作 → 用尺子确认仍停在目标帧 → 恢复。每个动作前后都复核帧号。
- 依赖：Windows、**PC 客户端** `Arknights.exe`（不支持模拟器）、AFA、尺子，以及 MAA 的 `resource/` 目录（地图坐标投影、部署栏识别、干员目录）。
- 实机验收：部署、开技能、撤退流程已通过；逐帧推进 10/10 通过。编辑器、召唤物延迟绑定等新功能尚未实机验收。
- 限制：依赖费用条，所以费用已满、回费锁定的关卡和剿灭作战都不能用。部署后的恢复偶尔超时（HS-9 日志），作者加了 500ms 稳定窗口来修。
- 第一期只支持人工打轴，没有自动规划。**这正好是本项目要补的部分。**

**对本项目的影响**
- **执行层**：保留 `Executor.run(plan) -> RunResult` 接口，提供两个实现：
  - `MaaExecutor`：MVP 使用，支持模拟器，按击杀数、费用触发，普通关够用。
  - `FrameExecutor`：生成 replicator 格式的作业（MAA 作业 + `frame`），交给 replicator 执行。用于少人高难，要求 PC 客户端。
- **Plan 用帧号表达时机**：`trigger` 使用绝对帧 `frame`（30 帧 = 1 秒）。`MaaExecutor` 再把帧号近似转换成费用、击杀条件。
- **集成方式**：replicator 目前是 GUI 程序，没有命令行或接口模式。需要先确认它能否通过命令行加载作业、自动开始运行、输出结果（第 8 节第 9 条）。不能的话，有两种办法：给上游提 PR，或者 fork 后加一个无界面入口。注意 AGPL-3.0 只在分发时有要求，自用不受影响。
- **复用尺子 API**：结果识别和复盘可以直接读尺子的 WebSocket，拿到每个时刻的帧号，用来定位"第几帧漏的怪"。
- **安全性**：这套工具链只做截图和键鼠模拟，与 MAA 属于同一类。AFA 自己提示，AutoHotkey 可能触发其他游戏的反作弊，建议开启"随游戏进程关闭"。
- **仍然不考虑**读内存或注入客户端。

## 3. 系统架构

```
[拆包数据] ──┐
[PRTS 文本] ─┼─> ① 关卡解析 ──> LevelModel ──┐
             │                               ├─> ③ 规划器 ──> Plan ──> ④ 作业生成 ──> MAA 作业 JSON
[MAA OperBox]┴─> ② 干员库   ──> Roster    ──┘        ^                                    │
   + 手动补充表                                        │                                    v
                                                       └──── ⑥ 复盘调整 <── ⑤ 执行与结果识别（MAA + 截图）
```

模块之间只通过 JSON 数据结构交互（见第 4 节），方便多个模型并行开发，各模块可以单独测试。

| 模块 | 职责 | 实现方式 | 难度 |
|---|---|---|---|
| ① 关卡解析 | 关卡文件 → 地图格子、路线、出怪时间线、关键格子 | 纯代码 | 低 |
| ② 干员库 | OperBox 结果 + 手动表 + 拆包数值 → 我的可用干员及实际属性 | 纯代码 | 低 |
| ③ 规划器 | 关卡 + 干员 → 部署方案和时间线 | 规则 + LLM | **高** |
| ④ 作业生成 | Plan → MAA 作业 JSON，完成坐标和触发条件转换 | 纯代码 | 中 |
| ⑤ 执行与识别 | 调用 MAA 运行，识别结算画面（胜负、星级、漏怪） | MAA 接口 + 图像识别 | 中 |
| ⑥ 复盘调整 | 结合失败信息修改 Plan | LLM | 中 |

## 4. 核心数据结构（草案）

**LevelModel**（① 的输出）
```json
{
  "stage_id": "act56side_ex01", "code": "DS-EX-1", "difficulty": "normal",
  "options": {"deploy_limit": 8, "initial_cost": 10, "max_cost": 99, "life": 3, "cost_interval": 1.0},
  "grid": {"width": 11, "height": 9,
           "tiles": [[{"type": "road", "height": "low", "buildable": "melee", "special": null}]]},
  "routes": [{"id": 0, "mode": "WALK", "start": [x, y], "end": [x, y],
              "path": [[x, y]], "waits": [{"at": [x, y], "seconds": 9}]}],
  "spawns": [{"t": 0.0, "enemy": "enemy_10251_dctpmg_a", "route": 0, "raid_only": false}],
  "enemies": {"enemy_10251_dctpmg_a": {"name": "...", "hp": 0, "atk": 0, "def": 0, "res": 0,
              "speed": 0, "flying": false, "ranged": false, "tags": [], "abilities_text": "..."}},
  "key_tiles": [{"pos": [x, y], "reason": "路线汇合点 / 唯一通路 / 离蓝门最近"}],
  "mechanics_text": "PRTS 特殊机制说明原文"
}
```
- 所有坐标统一使用 **MAA 坐标系**，转换只在 ① 中做一次。
- `key_tiles` 由代码计算：路线覆盖次数多的格子、所有路线都必经的格子、蓝门前的格子。

**Roster**（② 的输出）：每名干员的 `name`、`class`、`branch`、`elite`、`level`、`potential`、`skill_level`、`masteries`、`module`、`cost`、`block`、`redeploy`、`range`（格子列表）、`atk/def/hp/res` 实际数值、`skills`（简要描述、技力、持续时间）、`tags`（对空、法伤、治疗、减速等）。

**Plan**（③ 的输出，与 MAA 格式无关）
```json
{
  "squad": [{"name": "...", "skill": 2}],
  "steps": [{"op": "deploy", "name": "...", "pos": [x, y], "dir": "Left",
             "trigger": {"after_kills": 0, "min_cost": 0, "frame": 63},
             "reason": "守左门汇合点"}],
  "skill_policy": {"...": "auto | manual"},
  "assumptions": ["2 号位重装能单挡巫师A"]
}
```
`reason` 和 `assumptions` 必须填写，复盘时用来判断是哪条假设出了错。

**RunResult**（⑤ 的输出）：`success`、`stars`、`leaked`（漏怪数）、`fail_time` 或 `fail_wave`、`last_screenshot`、`maa_log`。

## 5. 规划器设计（核心）

不让 LLM 直接从零出解法。规划分四步，前两步由代码完成，LLM 只在后两步做决策，并且只能从代码给出的候选里选择。

1. **地图分析（代码）**：算出每条路线经过哪些格子，找出汇合点、必经格子、各门到蓝门的行走时间（路径长度 ÷ 移速 × `moveMultiplier`，需校准，见第 8 节）。
2. **威胁分析（代码 + 规则）**：给每个敌人打标签（飞行、高防 >800、高法抗 ≥50、远程、精英/BOSS、特殊能力），按出场时间排出压力曲线：每个时间段内有多少敌人到达各关键格子。
3. **职责推导（LLM，输入是结构化摘要）**：输出职责清单，例如"左路汇合点 (4,3)：阻挡 ≥2 的近战，需扛住 X 秒的物理伤害"、"对空：覆盖 (5,6)"、"法伤：处理高防的巫师E"。
4. **干员匹配与站位（代码枚举候选 + LLM 选择）**：
   - 对每个职责，代码列出所有满足条件的 `(干员, 格子, 朝向)` 组合：格子可部署类型匹配，攻击范围覆盖目标格子。
   - LLM 从候选里挑选，再按费用曲线和敌人到达时间排部署顺序。
   - 代码做硬校验：费用来得及、人数不超上限、格子不冲突、每条路线都有阻挡或输出覆盖。不通过就打回 LLM 重选。

**通用经验**：可以整理一份普通关的打法常识（先下先锋回费、阻挡点放重装、治疗覆盖阻挡位等）放进 LLM 提示词。这份文档可以从社区攻略里提炼，不用写成代码。

**冷启动兜底**：MAA 作业站（`https://prts.plus`）有现成作业时，可以先下载作业，把其中你没有的干员替换成同职责的干员，作为初始 Plan。成功率会比从零规划高很多，建议作为规划器的第一条路径。

## 6. 复盘循环

1. 执行作业，得到 RunResult。
2. 失败时，根据 `fail_time` 对照 `spawns`，定位是哪一波、哪条路线漏的怪。
3. 把失败信息、Plan 中的 `assumptions` 和最后的截图交给 LLM，让它只修改相关的步骤（换人、换位、提前部署、换技能）。
4. 设置上限：最多 5 次尝试。超过后停止，并输出失败原因汇总，由人来判断。
5. 每次尝试都记日志，成功的作业存档复用。

**节省体力**：优先用"演习"模式试错（PRTS 显示演习消耗 1），需确认 MAA Copilot 是否支持从演习入口进入（第 8 节第 4 条）。

## 7. 里程碑

每个里程碑都能单独验收。前一个没通过，就不进入下一个。

| # | 内容 | 验收标准 |
|---|---|---|
| M0 | 环境准备：模拟器、MAA、Python 绑定可以运行；手动下载一份社区作业并跑通 | 社区作业能自动过一张关 |
| M1 | ① 关卡解析 + 可视化 | 3 张关卡输出的地图、路线与 map.ark-nights.com 一致；出怪顺序与 PRTS 情报一致 |
| M2 | ② 干员库 | OperBox 导入成功；补充表格式确定；能查询"我有哪些对空干员" |
| M3 | ④ 作业生成：手写一份 Plan，转换成 MAA 作业并通关 | 坐标、朝向全部正确，过关 |
| M4 | ⑤ 结果识别 | 能正确识别成功、失败、星级，10 次测试零误判 |
| M5 | ③ 规划器（替换作业路径） | 社区作业换掉 1 到 2 名干员后，3 张普通关中至少 2 张一次通过 |
| M6 | ③ 规划器（从零规划）+ ⑥ 复盘 | 5 张简单普通关，在 5 次尝试内通过至少 3 张 |
| M7 | 扩展 | 主线普通关批量测试 |
| M8 | 帧级执行：PC 客户端 + 尺子 + AFA + replicator 跑通；④ 能输出带 `frame` 的作业 | 用 replicator 复现一份手写帧作业，并且能由程序启动 |
| M9 | 少人解探索：在 M8 的基础上，对已有作业做减人搜索 | 1 张普通关，比现有作业少用 1 人仍能通过 |

**建议的开发顺序**：M0 → M1 和 M2 并行 → M3 → M4 → M5 → M6。M1、M2、M4 之间没有依赖，可以分给不同模型同时做。

## 8. 风险与待验证假设

按风险从高到低排列，建议在 M0 和 M1 阶段尽早验证。

1. **战斗结果识别**：MAA 没有胜负和星级回调，需要自己识别结算画面。验证方法：查看 MAA 源码中 Copilot 任务的结束判定，或直接截图做模板匹配。
2. **出怪时间的精确度**：目前只把 `preDelay` 加总。需要确认 `blockFragment`、`maxTimeWaitingForNextWave` 是否会让下一波等上一波清完，以及敌人实际移速与数据的换算关系。验证方法：录一段实战视频对照。
3. **坐标转换**：拆包坐标到 MAA 坐标的转换只在 ① 中做一次，用 map.ark-nights.com 校对 3 张关卡。
4. **演习模式**：确认 MAA Copilot 能否从演习入口进入。不行的话，试错要消耗体力。
5. **干员练度数据**：OperBox 不提供技能等级、专精和模组。需要确定手动补充表的格式，或者只维护常用的 30 到 40 名干员。
6. **LLM 规划质量**：这是不确定性最大的一环。用 M5 的替换路径先拿到可用结果，再逐步推进从零规划。
7. **活动特殊机制**：特殊格子（例如"明晰梦域"）和装置在数据里只有参数。MVP 阶段的选关要避开机制重的关卡。
8. **数据更新**：新活动的拆包数据可能晚于开服几天，新关卡不保证当天可用。
9. **replicator 能否被程序调用**：它目前是 GUI 程序，开局要人工切换焦点、绑定干员卡片。如果不能用命令行加载作业、自动开始和回报结果，就无法纳入自动试错循环。验证方法：阅读 `crates/repl-app/src/runner.rs` 和 `session.rs`，评估加无界面入口的工作量，或者联系作者。
10. **帧级执行只支持 PC 客户端**：MVP 用模拟器 + MAA，帧级阶段要切换到 PC 客户端，两边的坐标和分辨率要分别校验。

## 9. 交接给 t3code 的建议

- **技术栈**：Python 3.10+（MAA 有官方 Python 绑定，处理 JSON 方便）。
- **任务拆分**：每个模块（①②④⑤）独立成包，以第 4 节的数据结构为接口，先定 JSON Schema，再分给不同模型开发。③ 和 ⑥ 依赖前面的模块，放在后面做。
- **测试数据**：DS-EX-1 坏巫婆（`act56side_ex01`）可作为第一个测试关卡。它地图小、敌人少，但有活动特殊格；建议再选 1 到 2 张无特殊机制的主线普通关作为基准。
- **不要做的事**：不要一开始就写战斗模拟器；不要让 LLM 直接输出 MAA 坐标，坐标一律由代码从候选中生成和校验。
