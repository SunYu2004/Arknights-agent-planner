"""Tests for REQ-02, REQ-03, REQ-04, REQ-05, R-002, R-003, and Hall conflict witnesses."""

from __future__ import annotations

import itertools
import unittest

from arknights_planner.models import CheckStatus
from arknights_planner.reporter import check_data


class TestMatchingAndLogic(unittest.TestCase):
    def test_req02_higher_elite_ignores_lower_tier_level_and_skill1_does_not_substitute_skill2(self) -> None:
        cop = {
            "stage_name": "TEST-ELITE",
            "difficulty": 1,
            "opers": [
                {
                    "name": "甲",
                    "skill": 1,
                    "requirements": {"elite": 1, "level": 50},
                },
                {
                    "name": "丙",
                    "skill": 2,
                    "requirements": {"skill_level": 8},
                },
            ],
        }
        # 甲 is E2 with level=None -> MUST satisfy E1 Lv50 without asking for level!
        # 丙 has skill 1 = 10, skill 2 = None -> MUST NOT substitute skill 1 for skill 2!
        roster = {
            "operators": [
                {"id": "op_a", "name": "甲", "own": True, "elite": 2, "level": None},
                {"id": "op_g", "name": "丙", "own": True, "elite": 2, "skills": {"1": 10, "2": None}},
            ]
        }
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.NEEDS_INFO)
        by_slot = {a.slot_id: a for a in rep.assignments}
        self.assertEqual(by_slot["oper_0"].status, "satisfied")
        self.assertEqual(by_slot["oper_0"].missing_fields, ())
        self.assertEqual(by_slot["oper_1"].status, "needs_info")
        self.assertTrue(any("技能 2" in mf for mf in by_slot["oper_1"].missing_fields))

    def test_req02_unrequested_attributes_not_asked(self) -> None:
        cop = {
            "stage_name": "TEST-MIN",
            "difficulty": 1,
            "opers": [{"name": "甲"}],
        }
        roster = {
            "operators": [
                {"id": "op_a", "name": "甲", "own": True, "elite": None, "level": None, "skills": {}},
            ]
        }
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.MATCHED)

    def test_req03_req04_section1_three_states_and_reserve_alpha_explanation(self) -> None:
        cop = {
            "stage_name": "TEST-1-1",
            "difficulty": 1,
            "opers": [
                {"name": "甲", "skill": 1, "requirements": {"elite": 1, "level": 50}},
                {"name": "丙", "skill": 2, "requirements": {"elite": 2, "skill_level": 8}},
            ],
            "groups": [
                {
                    "name": "守门",
                    "opers": [
                        {"name": "甲", "skill": 1, "requirements": {"elite": 1, "level": 50}},
                        {"name": "乙", "skill": 1, "requirements": {"elite": 1, "level": 50}},
                    ],
                }
            ],
        }

        def make_roster(gamma_s2):
            return {
                "operators": [
                    {"id": "op_a", "name": "甲", "own": True, "elite": 2, "level": 1},
                    {"id": "op_b", "name": "乙", "own": True, "elite": 1, "level": 60},
                    {
                        "id": "op_g",
                        "name": "丙",
                        "own": True,
                        "elite": 2,
                        "level": 40,
                        "skills": {"1": 9, "2": gamma_s2},
                    },
                ]
            }

        # State 1: 丙 skill 2 is None -> needs_info (only asks 丙 skill 2)
        rep_unk = check_data(cop, make_roster(None))
        self.assertEqual(rep_unk.status, CheckStatus.NEEDS_INFO)
        by_slot = {a.slot_id: a for a in rep_unk.assignments}
        self.assertEqual(by_slot["group_0"].assigned_operator_name, "乙")
        self.assertEqual(by_slot["oper_0"].assigned_operator_name, "甲")
        self.assertIn("留给", by_slot["group_0"].reason)
        self.assertEqual(by_slot["oper_1"].status, "needs_info")
        self.assertEqual(len(rep_unk.next_steps), 1)
        self.assertIn("技能 2", rep_unk.next_steps[0])

        # State 2: 丙 skill 2 = 8 -> matched + unverified clear disclaimer
        rep_pass = check_data(cop, make_roster(8))
        self.assertEqual(rep_pass.status, CheckStatus.MATCHED)
        self.assertIn("未验证通关", rep_pass.summary_line)
        by_slot_p = {a.slot_id: a for a in rep_pass.assignments}
        self.assertEqual(by_slot_p["group_0"].assigned_operator_name, "乙")
        self.assertEqual(by_slot_p["oper_0"].assigned_operator_name, "甲")
        self.assertIn("留给", by_slot_p["group_0"].reason)
        self.assertTrue(any("费用" in u for u in rep_pass.unchecked))
        self.assertTrue(any("站位" in u for u in rep_pass.unchecked))
        self.assertTrue(any("技能释放时机" in u for u in rep_pass.unchecked))

        # State 3: 丙 skill 2 = 7 -> not_satisfied (short by 1 level)
        rep_fail = check_data(cop, make_roster(7))
        self.assertEqual(rep_fail.status, CheckStatus.NOT_SATISFIED)
        self.assertIn("还差 1 级", rep_fail.summary_line)
        self.assertIn("技能 2", rep_fail.summary_line)

    def test_req03_two_slots_only_alpha_reports_conflict_deficit_1(self) -> None:
        cop = {
            "stage_name": "TEST-CONFLICT",
            "difficulty": 1,
            "opers": [{"name": "甲"}, {"name": "甲"}],
        }
        roster = {"operators": [{"id": "op_a", "name": "甲", "own": True}]}
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.NOT_SATISFIED)
        self.assertTrue(any(i.code == "operator_conflict" for i in rep.issues))
        self.assertIn("至少缺 1 位", rep.summary_line)

    def test_req03_unregistered_duplicate_slots_still_detect_conflict(self) -> None:
        cop = {
            "stage_name": "TEST-UNREG-CONFLICT",
            "difficulty": 1,
            "opers": [{"name": "未录甲"}, {"name": "未录甲"}],
        }
        roster = {"operators": []}
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.NOT_SATISFIED)
        self.assertIn("至少缺 1 位", rep.summary_line)

    def test_req03_candidate_order_invariance(self) -> None:
        candidates = [{"name": "甲"}, {"name": "乙"}, {"name": "丁"}]
        roster = {
            "operators": [
                {"id": "op_a", "name": "甲", "own": True},
                {"id": "op_b", "name": "乙", "own": True},
                {"id": "op_d", "name": "丁", "own": None},
            ]
        }
        baseline = None
        for perm in itertools.permutations(candidates):
            cop = {
                "stage_name": "TEST-ORDER",
                "difficulty": 1,
                "opers": [{"name": "甲"}],
                "groups": [{"name": "任选", "opers": list(perm)}],
            }
            rep = check_data(cop, roster)
            self.assertEqual(rep.status, CheckStatus.MATCHED)
            sig = [(a.slot_id, a.assigned_operator_id, a.status) for a in rep.assignments]
            if baseline is None:
                baseline = sig
            else:
                self.assertEqual(sig, baseline)

    def test_r002_ambiguous_name_shared_capacity_three_slots_two_real_ids(self) -> None:
        # 2 real operators both named "甲", 3 fixed slots all requiring "甲" -> MUST be NOT_SATISFIED (deficit >= 1)
        cop_3 = {
            "stage_name": "TEST-AMB-3",
            "difficulty": 1,
            "opers": [{"name": "甲"}, {"name": "甲"}, {"name": "甲"}],
        }
        roster_2 = {
            "operators": [
                {"id": "op_a1", "name": "甲", "own": True},
                {"id": "op_a2", "name": "甲", "own": True},
            ]
        }
        rep_3 = check_data(cop_3, roster_2)
        self.assertEqual(rep_3.status, CheckStatus.NOT_SATISFIED)
        self.assertTrue(any(i.code == "operator_conflict" for i in rep_3.issues))
        self.assertIn("至少缺 1 位", rep_3.summary_line)

        # With only 1 slot requiring ambiguous "甲" -> MUST be NEEDS_INFO asking for id disambiguation
        cop_1 = {
            "stage_name": "TEST-AMB-1",
            "difficulty": 1,
            "opers": [{"name": "甲"}],
        }
        rep_1 = check_data(cop_1, roster_2)
        self.assertEqual(rep_1.status, CheckStatus.NEEDS_INFO)
        self.assertTrue(any(i.code == "name_ambiguity" for i in rep_1.issues))

    def test_r003_unknown_own_does_not_mask_known_skill_or_elite_deficit(self) -> None:
        cop = {
            "stage_name": "TEST-R003",
            "difficulty": 1,
            "opers": [{"name": "丙", "skill": 2, "requirements": {"skill_level": 8}}],
        }
        roster = {
            "operators": [
                {"id": "op_g", "name": "丙", "own": None, "skills": {"2": 7}},
            ]
        }
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.NOT_SATISFIED)
        self.assertIn("还差 1 级", rep.summary_line)

    def test_req04_confirmed_solution_not_blocked_by_unknown_or_unsupported_alternative(self) -> None:
        # Group has 乙 (confirmed satisfied), 丁 (unknown), 甲 (unsupported module=1) -> G1 proves MATCHED
        cop = {
            "stage_name": "TEST-ALT-PASS",
            "difficulty": 1,
            "groups": [
                {
                    "name": "守门",
                    "opers": [
                        {"name": "甲", "requirements": {"module": 1}},
                        {"name": "丁"},
                        {"name": "乙"},
                    ],
                }
            ],
        }
        roster = {
            "operators": [
                {"id": "op_a", "name": "甲", "own": True},
                {"id": "op_b", "name": "乙", "own": True},
                {"id": "op_d", "name": "丁", "own": None},
            ]
        }
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.MATCHED)
        self.assertEqual(rep.assignments[0].assigned_operator_name, "乙")
        # Non-blocking unsupported module is STILL reported, never silently dropped
        self.assertTrue(
            any(i.field_path == "copilot: $.groups[0].opers[0].requirements.module" for i in rep.issues)
        )

    def test_req04_unrelated_unknown_does_not_mask_hard_shortage(self) -> None:
        cop = {
            "stage_name": "TEST-HARD-GAP",
            "difficulty": 1,
            "opers": [
                {"name": "丁"},  # unregistered -> unknown
                {"name": "丙", "skill": 2, "requirements": {"skill_level": 8}},  # hard fail
            ],
        }
        roster = {
            "operators": [
                {"id": "op_g", "name": "丙", "own": False},
            ]
        }
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.NOT_SATISFIED)
        self.assertTrue(any(i.code == "slot_unsatisfied" and i.slot_id == "oper_1" for i in rep.issues))

    def test_req05_no_invented_substitutes(self) -> None:
        # Copilot only permits 甲; player only owns 乙 -> must NOT invent 乙 as substitute
        cop = {
            "stage_name": "TEST-NOSUB",
            "difficulty": 1,
            "opers": [{"name": "甲"}],
        }
        roster = {
            "operators": [
                {"id": "op_a", "name": "甲", "own": False},
                {"id": "op_b", "name": "乙", "own": True, "elite": 2, "level": 90},
            ]
        }
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.NOT_SATISFIED)
        self.assertIsNone(rep.assignments[0].assigned_operator_name)

    def test_r008_unknown_elite_with_level_requirement_requires_elite_info(self) -> None:
        # Strictly follows frozen Plan v2 §2.3: req_level=50 with elite=None -> NEEDS_INFO (ask elite)
        cop = {
            "stage_name": "TEST-R008",
            "difficulty": 1,
            "opers": [{"name": "甲", "requirements": {"level": 50}}],
        }
        roster = {
            "operators": [
                {"id": "op_a", "name": "甲", "own": True, "elite": None, "level": 50},
            ]
        }
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.NEEDS_INFO)
        self.assertTrue(any("精英阶段" in mf for mf in rep.assignments[0].missing_fields))

    def test_r009_real_id_cannot_collide_with_unregistered_virtual_key(self) -> None:
        # Real operator id literally named "unregistered::B" for operator A must NOT collide with unregistered B
        cop = {
            "stage_name": "TEST-R009",
            "difficulty": 1,
            "opers": [{"name": "A"}, {"name": "B"}],
        }
        roster = {
            "operators": [
                {"id": "unregistered::B", "name": "A", "own": True},
            ]
        }
        rep = check_data(cop, roster)
        self.assertEqual(rep.status, CheckStatus.NEEDS_INFO)
        by_slot = {a.slot_id: a for a in rep.assignments}
        self.assertEqual(by_slot["oper_0"].status, "satisfied")
        self.assertEqual(by_slot["oper_0"].assigned_operator_id, "unregistered::B")
        self.assertEqual(by_slot["oper_1"].status, "needs_info")
        self.assertFalse(any(i.code == "operator_conflict" for i in rep.issues))

    def test_r010_duplicate_operator_different_thresholds_order_invariant_prefers_lower(self) -> None:
        cand_8 = {"name": "甲", "skill": 2, "requirements": {"skill_level": 8}}
        cand_9 = {"name": "甲", "skill": 2, "requirements": {"skill_level": 9}}
        roster = {
            "operators": [
                {"id": "op_a", "name": "甲", "own": True, "skills": {"2": None}},
            ]
        }
        rep_89 = check_data(
            {"stage_name": "TEST-R010", "difficulty": 1, "groups": [{"name": "G", "opers": [cand_8, cand_9]}]},
            roster,
        )
        rep_98 = check_data(
            {"stage_name": "TEST-R010", "difficulty": 1, "groups": [{"name": "G", "opers": [cand_9, cand_8]}]},
            roster,
        )
        self.assertEqual(rep_89.status, CheckStatus.NEEDS_INFO)
        self.assertEqual(rep_98.status, CheckStatus.NEEDS_INFO)
        self.assertEqual(rep_89.next_steps, rep_98.next_steps)
        self.assertIn("至少 8", rep_89.next_steps[0])
        self.assertIn("至少 8", rep_98.next_steps[0])


if __name__ == "__main__":
    unittest.main()
