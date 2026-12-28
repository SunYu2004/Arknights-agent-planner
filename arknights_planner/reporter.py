"""Report builder, privacy sanitizer, and Chinese summary renderer."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from .matcher import match_copilot
from .models import CheckReport, CheckStatus, Issue
from .parser import parse_copilot, parse_roster, read_json_readonly

TOOL_VERSION = "0.1.0"
SCHEMA_VERSION = "0.1.0"

BASE_UNCHECKED: tuple[str, ...] = (
    "未核对实战通关结果（阵容要求匹配不等于保证通关）",
    "未核对部署费用（DP 轴与开局回费）",
    "未核对站位、部署顺序与干员朝向",
    "未核对技能释放时机与技能轴（含 skill_usage）",
    "未核对 actions 动作序列及未列于顶层 opers/groups 的干员",
    "未依据游戏内星级解锁表从技能序号反推最低精英阶段",
)

STATUS_ZH: dict[CheckStatus, str] = {
    CheckStatus.MATCHED: "匹配（未验证通关）",
    CheckStatus.NEEDS_INFO: "待补资料",
    CheckStatus.NOT_SATISFIED: "明确不满足",
    CheckStatus.INVALID_INPUT: "输入无效",
    CheckStatus.UNSUPPORTED: "超出支持范围",
}


def check_data(
    copilot_data: Any,
    roster_data: Any,
    copilot_digest: dict[str, Any] | None = None,
    roster_digest: dict[str, Any] | None = None,
) -> CheckReport:
    """Run full validation and matching on in-memory parsed JSON objects."""
    c_dig = dict(copilot_digest or {"role": "copilot", "sha256": None, "bytes": 0})
    r_dig = dict(roster_digest or {"role": "roster", "sha256": None, "bytes": 0})

    copilot = parse_copilot(copilot_data)
    roster = parse_roster(roster_data)

    c_dig["slot_count"] = len(copilot.slots)
    r_dig["operator_count"] = len(roster.by_id)
    inputs = {"copilot": c_dig, "roster": r_dig}
    unchecked = BASE_UNCHECKED + copilot.extra_unchecked

    # Priority 1: invalid_input (strictly before unsupported)
    invalid_issues = list(copilot.invalid_issues) + list(roster.invalid_issues)
    if invalid_issues:
        next_steps: list[str] = []
        for iss in invalid_issues:
            step = iss.next_action or f"修正 {iss.field_path}：{iss.message}"
            if step not in next_steps:
                next_steps.append(step)
        return CheckReport(
            tool_version=TOOL_VERSION,
            schema_version=SCHEMA_VERSION,
            stage=copilot.stage,
            status=CheckStatus.INVALID_INPUT,
            summary_line="输入无效，请先修正作业或个人阵容中的格式错误",
            inputs=inputs,
            assignments=(),
            issues=tuple(invalid_issues),
            unchecked=unchecked,
            next_steps=tuple(next_steps),
        )

    # Priority 2: top-level unsupported (e.g., non-normal difficulty or top-level support unit)
    if copilot.top_unsupported_issues:
        issues = list(copilot.top_unsupported_issues) + list(roster.warning_issues)
        next_steps = []
        for iss in copilot.top_unsupported_issues:
            step = iss.next_action or f"检查 {iss.field_path}：{iss.message}"
            if step not in next_steps:
                next_steps.append(step)
        return CheckReport(
            tool_version=TOOL_VERSION,
            schema_version=SCHEMA_VERSION,
            stage=copilot.stage,
            status=CheckStatus.UNSUPPORTED,
            summary_line="超出当前版本支持范围（仅支持显式普通模式且不含助战的作业）",
            inputs=inputs,
            assignments=(),
            issues=tuple(issues),
            unchecked=unchecked,
            next_steps=tuple(next_steps),
        )

    # Priority 3..5: three-tier bipartite matching
    outcome = match_copilot(copilot, roster)
    return CheckReport(
        tool_version=TOOL_VERSION,
        schema_version=SCHEMA_VERSION,
        stage=copilot.stage,
        status=outcome.status,
        summary_line=outcome.summary_line,
        inputs=inputs,
        assignments=outcome.assignments,
        issues=outcome.issues,
        unchecked=unchecked,
        next_steps=outcome.next_steps,
    )


def check_files(copilot_path: Path, roster_path: Path) -> CheckReport:
    """Read both JSON files strictly read-only and produce a sanitized CheckReport."""
    c_data, c_dig, c_err = read_json_readonly(copilot_path, "copilot")
    r_data, r_dig, r_err = read_json_readonly(roster_path, "roster")

    read_errors: list[Issue] = [e for e in (c_err, r_err) if e is not None]
    if read_errors:
        inputs = {"copilot": c_dig, "roster": r_dig}
        next_steps = tuple(
            e.next_action or e.message for e in read_errors
        )
        return CheckReport(
            tool_version=TOOL_VERSION,
            schema_version=SCHEMA_VERSION,
            stage=None,
            status=CheckStatus.INVALID_INPUT,
            summary_line="输入文件读取或 JSON 解析失败",
            inputs=inputs,
            assignments=(),
            issues=tuple(read_errors),
            unchecked=BASE_UNCHECKED,
            next_steps=next_steps,
        )

    return check_data(c_data, r_data, c_dig, r_dig)


def report_to_dict(report: CheckReport) -> dict[str, Any]:
    """Convert CheckReport to a JSON-serializable dict with string enums."""
    data = asdict(report)
    data["status"] = report.status.value
    return data


def format_text_summary(report: CheckReport) -> str:
    """Render a concise, readable Chinese CLI summary."""
    lines: list[str] = []
    lines.append(f"=== 明日方舟作业阵容核对（v{report.tool_version}）===")
    lines.append(f"关卡：{report.stage or '未知'}")
    lines.append(f"结论：{STATUS_ZH[report.status]}（{report.status.value}）")
    lines.append(f"摘要：{report.summary_line}")

    if report.assignments:
        lines.append("")
        lines.append("【逐位置分配与依据】")
        for a in report.assignments:
            op_text = a.assigned_operator_name or "无可用分配"
            skill_text = f"（技能 {a.skill}）" if a.skill is not None else ""
            lines.append(f"- {a.slot_label} -> {op_text}{skill_text} [{a.status}]：{a.reason}")

    if report.issues:
        lines.append("")
        lines.append("【问题与提示】")
        for iss in report.issues:
            lines.append(f"- [{iss.severity}] {iss.field_path}：{iss.message}")

    if report.next_steps:
        lines.append("")
        lines.append("【下一步建议】")
        for idx, step in enumerate(report.next_steps, start=1):
            lines.append(f"{idx}. {step}")

    lines.append("")
    lines.append("【未核对范围声明】")
    for item in report.unchecked:
        lines.append(f"- {item}")

    return "\n".join(lines)
