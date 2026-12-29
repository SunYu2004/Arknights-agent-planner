"""Read-only JSON parsers and schema/support-matrix validators."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Optional

from .models import (
    CandidateReq,
    FieldConflict,
    Issue,
    OperatorRecord,
    ParsedCopilot,
    ParsedRoster,
    SlotSpec,
)

VALID_SKILL_KEYS = ("1", "2", "3")
KNOWN_REQUIREMENT_KEYS = {"elite", "level", "skill_level", "module", "potential"}
SUPPORT_FLAG_KEYS = ("support", "is_support", "use_support")
TOP_SUPPORT_OBJECT_KEYS = ("support_unit",)
ALLOWED_OVERRIDE_FIELDS = {"name", "own", "elite", "level", "skills", "source", "id"}
MAX_JSON_DEPTH = 128

# Explicit schema allowlist for JSON path rendering: ONLY known schema keys appear verbatim;
# all unknown/dynamic keys are unconditionally hashed as key#<sha256[:8]> (R-006).
KNOWN_PUBLIC_KEYS = frozenset(
    {
        "stage_name",
        "difficulty",
        "opers",
        "groups",
        "doc",
        "actions",
        "name",
        "id",
        "skill",
        "skill_usage",
        "requirements",
        "elite",
        "level",
        "skill_level",
        "module",
        "potential",
        "support",
        "is_support",
        "use_support",
        "support_unit",
        "operators",
        "overrides",
        "own",
        "skills",
        "source",
        "schema_version",
        "1",
        "2",
        "3",
        "title",
        "details",
    }
)

_PATH_LIKE_RE = re.compile(r"([\\/]|^[A-Za-z]:|://)")
_SENSITIVE_DISPLAY_RE = re.compile(
    r"(?i)(uid|user|users|home|acct|account|player|token|secret|pass|pwd|auth|cookie|email)"
)
_LONG_DIGITS_RE = re.compile(r"\d{6,}")
_FILE_EXT_RE = re.compile(r"(?i)\.(json|txt|csv|log|yaml|yml|ini|cfg|env|pem|key)$")
_EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_json_scalar(value: Any) -> bool:
    if isinstance(value, float):
        return math.isfinite(value)
    return value is None or isinstance(value, (str, int, bool))


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"非标准 JSON 数值常量：{token}")


def _safe_hash8(raw_text: str) -> str:
    """Deterministic hash that never raises on lone UTF-16 surrogates (R-013)."""
    return hashlib.sha256(raw_text.encode("utf-8", errors="surrogatepass")).hexdigest()[:8]


def _safe_source_tag(raw_source: str) -> str:
    """Return a privacy-safe deterministic source identifier without echoing raw paths/UIDs (R-006, R-013)."""
    return f"source#{_safe_hash8(raw_source)}"


def _has_lone_surrogate(text: str) -> bool:
    return any(0xD800 <= ord(ch) <= 0xDFFF for ch in text)


def _is_known_public_key(key: str) -> bool:
    return key in KNOWN_PUBLIC_KEYS


def _unknown_key_label(key: str) -> str:
    """Unconditionally hash unknown/dynamic keys without regex guessing (R-006)."""
    return f"key#{_safe_hash8(key)}"


def _unknown_key_path(parent_path: str, key: str) -> str:
    return f"{parent_path}[{_unknown_key_label(key)}]"


def _child_key_path(parent_path: str, key: str) -> str:
    if _is_known_public_key(key):
        return f"{parent_path}.{key}"
    return _unknown_key_path(parent_path, key)


def _is_sensitive_display_text(text: str) -> bool:
    """Detect path/account/file/control patterns in outward business identifiers (R-006)."""
    if _has_lone_surrogate(text):
        return True
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        return True
    if _PATH_LIKE_RE.search(text):
        return True
    if _SENSITIVE_DISPLAY_RE.search(text):
        return True
    if _LONG_DIGITS_RE.search(text):
        return True
    if _FILE_EXT_RE.search(text):
        return True
    if _EMAIL_RE.search(text):
        return True
    return False


def safe_display_text(text: str, prefix: str) -> str:
    """Keep ordinary business identifiers readable while redacting paths/accounts/files (R-006)."""
    if _is_sensitive_display_text(text):
        return f"{prefix}#{_safe_hash8(text)}"
    return text


def _find_invalid_json_primitives(value: Any, path: str, role: str, out: list[Issue]) -> None:
    """Iteratively detect NaN/Infinity (R-011), lone surrogates (R-013), and excessive depth (R-014)."""
    stack: list[tuple[Any, str, int]] = [(value, path, 0)]
    depth_reported = False

    while stack:
        cur_val, cur_path, depth = stack.pop()
        if depth > MAX_JSON_DEPTH:
            if not depth_reported:
                depth_reported = True
                out.append(
                    Issue(
                        code="invalid_json_depth",
                        severity="error",
                        field_path=f"{role}: {cur_path}",
                        message=f"JSON 嵌套层级超过安全上限（>{MAX_JSON_DEPTH} 层）",
                        next_action=f"请简化 {role}: {cur_path} 中过深的嵌套结构后重试",
                    )
                )
            continue

        if isinstance(cur_val, float):
            if not math.isfinite(cur_val):
                out.append(
                    Issue(
                        code="invalid_json_number",
                        severity="error",
                        field_path=f"{role}: {cur_path}",
                        message="包含非标准 JSON 数值（NaN 或 Infinity）",
                        next_action=f"请移除 {role}: {cur_path} 中的 NaN/Infinity 并使用标准 JSON 数值",
                    )
                )
        elif isinstance(cur_val, str):
            if _has_lone_surrogate(cur_val):
                out.append(
                    Issue(
                        code="invalid_unicode_surrogate",
                        severity="error",
                        field_path=f"{role}: {cur_path}",
                        message="包含无法正常 UTF-8 编码的孤立 UTF-16 代理字符",
                        next_action=f"请修正 {role}: {cur_path} 中的非法 Unicode 转义字符",
                    )
                )
        elif isinstance(cur_val, dict):
            items = list(cur_val.items())
            for k, v in reversed(items):
                if not isinstance(k, str):
                    continue
                child_path = _child_key_path(cur_path, k)
                if _has_lone_surrogate(k):
                    out.append(
                        Issue(
                            code="invalid_unicode_surrogate",
                            severity="error",
                            field_path=f"{role}: {child_path}",
                            message="对象键名包含无法正常 UTF-8 编码的孤立 UTF-16 代理字符",
                            next_action=f"请修正 {role}: {child_path} 的非法 Unicode 键名",
                        )
                    )
                stack.append((v, child_path, depth + 1))
        elif isinstance(cur_val, list):
            for idx in range(len(cur_val) - 1, -1, -1):
                stack.append((cur_val[idx], f"{cur_path}[{idx}]", depth + 1))


def read_json_readonly(path: Path, role: str) -> tuple[Optional[Any], dict[str, Any], Optional[Issue]]:
    """Read a JSON file strictly in read-only mode without leaking paths or filenames."""
    try:
        raw = path.read_bytes()
    except OSError:
        digest = {"role": role, "sha256": None, "bytes": 0}
        return (
            None,
            digest,
            Issue(
                code="file_read_error",
                severity="error",
                field_path=f"{role}: $",
                message=f"无法以只读方式读取 {role} JSON 文件（文件不存在或无读取权限）",
                next_action=f"请确认 {role} 输入文件存在且可读",
            ),
        )

    sha256 = hashlib.sha256(raw).hexdigest()
    digest = {"role": role, "sha256": sha256, "bytes": len(raw)}
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return (
            None,
            digest,
            Issue(
                code="invalid_encoding",
                severity="error",
                field_path=f"{role}: $",
                message=f"{role} 文件不是有效的 UTF-8 编码",
                next_action=f"请将 {role} 文件保存为 UTF-8 编码的 JSON",
            ),
        )

    try:
        data = json.loads(text, parse_constant=_reject_json_constant)
    except json.JSONDecodeError as exc:
        return (
            None,
            digest,
            Issue(
                code="invalid_json",
                severity="error",
                field_path=f"{role}: $",
                message=f"{role} JSON 语法错误（第 {exc.lineno} 行第 {exc.colno} 列）",
                next_action=f"请修正 {role} 文件的 JSON 语法后重试",
            ),
        )
    except ValueError:
        return (
            None,
            digest,
            Issue(
                code="invalid_json_number",
                severity="error",
                field_path=f"{role}: $",
                message=f"{role} 包含非标准 JSON 数值常量（如 NaN/Infinity）",
                next_action=f"请修正 {role} 文件中的非标准数值后重试",
            ),
        )
    except RecursionError:
        return (
            None,
            digest,
            Issue(
                code="invalid_json_depth",
                severity="error",
                field_path=f"{role}: $",
                message=f"{role} JSON 嵌套层级过深，无法安全解析",
                next_action=f"请简化 {role} 文件中过深的嵌套结构后重试",
            ),
        )

    return data, digest, None


def _parse_candidate(
    raw: Any,
    field_path: str,
    invalid_issues: list[Issue],
    extra_unchecked: list[str],
) -> Optional[CandidateReq]:
    if not isinstance(raw, dict):
        invalid_issues.append(
            Issue(
                code="invalid_candidate",
                severity="error",
                field_path=f"copilot: {field_path}",
                message="干员条目必须是 JSON 对象",
            )
        )
        return None

    name_val = raw.get("name")
    if not _is_nonempty_str(name_val):
        invalid_issues.append(
            Issue(
                code="missing_operator_name",
                severity="error",
                field_path=f"copilot: {field_path}.name",
                message="干员条目缺少非空字符串字段 name",
            )
        )
        return None
    name = name_val.strip()

    op_id: Optional[str] = None
    if "id" in raw and raw["id"] is not None:
        if not _is_nonempty_str(raw["id"]):
            invalid_issues.append(
                Issue(
                    code="invalid_operator_id",
                    severity="error",
                    field_path=f"copilot: {field_path}.id",
                    message="干员条目字段 id 必须为非空字符串",
                )
            )
        else:
            op_id = raw["id"].strip()

    skill: Optional[int] = None
    if "skill" in raw and raw["skill"] is not None:
        sv = raw["skill"]
        if not _is_strict_int(sv) or sv not in (1, 2, 3):
            invalid_issues.append(
                Issue(
                    code="invalid_skill",
                    severity="error",
                    field_path=f"copilot: {field_path}.skill",
                    message="技能序号 skill 必须为整数 1、2 或 3",
                )
            )
        else:
            skill = sv

    if "skill_usage" in raw and raw["skill_usage"] is not None:
        if not _is_json_scalar(raw["skill_usage"]):
            invalid_issues.append(
                Issue(
                    code="invalid_skill_usage",
                    severity="error",
                    field_path=f"copilot: {field_path}.skill_usage",
                    message="skill_usage 必须为 JSON 标量值",
                )
            )

    unsupported: list[tuple[str, str]] = []
    notes: list[str] = []

    for skey in SUPPORT_FLAG_KEYS:
        if skey in raw and raw[skey] is not None:
            sval = raw[skey]
            if not isinstance(sval, bool):
                invalid_issues.append(
                    Issue(
                        code="invalid_support_flag",
                        severity="error",
                        field_path=f"copilot: {field_path}.{skey}",
                        message=f"助战标记 {skey} 必须为布尔值",
                    )
                )
            elif sval is True:
                unsupported.append(
                    (f"copilot: {field_path}.{skey}", f"不支持隐含助战/借用干员（{skey}=true）")
                )

    req_elite = 0
    req_level = 0
    req_skill_level = 0

    req_raw = raw.get("requirements")
    if req_raw is not None:
        if not isinstance(req_raw, dict):
            invalid_issues.append(
                Issue(
                    code="invalid_requirements",
                    severity="error",
                    field_path=f"copilot: {field_path}.requirements",
                    message="requirements 必须为 JSON 对象或 null",
                )
            )
        else:
            # elite
            if "elite" in req_raw and req_raw["elite"] is not None:
                ev = req_raw["elite"]
                if not _is_strict_int(ev) or ev < 0 or ev > 2:
                    invalid_issues.append(
                        Issue(
                            code="invalid_req_elite",
                            severity="error",
                            field_path=f"copilot: {field_path}.requirements.elite",
                            message="requirements.elite 必须为整数 0、1 或 2",
                        )
                    )
                else:
                    req_elite = ev

            # level
            if "level" in req_raw and req_raw["level"] is not None:
                lv = req_raw["level"]
                if not _is_strict_int(lv) or lv < 0:
                    invalid_issues.append(
                        Issue(
                            code="invalid_req_level",
                            severity="error",
                            field_path=f"copilot: {field_path}.requirements.level",
                            message="requirements.level 必须为非负整数",
                        )
                    )
                else:
                    req_level = lv

            # skill_level
            if "skill_level" in req_raw and req_raw["skill_level"] is not None:
                slv = req_raw["skill_level"]
                if not _is_strict_int(slv) or slv < 0 or slv > 10:
                    invalid_issues.append(
                        Issue(
                            code="invalid_req_skill_level",
                            severity="error",
                            field_path=f"copilot: {field_path}.requirements.skill_level",
                            message="requirements.skill_level 必须为 0 到 10 的整数",
                        )
                    )
                else:
                    req_skill_level = slv

            # potential: 0 or 1 or null/omitted = no requirement; >= 2 unsupported
            if "potential" in req_raw and req_raw["potential"] is not None:
                pv = req_raw["potential"]
                if not _is_strict_int(pv) or pv < 0:
                    invalid_issues.append(
                        Issue(
                            code="invalid_req_potential",
                            severity="error",
                            field_path=f"copilot: {field_path}.requirements.potential",
                            message="requirements.potential 必须为非负整数",
                        )
                    )
                elif pv >= 2:
                    unsupported.append(
                        (
                            f"copilot: {field_path}.requirements.potential",
                            f"不支持潜能限制（potential={pv}）",
                        )
                    )

            # module: strictly omitted or null means no requirement; ANY non-null value is unsupported (R-001)
            # Do not echo arbitrary raw values in report output (R-006)
            if "module" in req_raw and req_raw["module"] is not None:
                unsupported.append(
                    (
                        f"copilot: {field_path}.requirements.module",
                        f"不支持模组限制（值类型 {type(req_raw['module']).__name__}，具体值已脱敏省略）",
                    )
                )

            # unknown keys in requirements: any non-null value is strictly unsupported (R-001, R-006)
            for k in sorted(req_raw.keys()):
                if k in KNOWN_REQUIREMENT_KEYS:
                    continue
                if req_raw[k] is not None:
                    safe_path = _unknown_key_path(f"{field_path}.requirements", k)
                    safe_label = _unknown_key_label(k)
                    unsupported.append(
                        (
                            f"copilot: {safe_path}",
                            f"不支持未定义练度限制字段 {safe_label}（值类型 {type(req_raw[k]).__name__}，具体值已脱敏省略）",
                        )
                    )

    if req_skill_level > 0 and skill is None:
        unsupported.append(
            (
                f"copilot: {field_path}.skill",
                "存在技能等级要求但未指定技能序号 skill，v0.1.0 拒绝默认猜测技能 1",
            )
        )
    elif req_skill_level == 0 and skill is None:
        notes.append("未指定技能序号（无技能等级要求，已跳过技能核对）")
        msg = "作业中存在未指定技能序号的干员条目（因无技能等级门槛未追问）"
        if msg not in extra_unchecked:
            extra_unchecked.append(msg)

    return CandidateReq(
        field_path=field_path,
        name=name,
        op_id=op_id,
        skill=skill,
        req_elite=req_elite,
        req_level=req_level,
        req_skill_level=req_skill_level,
        unsupported_fields=tuple(unsupported),
        notes=tuple(notes),
    )


def parse_copilot(data: Any) -> ParsedCopilot:
    """Validate and parse a normal-mode MAA copilot JSON subset."""
    invalid_issues: list[Issue] = []
    top_unsupported: list[Issue] = []
    extra_unchecked: list[str] = []

    if not isinstance(data, dict):
        invalid_issues.append(
            Issue(
                code="invalid_root",
                severity="error",
                field_path="copilot: $",
                message="作业 JSON 顶层必须是对象",
                next_action="请提供格式正确的 MAA 作业 JSON 对象",
            )
        )
        return ParsedCopilot(None, (), tuple(invalid_issues), (), ())

    _find_invalid_json_primitives(data, "$", "copilot", invalid_issues)

    # stage_name
    stage: Optional[str] = None
    if not _is_nonempty_str(data.get("stage_name")):
        invalid_issues.append(
            Issue(
                code="missing_stage_name",
                severity="error",
                field_path="copilot: $.stage_name",
                message="缺少唯一关卡标识 stage_name 或其不是非空字符串",
                next_action="请在作业 JSON 顶层补充非空字符串 stage_name",
            )
        )
    elif not _has_lone_surrogate(data["stage_name"]):
        stage = safe_display_text(data["stage_name"].strip(), "stage")

    # difficulty: strictly mutually exclusive (R-001)
    if "difficulty" not in data or data["difficulty"] is None:
        top_unsupported.append(
            Issue(
                code="unsupported_difficulty",
                severity="error",
                field_path="copilot: $.difficulty",
                message="未显式声明普通模式（difficulty 缺失或为 null）；v0.1.0 保守要求显式普通模式 1 或 'normal'",
                next_action="确认该作业为普通模式后，显式标注 difficulty 为 1 或 'normal'",
            )
        )
    else:
        diff = data["difficulty"]
        if isinstance(diff, bool) or not isinstance(diff, (int, str)):
            invalid_issues.append(
                Issue(
                    code="invalid_difficulty_type",
                    severity="error",
                    field_path="copilot: $.difficulty",
                    message="difficulty 类型无效，必须为整数、字符串或 null",
                    next_action="请将 difficulty 修正为 1 或 'normal'",
                )
            )
        elif _is_strict_int(diff):
            if diff != 1:
                top_unsupported.append(
                    Issue(
                        code="unsupported_difficulty",
                        severity="error",
                        field_path="copilot: $.difficulty",
                        message=f"不支持的难度值 difficulty={diff}（v0.1.0 仅支持显式普通模式 1 或 'normal'）",
                        next_action="v0.1.0 仅支持普通模式作业，请更换普通关作业",
                    )
                )
        else:
            if diff.strip().lower() != "normal":
                top_unsupported.append(
                    Issue(
                        code="unsupported_difficulty",
                        severity="error",
                        field_path="copilot: $.difficulty",
                        message="不支持的非普通难度字符串模式（v0.1.0 仅支持显式普通模式 1 或 'normal'，原文本已脱敏省略）",
                        next_action="v0.1.0 仅支持普通模式作业，请更换普通关作业",
                    )
                )

    # top-level support flags
    for skey in SUPPORT_FLAG_KEYS:
        if skey in data and data[skey] is not None:
            sval = data[skey]
            if not isinstance(sval, bool):
                invalid_issues.append(
                    Issue(
                        code="invalid_support_flag",
                        severity="error",
                        field_path=f"copilot: $.{skey}",
                        message=f"顶层助战字段 {skey} 必须为布尔值",
                    )
                )
            elif sval is True:
                top_unsupported.append(
                    Issue(
                        code="unsupported_support_unit",
                        severity="error",
                        field_path=f"copilot: $.{skey}",
                        message=f"v0.1.0 不支持隐含助战/借用干员（{skey}=true）",
                        next_action="请使用不含助战依赖的作业或在后续版本支持后再试",
                    )
                )

    for skey in TOP_SUPPORT_OBJECT_KEYS:
        if skey in data and data[skey] is not None and data[skey] is not False:
            top_unsupported.append(
                Issue(
                    code="unsupported_support_unit",
                    severity="error",
                    field_path=f"copilot: $.{skey}",
                    message=f"v0.1.0 不支持助战配置字段 {skey}",
                    next_action="请使用不含助战依赖的作业",
                )
            )

    # opers & groups: distinguish omitted key vs explicit null (R-007)
    has_opers = "opers" in data
    has_groups = "groups" in data
    opers_valid_type = True
    groups_valid_type = True

    opers_list: list[Any] = []
    if has_opers:
        raw_opers = data["opers"]
        if not isinstance(raw_opers, list):
            opers_valid_type = False
            invalid_issues.append(
                Issue(
                    code="invalid_opers",
                    severity="error",
                    field_path="copilot: $.opers",
                    message="opers 存在时必须为数组（不能为 null 或其他类型）",
                    next_action="请将 $.opers 修正为数组或省略该字段",
                )
            )
        else:
            opers_list = raw_opers

    groups_list: list[Any] = []
    if has_groups:
        raw_groups = data["groups"]
        if not isinstance(raw_groups, list):
            groups_valid_type = False
            invalid_issues.append(
                Issue(
                    code="invalid_groups",
                    severity="error",
                    field_path="copilot: $.groups",
                    message="groups 存在时必须为数组（不能为 null 或其他类型）",
                    next_action="请将 $.groups 修正为数组或省略该字段",
                )
            )
        else:
            groups_list = raw_groups

    if opers_valid_type and groups_valid_type and len(opers_list) == 0 and len(groups_list) == 0:
        invalid_issues.append(
            Issue(
                code="empty_squad_requirements",
                severity="error",
                field_path="copilot: $",
                message="作业中 opers 与 groups 不能同时为空",
                next_action="请在作业中至少提供一位指定干员或一个非空任选组",
            )
        )

    slots: list[SlotSpec] = []

    for idx, item in enumerate(opers_list):
        fpath = f"$.opers[{idx}]"
        cand = _parse_candidate(item, fpath, invalid_issues, extra_unchecked)
        if cand is not None:
            safe_cname = safe_display_text(cand.name, "op")
            slots.append(
                SlotSpec(
                    slot_id=f"oper_{idx}",
                    slot_label=f"固定位 #{idx + 1}（{safe_cname}）",
                    kind="oper",
                    field_path=fpath,
                    candidates=(cand,),
                )
            )

    for gidx, gitem in enumerate(groups_list):
        gpath = f"$.groups[{gidx}]"
        if not isinstance(gitem, dict):
            invalid_issues.append(
                Issue(
                    code="invalid_group",
                    severity="error",
                    field_path=f"copilot: {gpath}",
                    message="任选组元素必须是 JSON 对象",
                )
            )
            continue

        gname_raw = gitem.get("name")
        gname = f"任选组 #{gidx + 1}"
        if gname_raw is not None:
            if not isinstance(gname_raw, str):
                invalid_issues.append(
                    Issue(
                        code="invalid_group_name",
                        severity="error",
                        field_path=f"copilot: {gpath}.name",
                        message="任选组 name 必须为字符串",
                    )
                )
            elif gname_raw.strip():
                safe_gname = safe_display_text(gname_raw.strip(), "group")
                gname = f"任选组 #{gidx + 1}（{safe_gname}）"

        gopers = gitem.get("opers")
        if not isinstance(gopers, list) or len(gopers) == 0:
            invalid_issues.append(
                Issue(
                    code="empty_group",
                    severity="error",
                    field_path=f"copilot: {gpath}.opers",
                    message="任选组缺少非空 opers 候选列表（空组无效）",
                    next_action=f"请检查并补全 {gpath}.opers 的候选干员列表",
                )
            )
            continue

        cands: list[CandidateReq] = []
        for cidx, citem in enumerate(gopers):
            cpath = f"{gpath}.opers[{cidx}]"
            cand = _parse_candidate(citem, cpath, invalid_issues, extra_unchecked)
            if cand is not None:
                cands.append(cand)

        if cands:
            slots.append(
                SlotSpec(
                    slot_id=f"group_{gidx}",
                    slot_label=gname,
                    kind="group",
                    field_path=gpath,
                    candidates=tuple(cands),
                )
            )

    return ParsedCopilot(
        stage=stage,
        slots=tuple(slots),
        invalid_issues=tuple(invalid_issues),
        top_unsupported_issues=tuple(top_unsupported),
        extra_unchecked=tuple(extra_unchecked),
    )


def _validate_skills_dict(
    raw_skills: Any,
    field_prefix: str,
    invalid_issues: list[Issue],
) -> Optional[dict[str, Optional[int]]]:
    """Validate an explicit skills field: MUST be a dict, never null (R-012)."""
    if not isinstance(raw_skills, dict):
        invalid_issues.append(
            Issue(
                code="invalid_roster_skills",
                severity="error",
                field_path=f"roster: {field_prefix}.skills",
                message="skills 存在时必须为 JSON 对象（不能为 null 或其他类型）",
                next_action=f"请将 roster: {field_prefix}.skills 修正为对象（如 {{\"2\": null}}）或省略该字段",
            )
        )
        return None
    parsed: dict[str, Optional[int]] = {}
    for k, v in raw_skills.items():
        if k not in VALID_SKILL_KEYS:
            safe_path = _unknown_key_path(f"{field_prefix}.skills", str(k))
            safe_label = _unknown_key_label(str(k))
            invalid_issues.append(
                Issue(
                    code="invalid_roster_skill_key",
                    severity="error",
                    field_path=f"roster: {safe_path}",
                    message=f"skills 的键仅允许 '1'、'2' 或 '3'（非法键：{safe_label}）",
                )
            )
            continue
        if v is None:
            parsed[k] = None
        elif _is_strict_int(v) and 1 <= v <= 10:
            parsed[k] = v
        else:
            invalid_issues.append(
                Issue(
                    code="invalid_roster_skill_level",
                    severity="error",
                    field_path=f"roster: {field_prefix}.skills.{k}",
                    message="技能等级必须为 1 到 10 的整数或 null",
                )
            )
    return parsed


def parse_roster(data: Any) -> ParsedRoster:
    """Validate and parse the personal hand-filled roster JSON with local overrides."""
    invalid_issues: list[Issue] = []
    warning_issues: list[Issue] = []

    if not isinstance(data, dict):
        invalid_issues.append(
            Issue(
                code="invalid_roster_root",
                severity="error",
                field_path="roster: $",
                message="个人阵容 JSON 顶层必须是对象",
                next_action="请提供包含 operators 数组的个人阵容 JSON",
            )
        )
        return ParsedRoster({}, {}, tuple(invalid_issues), ())

    _find_invalid_json_primitives(data, "$", "roster", invalid_issues)

    raw_ops = data.get("operators")
    if not isinstance(raw_ops, list):
        invalid_issues.append(
            Issue(
                code="missing_roster_operators",
                severity="error",
                field_path="roster: $.operators",
                message="个人阵容缺少数组字段 operators",
                next_action="请在个人阵容 JSON 中提供 operators 数组",
            )
        )
        return ParsedRoster({}, {}, tuple(invalid_issues), ())

    by_id: dict[str, OperatorRecord] = {}

    for idx, item in enumerate(raw_ops):
        prefix = f"$.operators[{idx}]"
        if not isinstance(item, dict):
            invalid_issues.append(
                Issue(
                    code="invalid_roster_entry",
                    severity="error",
                    field_path=f"roster: {prefix}",
                    message="干员记录必须是 JSON 对象",
                )
            )
            continue

        op_id_raw = item.get("id")
        if not _is_nonempty_str(op_id_raw):
            invalid_issues.append(
                Issue(
                    code="missing_roster_id",
                    severity="error",
                    field_path=f"roster: {prefix}.id",
                    message="个人阵容干员缺少唯一非空字符串 id",
                )
            )
            continue
        op_id = op_id_raw.strip()

        if op_id in by_id:
            safe_id = safe_display_text(op_id, "id")
            invalid_issues.append(
                Issue(
                    code="duplicate_roster_id",
                    severity="error",
                    field_path=f"roster: {prefix}.id",
                    message=f"个人阵容存在重复的唯一干员身份 id='{safe_id}'",
                    next_action=f"请合并重复的 id='{safe_id}' 或改用 overrides 覆盖指定字段",
                )
            )
            continue

        name_raw = item.get("name")
        if not _is_nonempty_str(name_raw):
            invalid_issues.append(
                Issue(
                    code="missing_roster_name",
                    severity="error",
                    field_path=f"roster: {prefix}.name",
                    message="个人阵容干员缺少非空字符串 name",
                )
            )
            continue
        name = name_raw.strip()

        source_raw = item.get("source")
        if source_raw is None:
            source = "manual"
        elif _is_nonempty_str(source_raw):
            source = source_raw.strip()
        else:
            invalid_issues.append(
                Issue(
                    code="invalid_roster_source",
                    severity="error",
                    field_path=f"roster: {prefix}.source",
                    message="source 必须为非空字符串或 null",
                )
            )
            source = "manual"

        own: Optional[bool] = None
        if "own" in item and item["own"] is not None:
            if not isinstance(item["own"], bool):
                invalid_issues.append(
                    Issue(
                        code="invalid_roster_own",
                        severity="error",
                        field_path=f"roster: {prefix}.own",
                        message="own 必须为布尔值（true/false）或 null",
                    )
                )
            else:
                own = item["own"]

        elite: Optional[int] = None
        if "elite" in item and item["elite"] is not None:
            ev = item["elite"]
            if not _is_strict_int(ev) or ev < 0 or ev > 2:
                invalid_issues.append(
                    Issue(
                        code="invalid_roster_elite",
                        severity="error",
                        field_path=f"roster: {prefix}.elite",
                        message="elite 必须为整数 0、1、2 或 null",
                    )
                )
            else:
                elite = ev

        level: Optional[int] = None
        if "level" in item and item["level"] is not None:
            lv = item["level"]
            if not _is_strict_int(lv) or lv < 1:
                invalid_issues.append(
                    Issue(
                        code="invalid_roster_level",
                        severity="error",
                        field_path=f"roster: {prefix}.level",
                        message="level 必须为正整数（>=1）或 null",
                    )
                )
            else:
                level = lv

        if "skills" in item:
            skills = _validate_skills_dict(item["skills"], prefix, invalid_issues)
            if skills is None:
                skills = {}
        else:
            skills = {}

        field_sources: dict[str, str] = {}
        for fkey in ("name", "own", "elite", "level"):
            if fkey in item:
                field_sources[fkey] = source
        for skey in skills:
            field_sources[f"skills.{skey}"] = source

        by_id[op_id] = OperatorRecord(
            id=op_id,
            name=name,
            own=own,
            elite=elite,
            level=level,
            skills=skills,
            source=source,
            field_sources=field_sources,
            conflicts=[],
        )

    # Apply optional overrides (in-memory only, field-level, preserving conflict provenance)
    if "overrides" in data:
        raw_overrides = data["overrides"]
        if not isinstance(raw_overrides, list):
            invalid_issues.append(
                Issue(
                    code="invalid_roster_overrides",
                    severity="error",
                    field_path="roster: $.overrides",
                    message="overrides 存在时必须为数组（不能为 null 或其他类型）",
                )
            )
        else:
            for oidx, ov in enumerate(raw_overrides):
                prefix = f"$.overrides[{oidx}]"
                if not isinstance(ov, dict):
                    invalid_issues.append(
                        Issue(
                            code="invalid_override_entry",
                            severity="error",
                            field_path=f"roster: {prefix}",
                            message="overrides 元素必须为 JSON 对象",
                        )
                    )
                    continue

                ov_id_raw = ov.get("id")
                if not _is_nonempty_str(ov_id_raw):
                    invalid_issues.append(
                        Issue(
                            code="missing_override_id",
                            severity="error",
                            field_path=f"roster: {prefix}.id",
                            message="overrides 条目缺少非空字符串 id",
                        )
                    )
                    continue
                ov_id = ov_id_raw.strip()

                if ov_id not in by_id:
                    safe_id = safe_display_text(ov_id, "id")
                    invalid_issues.append(
                        Issue(
                            code="override_target_not_found",
                            severity="error",
                            field_path=f"roster: {prefix}.id",
                            message=f"overrides 指向的 id='{safe_id}' 在 operators 中不存在",
                            next_action=f"请先在 operators 中登记 id='{safe_id}' 或修正 overrides.id",
                        )
                    )
                    continue

                for k in sorted(ov.keys()):
                    if k not in ALLOWED_OVERRIDE_FIELDS:
                        safe_path = _unknown_key_path(prefix, str(k))
                        safe_label = _unknown_key_label(str(k))
                        invalid_issues.append(
                            Issue(
                                code="invalid_override_field",
                                severity="error",
                                field_path=f"roster: {safe_path}",
                                message=f"overrides 不支持未知字段 '{safe_label}'",
                            )
                        )

                ov_source_raw = ov.get("source")
                if ov_source_raw is None:
                    ov_source = f"override[{oidx}]"
                elif _is_nonempty_str(ov_source_raw):
                    ov_source = ov_source_raw.strip()
                else:
                    invalid_issues.append(
                        Issue(
                            code="invalid_override_source",
                            severity="error",
                            field_path=f"roster: {prefix}.source",
                            message="overrides.source 必须为非空字符串或 null",
                        )
                    )
                    ov_source = f"override[{oidx}]"

                rec = by_id[ov_id]

                def _apply_scalar(field_name: str, new_val: Any) -> None:
                    old_val = getattr(rec, field_name)
                    old_src = rec.field_sources.get(field_name, rec.source)
                    if old_val != new_val:
                        rec.conflicts.append(
                            FieldConflict(
                                field=field_name,
                                old_value=old_val,
                                old_source=old_src,
                                new_value=new_val,
                                new_source=ov_source,
                            )
                        )
                    setattr(rec, field_name, new_val)
                    rec.field_sources[field_name] = ov_source

                if "name" in ov:
                    if not _is_nonempty_str(ov["name"]):
                        invalid_issues.append(
                            Issue(
                                code="invalid_override_name",
                                severity="error",
                                field_path=f"roster: {prefix}.name",
                                message="overrides.name 必须为非空字符串",
                            )
                        )
                    else:
                        _apply_scalar("name", ov["name"].strip())

                if "own" in ov:
                    if ov["own"] is not None and not isinstance(ov["own"], bool):
                        invalid_issues.append(
                            Issue(
                                code="invalid_override_own",
                                severity="error",
                                field_path=f"roster: {prefix}.own",
                                message="overrides.own 必须为布尔值或 null",
                            )
                        )
                    else:
                        _apply_scalar("own", ov["own"])

                if "elite" in ov:
                    ev = ov["elite"]
                    if ev is not None and (not _is_strict_int(ev) or ev < 0 or ev > 2):
                        invalid_issues.append(
                            Issue(
                                code="invalid_override_elite",
                                severity="error",
                                field_path=f"roster: {prefix}.elite",
                                message="overrides.elite 必须为整数 0、1、2 或 null",
                            )
                        )
                    else:
                        _apply_scalar("elite", ev)

                if "level" in ov:
                    lv = ov["level"]
                    if lv is not None and (not _is_strict_int(lv) or lv < 1):
                        invalid_issues.append(
                            Issue(
                                code="invalid_override_level",
                                severity="error",
                                field_path=f"roster: {prefix}.level",
                                message="overrides.level 必须为正整数（>=1）或 null",
                            )
                        )
                    else:
                        _apply_scalar("level", lv)

                if "skills" in ov:
                    ov_skills = _validate_skills_dict(ov["skills"], prefix, invalid_issues)
                    if ov_skills is not None:
                        for skey, sval in ov_skills.items():
                            old_val = rec.skills.get(skey)
                            old_src = rec.field_sources.get(f"skills.{skey}", rec.source)
                            if old_val != sval:
                                rec.conflicts.append(
                                    FieldConflict(
                                        field=f"skills.{skey}",
                                        old_value=old_val,
                                        old_source=old_src,
                                        new_value=sval,
                                        new_source=ov_source,
                                    )
                                )
                            rec.skills[skey] = sval
                            rec.field_sources[f"skills.{skey}"] = ov_source

    # Build canonical by_name index and check non-blocking warnings
    name_buckets: dict[str, list[OperatorRecord]] = {}
    for op_id in sorted(by_id.keys()):
        rec = by_id[op_id]
        name_buckets.setdefault(rec.name, []).append(rec)
        safe_rec_id = safe_display_text(rec.id, "id")
        safe_rec_name = safe_display_text(rec.name, "op")
        if rec.own is False and (
            rec.elite is not None
            or rec.level is not None
            or any(v is not None for v in rec.skills.values())
        ):
            warning_issues.append(
                Issue(
                    code="own_false_with_stats",
                    severity="warning",
                    field_path=f"roster: id={safe_rec_id}",
                    operator=safe_rec_name,
                    message=f"干员 {safe_rec_name}（id={safe_rec_id}）标为未拥有（own=false），但同时填写了练度或技能等级；判定仍按未拥有处理",
                )
            )
        for conflict in rec.conflicts:
            if conflict.old_value is not None:
                # Keep raw old_value/old_source/new_source in rec.conflicts (in-memory),
                # emit privacy-safe source tags and omit historical string values in report output (R-006).
                old_tag = _safe_source_tag(conflict.old_source)
                new_tag = _safe_source_tag(conflict.new_source)
                if conflict.field == "name":
                    msg = (
                        f"手填覆盖冲突已保留来源：{safe_rec_name}（id={safe_rec_id}）的 name "
                        f"已由历史名称（{old_tag}，原值已脱敏省略）覆盖为当前名称（{new_tag}）"
                    )
                else:
                    msg = (
                        f"手填覆盖冲突已保留来源：{safe_rec_name}（id={safe_rec_id}）的 {conflict.field} "
                        f"由 {conflict.old_value!r}（{old_tag}）覆盖为 "
                        f"{conflict.new_value!r}（{new_tag}）"
                    )
                warning_issues.append(
                    Issue(
                        code="override_conflict_preserved",
                        severity="info",
                        field_path=f"roster: id={safe_rec_id}.{conflict.field}",
                        operator=safe_rec_name,
                        message=msg,
                    )
                )

    by_name = {k: tuple(v) for k, v in name_buckets.items()}
    return ParsedRoster(
        by_id=by_id,
        by_name=by_name,
        invalid_issues=tuple(invalid_issues),
        warning_issues=tuple(warning_issues),
    )
