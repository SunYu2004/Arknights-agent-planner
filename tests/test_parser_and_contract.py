"""Tests for REQ-01, REQ-02, REQ-05, and R-001 parser/support-matrix contracts."""

from __future__ import annotations

import unittest

from arknights_planner.models import CheckStatus
from arknights_planner.parser import parse_roster
from arknights_planner.reporter import check_data


def _base_roster() -> dict:
    return {
        "schema_version": "0.1.0",
        "operators": [
            {
                "id": "op_a",
                "name": "甲",
                "own": True,
                "elite": 2,
                "level": 60,
                "skills": {"1": 7, "2": 8},
                "source": "base_manual",
            },
            {
                "id": "op_b",
                "name": "乙",
                "own": True,
                "elite": 1,
                "level": 60,
                "skills": {"1": 7},
                "source": "base_manual",
            },
        ],
    }


def _base_copilot(**overrides) -> dict:
    doc = {
        "stage_name": "TEST-1-1",
        "difficulty": 1,
        "opers": [{"name": "甲", "skill": 1}],
        "groups": [{"name": "守门", "opers": [{"name": "乙", "skill": 1}]}],
    }
    doc.update(overrides)
    return doc


class TestParserAndContract(unittest.TestCase):
    def test_req01_valid_normal_mode_int_and_str(self) -> None:
        for diff in (1, "normal", "NORMAL", " Normal "):
            rep = check_data(_base_copilot(difficulty=diff), _base_roster())
            self.assertEqual(rep.status, CheckStatus.MATCHED, f"difficulty={diff!r}")
            self.assertEqual(rep.stage, "TEST-1-1")

    def test_req01_missing_stage_and_empty_group_report_field_paths(self) -> None:
        cop = _base_copilot(stage_name="   ", groups=[{"name": "空组", "opers": []}])
        rep = check_data(cop, _base_roster())
        self.assertEqual(rep.status, CheckStatus.INVALID_INPUT)
        paths = {i.field_path for i in rep.issues}
        self.assertIn("copilot: $.stage_name", paths)
        self.assertIn("copilot: $.groups[0].opers", paths)

    def test_req01_both_opers_and_groups_empty_is_invalid(self) -> None:
        cop = _base_copilot(opers=[], groups=[])
        rep = check_data(cop, _base_roster())
        self.assertEqual(rep.status, CheckStatus.INVALID_INPUT)
        self.assertTrue(any(i.code == "empty_squad_requirements" for i in rep.issues))

    def test_r001_difficulty_mutually_exclusive_null_vs_bool_vs_unsupported(self) -> None:
        # Omitted, null, 0, 2, 3, "challenge" -> strictly UNSUPPORTED (no overlap with invalid_input)
        for diff in (None, 0, 2, 3, "challenge", "hard"):
            cop = _base_copilot(difficulty=diff)
            rep = check_data(cop, _base_roster())
            self.assertEqual(rep.status, CheckStatus.UNSUPPORTED, f"difficulty={diff!r}")
            self.assertTrue(any(i.field_path == "copilot: $.difficulty" for i in rep.issues))

        cop_omitted = _base_copilot()
        del cop_omitted["difficulty"]
        rep_omitted = check_data(cop_omitted, _base_roster())
        self.assertEqual(rep_omitted.status, CheckStatus.UNSUPPORTED)
        self.assertTrue(any(i.field_path == "copilot: $.difficulty" for i in rep_omitted.issues))

        # Bool / list / dict -> strictly INVALID_INPUT (Python bool must NOT pass as int 1!)
        for bad_diff in (True, False, [1], {"mode": 1}, 1.5):
            rep_bad = check_data(_base_copilot(difficulty=bad_diff), _base_roster())
            self.assertEqual(rep_bad.status, CheckStatus.INVALID_INPUT, f"difficulty={bad_diff!r}")
            self.assertTrue(any(i.field_path == "copilot: $.difficulty" for i in rep_bad.issues))

    def test_req01_invalid_takes_precedence_over_unsupported_difficulty(self) -> None:
        cop = _base_copilot(stage_name="", difficulty=2)
        rep = check_data(cop, _base_roster())
        self.assertEqual(rep.status, CheckStatus.INVALID_INPUT)

    def test_r001_strict_sentinels_module_and_unknown_requirement_keys(self) -> None:
        # module: ANY non-null value (including 0, "", False, [], {}) MUST be UNSUPPORTED
        for mod_val in (0, "", False, [], {}, 1, "X-3"):
            cop = {
                "stage_name": "TEST-MOD",
                "difficulty": 1,
                "opers": [{"name": "甲", "skill": 1, "requirements": {"module": mod_val}}],
            }
            rep = check_data(cop, _base_roster())
            self.assertEqual(rep.status, CheckStatus.UNSUPPORTED, f"module={mod_val!r}")
            self.assertTrue(
                any(i.field_path == "copilot: $.opers[0].requirements.module" for i in rep.issues)
            )

        # module: None is allowed (no requirement)
        cop_none = {
            "stage_name": "TEST-MOD",
            "difficulty": 1,
            "opers": [{"name": "甲", "skill": 1, "requirements": {"module": None}}],
        }
        self.assertEqual(check_data(cop_none, _base_roster()).status, CheckStatus.MATCHED)

        # unknown requirement key: ANY non-null value (including False, 0, "", []) -> UNSUPPORTED
        # Per R-006 Plan A, ALL unknown requirement keys emit deterministic key#<sha256[:8]> paths
        import hashlib as _hashlib

        trust_hash = _hashlib.sha256(b"trust").hexdigest()[:8]
        for unk_val in (False, 0, "", [], {}, True, "custom"):
            cop = {
                "stage_name": "TEST-UNK",
                "difficulty": 1,
                "opers": [{"name": "甲", "skill": 1, "requirements": {"trust": unk_val}}],
            }
            rep = check_data(cop, _base_roster())
            self.assertEqual(rep.status, CheckStatus.UNSUPPORTED, f"trust={unk_val!r}")
            self.assertTrue(
                any(
                    i.field_path == f"copilot: $.opers[0].requirements[key#{trust_hash}]"
                    for i in rep.issues
                )
            )

    def test_req05_potential_and_support_flags_and_missing_skill_with_threshold(self) -> None:
        # potential 0 or 1 -> allowed; >= 2 -> UNSUPPORTED
        for pot in (0, 1):
            cop = {
                "stage_name": "TEST-POT",
                "difficulty": 1,
                "opers": [{"name": "甲", "skill": 1, "requirements": {"potential": pot}}],
            }
            self.assertEqual(check_data(cop, _base_roster()).status, CheckStatus.MATCHED)

        cop_pot2 = {
            "stage_name": "TEST-POT",
            "difficulty": 1,
            "opers": [{"name": "甲", "skill": 1, "requirements": {"potential": 2}}],
        }
        rep_pot2 = check_data(cop_pot2, _base_roster())
        self.assertEqual(rep_pot2.status, CheckStatus.UNSUPPORTED)
        self.assertTrue(
            any(i.field_path == "copilot: $.opers[0].requirements.potential" for i in rep_pot2.issues)
        )

        # skill omitted with skill_level threshold -> UNSUPPORTED (never guess skill 1)
        cop_noskill = {
            "stage_name": "TEST-SKILL",
            "difficulty": 1,
            "opers": [{"name": "甲", "requirements": {"skill_level": 7}}],
        }
        rep_noskill = check_data(cop_noskill, _base_roster())
        self.assertEqual(rep_noskill.status, CheckStatus.UNSUPPORTED)
        self.assertTrue(any(i.field_path == "copilot: $.opers[0].skill" for i in rep_noskill.issues))

        # skill omitted WITHOUT skill_level threshold -> MATCHED & noted in unchecked
        cop_noskill_ok = {
            "stage_name": "TEST-SKILL",
            "difficulty": 1,
            "opers": [{"name": "甲"}],
        }
        rep_ok = check_data(cop_noskill_ok, _base_roster())
        self.assertEqual(rep_ok.status, CheckStatus.MATCHED)
        self.assertTrue(any("未指定技能序号" in u for u in rep_ok.unchecked))

        # support unit flag -> UNSUPPORTED
        cop_sup = {
            "stage_name": "TEST-SUP",
            "difficulty": 1,
            "opers": [{"name": "甲", "is_support": True}],
        }
        rep_sup = check_data(cop_sup, _base_roster())
        self.assertEqual(rep_sup.status, CheckStatus.UNSUPPORTED)
        self.assertTrue(any(i.field_path == "copilot: $.opers[0].is_support" for i in rep_sup.issues))

    def test_req02_duplicate_roster_id_and_override_partial_merge_with_provenance(self) -> None:
        # Duplicate id in base operators -> INVALID_INPUT
        dup_roster = {
            "operators": [
                {"id": "op_a", "name": "甲", "own": True},
                {"id": "op_a", "name": "甲", "own": False},
            ]
        }
        rep_dup = check_data(_base_copilot(), dup_roster)
        self.assertEqual(rep_dup.status, CheckStatus.INVALID_INPUT)
        self.assertTrue(any(i.code == "duplicate_roster_id" for i in rep_dup.issues))

        # Overrides only replace specified fields and skill subkeys while recording conflict provenance
        roster_with_override = {
            "operators": [
                {
                    "id": "op_g",
                    "name": "丙",
                    "own": True,
                    "elite": 2,
                    "level": 40,
                    "skills": {"1": 7, "2": 7},
                    "source": "base_sheet",
                }
            ],
            "overrides": [
                {
                    "id": "op_g",
                    "skills": {"2": 8},
                    "source": "manual_patch",
                }
            ],
        }
        parsed = parse_roster(roster_with_override)
        self.assertEqual(parsed.invalid_issues, ())
        op_g = parsed.by_id["op_g"]
        self.assertEqual(op_g.elite, 2)
        self.assertEqual(op_g.level, 40)
        self.assertEqual(op_g.skills["1"], 7)  # untouched
        self.assertEqual(op_g.skills["2"], 8)  # overridden
        self.assertEqual(len(op_g.conflicts), 1)
        c = op_g.conflicts[0]
        self.assertEqual(c.field, "skills.2")
        self.assertEqual((c.old_value, c.old_source), (7, "base_sheet"))
        self.assertEqual((c.new_value, c.new_source), (8, "manual_patch"))
        self.assertTrue(any(i.code == "override_conflict_preserved" for i in parsed.warning_issues))

    def test_bool_rejected_in_integer_fields(self) -> None:
        cop = {
            "stage_name": "TEST-BOOL",
            "difficulty": 1,
            "opers": [{"name": "甲", "skill": True, "requirements": {"elite": True, "level": False}}],
        }
        rep = check_data(cop, _base_roster())
        self.assertEqual(rep.status, CheckStatus.INVALID_INPUT)
        paths = {i.field_path for i in rep.issues}
        self.assertIn("copilot: $.opers[0].skill", paths)
        self.assertIn("copilot: $.opers[0].requirements.elite", paths)
        self.assertIn("copilot: $.opers[0].requirements.level", paths)

    def test_r007_explicit_null_opers_or_groups_is_invalid_input(self) -> None:
        # Valid opers + explicit groups: null -> INVALID_INPUT ($.groups)
        cop1 = {
            "stage_name": "TEST-NULL-GRP",
            "difficulty": 1,
            "opers": [{"name": "甲", "skill": 1}],
            "groups": None,
        }
        rep1 = check_data(cop1, _base_roster())
        self.assertEqual(rep1.status, CheckStatus.INVALID_INPUT)
        self.assertTrue(any(i.field_path == "copilot: $.groups" for i in rep1.issues))

        # Valid groups + explicit opers: null -> INVALID_INPUT ($.opers)
        cop2 = {
            "stage_name": "TEST-NULL-OP",
            "difficulty": 1,
            "opers": None,
            "groups": [{"name": "守门", "opers": [{"name": "乙", "skill": 1}]}],
        }
        rep2 = check_data(cop2, _base_roster())
        self.assertEqual(rep2.status, CheckStatus.INVALID_INPUT)
        self.assertTrue(any(i.field_path == "copilot: $.opers" for i in rep2.issues))

        # Omitted groups (not present) with valid opers -> MATCHED
        cop3 = {
            "stage_name": "TEST-OMIT-GRP",
            "difficulty": 1,
            "opers": [{"name": "甲", "skill": 1}],
        }
        self.assertEqual(check_data(cop3, _base_roster()).status, CheckStatus.MATCHED)

    def test_r011_nonstandard_json_nan_infinity_rejected_in_memory_and_files(self) -> None:
        # In-memory check_data with NaN / Infinity in actions
        for bad_num in (float("nan"), float("inf"), float("-inf")):
            cop = {
                "stage_name": "TEST-NAN",
                "difficulty": 1,
                "opers": [{"name": "甲"}],
                "actions": [bad_num],
            }
            rep = check_data(cop, _base_roster())
            self.assertEqual(rep.status, CheckStatus.INVALID_INPUT)
            self.assertTrue(any(i.code == "invalid_json_number" for i in rep.issues))

    def test_r006_source_and_arbitrary_unsupported_values_sanitized_in_report(self) -> None:
        roster = {
            "operators": [
                {
                    "id": "op_a",
                    "name": "甲",
                    "own": True,
                    "elite": 2,
                    "level": 1,
                    "source": "C:/Users/UID998877/private.json",
                }
            ],
            "overrides": [
                {
                    "id": "op_a",
                    "level": 2,
                    "source": "D:/secret_account_888/patch.json",
                }
            ],
        }
        cop = {
            "stage_name": "TEST-PRIV-SRC",
            "difficulty": 1,
            "opers": [
                {
                    "name": "甲",
                    "requirements": {
                        "module": "C:/Users/UID998877/mod_secret",
                        "custom_secret": "token_xyz_998877",
                    },
                }
            ],
        }
        # Verify raw sources are preserved in memory
        parsed = parse_roster(roster)
        self.assertEqual(parsed.by_id["op_a"].conflicts[0].old_source, "C:/Users/UID998877/private.json")
        self.assertEqual(parsed.by_id["op_a"].conflicts[0].new_source, "D:/secret_account_888/patch.json")

        # Verify zero raw path/UID/token leaks into report issues or formatted summary
        from arknights_planner.reporter import format_text_summary, report_to_dict
        import json as _json

        rep = check_data(cop, roster)
        dumped = _json.dumps(report_to_dict(rep), ensure_ascii=False) + "\n" + format_text_summary(rep)
        for forbidden in (
            "C:/Users/UID998877",
            "UID998877",
            "private.json",
            "secret_account_888",
            "patch.json",
            "mod_secret",
            "token_xyz_998877",
        ):
            self.assertNotIn(forbidden, dumped)
        self.assertTrue(any(i.code == "override_conflict_preserved" for i in rep.issues))

    def test_r006_dynamic_keys_and_overwritten_name_sanitized_in_json_and_text(self) -> None:
        import json as _json
        from arknights_planner.reporter import format_text_summary, report_to_dict

        secret = "C:/Users/UID123456/private.json"
        forbidden_tokens = ("C:/Users", "UID123456", "private.json", secret)

        # Case 1: dynamic unknown requirement key is a sensitive path/UID
        cop1 = {
            "stage_name": "T",
            "difficulty": 1,
            "opers": [{"name": "A", "requirements": {secret: False}}],
        }
        ros1 = {"operators": [{"id": "a", "name": "A", "own": True}]}
        rep1 = check_data(cop1, ros1)
        self.assertEqual(rep1.status, CheckStatus.UNSUPPORTED)
        out1 = _json.dumps(report_to_dict(rep1), ensure_ascii=False) + "\n" + format_text_summary(rep1)
        for tok in forbidden_tokens:
            self.assertNotIn(tok, out1)

        # Case 2: dynamic invalid skill key is a sensitive path/UID
        cop2 = {"stage_name": "T", "difficulty": 1, "opers": [{"name": "A"}]}
        ros2 = {"operators": [{"id": "a", "name": "A", "own": True, "skills": {secret: 8}}]}
        rep2 = check_data(cop2, ros2)
        self.assertEqual(rep2.status, CheckStatus.INVALID_INPUT)
        out2 = _json.dumps(report_to_dict(rep2), ensure_ascii=False) + "\n" + format_text_summary(rep2)
        for tok in forbidden_tokens:
            self.assertNotIn(tok, out2)

        # Case 3: base name is sensitive path/UID and overwritten to "A"
        ros3 = {
            "operators": [{"id": "a", "name": secret, "own": True}],
            "overrides": [{"id": "a", "name": "A"}],
        }
        parsed3 = parse_roster(ros3)
        self.assertEqual(parsed3.by_id["a"].conflicts[0].old_value, secret)  # preserved in memory
        rep3 = check_data(cop2, ros3)
        self.assertEqual(rep3.status, CheckStatus.MATCHED)
        out3 = _json.dumps(report_to_dict(rep3), ensure_ascii=False) + "\n" + format_text_summary(rep3)
        for tok in forbidden_tokens:
            self.assertNotIn(tok, out3)
        self.assertTrue(any(i.code == "override_conflict_preserved" for i in rep3.issues))

    def test_r012_explicit_null_roster_skills_and_overrides_rejected(self) -> None:
        cop = {"stage_name": "T", "difficulty": 1, "opers": [{"name": "A"}]}

        # Base entry skills: null -> INVALID_INPUT at roster: $.operators[0].skills
        ros_base_null = {"operators": [{"id": "a", "name": "A", "own": True, "skills": None}]}
        rep1 = check_data(cop, ros_base_null)
        self.assertEqual(rep1.status, CheckStatus.INVALID_INPUT)
        self.assertTrue(any(i.field_path == "roster: $.operators[0].skills" for i in rep1.issues))

        # Override entry skills: null -> INVALID_INPUT at roster: $.overrides[0].skills
        ros_ov_null = {
            "operators": [{"id": "a", "name": "A", "own": True}],
            "overrides": [{"id": "a", "skills": None}],
        }
        rep2 = check_data(cop, ros_ov_null)
        self.assertEqual(rep2.status, CheckStatus.INVALID_INPUT)
        self.assertTrue(any(i.field_path == "roster: $.overrides[0].skills" for i in rep2.issues))

        # Omitted skills and {"2": null} remain valid
        ros_omit = {"operators": [{"id": "a", "name": "A", "own": True}]}
        ros_sub_null = {"operators": [{"id": "a", "name": "A", "own": True, "skills": {"2": None}}]}
        self.assertEqual(check_data(cop, ros_omit).status, CheckStatus.MATCHED)
        self.assertEqual(check_data(cop, ros_sub_null).status, CheckStatus.MATCHED)

    def test_r013_lone_surrogate_in_memory_returns_invalid_input_without_crash(self) -> None:
        cop = {"stage_name": "T", "difficulty": 1, "opers": [{"name": "A"}]}
        ros = {
            "operators": [{"id": "a", "name": "A", "own": True, "source": "\ud800"}],
            "overrides": [{"id": "a", "own": False}],
        }
        rep = check_data(cop, ros)
        self.assertEqual(rep.status, CheckStatus.INVALID_INPUT)
        self.assertTrue(any(i.code == "invalid_unicode_surrogate" for i in rep.issues))
        self.assertTrue(any(i.field_path == "roster: $.operators[0].source" for i in rep.issues))

    def test_r006_numeric_account_keys_and_path_in_stage_or_operator_id_sanitized(self) -> None:
        import json as _json
        from arknights_planner.reporter import format_text_summary, report_to_dict

        secret_path = "C:/Users/UID123456/private.json"
        base_ros = {"operators": [{"id": "a", "name": "A", "own": True}]}

        # 1) Pure numeric account key in requirements
        cop_num = {
            "stage_name": "T",
            "difficulty": 1,
            "opers": [{"name": "A", "requirements": {"123456789": False}}],
        }
        rep_num = check_data(cop_num, base_ros)
        self.assertEqual(rep_num.status, CheckStatus.UNSUPPORTED)
        out_num = _json.dumps(report_to_dict(rep_num), ensure_ascii=False) + "\n" + format_text_summary(rep_num)
        self.assertNotIn("123456789", out_num)
        self.assertIn("key#", out_num)

        # 2) Short key containing account ID in requirements
        cop_acct = {
            "stage_name": "T",
            "difficulty": 1,
            "opers": [{"name": "A", "requirements": {"player_123456789": False}}],
        }
        rep_acct = check_data(cop_acct, base_ros)
        self.assertEqual(rep_acct.status, CheckStatus.UNSUPPORTED)
        out_acct = _json.dumps(report_to_dict(rep_acct), ensure_ascii=False) + "\n" + format_text_summary(rep_acct)
        self.assertNotIn("player_123456789", out_acct)
        self.assertNotIn("123456789", out_acct)
        self.assertIn("key#", out_acct)

        # 3) Absolute path in roster operator id -> internal matching works, outward assigned_operator_id redacted
        cop_basic = {"stage_name": "T", "difficulty": 1, "opers": [{"name": "A"}]}
        ros_path_id = {
            "operators": [{"id": secret_path, "name": "A", "own": True}],
            "overrides": [{"id": secret_path, "elite": 2, "level": 1}],
        }
        parsed = parse_roster(ros_path_id)
        self.assertIn(secret_path, parsed.by_id)  # internal identity preserved verbatim
        self.assertEqual(parsed.by_id[secret_path].elite, 2)
        rep_id = check_data(cop_basic, ros_path_id)
        self.assertEqual(rep_id.status, CheckStatus.MATCHED)
        self.assertTrue((rep_id.assignments[0].assigned_operator_id or "").startswith("id#"))
        out_id = _json.dumps(report_to_dict(rep_id), ensure_ascii=False) + "\n" + format_text_summary(rep_id)
        for tok in ("C:/Users", "UID123456", "private.json", secret_path):
            self.assertNotIn(tok, out_id)

        # 4) Absolute path in stage_name -> both JSON stage and Chinese summary redacted
        cop_path_stage = {"stage_name": secret_path, "difficulty": 1, "opers": [{"name": "A"}]}
        rep_stage = check_data(cop_path_stage, base_ros)
        self.assertEqual(rep_stage.status, CheckStatus.MATCHED)
        self.assertTrue((rep_stage.stage or "").startswith("stage#"))
        out_stage = _json.dumps(report_to_dict(rep_stage), ensure_ascii=False) + "\n" + format_text_summary(rep_stage)
        for tok in ("C:/Users", "UID123456", "private.json", secret_path):
            self.assertNotIn(tok, out_stage)

        # 5) Ordinary stage and operator id remain readable
        rep_norm = check_data(
            {"stage_name": "TEST-1-1", "difficulty": 1, "opers": [{"name": "甲"}]},
            {"operators": [{"id": "op_alpha", "name": "甲", "own": True}]},
        )
        self.assertEqual(rep_norm.stage, "TEST-1-1")
        self.assertEqual(rep_norm.assignments[0].assigned_operator_id, "op_alpha")

    def test_r014_deeply_nested_in_memory_json_returns_invalid_input_without_recursion_error(self) -> None:
        deep: list = [0]
        for _ in range(1500):
            deep = [deep]
        cop = {"stage_name": "T", "difficulty": 1, "opers": [{"name": "A"}], "doc": deep}
        ros = {"operators": [{"id": "a", "name": "A", "own": True}]}
        rep = check_data(cop, ros)
        self.assertEqual(rep.status, CheckStatus.INVALID_INPUT)
        self.assertTrue(any(i.code == "invalid_json_depth" for i in rep.issues))


if __name__ == "__main__":
    unittest.main()
