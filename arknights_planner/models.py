"""Data models and status enumerations for v0.1.0."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class CheckStatus(str, Enum):
    MATCHED = "matched"
    NEEDS_INFO = "needs_info"
    NOT_SATISFIED = "not_satisfied"
    INVALID_INPUT = "invalid_input"
    UNSUPPORTED = "unsupported"


class EdgeState(str, Enum):
    SATISFIED = "satisfied"
    UNKNOWN = "unknown"
    UNSUPPORTED = "unsupported"
    UNSATISFIED = "unsatisfied"


EDGE_RANK: dict[EdgeState, int] = {
    EdgeState.SATISFIED: 0,
    EdgeState.UNKNOWN: 1,
    EdgeState.UNSUPPORTED: 2,
    EdgeState.UNSATISFIED: 3,
}


@dataclass(frozen=True)
class FieldConflict:
    field: str
    old_value: Any
    old_source: str
    new_value: Any
    new_source: str


@dataclass
class OperatorRecord:
    id: str
    name: str
    own: Optional[bool] = None
    elite: Optional[int] = None
    level: Optional[int] = None
    skills: dict[str, Optional[int]] = field(default_factory=dict)
    source: str = "manual"
    field_sources: dict[str, str] = field(default_factory=dict)
    conflicts: list[FieldConflict] = field(default_factory=list)


@dataclass(frozen=True)
class CandidateReq:
    field_path: str
    name: str
    op_id: Optional[str] = None
    skill: Optional[int] = None
    req_elite: int = 0
    req_level: int = 0
    req_skill_level: int = 0
    unsupported_fields: tuple[tuple[str, str], ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class SlotSpec:
    slot_id: str
    slot_label: str
    kind: str  # "oper" or "group"
    field_path: str
    candidates: tuple[CandidateReq, ...]


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str  # "error" | "warning" | "info"
    field_path: str
    message: str
    slot_id: Optional[str] = None
    operator: Optional[str] = None
    next_action: Optional[str] = None


@dataclass(frozen=True, order=True)
class OpVertexKey:
    """Typed right-hand vertex key preventing collisions between real IDs and virtual keys (R-009)."""

    kind: str  # "real" | "unreg_id" | "unreg_name"
    value: str


@dataclass(frozen=True)
class EvaluatedEdge:
    slot_id: str
    op_key: OpVertexKey
    operator_id: Optional[str]
    operator_name: str
    candidate_field_path: str
    skill: Optional[int]
    state: EdgeState
    req_elite: int = 0
    req_level: int = 0
    req_skill_level: int = 0
    hard_failures: tuple[str, ...] = ()
    unsupported_reasons: tuple[tuple[str, str], ...] = ()
    missing_fields: tuple[str, ...] = ()
    ambiguous_ids: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class SlotAssignment:
    slot_id: str
    slot_label: str
    kind: str
    status: str  # "satisfied" | "needs_info" | "unsatisfied" | "unsupported"
    assigned_operator_id: Optional[str]
    assigned_operator_name: Optional[str]
    skill: Optional[int]
    reason: str
    missing_fields: tuple[str, ...] = ()


@dataclass(frozen=True)
class ParsedCopilot:
    stage: Optional[str]
    slots: tuple[SlotSpec, ...]
    invalid_issues: tuple[Issue, ...]
    top_unsupported_issues: tuple[Issue, ...]
    extra_unchecked: tuple[str, ...]


@dataclass(frozen=True)
class ParsedRoster:
    by_id: dict[str, OperatorRecord]
    by_name: dict[str, tuple[OperatorRecord, ...]]
    invalid_issues: tuple[Issue, ...]
    warning_issues: tuple[Issue, ...]


@dataclass(frozen=True)
class CheckReport:
    tool_version: str
    schema_version: str
    stage: Optional[str]
    status: CheckStatus
    summary_line: str
    inputs: dict[str, dict[str, Any]]
    assignments: tuple[SlotAssignment, ...]
    issues: tuple[Issue, ...]
    unchecked: tuple[str, ...]
    next_steps: tuple[str, ...]
