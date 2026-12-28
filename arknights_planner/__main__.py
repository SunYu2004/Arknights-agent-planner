"""Command-line entry point: python -m arknights_planner check <copilot> <roster>."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional, Sequence

from .reporter import check_files, format_text_summary, report_to_dict


def _is_same_target(out_path: Path, input_path: Path) -> bool:
    """Detect whether out_path points to the same file or alias as input_path (R-004)."""
    try:
        if out_path.exists() and input_path.exists() and os.path.samefile(out_path, input_path):
            return True
    except OSError:
        pass
    try:
        out_res = os.path.normcase(str(out_path.resolve()))
        in_res = os.path.normcase(str(input_path.resolve()))
        if out_res == in_res:
            return True
    except OSError:
        pass
    return False


def _safe_print(text: str, stream=None) -> None:
    target = stream if stream is not None else sys.stdout
    try:
        print(text, file=target)
    except UnicodeEncodeError:
        enc = getattr(target, "encoding", None) or "utf-8"
        encoded = text.encode(enc, errors="replace").decode(enc, errors="replace")
        print(encoded, file=target)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m arknights_planner",
        description="离线只读普通关 MAA 作业阵容核对工具（v0.1.0）",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check_cmd = sub.add_parser("check", help="核对作业 JSON 与个人阵容 JSON")
    check_cmd.add_argument("copilot", help="本地普通关 MAA 作业 JSON 路径（只读）")
    check_cmd.add_argument("roster", help="本地手填个人阵容 JSON 路径（只读）")
    check_cmd.add_argument(
        "--json-out",
        dest="json_out",
        default=None,
        help="可选：输出脱敏机器可读 JSON 报告的路径（禁止与输入同文件）",
    )
    check_cmd.add_argument(
        "--json-stdout",
        action="store_true",
        help="可选：将机器可读 JSON 报告直接打印到标准输出（不打印文本摘要）",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "check":
        copilot_path = Path(args.copilot)
        roster_path = Path(args.roster)

        if args.json_out is not None:
            out_path = Path(args.json_out)
            if _is_same_target(out_path, copilot_path) or _is_same_target(out_path, roster_path):
                _safe_print(
                    "错误：--json-out 指向了输入文件或其路径别名，已拒绝写入以保护原文件只读。",
                    stream=sys.stderr,
                )
                return 2

        report = check_files(copilot_path, roster_path)
        payload = report_to_dict(report)

        if args.json_out is not None:
            out_path = Path(args.json_out)
            try:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(
                    json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            except OSError:
                _safe_print(
                    "错误：无法写入 --json-out 目标报告文件（权限不足或路径不可写）。",
                    stream=sys.stderr,
                )
                return 2

        if args.json_stdout:
            _safe_print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            _safe_print(format_text_summary(report))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
