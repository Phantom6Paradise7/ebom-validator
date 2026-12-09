"""Core data model: a BOM is a flat list of BOM lines with parent links."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class Severity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"

    @property
    def rank(self) -> int:
        return {"INFO": 0, "WARNING": 1, "ERROR": 2}[self.value]


@dataclass
class BOMLine:
    """One line of an engineering BOM.

    Only ``item_id`` is required. Every other field is optional so that
    exports from different PLM systems (Teamcenter, Windchill, SAP, Agile,
    spreadsheets) can be validated with whatever columns they provide.
    """

    item_id: str
    revision: Optional[str] = None
    name: Optional[str] = None
    parent_id: Optional[str] = None
    find_number: Optional[str] = None
    quantity: Optional[str] = None  # kept raw; rules decide what is valid
    uom: Optional[str] = None
    release_status: Optional[str] = None
    has_design: Optional[bool] = None
    level: Optional[int] = None
    row: Optional[int] = None  # 1-based source row, for error messages
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        rev = f"/{self.revision}" if self.revision else ""
        return f"{self.item_id}{rev}"


@dataclass
class Issue:
    rule_id: str
    rule_name: str
    severity: Severity
    item_id: str
    message: str
    recommendation: str = ""
    row: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d


@dataclass
class BOM:
    lines: List[BOMLine]
    source: Optional[str] = None
    # Which optional fields were actually present in the source, so rules
    # can skip checks for data the export never contained.
    present_fields: frozenset = frozenset()

    def has_field(self, name: str) -> bool:
        return name in self.present_fields

    def __len__(self) -> int:
        return len(self.lines)

    def __iter__(self):
        return iter(self.lines)


@dataclass
class ValidationReport:
    source: Optional[str]
    total_lines: int
    issues: List[Issue]
    rules_run: List[str]

    @property
    def errors(self) -> int:
        return sum(1 for i in self.issues if i.severity is Severity.ERROR)

    @property
    def warnings(self) -> int:
        return sum(1 for i in self.issues if i.severity is Severity.WARNING)

    @property
    def infos(self) -> int:
        return sum(1 for i in self.issues if i.severity is Severity.INFO)

    def failed(self, fail_on: Severity = Severity.ERROR) -> bool:
        return any(i.severity.rank >= fail_on.rank for i in self.issues)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "total_lines": self.total_lines,
            "summary": {
                "errors": self.errors,
                "warnings": self.warnings,
                "info": self.infos,
            },
            "rules_run": self.rules_run,
            "issues": [i.to_dict() for i in self.issues],
        }
