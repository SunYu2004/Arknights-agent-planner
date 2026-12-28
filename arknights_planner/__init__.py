"""Arknights offline copilot roster checker (v0.1.0)."""

from .models import CheckReport, CheckStatus, EdgeState
from .reporter import check_files, format_text_summary, report_to_dict

__version__ = "0.1.0"
SCHEMA_VERSION = "0.1.0"

__all__ = [
    "__version__",
    "SCHEMA_VERSION",
    "CheckReport",
    "CheckStatus",
    "EdgeState",
    "check_files",
    "format_text_summary",
    "report_to_dict",
]
