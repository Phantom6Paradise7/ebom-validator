"""Run registered rules against a BOM."""

from __future__ import annotations

from typing import Iterable, Optional

from .model import BOM, Severity, ValidationReport
from .rules import REGISTRY, Config, list_rules


def validate(bom: BOM, config: Optional[Config] = None, only: Optional[Iterable[str]] = None) -> ValidationReport:
    """Validate ``bom`` and return a report.

    Rules whose required columns are absent from the export are skipped, so a
    file without a release-status column never produces release-state noise.
    """
    cfg = config or Config()
    wanted = {r.upper() for r in only} if only else None
    issues = []
    ran = []
    for r in list_rules():
        if r.id in cfg.disabled_rules or r.name in cfg.disabled_rules:
            continue
        if wanted is not None and r.id not in wanted and r.name.upper() not in wanted:
            continue
        if not all(bom.has_field(f) for f in r.requires):
            continue
        ran.append(r.id)
        issues.extend(r.fn(bom, cfg))
    issues.sort(key=lambda i: (-i.severity.rank, i.row or 0, i.rule_id))
    return ValidationReport(source=bom.source, total_lines=len(bom), issues=issues, rules_run=ran)


__all__ = ["validate", "Config", "REGISTRY", "Severity"]
