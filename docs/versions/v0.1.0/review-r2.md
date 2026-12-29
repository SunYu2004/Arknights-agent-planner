# 第 1 次复核归档 · v0.1.0（review-r2）

> 本文件按 `workflow/RULES.md` 与 `workflow/roles/developer.md` 完整保留独立 GPT 第 1 次复核原文（一字未改），委派标识写在原文之外。

## 委派元数据（原文外记录）

| 字段 | 值 |
| --- | --- |
| 审查轮次 | 第 1 次复核（review-r2） |
| 委派任务 ID | `node:delegated-task:command%3Amcp%3Ab9f03cb0-a739-4b24-83d3-bdfc7372205e%3Adelegate-task%3Av0.1.0-code-review-r2` |
| 子线程 ID | `thread:delegated-task:command%3Amcp%3Ab9f03cb0-a739-4b24-83d3-bdfc7372205e%3Adelegate-task%3Av0.1.0-code-review-r2` |
| 提供商 / 实际模型 | `codex` / `gpt-6.3-astra`（`reasoningEffort: medium`） |
| 隔离与权限 | `isolation: worktree`、`runtimeMode: approval-required`（Supervised）、`role: review` |
| 基线 / 冻结规划 | 基线 `c8930fbd1134827138027f04573317ee82682e09` / 规划第 2 稿 `e1a79a67bb2595482d0ca39b41d8f04820690e23` |
| 修复后被测代码 / 委派目标 / 实测 HEAD | 代码 `9798f2df53d5777602c15d180c1729fb5df99eb8` / 目标与实测 HEAD `d45997f65b78e99d818ed5209b348acbd7a0ea1a` |
| 完成状态 | `completed`（结论：需修改；R-007～R-011 已关闭，R-006 部分解决仍阻塞，新增 R-012 P1、R-013 P2） |

---

## GPT 独立第 1 次复核原文（完整保留）

# 独立审查 · 复核 · v0.1.0

**结论：需修改。** 32 项测试全部通过，六组样例符合预期。上轮五项问题已解决，R-006 原反例已修复，但脱敏仍有遗漏。另发现两项输入处理缺陷。暂不建议验收。

| 项目 | 核对结果 |
|---|---|
| 模型 | Codex GPT-6.3-astra |
| 审查轮次 | 第 1 次复核（review-r2） |
| 基线 | `c8930fbd1134827138027f04573317ee82682e09` |
| 批准规划 | 第 2 稿 `e1a79a67bb2595482d0ca39b41d8f04820690e23` |
| 修复后被测代码 | `9798f2df53d5777602c15d180c1729fb5df99eb8` |
| 委派目标 | `d45997f65b78e99d818ed5209b348acbd7a0ea1a` |
| **实际 HEAD** | **`d45997f65b78e99d818ed5209b348acbd7a0ea1a`** |
| 范围 | REQ-01～06、R-006～R-011、回归风险、实现报告、玩家说明与证据 |

## 独立验证

Windows PowerShell，Python 3.10.5。审查前后工作区干净。冻结规划无差异，修复快照之后仅有文档、证据与看板变动。

| 验证 | 命令与实际结果 |
|---|---|
| 全量测试 | `python -m unittest discover -s tests`，禁用字节码写入，32 项通过，耗时 1.226 秒 |
| 根目录运行 | `python -m arknights_planner check examples/copilot_basic.json examples/roster_pass.json`，成功显示中文分配及未验证通关声明 |
| 六组 CLI 样例 | `python -B -X utf8 -m arknights_planner check <作业> <个人表> --json-stdout`，退出码均为 0，六组摘要均与归档一致 |
| 输入保护 | 八份样例运行前后 SHA-256 全部相同，统一为 LF 后八份哈希均与归档吻合 |
| 独立反例 | `python -B -X utf8 -` 调用 `check_data`，另用标准库 `unittest.mock.patch.object(Path,'read_bytes',...)` 向 CLI 提供 JSON 字节，验证实际解析和输出逻辑 |

### 需求状态

| 需求 | 状态 | 预期与实测 |
|---|---|---|
| REQ-01 | 通过 | 固定与任选混合、空组、难度类型、显式空数组字段、非标准数值均按约定处理 |
| REQ-02 | 需修改 | 高精英免检、技能隔离、未知精英追问、局部覆盖通过。`skills:null` 被接受，见 R-012 |
| REQ-03 | 通过 | 守门乙、输出甲正确；双位争甲、三位争双同名分别至少缺一人。真实 ID 与虚拟键不再碰撞，重复候选换序稳定 |
| REQ-04 | 需修改 | 空白、8、7 分别为 `needs_info`、`matched`、`not_satisfied`，仅追问丙技能 2 或指出差一级。异常输入仍可能误报匹配或中断，见 R-012、R-013 |
| REQ-05 | 通过 | 模组限制正确拦截，独立可行替代可放行，未发现自创替代。匹配态明确声明未核对费用、站位、技能时机与通关 |
| REQ-06 | 需修改 | 根目录免安装运行、输入哈希、现有防覆盖测试通过。报告仍可泄露账号与路径，见 R-006；来源摘要处理存在异常，见 R-013 |

未独立实测符号链接、其他操作系统或其他 Python 小版本。硬链接测试允许文件系统不支持时跳过该分支，本轮未额外记录分支执行标识。

## 发现

以下反例使用虚构数据。公共作业为 `{"stage_name":"T","difficulty":1,"opers":[{"name":"A"}]}`，公共个人表为 `{"operators":[{"id":"a","name":"A","own":true}]}`。

### R-006 · P1 · REQ-06 · 部分解决，仍阻塞

**位置**：[parser.py:315–326](C:/Users/孙宇/.t3/worktrees/arknights-planner/t3-5143a68b-cb7151018bc2f621/arknights_planner/parser.py:315)、[parser.py:625–634](C:/Users/孙宇/.t3/worktrees/arknights-planner/t3-5143a68b-cb7151018bc2f621/arknights_planner/parser.py:625)、[parser.py:1012–1026](C:/Users/孙宇/.t3/worktrees/arknights-planner/t3-5143a68b-cb7151018bc2f621/arknights_planner/parser.py:1012)。

令 `S="C:/Users/UID123456/private.json"`。

| 触发条件 | 实测状态 | JSON／中文摘要含 S |
|---|---|---|
| 候选 `requirements` 为 `{S:false}`，S 作为实际键名 | `unsupported` | 均含 |
| 个人条目 `skills` 为 `{S:8}` | `invalid_input` | 均含 |
| 基础条目 `name` 为 S，覆盖项为 `{"id":"a","name":"A"}` | `matched` | 均含 |

第三例的完整个人表为：

```json
{
  "operators": [
    {"id":"a","name":"C:/Users/UID123456/private.json","own":true}
  ],
  "overrides": [
    {"id":"a","name":"A"}
  ]
}
```

来源摘要标签本身已修复，未知限制的**值**也已省略。但动态键名仍直接进入字段路径和消息，名称覆盖冲突还会输出原始旧值。即便最终成功匹配，报告仍可能泄露已经被覆盖的敏感内容。

**最小修复建议**：统一处理输出中的不可信动态键名和历史字符串值。正常字段保留精确定位，包含路径、账号等敏感内容的键使用安全标识或序号定位。名称冲突保留内存原值，报告仅说明名称发生覆盖。补充上述三组 JSON 与中文摘要双通道回归测试。

### R-012 · P1 · REQ-02、REQ-04 · 个人技能对象类型校验遗漏

**位置**：[parser.py:609–624](C:/Users/孙宇/.t3/worktrees/arknights-planner/t3-5143a68b-cb7151018bc2f621/arknights_planner/parser.py:609)、[parser.py:799](C:/Users/孙宇/.t3/worktrees/arknights-planner/t3-5143a68b-cb7151018bc2f621/arknights_planner/parser.py:799)、[parser.py:972](C:/Users/孙宇/.t3/worktrees/arknights-planner/t3-5143a68b-cb7151018bc2f621/arknights_planner/parser.py:972)。

```json
{"operators":[{"id":"a","name":"A","own":true,"skills":null}]}
```

批准稿 §2.2 规定 `skills` 为对象，允许对象内技能等级为 `null`。当前解析器将整个 `skills:null` 当成空对象，CLI 实测返回 `matched`，没有错误提示。覆盖项也显式跳过整个 `skills:null`。

**预期**：显式非对象应返回 `invalid_input`，定位 `roster: $.operators[0].skills`。字段省略与 `{"2":null}` 保持合法。

**最小修复建议**：区分字段缺失和显式 `null`，基础条目与覆盖项使用一致的对象校验。若决定允许整个对象为 `null`，需明确核对与批准稿的契约差异。

### R-013 · P2 · REQ-04、REQ-06 · 来源摘要引入未捕获编码异常

**位置**：[parser.py:46–49](C:/Users/孙宇/.t3/worktrees/arknights-planner/t3-5143a68b-cb7151018bc2f621/arknights_planner/parser.py:46)、[parser.py:1014–1015](C:/Users/孙宇/.t3/worktrees/arknights-planner/t3-5143a68b-cb7151018bc2f621/arknights_planner/parser.py:1014)。

```json
{
  "operators":[{"id":"a","name":"A","own":true,"source":"\ud800"}],
  "overrides":[{"id":"a","own":false}]
}
```

标准库 JSON 解析接受该转义字符串。覆盖冲突触发 `_safe_source_tag`，严格 UTF-8 编码抛出 `UnicodeEncodeError`。内存调用与模拟文件字节的 CLI 入口均已复现，无法生成五态报告。

**影响**：异常来源文本可导致程序中断，未经处理的异常还可能通过 traceback 显示本机代码路径。后者为代码推导，本轮未捕获真实终端 traceback。

**最小修复建议**：解析时拒绝无法正常编码的字符串并返回带安全字段定位的 `invalid_input`，或为摘要采用确定性的安全编码处理。补充转义孤立代理字符的文件入口回归测试。

## 报告核对与复核

### 上轮问题关闭状态

| 编号 | 结论 | 复核依据 |
|---|---|---|
| R-006 | **部分解决，仍存在** | `source` 原文、模组值、未知限制值及非普通难度字符串已脱敏。动态键名和覆盖前名称仍泄露路径，另有 R-013 |
| R-007 | 已解决 | `groups:null`、`opers:null` 均按 `invalid_input` 处理，精确字段路径正确 |
| R-008 | 已解决 | 等级达到门槛但精英未知时返回 `needs_info`，恢复批准真值表 |
| R-009 | 已解决 | 真实 ID 为 `unregistered::B`、另需未登记 B 时返回 `needs_info`，未误报争用 |
| R-010 | 已解决 | 原 8／9 门槛回归通过。独立构造 7／8 两种排列，均提示至少 7 |
| R-011 | 已解决 | 文件入口及内存非有限数值测试通过，未再将 NaN 判作匹配 |

R-012 属于本版个人表解析边界遗漏。R-013 由本轮新增来源摘要逻辑引入。未发现 R-007～R-011 修复破坏正常匹配、身份容量或样例结果。

### 报告与证据

- **实现报告**：32 项测试、六组样例、八份输入哈希与独立验证一致。`REQ-06` 的彻底脱敏声明被反例推翻，`REQ-02`、`REQ-04` 的完成状态应随修复更新。
- **玩家说明**：三条试用命令清楚可执行，匹配与通关边界明确。当前“全脱敏”承诺超出实测能力，应随 R-006 修正。
- **修复记录**：主要修复内容与代码一致，部分行号已漂移。上轮缺少的同名争用示例已补齐。
- **测试证据**：两份证据均标明修复后快照 `9798f2d`。测试输出夹有 PowerShell `RemoteException` 文本，末尾为 `OK`，独立重跑亦全部通过，未据此判定测试失败。

**阻塞项**：R-006、R-012 修复并补充回归测试后，需对新候选独立复核。R-013 应解决或由负责人明确延期。按协作规则，本版尚余一次修复轮次。

本轮未修改受控文件、提交、合并或继续派单。最终验收决定留给负责人。
