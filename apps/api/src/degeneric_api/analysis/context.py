"""Read-only view over a completed ingestion result.

Modules never touch the raw result. They ask this context for the data they
need, which keeps every module small and keeps missing data in one place.
"""

from __future__ import annotations

from dataclasses import dataclass

from degeneric_schemas import (
    CaptureInfo,
    DomStats,
    IngestionResult,
    SiteStyles,
    StructureExtraction,
)


@dataclass(frozen=True)
class ViewData:
    """Everything captured for one viewport name."""

    name: str
    capture: CaptureInfo | None
    structure: StructureExtraction | None
    styles: SiteStyles | None
    dom: DomStats | None

    @property
    def viewport_width(self) -> float:
        if self.capture is not None:
            return float(self.capture.viewport.width)
        if self.dom is not None:
            return float(self.dom.viewport.width)
        return 0.0


def _pick(views: dict[str, ViewData], name: str) -> ViewData | None:
    if name in views:
        return views[name]
    for key, value in views.items():
        if key.lower() == name:
            return value
    return None


@dataclass(frozen=True)
class AnalysisContext:
    """The whole result plus convenience views for the common viewports."""

    result: IngestionResult
    views: dict[str, ViewData]

    @classmethod
    def from_result(cls, result: IngestionResult) -> AnalysisContext:
        names: list[str] = []
        for source in (result.captures, result.structure, result.styles, result.dom):
            for name in source:
                if name not in names:
                    names.append(name)
        views = {
            name: ViewData(
                name=name,
                capture=result.captures.get(name),
                structure=result.structure.get(name),
                styles=result.styles.get(name),
                dom=result.dom.get(name),
            )
            for name in names
        }
        return cls(result=result, views=views)

    @property
    def viewport_names(self) -> list[str]:
        return list(self.views)

    @property
    def desktop(self) -> ViewData | None:
        return _pick(self.views, "desktop")

    @property
    def mobile(self) -> ViewData | None:
        return _pick(self.views, "mobile")

    @property
    def primary(self) -> ViewData | None:
        """Desktop when it exists, otherwise the first captured viewport."""
        desktop = self.desktop
        if desktop is not None:
            return desktop
        return next(iter(self.views.values()), None)

    def with_styles(self) -> list[ViewData]:
        return [view for view in self.views.values() if view.styles is not None]

    def with_structure(self) -> list[ViewData]:
        return [view for view in self.views.values() if view.structure is not None]

    @property
    def website(self):
        return self.result.website
