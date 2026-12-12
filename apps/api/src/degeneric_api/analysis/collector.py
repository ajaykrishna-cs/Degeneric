"""Finding collection and module result types.

A module writes findings through :class:`FindingCollector`. The collector
assigns the identifier and keeps the evidence shape consistent, so a module
only states what it measured.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from degeneric_schemas.design_analysis import (
    AnalysisFinding,
    AnalysisMethod,
    DimensionReport,
    FindingEvidence,
    ModuleStatus,
)
from degeneric_schemas.findings import Dimension

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


class FindingCollector:
    """Collect the findings of one module, numbered per dimension."""

    def __init__(self, dimension: Dimension) -> None:
        self.dimension = dimension
        self._items: list[AnalysisFinding] = []
        self.checked: list[str] = []
        self.unavailable: list[str] = []

    def add(
        self,
        *,
        title: str,
        description: str,
        severity: str,
        confidence: float,
        observed: dict[str, object] | None = None,
        elements: list[str] | None = None,
        viewports: list[str] | None = None,
        analysis_method: AnalysisMethod = "deterministic",
        limitations: str | None = None,
    ) -> AnalysisFinding:
        index = len(self._items) + 1
        finding = AnalysisFinding(
            id=f"{self.dimension}-{index:03d}",
            dimension=self.dimension,
            title=title,
            description=description,
            severity=severity,  # type: ignore[arg-type]
            confidence=confidence,
            analysis_method=analysis_method,
            evidence=FindingEvidence(
                observed=observed or {},
                elements=(elements or [])[:20],
                viewports=(viewports or [])[:6],
            ),
            limitations=limitations,
        )
        self._items.append(finding)
        return finding

    def check(self, *names: str) -> None:
        """Record what the module evaluated, for the report's coverage list."""
        for name in names:
            if name not in self.checked:
                self.checked.append(name)

    def missing(self, *names: str) -> None:
        """Record what the module could not evaluate, and why."""
        for name in names:
            if name not in self.unavailable:
                self.unavailable.append(name)

    @property
    def findings(self) -> list[AnalysisFinding]:
        return list(self._items)

    def result(self) -> DimensionReport:
        status: ModuleStatus = "complete"
        if self.unavailable and not self.checked:
            status = "unavailable"
        elif self.unavailable:
            status = "partial"
        return DimensionReport(
            dimension=self.dimension,
            status=status,
            findings=self._items,
            checked=self.checked,
            unavailable=self.unavailable,
        )


@dataclass
class ModuleOutcome:
    """What one analysis module produced, including its coverage."""

    dimension: Dimension
    findings: list[AnalysisFinding] = field(default_factory=list)
    checked: list[str] = field(default_factory=list)
    unavailable: list[str] = field(default_factory=list)

    def report(self) -> DimensionReport:
        status: ModuleStatus = "complete"
        if self.unavailable and not self.checked:
            status = "unavailable"
        elif self.unavailable:
            status = "partial"
        return DimensionReport(
            dimension=self.dimension,
            status=status,
            findings=self.findings,
            checked=self.checked,
            unavailable=self.unavailable,
        )
