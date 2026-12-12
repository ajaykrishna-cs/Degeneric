"""Degeneric shared data contracts.

These models are the single source of truth for data that crosses a boundary:
API request/response bodies, pipeline stage outputs and stored reports.

Every model forbids unknown fields. Adding a field is a deliberate contract
change, reviewed together with the consumers.
"""

from degeneric_schemas.analysis import AnalysisRequest, Viewport
from degeneric_schemas.base import DegenericModel
from degeneric_schemas.design_analysis import (
    DIMENSIONS,
    AnalysisFinding,
    AnalysisMethod,
    AnalysisSummary,
    DataQuality,
    DesignAnalysis,
    DimensionReport,
    FindingEvidence,
    ModuleStatus,
    Severity,
)
from degeneric_schemas.evidence import Evidence
from degeneric_schemas.findings import (
    DesignFinding,
    Dimension,
    Effort,
    FindingKind,
    Priority,
    Recommendation,
)
from degeneric_schemas.ingestion import (
    AssetExtraction,
    BackgroundImage,
    BoxEdges,
    CaptureInfo,
    ColorExtraction,
    ColorUsage,
    DocumentSize,
    DomStats,
    ElementBox,
    FontFamilyUsage,
    HeadingType,
    ImageAsset,
    IngestionErrorInfo,
    IngestionRequest,
    IngestionResult,
    IngestionStatus,
    IngestionStatusResponse,
    LayoutExtraction,
    LayoutSample,
    PageElement,
    PageExtraction,
    PageMetadata,
    RenderingInfo,
    RepeatedGroup,
    SiteStyles,
    SpacingValue,
    StructureExtraction,
    TypographyExtraction,
    TypographyStyle,
)
from degeneric_schemas.report import AnalysisReport, EngineInfo, InputRef
from degeneric_schemas.website import SiteContext, WebsiteMetadata

__all__ = [
    "DIMENSIONS",
    "AnalysisFinding",
    "AnalysisMethod",
    "AnalysisReport",
    "AnalysisRequest",
    "AnalysisSummary",
    "AssetExtraction",
    "BackgroundImage",
    "BoxEdges",
    "CaptureInfo",
    "ColorExtraction",
    "ColorUsage",
    "DegenericModel",
    "DocumentSize",
    "DomStats",
    "ElementBox",
    "FontFamilyUsage",
    "HeadingType",
    "ImageAsset",
    "IngestionErrorInfo",
    "IngestionRequest",
    "IngestionResult",
    "IngestionStatus",
    "IngestionStatusResponse",
    "LayoutExtraction",
    "LayoutSample",
    "PageElement",
    "PageExtraction",
    "PageMetadata",
    "RenderingInfo",
    "RepeatedGroup",
    "SiteStyles",
    "SpacingValue",
    "StructureExtraction",
    "TypographyExtraction",
    "TypographyStyle",
    "DataQuality",
    "DesignAnalysis",
    "DesignFinding",
    "Dimension",
    "DimensionReport",
    "Effort",
    "EngineInfo",
    "Evidence",
    "FindingEvidence",
    "FindingKind",
    "InputRef",
    "ModuleStatus",
    "Priority",
    "Recommendation",
    "Severity",
    "SiteContext",
    "Viewport",
    "WebsiteMetadata",
]

__version__ = "0.1.0"
