"""Attribute evaluator, three-tier bipartite matcher, and verifiable Hall witness extractor."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Optional

from .models import (
    EDGE_RANK,
    CandidateReq,
    CheckStatus,
    EdgeState,
    EvaluatedEdge,
    Issue,
    OpVertexKey,
    OperatorRecord,
    ParsedCopilot,
    ParsedRoster,
    SlotAssignment,
    SlotSpec,
)
from .parser import safe_display_text


@dataclass(frozen=True)
class MatchOutcome:
    status: CheckStatus
    summary_line: str
    assignments: tuple[SlotAssignment, ...]
    issues: tuple[Issue, ...]
    next_steps: tuple[str, ...]


def _evaluate_candidate_against_op(
    slot: SlotSpec,
    cand: CandidateReq,
    op: Optional[OperatorRecord],
    op_key: OpVertexKey,
    ambiguous_ids: tuple[str, ...] = (),
) -> EvaluatedEdge:
    """Evaluate one (slot, candidate, real/virtual operator) pair.

    Per R-003, known hard failures are collected first without gating on own is True,
    so unknown own never masks a known skill/elite/level deficit.
    """
    raw_name = op.name if op is not None else cand.name
    display_name = safe_display_text(raw_name, "op")
    op_id = safe_display_text(op.id, "id") if op is not None else None
    safe_amb_ids = tuple(safe_display_text(aid, "id") for aid in ambiguous_ids)
    is_ambiguous = len(safe_amb_ids) >= 2

    if op is None:
        if cand.unsupported_fields:
            reasons = "；".join(r for _, r in cand.unsupported_fields)
            return EvaluatedEdge(
                slot_id=slot.slot_id,
                op_key=op_key,
                operator_id=None,
                operator_name=display_name,
                candidate_field_path=cand.field_path,
                skill=cand.skill,
                state=EdgeState.UNSUPPORTED,
                req_elite=cand.req_elite,
                req_level=cand.req_level,
                req_skill_level=cand.req_skill_level,
                unsupported_reasons=cand.unsupported_fields,
                reason=f"{display_name} 涉及未支持规则：{reasons}",
            )

        missing: list[str] = ["未在个人表登记（请先确认是否拥有 own）"]
        if cand.req_elite > 0 and cand.req_level == 0:
            missing.append(f"若已拥有，需补精英阶段（要求至少精 {cand.req_elite}）")
        elif cand.req_level > 0:
            missing.append(
                f"若已拥有，需补精英阶段与等级（要求至少精 {cand.req_elite} {cand.req_level} 级）"
            )
        if cand.req_skill_level > 0 and cand.skill in (1, 2, 3):
            missing.append(
                f"若已拥有，需补技能 {cand.skill} 等级（要求至少 {cand.req_skill_level}）"
            )
        return EvaluatedEdge(
            slot_id=slot.slot_id,
            op_key=op_key,
            operator_id=None,
            operator_name=display_name,
            candidate_field_path=cand.field_path,
            skill=cand.skill,
            state=EdgeState.UNKNOWN,
            req_elite=cand.req_elite,
            req_level=cand.req_level,
            req_skill_level=cand.req_skill_level,
            missing_fields=tuple(missing),
            reason=f"{display_name} 尚未在个人表登记，暂无法确认",
        )

    # Step 1: Collect ALL known hard failures (R-003: do NOT skip elite/level/skill when own is None)
    hard_failures: list[str] = []
    if op.own is False:
        hard_failures.append(f"{display_name} 明确未拥有（own=false）")
    else:
        # Elite / level lexicographical comparison
        if cand.req_elite > 0 and op.elite is not None and op.elite < cand.req_elite:
            hard_failures.append(
                f"{display_name} 精英阶段不足（当前精 {op.elite}，要求至少精 {cand.req_elite}）"
            )
        elif (
            cand.req_level > 0
            and op.elite is not None
            and op.elite == cand.req_elite
            and op.level is not None
            and op.level < cand.req_level
        ):
            diff = cand.req_level - op.level
            hard_failures.append(
                f"{display_name} 等级不足（当前精 {op.elite} {op.level} 级，要求精 {cand.req_elite} {cand.req_level} 级，还差 {diff} 级）"
            )

        # Designated skill level comparison (never substitute skill 1 for skill 2)
        if cand.req_skill_level > 0 and cand.skill in (1, 2, 3):
            actual_sl = op.skills.get(str(cand.skill))
            if actual_sl is not None and actual_sl < cand.req_skill_level:
                diff = cand.req_skill_level - actual_sl
                hard_failures.append(
                    f"练度不足，{display_name} 的技能 {cand.skill} 还差 {diff} 级（当前 {actual_sl}，要求至少 {cand.req_skill_level}）"
                )

    # Step 2: Strict state priority
    if hard_failures:
        return EvaluatedEdge(
            slot_id=slot.slot_id,
            op_key=op_key,
            operator_id=op_id,
            operator_name=display_name,
            candidate_field_path=cand.field_path,
            skill=cand.skill,
            state=EdgeState.UNSATISFIED,
            req_elite=cand.req_elite,
            req_level=cand.req_level,
            req_skill_level=cand.req_skill_level,
            hard_failures=tuple(hard_failures),
            unsupported_reasons=cand.unsupported_fields,
            ambiguous_ids=safe_amb_ids,
            reason="；".join(hard_failures),
        )

    if cand.unsupported_fields:
        reasons = "；".join(r for _, r in cand.unsupported_fields)
        return EvaluatedEdge(
            slot_id=slot.slot_id,
            op_key=op_key,
            operator_id=op_id,
            operator_name=display_name,
            candidate_field_path=cand.field_path,
            skill=cand.skill,
            state=EdgeState.UNSUPPORTED,
            req_elite=cand.req_elite,
            req_level=cand.req_level,
            req_skill_level=cand.req_skill_level,
            unsupported_reasons=cand.unsupported_fields,
            ambiguous_ids=safe_amb_ids,
            reason=f"{display_name} 涉及未支持规则：{reasons}",
        )

    # Step 3: Collect missing fields strictly per frozen Plan v2 §2.3 (R-008)
    missing_fields: list[str] = []
    if is_ambiguous:
        safe_cand_name = safe_display_text(cand.name, "op")
        missing_fields.append(
            f"同名干员「{safe_cand_name}」无法消歧，需在作业中指定唯一 id（候选：{', '.join(safe_amb_ids)}）"
        )
    if op.own is None:
        missing_fields.append(f"{display_name} 是否拥有（own）")

    if cand.req_elite > 0 and cand.req_level == 0:
        if op.elite is None:
            missing_fields.append(f"{display_name} 的精英阶段（要求至少精 {cand.req_elite}）")
    elif cand.req_level > 0:
        if op.elite is None:
            missing_fields.append(
                f"{display_name} 的精英阶段（要求精 {cand.req_elite} {cand.req_level} 级；若高于精 {cand.req_elite} 可免补等级）"
            )
            if op.level is None:
                missing_fields.append(f"{display_name} 的等级（仅在精 {cand.req_elite} 时需要）")
        elif op.elite == cand.req_elite and op.level is None:
            missing_fields.append(
                f"{display_name} 的等级（当前精 {op.elite}，要求至少 {cand.req_level} 级）"
            )
        # Note: if op.elite > cand.req_elite, higher promotion satisfies lower-tier level automatically!

    if cand.req_skill_level > 0 and cand.skill in (1, 2, 3):
        if op.skills.get(str(cand.skill)) is None:
            missing_fields.append(
                f"{display_name} 的技能 {cand.skill} 等级（要求至少 {cand.req_skill_level}）"
            )

    if missing_fields:
        return EvaluatedEdge(
            slot_id=slot.slot_id,
            op_key=op_key,
            operator_id=op_id,
            operator_name=display_name,
            candidate_field_path=cand.field_path,
            skill=cand.skill,
            state=EdgeState.UNKNOWN,
            req_elite=cand.req_elite,
            req_level=cand.req_level,
            req_skill_level=cand.req_skill_level,
            missing_fields=tuple(missing_fields),
            ambiguous_ids=safe_amb_ids,
            reason=f"暂无法确认，需补：{'；'.join(missing_fields)}",
        )

    # Fully satisfied
    sat_parts: list[str] = [f"已拥有 {display_name}"]
    if cand.req_elite > 0 or cand.req_level > 0:
        if op.elite is not None and op.elite > cand.req_elite:
            sat_parts.append(f"精 {op.elite} 高于要求精 {cand.req_elite}（免检低阶等级）")
        elif cand.req_level > 0:
            sat_parts.append(f"精 {op.elite} {op.level} 级满足精 {cand.req_elite} {cand.req_level} 级")
        else:
            sat_parts.append(f"精 {op.elite} 满足精 {cand.req_elite}")
    if cand.req_skill_level > 0 and cand.skill in (1, 2, 3):
        sat_parts.append(
            f"技能 {cand.skill} 等级 {op.skills.get(str(cand.skill))} 满足至少 {cand.req_skill_level}"
        )

    return EvaluatedEdge(
        slot_id=slot.slot_id,
        op_key=op_key,
        operator_id=op_id,
        operator_name=display_name,
        candidate_field_path=cand.field_path,
        skill=cand.skill,
        state=EdgeState.SATISFIED,
        req_elite=cand.req_elite,
        req_level=cand.req_level,
        req_skill_level=cand.req_skill_level,
        reason="，".join(sat_parts),
    )


def _edge_quality_key(edge: EvaluatedEdge) -> tuple[int, int, int, int, int, int, OpVertexKey, str]:
    """Order-invariant tie-breaker including full thresholds and reason (R-010).

    Prefers better state -> fewer missing fields -> easier thresholds
    (lower elite, lower level, lower skill_level) -> lower skill -> typed vertex key -> reason.
    """
    return (
        EDGE_RANK[edge.state],
        len(edge.missing_fields),
        edge.req_elite,
        edge.req_level,
        edge.req_skill_level,
        edge.skill if edge.skill is not None else 0,
        edge.op_key,
        edge.reason,
    )


def _build_slot_edges(
    slots: tuple[SlotSpec, ...],
    roster: ParsedRoster,
) -> tuple[
    dict[str, list[EvaluatedEdge]],
    list[Issue],
    dict[OpVertexKey, str],
]:
    """Evaluate and canonically sort edges for every slot.

    Returns:
      - slot_edges: slot_id -> canonically sorted unique-by-op_key edges
      - extra_issues: all unsupported field notices & name ambiguity notices
      - op_labels: op_key -> human-readable operator label
    """
    slot_edges: dict[str, list[EvaluatedEdge]] = {}
    extra_issues: list[Issue] = []
    seen_issue_keys: set[tuple[str, str, str]] = set()
    op_labels: dict[OpVertexKey, str] = {}

    for slot in slots:
        best_by_op: dict[OpVertexKey, EvaluatedEdge] = {}

        for cand in slot.candidates:
            safe_cand_name = safe_display_text(cand.name, "op")
            # Record every unsupported field so none can ever be silently dropped
            for upath, ureason in cand.unsupported_fields:
                ikey = ("unsupported_field", upath, ureason)
                if ikey not in seen_issue_keys:
                    seen_issue_keys.add(ikey)
                    extra_issues.append(
                        Issue(
                            code="unsupported_constraint",
                            severity="warning",
                            field_path=upath,
                            slot_id=slot.slot_id,
                            operator=safe_cand_name,
                            message=ureason,
                            next_action="v0.1.0 不支持该练度/规则限制，请人工核对或更换受支持的普通作业",
                        )
                    )

            evaluated_batch: list[EvaluatedEdge] = []
            if cand.op_id is not None:
                op = roster.by_id.get(cand.op_id)
                safe_cand_id = safe_display_text(cand.op_id, "id")
                if op is not None:
                    op_key = OpVertexKey("real", op.id)
                    safe_op_name = safe_display_text(op.name, "op")
                    safe_op_id = safe_display_text(op.id, "id")
                    op_labels[op_key] = f"{safe_op_name}（id={safe_op_id}）"
                    if op.name != cand.name:
                        ikey = ("id_name_mismatch", f"copilot: {cand.field_path}", op.id)
                        if ikey not in seen_issue_keys:
                            seen_issue_keys.add(ikey)
                            extra_issues.append(
                                Issue(
                                    code="id_name_mismatch",
                                    severity="warning",
                                    field_path=f"copilot: {cand.field_path}",
                                    slot_id=slot.slot_id,
                                    operator=safe_op_name,
                                    message=f"作业中 id='{safe_cand_id}' 的名称为「{safe_cand_name}」，个人表中对应名称为「{safe_op_name}」，已按唯一 id 匹配",
                                )
                            )
                    evaluated_batch.append(_evaluate_candidate_against_op(slot, cand, op, op_key))
                else:
                    op_key = OpVertexKey("unreg_id", cand.op_id)
                    op_labels[op_key] = f"{safe_cand_name}（未登记 id={safe_cand_id}）"
                    evaluated_batch.append(_evaluate_candidate_against_op(slot, cand, None, op_key))
            else:
                matches = roster.by_name.get(cand.name, ())
                if len(matches) == 1:
                    op = matches[0]
                    op_key = OpVertexKey("real", op.id)
                    op_labels[op_key] = safe_display_text(op.name, "op")
                    evaluated_batch.append(_evaluate_candidate_against_op(slot, cand, op, op_key))
                elif len(matches) == 0:
                    op_key = OpVertexKey("unreg_name", cand.name)
                    op_labels[op_key] = f"{safe_cand_name}（未登记）"
                    evaluated_batch.append(_evaluate_candidate_against_op(slot, cand, None, op_key))
                else:
                    # R-002: connect to ALL real matching candidate IDs, sharing right-side capacity!
                    amb_ids = tuple(m.id for m in matches)
                    safe_amb_ids = tuple(safe_display_text(mid, "id") for mid in amb_ids)
                    ikey = ("name_ambiguity", f"copilot: {cand.field_path}", ",".join(amb_ids))
                    if ikey not in seen_issue_keys:
                        seen_issue_keys.add(ikey)
                        extra_issues.append(
                            Issue(
                                code="name_ambiguity",
                                severity="warning",
                                field_path=f"copilot: {cand.field_path}",
                                slot_id=slot.slot_id,
                                operator=safe_cand_name,
                                message=(
                                    f"干员名称「{safe_cand_name}」在个人表中命中 {len(safe_amb_ids)} 个不同身份"
                                    f"（{', '.join(safe_amb_ids)}），无法仅凭名称消歧"
                                ),
                                next_action=f"请在 copilot: {cand.field_path} 补充唯一 id 以消歧",
                            )
                        )
                    for m in matches:
                        m_key = OpVertexKey("real", m.id)
                        op_labels[m_key] = f"{safe_display_text(m.name, 'op')}（id={safe_display_text(m.id, 'id')}）"
                        evaluated_batch.append(
                            _evaluate_candidate_against_op(
                                slot, cand, m, m_key, ambiguous_ids=amb_ids
                            )
                        )

            for edge in evaluated_batch:
                prev = best_by_op.get(edge.op_key)
                if prev is None or _edge_quality_key(edge) < _edge_quality_key(prev):
                    best_by_op[edge.op_key] = edge

        # Canonical order independent of input candidate list order (REQ-03)
        ordered = sorted(best_by_op.values(), key=_edge_quality_key)
        slot_edges[slot.slot_id] = ordered

    return slot_edges, extra_issues, op_labels


def _min_cost_max_bipartite_matching(
    slots: tuple[SlotSpec, ...],
    slot_edges: dict[str, list[EvaluatedEdge]],
    allowed_states: set[EdgeState],
    edge_cost_fn,
) -> dict[str, EvaluatedEdge]:
    """Deterministic min-cost max-cardinality bipartite matching via SPFA augmenting paths."""
    m = len(slots)
    right_keys = sorted(
        {
            e.op_key
            for s in slots
            for e in slot_edges[s.slot_id]
            if e.state in allowed_states
        }
    )
    if not right_keys:
        return {}

    r_index = {k: i for i, k in enumerate(right_keys)}
    k_right = len(right_keys)

    src = 0
    slot_offset = 1
    right_offset = 1 + m
    snk = 1 + m + k_right
    n_nodes = snk + 1

    # Residual graph adjacency: list of [to, rev_idx, cap, cost, payload]
    adj: list[list[list]] = [[] for _ in range(n_nodes)]

    def add_edge(u: int, v: int, cap: int, cost: int, payload: Optional[EvaluatedEdge] = None) -> None:
        fwd = [v, len(adj[v]), cap, cost, payload]
        rev = [u, len(adj[u]), 0, -cost, None]
        adj[u].append(fwd)
        adj[v].append(rev)

    for i in range(m):
        add_edge(src, slot_offset + i, 1, 0)

    for i, slot in enumerate(slots):
        # Edges are already canonically sorted
        for edge in slot_edges[slot.slot_id]:
            if edge.state in allowed_states:
                rj = right_offset + r_index[edge.op_key]
                add_edge(slot_offset + i, rj, 1, edge_cost_fn(edge), edge)

    for j in range(k_right):
        add_edge(right_offset + j, snk, 1, 0)

    inf = 10**18
    while True:
        dist = [inf] * n_nodes
        in_queue = [False] * n_nodes
        parent_node = [-1] * n_nodes
        parent_edge = [-1] * n_nodes
        dist[src] = 0
        q: deque[int] = deque([src])
        in_queue[src] = True

        while q:
            u = q.popleft()
            in_queue[u] = False
            du = dist[u]
            for ei, e in enumerate(adj[u]):
                v, _, cap, cost, _ = e
                if cap > 0 and du + cost < dist[v]:
                    dist[v] = du + cost
                    parent_node[v] = u
                    parent_edge[v] = ei
                    if not in_queue[v]:
                        q.append(v)
                        in_queue[v] = True

        if dist[snk] == inf:
            break

        # Augment 1 unit along shortest path
        cur = snk
        while cur != src:
            pu = parent_node[cur]
            pe = parent_edge[cur]
            fwd = adj[pu][pe]
            rev = adj[cur][fwd[1]]
            fwd[2] -= 1
            rev[2] += 1
            cur = pu

    matched: dict[str, EvaluatedEdge] = {}
    for i, slot in enumerate(slots):
        u = slot_offset + i
        for e in adj[u]:
            v, _, cap, _, payload = e
            if payload is not None and cap == 0 and right_offset <= v < snk:
                matched[slot.slot_id] = payload
                break
    return matched


def _extract_hall_witnesses(
    slots: tuple[SlotSpec, ...],
    slot_edges: dict[str, list[EvaluatedEdge]],
    g3_matching: dict[str, EvaluatedEdge],
) -> list[tuple[list[SlotSpec], list[OpVertexKey]]]:
    """Extract verifiable Hall conflict witnesses A subset S with |A| > |N_G3(A)|.

    Does not promise global minimum cardinality; guarantees every returned (A, N(A))
    satisfies N_G3(A) == set(N_A) and len(A) > len(N_A).
    """
    allowed = {EdgeState.SATISFIED, EdgeState.UNKNOWN, EdgeState.UNSUPPORTED}

    # Build op_key -> matched slot_id in G3
    right_to_slot: dict[OpVertexKey, str] = {
        edge.op_key: sid for sid, edge in g3_matching.items()
    }
    neighbors: dict[str, list[OpVertexKey]] = {
        s.slot_id: [e.op_key for e in slot_edges[s.slot_id] if e.state in allowed]
        for s in slots
    }

    unmatched_slots = [s for s in slots if s.slot_id not in g3_matching]
    witnesses: list[tuple[list[SlotSpec], list[OpVertexKey]]] = []
    covered_unmatched: set[str] = set()

    for start in unmatched_slots:
        if start.slot_id in covered_unmatched:
            continue
        if not neighbors[start.slot_id]:
            # Zero-neighbor direct hard failure witness: |A|=1 > |N(A)|=0
            witnesses.append(([start], []))
            covered_unmatched.add(start.slot_id)
            continue

        visited_slots: set[str] = {start.slot_id}
        visited_ops: set[OpVertexKey] = set()
        q: deque[str] = deque([start.slot_id])

        while q:
            sid = q.popleft()
            for op_key in neighbors[sid]:
                if op_key not in visited_ops:
                    visited_ops.add(op_key)
                    owner_sid = right_to_slot.get(op_key)
                    if owner_sid is not None and owner_sid not in visited_slots:
                        visited_slots.add(owner_sid)
                        q.append(owner_sid)

        # Also absorb any other unmatched slot whose entire neighborhood is already in visited_ops
        # so multi-slot contention on the same operator pool is presented together cleanly.
        changed = True
        while changed:
            changed = False
            for other in unmatched_slots:
                if other.slot_id not in visited_slots and neighbors[other.slot_id]:
                    if any(op in visited_ops for op in neighbors[other.slot_id]):
                        visited_slots.add(other.slot_id)
                        q.append(other.slot_id)
                        changed = True
                        while q:
                            sid = q.popleft()
                            for op_key in neighbors[sid]:
                                if op_key not in visited_ops:
                                    visited_ops.add(op_key)
                                    owner_sid = right_to_slot.get(op_key)
                                    if owner_sid is not None and owner_sid not in visited_slots:
                                        visited_slots.add(owner_sid)
                                        q.append(owner_sid)

        for sid in visited_slots:
            if sid not in g3_matching:
                covered_unmatched.add(sid)

        # Canonical order for slots & ops in witness
        slot_list = [s for s in slots if s.slot_id in visited_slots]
        op_list = sorted(visited_ops)

        # Verify Hall invariant strictly
        assert len(slot_list) > len(op_list), "Hall witness invariant violated"
        for s in slot_list:
            for nb in neighbors[s.slot_id]:
                assert nb in visited_ops, "Hall neighborhood closure violated"

        witnesses.append((slot_list, op_list))

    return witnesses


def _decorate_assignment_reason(
    slot: SlotSpec,
    chosen: EvaluatedEdge,
    slot_edges: dict[str, list[EvaluatedEdge]],
    matching: dict[str, EvaluatedEdge],
    slot_by_id: dict[str, SlotSpec],
) -> str:
    """Add clear 'why reserved' explanation when a group's alternative candidate is used elsewhere."""
    base = chosen.reason
    if slot.kind != "group":
        return base

    op_to_other_slot: dict[OpVertexKey, SlotSpec] = {
        e.op_key: slot_by_id[sid]
        for sid, e in matching.items()
        if sid != slot.slot_id
    }
    reserved_notes: list[str] = []
    for alt in slot_edges[slot.slot_id]:
        if alt.op_key == chosen.op_key:
            continue
        if alt.state in (EdgeState.SATISFIED, EdgeState.UNKNOWN) and alt.op_key in op_to_other_slot:
            other = op_to_other_slot[alt.op_key]
            reserved_notes.append(f"将 {alt.operator_name} 留给「{other.slot_label}」避免重复占用")
    if reserved_notes:
        return f"选 {chosen.operator_name}（{base}）；" + "；".join(reserved_notes)
    return f"选 {chosen.operator_name}（{base}）"


def match_copilot(copilot: ParsedCopilot, roster: ParsedRoster) -> MatchOutcome:
    """Execute three-tier bipartite matching (G1 -> G2 -> G3) and build explainable outcome."""
    slots = copilot.slots
    slot_by_id = {s.slot_id: s for s in slots}
    m = len(slots)

    slot_edges, extra_issues, op_labels = _build_slot_edges(slots, roster)

    # Tier 1 (G1): SATISFIED edges only
    g1_matching = _min_cost_max_bipartite_matching(
        slots,
        slot_edges,
        {EdgeState.SATISFIED},
        lambda _e: 0,
    )
    if len(g1_matching) == m:
        assignments: list[SlotAssignment] = []
        for slot in slots:
            chosen = g1_matching[slot.slot_id]
            reason = _decorate_assignment_reason(slot, chosen, slot_edges, g1_matching, slot_by_id)
            assignments.append(
                SlotAssignment(
                    slot_id=slot.slot_id,
                    slot_label=slot.slot_label,
                    kind=slot.kind,
                    status="satisfied",
                    assigned_operator_id=chosen.operator_id,
                    assigned_operator_name=chosen.operator_name,
                    skill=chosen.skill,
                    reason=reason,
                )
            )

        # Keep non-blocking warnings/info (e.g., unused unsupported candidate in a group, overrides)
        issues = list(roster.warning_issues) + extra_issues
        next_steps = [
            "阵容要求已全部满足，但本工具未核对费用、站位、技能时机与实战通关，请进图前人工确认战术细节。",
        ]
        return MatchOutcome(
            status=CheckStatus.MATCHED,
            summary_line="阵容要求匹配，未验证通关",
            assignments=tuple(assignments),
            issues=tuple(issues),
            next_steps=tuple(next_steps),
        )

    # Tier 2 (G2): SATISFIED + UNKNOWN (min-cost max-matching to minimize unnecessary queries)
    g2_matching = _min_cost_max_bipartite_matching(
        slots,
        slot_edges,
        {EdgeState.SATISFIED, EdgeState.UNKNOWN},
        lambda e: 0 if e.state == EdgeState.SATISFIED else 1000 + len(e.missing_fields),
    )
    if len(g2_matching) == m:
        assignments = []
        issues = list(roster.warning_issues) + extra_issues
        next_steps = []
        for slot in slots:
            chosen = g2_matching[slot.slot_id]
            reason = _decorate_assignment_reason(slot, chosen, slot_edges, g2_matching, slot_by_id)
            if chosen.state == EdgeState.SATISFIED:
                assignments.append(
                    SlotAssignment(
                        slot_id=slot.slot_id,
                        slot_label=slot.slot_label,
                        kind=slot.kind,
                        status="satisfied",
                        assigned_operator_id=chosen.operator_id,
                        assigned_operator_name=chosen.operator_name,
                        skill=chosen.skill,
                        reason=reason,
                    )
                )
            else:
                assignments.append(
                    SlotAssignment(
                        slot_id=slot.slot_id,
                        slot_label=slot.slot_label,
                        kind=slot.kind,
                        status="needs_info",
                        assigned_operator_id=chosen.operator_id,
                        assigned_operator_name=chosen.operator_name,
                        skill=chosen.skill,
                        reason=reason,
                        missing_fields=chosen.missing_fields,
                    )
                )
                issues.append(
                    Issue(
                        code="missing_operator_info",
                        severity="warning",
                        field_path=f"copilot: {chosen.candidate_field_path}",
                        slot_id=slot.slot_id,
                        operator=chosen.operator_name,
                        message=f"{slot.slot_label} 待补资料：{'；'.join(chosen.missing_fields)}",
                        next_action=f"补录：{'；'.join(chosen.missing_fields)}",
                    )
                )
                for mf in chosen.missing_fields:
                    step = f"为「{slot.slot_label}」补录：{mf}"
                    if step not in next_steps:
                        next_steps.append(step)

        return MatchOutcome(
            status=CheckStatus.NEEDS_INFO,
            summary_line="暂无法确认，需补充个人阵容资料",
            assignments=tuple(assignments),
            issues=tuple(issues),
            next_steps=tuple(next_steps),
        )

    # Tier 3 (G3): SATISFIED + UNKNOWN + UNSUPPORTED (excludes ONLY UNSATISFIED)
    g3_matching = _min_cost_max_bipartite_matching(
        slots,
        slot_edges,
        {EdgeState.SATISFIED, EdgeState.UNKNOWN, EdgeState.UNSUPPORTED},
        lambda e: (
            0
            if e.state == EdgeState.SATISFIED
            else (1 if e.state == EdgeState.UNKNOWN else 1000)
        ),
    )

    if len(g3_matching) == m:
        # Solvable ONLY by relying on at least one UNSUPPORTED rule -> conservatively UNSUPPORTED
        assignments = []
        issues = list(roster.warning_issues)
        blocking_paths: set[str] = set()
        next_steps = []

        for slot in slots:
            chosen = g3_matching[slot.slot_id]
            if chosen.state == EdgeState.UNSUPPORTED:
                assignments.append(
                    SlotAssignment(
                        slot_id=slot.slot_id,
                        slot_label=slot.slot_label,
                        kind=slot.kind,
                        status="unsupported",
                        assigned_operator_id=chosen.operator_id,
                        assigned_operator_name=chosen.operator_name,
                        skill=chosen.skill,
                        reason=chosen.reason,
                    )
                )
                for upath, ureason in chosen.unsupported_reasons:
                    blocking_paths.add(upath)
                    issues.append(
                        Issue(
                            code="blocking_unsupported_constraint",
                            severity="error",
                            field_path=upath,
                            slot_id=slot.slot_id,
                            operator=chosen.operator_name,
                            message=f"{slot.slot_label} 无法绕开未支持规则：{ureason}",
                            next_action=f"检查字段 {upath}，v0.1.0 不支持此限制，请人工核对或更换受支持作业",
                        )
                    )
                    step = f"检查未支持字段 {upath}（{ureason}）"
                    if step not in next_steps:
                        next_steps.append(step)
            elif chosen.state == EdgeState.UNKNOWN:
                assignments.append(
                    SlotAssignment(
                        slot_id=slot.slot_id,
                        slot_label=slot.slot_label,
                        kind=slot.kind,
                        status="needs_info",
                        assigned_operator_id=chosen.operator_id,
                        assigned_operator_name=chosen.operator_name,
                        skill=chosen.skill,
                        reason=chosen.reason,
                        missing_fields=chosen.missing_fields,
                    )
                )
            else:
                assignments.append(
                    SlotAssignment(
                        slot_id=slot.slot_id,
                        slot_label=slot.slot_label,
                        kind=slot.kind,
                        status="satisfied",
                        assigned_operator_id=chosen.operator_id,
                        assigned_operator_name=chosen.operator_name,
                        skill=chosen.skill,
                        reason=chosen.reason,
                    )
                )

        # Keep non-blocking unsupported/ambiguity notices for fields not already promoted to error
        for ei in extra_issues:
            if ei.field_path not in blocking_paths:
                issues.append(ei)

        return MatchOutcome(
            status=CheckStatus.UNSUPPORTED,
            summary_line="超出当前版本支持范围，无法在受支持规则内确认阵容",
            assignments=tuple(assignments),
            issues=tuple(issues),
            next_steps=tuple(next_steps) or ("请人工核对报告中列出的未支持字段或更换普通受支持作业",),
        )

    # G3 max matching < m -> Proven NOT_SATISFIED (hard shortage/conflict)
    witnesses = _extract_hall_witnesses(slots, slot_edges, g3_matching)
    issues = list(roster.warning_issues) + extra_issues
    next_steps = []
    conflict_slot_ids: set[str] = set()
    slot_conflict_summary: dict[str, str] = {}

    for w_slots, w_ops in witnesses:
        deficit = len(w_slots) - len(w_ops)
        for ws in w_slots:
            conflict_slot_ids.add(ws.slot_id)
        if len(w_ops) == 0:
            ws = w_slots[0]
            reasons = [e.reason for e in slot_edges[ws.slot_id]]
            detail = "；".join(reasons) if reasons else "无任何满足条件的候选干员"
            slot_conflict_summary[ws.slot_id] = detail
            issues.append(
                Issue(
                    code="slot_unsatisfied",
                    severity="error",
                    field_path=f"copilot: {ws.field_path}",
                    slot_id=ws.slot_id,
                    operator=(
                        safe_display_text(ws.candidates[0].name, "op")
                        if len(ws.candidates) == 1
                        else None
                    ),
                    message=f"{ws.slot_label} 不满足：{detail}",
                    next_action=f"提升或补齐「{ws.slot_label}」所需干员/练度，或更换不依赖该练度的作业",
                )
            )
            next_steps.append(f"解决「{ws.slot_label}」硬缺口：{detail}")
        else:
            slot_names = "、".join(s.slot_label for s in w_slots)
            op_names = "、".join(
                op_labels.get(ok, safe_display_text(ok.value, "id")) for ok in w_ops
            )
            msg = (
                f"干员争用冲突（可验证 Hall 见证）：位置 [{slot_names}]（共 {len(w_slots)} 位）"
                f"合计仅有 {len(w_ops)} 名可用候选 [{op_names}]，至少缺 {deficit} 位干员"
            )
            for ws in w_slots:
                slot_conflict_summary[ws.slot_id] = msg
            issues.append(
                Issue(
                    code="operator_conflict",
                    severity="error",
                    field_path=f"copilot: {w_slots[0].field_path}",
                    slot_id=w_slots[0].slot_id,
                    message=msg,
                    next_action=f"至少缺少 {deficit} 位独立干员以同时满足 [{slot_names}]，请补充其他作者允许的候选干员或更换作业",
                )
            )
            next_steps.append(msg)

    assignments = []
    for slot in slots:
        if slot.slot_id in conflict_slot_ids and slot.slot_id not in g3_matching:
            assignments.append(
                SlotAssignment(
                    slot_id=slot.slot_id,
                    slot_label=slot.slot_label,
                    kind=slot.kind,
                    status="unsatisfied",
                    assigned_operator_id=None,
                    assigned_operator_name=None,
                    skill=None,
                    reason=slot_conflict_summary.get(slot.slot_id, "不满足阵容要求"),
                )
            )
        elif slot.slot_id in g3_matching:
            chosen = g3_matching[slot.slot_id]
            if slot.slot_id in conflict_slot_ids:
                reason = f"{chosen.reason}（涉及争用冲突：{slot_conflict_summary[slot.slot_id]}）"
                st = "unsatisfied"
            elif chosen.state == EdgeState.SATISFIED:
                reason = chosen.reason
                st = "satisfied"
            elif chosen.state == EdgeState.UNKNOWN:
                reason = chosen.reason
                st = "needs_info"
            else:
                reason = chosen.reason
                st = "unsupported"
            assignments.append(
                SlotAssignment(
                    slot_id=slot.slot_id,
                    slot_label=slot.slot_label,
                    kind=slot.kind,
                    status=st,
                    assigned_operator_id=chosen.operator_id,
                    assigned_operator_name=chosen.operator_name,
                    skill=chosen.skill,
                    reason=reason,
                    missing_fields=chosen.missing_fields,
                )
            )
        else:
            assignments.append(
                SlotAssignment(
                    slot_id=slot.slot_id,
                    slot_label=slot.slot_label,
                    kind=slot.kind,
                    status="unsatisfied",
                    assigned_operator_id=None,
                    assigned_operator_name=None,
                    skill=None,
                    reason="无法满足阵容要求",
                )
            )

    # Concise headline summarizing hard gap(s)
    first_hard = next_steps[0] if next_steps else "阵容或练度明确不满足要求"
    return MatchOutcome(
        status=CheckStatus.NOT_SATISFIED,
        summary_line=f"明确不满足：{first_hard}",
        assignments=tuple(assignments),
        issues=tuple(issues),
        next_steps=tuple(next_steps),
    )
