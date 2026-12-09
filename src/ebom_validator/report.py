"""Render a ValidationReport as text, JSON, Markdown or SARIF."""

from __future__ import annotations

import json

from . import __version__
from .model import Severity, ValidationReport
from .rules import REGISTRY

_ICON = {Severity.ERROR: "✖", Severity.WARNING: "⚠", Severity.INFO: "ℹ"}


def to_text(report: ValidationReport, min_severity: Severity = Severity.INFO) -> str:
    out = []
    shown = [i for i in report.issues if i.severity.rank >= min_severity.rank]
    for i in shown:
        where = f"row {i.row}" if i.row else "-"
        out.append(f"{_ICON[i.severity]} {i.severity.value:<7} {i.rule_id} {i.rule_name:<26} {where:<8} {i.message}")
        if i.recommendation:
            out.append(f"{'':>45}→ {i.recommendation}")
    out.append("")
    out.append(
        f"{report.source or 'BOM'}: {report.total_lines} lines checked, "
        f"{report.errors} error(s), {report.warnings} warning(s), {report.infos} info"
    )
    return "\n".join(out)


def to_json(report: ValidationReport) -> str:
    return json.dumps(report.to_dict(), indent=2)


def to_markdown(report: ValidationReport, min_severity: Severity = Severity.INFO) -> str:
    lines = [
        f"## EBOM validation: {report.source or 'BOM'}",
        "",
        f"**{report.total_lines}** lines · **{report.errors}** errors · "
        f"**{report.warnings}** warnings · **{report.infos}** info",
        "",
    ]
    shown = [i for i in report.issues if i.severity.rank >= min_severity.rank]
    if not shown:
        lines.append("No issues found. ✅")
        return "\n".join(lines)
    lines += ["| Severity | Rule | Row | Item | Issue | Fix |", "|---|---|---|---|---|---|"]
    for i in shown:
        esc = lambda s: (s or "").replace("|", "\\|")  # noqa: E731
        lines.append(f"| {i.severity.value} | {i.rule_id} {i.rule_name} | {i.row or ''} | {esc(i.item_id)} "
                     f"| {esc(i.message)} | {esc(i.recommendation)} |")
    return "\n".join(lines)


def to_sarif(report: ValidationReport) -> str:
    """SARIF 2.1.0, so results show up in GitHub code scanning."""
    level = {Severity.ERROR: "error", Severity.WARNING: "warning", Severity.INFO: "note"}
    rules = [
        {"id": r.id, "name": r.name, "shortDescription": {"text": r.summary},
         "defaultConfiguration": {"level": level[r.severity]}}
        for r in (REGISTRY[k] for k in sorted(REGISTRY))
    ]
    results = []
    for i in report.issues:
        res = {"ruleId": i.rule_id, "level": level[i.severity], "message": {"text": i.message}}
        if report.source:
            loc = {"artifactLocation": {"uri": report.source}}
            if i.row:
                loc["region"] = {"startLine": i.row}
            res["locations"] = [{"physicalLocation": loc}]
        results.append(res)
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "ebom-validator", "version": __version__,
                                      "informationUri": "https://github.com/VenuGarlapati26/ebom-validator",
                                      "rules": rules}},
                  "results": results}],
    }
    return json.dumps(sarif, indent=2)


RENDERERS = {"text": to_text, "json": to_json, "markdown": to_markdown, "sarif": to_sarif}
