"""Design intelligence layer (Phase 4).

The layer reads the Phase 3 findings and the captured evidence, classifies the
page context, and returns recommendations that cite the findings they answer.
It never changes a finding.

Entry points:

- :func:`classify_website` - deterministic context estimate;
- :func:`build_intelligence` - the full report, with an optional model provider.
"""

from degeneric_api.intelligence.context import classify_website
from degeneric_api.intelligence.knowledge import PRINCIPLES
from degeneric_api.intelligence.orchestrator import ENGINE_VERSION, build_intelligence
from degeneric_api.intelligence.providers import get_provider
from degeneric_api.intelligence.validator import validate_recommendations

__all__ = [
    "ENGINE_VERSION",
    "PRINCIPLES",
    "build_intelligence",
    "classify_website",
    "get_provider",
    "validate_recommendations",
]
