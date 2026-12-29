# 第 3 次复核归档 · v0.1.0（review-r4）

> 本文件按 `workflow/RULES.md` 与 `workflow/roles/developer.md` 完整保留独立 GPT 第 3 次复核原文（一字未改），委派标识写在原文之外。

## 委派元数据（原文外记录）

| 字段 | 值 |
| --- | --- |
| 审查轮次 | 第 3 次复核（review-r4，负责人特批第 3 轮定向修复后） |
| 委派任务 ID | `node:delegated-task:command%3Amcp%3Aff647f51-aa8e-41d8-861e-da9aa3311f58%3Adelegate-task%3Av0.1.0-code-review-r4` |
| 子线程 ID | `thread:delegated-task:command%3Amcp%3Aff647f51-aa8e-41d8-861e-da9aa3311f58%3Adelegate-task%3Av0.1.0-code-review-r4` |
| 提供商 / 实际模型 | `codex` / `gpt-6.3-astra`（`reasoningEffort: medium`） |
| 隔离与权限 | `isolation: worktree`、`runtimeMode: approval-required`（Supervised）、`role: review` |
| 基线 / 冻结规划 | 基线 `c8930fbd1134827138027f04573317ee82682e09` / 规划第 2 稿 `e1a79a67bb2595482d0ca39b41d8f04820690e23` |
| 修复后被测代码 / 委派目标 / 实测 HEAD | 代码 `b06c4bc9537e911e9d81179011509566752b7df3` / 目标与实测 HEAD `77ff98c9cb5057480519556b16b4a17ee6c4ca53` |
| 完成状态 | `completed`（结论：**需负责人决策**；**0 个 P0、0 个 P1**；R-006～R-014 全部已解决；新增 R-015 P2、R-016 P2，均无隐私泄露；按规则停止修改代码并交负责人裁定是否延期两项 P2 并验收，或另行授权修复） |

---

## GPT 独立第 3 次复核原文（完整保留）

# 独立审查 · 第 3 次复核（review-r4）· v0.1.0

**结论：需负责人决策。** R-006 上轮泄露反例已修复，R-014 已解决。本轮发现方案 A 的两处执行偏差，暂不建议直接验收。

| 项目 | 核验结果 |
|---|---|
| 模型 | Codex `gpt-6.3-astra` |
| 基线 | `c8930fbd1134827138027f04573317ee82682e09` |
| 批准规划 | 第 2 稿 `e1a79a67bb2595482d0ca39b41d8f04820690e23` |
| 被测代码 | `b06c4bc9537e911e9d81179011509566752b7df3` |
| 委派目标 | `77ff98c9cb5057480519556b16b4a17ee6c4ca53` |
| 实际 HEAD | `77ff98c9cb5057480519556b16b4a17ee6c4ca53` |
| 审查范围 | REQ-01～06、负责人特批方案 A、R-006～014、实现报告、玩家说明及测试证据 |

## 独立验证

Windows PowerShell，Python 3.10.5。工作区干净，冻结规划与目标版本一致。被测代码之后仅修改文档、证据和看板。

```powershell
git rev-parse HEAD
git status --short
git diff --stat c8930fb HEAD
git diff --name-only b06c4bc HEAD
git diff e1a79a6 HEAD -- docs/versions/v0.1.0/01-plan-v2.md
python -B -X utf8 -m unittest tests.test_parser_and_contract tests.test_matching_and_logic
```

独立运行 31 项测试，全部通过。另通过 `python -B -X utf8 -` 调用 CLI `main()`，验证六组示例及八份输入文件 SHA-256，运行前后全部一致。使用 `unittest.mock.patch` 模拟只读文件输入，验证中文摘要和 JSON 双通道。

| 需求 | 结果 | 预期与实测 |
|---|---|---|
| REQ-01 | 通过 | 普通模式、缺关卡、空组、非法类型、非有限数值及过深输入处理符合预期 |
| REQ-02 | 通过 | 同名消歧、唯一身份、局部覆盖、高精英免检及指定技能隔离回归通过 |
| REQ-03 | 通过 | 固定位甲、守门乙。双位争甲与三位争双同名甲均判 `not_satisfied`，换序回归通过 |
| REQ-04 | 通过 | 空白、8、7 分别得到 `needs_info`、`matched`、`not_satisfied`。200 层和 1100 层输入均安全拒绝 |
| REQ-05 | 通过 | 模组限制样例返回 `unsupported`，保留未核对声明，确定可行解不受无关限制阻塞 |
| REQ-06 | 部分通过 | 原泄露反例已修复，输入哈希不变。普通标识误脱敏及异常路径显示不一致见下文 |

本次为遵守只读委派，未重新运行需要创建临时文件的完整 CLI 测试集。未独立实测硬链接、符号链接、其他系统和 Python 小版本。开发方归档的 40 项测试结果与本次独立运行的 31 项结果分开记录。

## 发现

### R-015 · P2 · REQ-06 · 普通业务标识被误脱敏

**位置**：`arknights_planner/parser.py:68–70、127–150、549`，`arknights_planner/matcher.py:47–50`。

敏感词正则按照任意子串匹配，导致普通标识中的 `pass`、`uid` 等字符组合触发脱敏。

独立复现命令为 `python -B -X utf8 -`，输入以下代码。

```python
from arknights_planner.reporter import check_data

for oid in ("op_alpha", "op_compass", "op_guiding"):
    r = check_data(
        {"stage_name": "PASS-1", "difficulty": 1,
         "opers": [{"name": "A"}]},
        {"operators": [{"id": oid, "name": "A", "own": True}]},
    )
    print(r.status.value, r.stage,
          r.assignments[0].assigned_operator_id)
```

| 输入 | 预期 | 实际 |
|---|---|---|
| `PASS-1` | 保留关卡名 | `stage#2060bc6f` |
| `op_alpha` | 保留 ID | `op_alpha` |
| `op_compass` | 保留 ID | `id#ea8f7553` |
| `op_guiding` | 保留 ID | `id#76bf729e` |

**影响**：匹配结果仍正确，但普通关卡名和干员 ID 可能无法辨认，偏离方案 A 明确要求的普通标识可读性。未发现由此造成新的隐私泄露。

**最小修复建议**：对账号或凭据关键词采用有边界的特征判断，保留路径、邮箱、长数字串保护，并增加上述普通标识反例及原敏感标识回归。

### R-016 · P2 · REQ-06 · 异常输入的未知键定位未统一

**位置**：`arknights_planner/parser.py:29–65、121–124、153–215、481–482、790–791、1043–1044`。

通用 JSON 校验使用跨对象共享的字段白名单，业务校验使用各对象自己的允许字段。某键在其他对象合法、在当前位置非法时，两条错误路径会采用不同的显示方式。

独立复现使用以下虚构输入，通过 `patch.object(Path, "read_bytes", side_effect=[cop, ros])` 调用 CLI。

```python
cop = b'{"stage_name":"S","difficulty":1,"opers":[{"name":"A","requirements":{"name":1e400}}]}'
ros = b'{"operators":[{"id":"a","name":"A","skills":{"module":1e400}}],"overrides":[{"id":"a","module":1e400}]}'
```

`1e400` 经当前 Python JSON 解码后为非有限浮点数，触发通用校验。实测返回 `invalid_input`，中文摘要和 JSON 均包含以下路径。

```text
copilot: $.opers[0].requirements.name
roster: $.operators[0].skills.module
roster: $.overrides[0].module
roster: $.operators[0].skills[key#120970d8]
roster: $.overrides[0][key#120970d8]
```

**预期**：`name` 在 `requirements` 中属于未知键，`module` 在 `skills` 和 `overrides` 中均属于非法键，按照方案 A 应统一使用摘要定位。合法的 `requirements.module` 仍应保留原名。

**影响**：同一非法字段可能同时出现明文和摘要两种定位方式。当前反例仅涉及固定白名单词汇，未证实会泄露任意账号或用户路径，因此列为 P2。

**最小修复建议**：让通用 JSON 校验依据当前对象的字段契约渲染路径，与业务校验共用同一套定位规则，补充非有限数值及非法代理字符的交叉测试。

## 报告核对与复核

已核对 `docs/versions/v0.1.0/review-r3.md`、`docs/versions/v0.1.0/fixes-r3.md`、实现报告、玩家说明及归档证据。

| 旧编号 | 结论 | 核验依据 |
|---|---|---|
| R-006 | 上轮泄露反例已解决 | 纯数字键、账号短键、绝对路径关卡名及干员 ID 均通过双通道验证。方案 A 另有 R-015、R-016 两项偏差 |
| R-007 | 已解决 | 显式 `opers:null`、`groups:null` 回归通过 |
| R-008 | 已解决 | 精英未知且存在等级要求时正确追问 |
| R-009 | 已解决 | 真实身份与虚拟身份隔离回归通过 |
| R-010 | 已解决 | 同一干员不同门槛换序回归通过 |
| R-011 | 已解决 | 非有限数值正确返回输入无效 |
| R-012 | 已解决 | 显式空技能对象及覆盖对象校验回归通过 |
| R-013 | 已解决 | 孤立代理字符解析与来源脱敏回归通过 |
| R-014 | 已解决 | 显式栈校验及解码异常捕获已落实。200 层、1100 层均返回 `invalid_json_depth`，双通道无异常中断 |

- **实现报告与证据**：归档显示 40 项测试通过、六组示例成功。六组状态及八份输入哈希不变与独立验证一致。全部未知键均统一脱敏的声明需要结合 R-016 修正。
- **测试预期变更**：`trust` 改为摘要定位符合批准方案，原有非空限制判定仍保留。
- **玩家说明**：三条试用命令清楚，未验证通关的边界明确。关于未知键一律隐藏的表述超过当前异常输入实测范围。
- **回归风险**：本轮运行代码变动集中于解析器和匹配器。未发现正常阵容匹配、技能比较或身份容量回归。
- **未经证实的风险**：未发现新的任意账号或绝对路径泄露证据，不将有限敏感词识别能力推定为新增 P1。

**阻塞项**：本轮未发现 P0/P1。R-015、R-016 为两项待裁定 P2。负责人特批的第三轮定向修复已完成，按照协作规则，需由负责人决定明确延期或另行授权修复，当前不推荐直接验收。

本次审查未修改文件、提交、合并、提权、连接游戏或继续派单。
