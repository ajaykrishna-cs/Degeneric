"""Design analysis engine (Phase 3).

Each module reads the captured evidence for one evaluation dimension and
returns findings with their measurements. ``orchestrator.analyse`` runs them
all and returns one ``DesignAnalysis``.

Nothing here calls a model, scores a design or suggests a change.
"""

from degeneric_api.analysis.orchestrator import ENGINE_VERSION, MODULES, analyse

__all__ = ["ENGINE_VERSION", "MODULES", "analyse"]
