"""Safe, static inspection of small website ZIP projects.

Archive members are inspected in memory; no uploaded path is ever extracted or
executed. Central-directory metadata and actual read sizes are both bounded.
"""

from __future__ import annotations

import json
import re
import zipfile
from collections import Counter
from datetime import UTC, datetime
from html.parser import HTMLParser
from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

from degeneric_schemas import (
    AssetExtraction,
    ColorExtraction,
    ColorUsage,
    DocumentSize,
    DomStats,
    FontFamilyUsage,
    IngestionResult,
    LayoutExtraction,
    PageElement,
    PageMetadata,
    RenderingInfo,
    SiteStyles,
    StructureExtraction,
    TypographyExtraction,
)

MAX_ARCHIVE_BYTES = 20 * 1024 * 1024
MAX_UNPACKED_BYTES = 100 * 1024 * 1024
MAX_MEMBERS = 500
MAX_PAGES = 10
MAX_TEXT_FILE = 2 * 1024 * 1024
TEXT_SUFFIXES = {".html", ".htm", ".css", ".js", ".jsx", ".ts", ".tsx", ".json", ".txt", ".svg"}


class UnsafeProject(ValueError):
    """The archive violates a project upload limit or safety rule."""


def inspect_project(
    data: bytes, job_id: str | None = None
) -> tuple[IngestionResult, str, list[str]]:
    if len(data) > MAX_ARCHIVE_BYTES:
        raise UnsafeProject("ZIP uploads are limited to 20 MB.")
    if not data.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        raise UnsafeProject("The upload is not a valid ZIP archive.")
    try:
        archive = zipfile.ZipFile(BytesIO(data))
        infos = archive.infolist()
    except (zipfile.BadZipFile, OSError) as exc:
        raise UnsafeProject("The ZIP archive is corrupt or unsupported.") from exc
    if len(infos) > MAX_MEMBERS:
        raise UnsafeProject("The ZIP contains too many files (limit: 500).")
    declared_total = 0
    actual_total = 0
    members: dict[str, bytes] = {}
    for info in infos:
        raw_name = info.filename
        path = PurePosixPath(raw_name)
        mode = (info.external_attr >> 16) & 0xFFFF
        if (
            path.is_absolute()
            or ".." in path.parts
            or "\\" in raw_name
            or raw_name.startswith(("/", "\\"))
            or (mode & 0o170000) == 0o120000
        ):
            raise UnsafeProject("The ZIP contains an unsafe path or symbolic link.")
        if info.is_dir():
            continue
        if PathSuffix(raw_name) == ".zip":
            raise UnsafeProject("Nested ZIP archives are not supported.")
        declared_total += info.file_size
        if declared_total > MAX_UNPACKED_BYTES:
            raise UnsafeProject("The ZIP expands beyond the 100 MB limit.")
        if info.file_size > 0 and info.compress_size == 0:
            raise UnsafeProject("The ZIP contains an invalid compressed file.")
        if info.compress_size and info.file_size / info.compress_size > 200:
            raise UnsafeProject("The ZIP contains an unusually compressed file.")
        keep_content = PathSuffix(raw_name) in TEXT_SUFFIXES and info.file_size <= MAX_TEXT_FILE
        content = bytearray() if keep_content else None
        try:
            with archive.open(info) as member:
                while chunk := member.read(64 * 1024):
                    actual_total += len(chunk)
                    if actual_total > MAX_UNPACKED_BYTES:
                        raise UnsafeProject("The ZIP expands beyond the 100 MB limit.")
                    if content is not None:
                        content.extend(chunk)
        except (RuntimeError, OSError, zipfile.BadZipFile) as exc:
            raise UnsafeProject("A ZIP member could not be read safely.") from exc
        if content is not None:
            members[raw_name] = bytes(content)
    html_files = sorted(
        (n for n in members if PathSuffix(n) in {".html", ".htm"}),
        key=lambda n: (n.lower().split("/")[-1] != "index.html", n),
    )[:MAX_PAGES]
    project_type = _project_type(members)
    if not html_files and project_type in {"react", "next", "vue", "angular"}:
        html_files = sorted(n for n in members if PathSuffix(n) in {".jsx", ".tsx"})[:MAX_PAGES]
    if not html_files:
        raise UnsafeProject("No HTML or supported component pages were found.")
    chosen = next((n for n in html_files if n.lower().endswith("index.html")), html_files[0])
    parser = _PageParser()
    parser.feed(members[chosen].decode("utf-8", errors="replace"))
    primary_title = parser.title
    for page in html_files:
        if page == chosen:
            continue
        parser.feed(members[page].decode("utf-8", errors="replace"))
        parser.title = primary_title
    css_text = "\n".join(
        v.decode("utf-8", errors="replace") for n, v in members.items() if PathSuffix(n) == ".css"
    )[:MAX_TEXT_FILE]
    css_text = f"{css_text}\n{parser.css}"[:MAX_TEXT_FILE]
    structure = parser.structure()
    colors = sorted(
        set(
            re.findall(
                r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\([^)]{1,60}\)|\b(?:black|white|red|blue|green)\b",
                css_text,
            )
        )
    )[:24]
    sizes = sorted({float(v) for v in re.findall(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", css_text)})[
        :40
    ]
    font_families = sorted(set(re.findall(r"font-family\s*:\s*([^;{}]+)", css_text, re.I)))[:12]
    palette = [ColorUsage(value=c, role="accent", element_count=1) for c in colors]
    styles = SiteStyles(
        typography=TypographyExtraction(
            styles=[],
            families=[
                FontFamilyUsage(family=name.strip()[:300], element_count=1)
                for name in font_families
            ],
            sizes_px=sizes,
            headings=[],
            body_text_px=None,
            body_line_height_px=None,
        ),
        colors=ColorExtraction(palette=palette, text=[], background=[], border=[], accent=palette),
        layout=LayoutExtraction(
            samples=[],
            spacing_values=[],
            radii_px=[],
            container_widths_px=[],
            max_content_width_px=None,
        ),
        assets=AssetExtraction(images=[], background_images=[]),
    )
    now = datetime.now(UTC)
    identifier = job_id or uuid4().hex
    page_names = html_files
    result = IngestionResult(
        id=identifier,
        website=PageMetadata(
            original_url=f"project://{chosen}",
            final_url=f"project://{chosen}",
            title=parser.title or chosen,
            canonical_url=None,
            description=None,
            language=parser.language,
            charset=None,
            favicon_url=None,
            viewport_meta=None,
            http_status=None,
            redirect_count=0,
            document=DocumentSize(width=0, height=0),
            captured_at=now,
        ),
        captures={},
        structure={"source": structure},
        styles={"source": styles},
        dom={
            "source": DomStats(
                element_count=parser.elements,
                max_depth=0,
                text_length=len(parser.full_text),
                document=DocumentSize(width=0, height=0),
                viewport=DocumentSize(width=0, height=0),
                has_horizontal_overflow=False,
            )
        },
        rendering=RenderingInfo(
            engine="static-source",
            engine_version=None,
            user_agent=None,
            redirect_count=0,
            duration_ms=0,
            requested_at=now,
            completed_at=now,
        ),
        completed_at=now,
    )
    return result, project_type, page_names


def PathSuffix(name: str) -> str:
    return PurePosixPath(name).suffix.lower()


def _project_type(members: dict[str, bytes]) -> str:
    package = next((body for name, body in members.items() if name.endswith("package.json")), None)
    if package is None:
        return "static"
    try:
        manifest = json.loads(package)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "node-unknown"
    deps = {
        **manifest.get("dependencies", {}),
        **manifest.get("devDependencies", {}),
    }
    if "next" in deps:
        return "next"
    if "react" in deps:
        return "react"
    if "vue" in deps:
        return "vue"
    if "@angular/core" in deps:
        return "angular"
    return "node-unknown"


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.language: str | None = None
        self._in_title = False
        self._in_style = False
        self.css = ""
        self._text: list[str] = []
        self.full_text = ""
        self.headings: list[PageElement] = []
        self.paragraphs: list[PageElement] = []
        self.images: list[PageElement] = []
        self.links: list[PageElement] = []
        self.sections: list[PageElement] = []
        self.landmarks: list[PageElement] = []
        self.outline: list[int] = []
        self.elements = 0
        self.class_counts: Counter[str] = Counter()

    def handle_starttag(self, tag: str, attrs) -> None:
        self.elements += 1
        attrs = dict(attrs)
        self.class_counts.update(attrs.get("class", "").split())
        if tag == "title":
            self._in_title = True
        elif tag == "style":
            self._in_style = True
        if tag == "html":
            self.language = attrs.get("lang")
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._text.clear()
            level = int(tag[1])
            self.outline.append(level)
        elif tag == "p":
            self._text.clear()
        elif tag == "img":
            self.images.append(
                self._element(
                    "image", tag, attrs.get("alt"), src=attrs.get("src"), alt=attrs.get("alt")
                )
            )
        elif tag == "a":
            self._text.clear()
        elif tag in {"section", "header", "footer", "main", "nav"}:
            self.sections.append(self._element("section", tag, None))
            if tag in {"header", "footer", "main", "nav"}:
                self.landmarks.append(self._element(tag, tag, None))
        if attrs.get("role") in {"header", "footer", "main", "nav"}:
            self.landmarks.append(self._element(attrs["role"], tag, None))
        if attrs.get("style"):
            self.css += f"\n{attrs['style']}"

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "style":
            self._in_style = False
        text = " ".join(self._text).strip()[:400]
        if tag.startswith("h") and len(tag) == 2 and tag[1].isdigit():
            level = int(tag[1])
            self.headings.append(self._element("heading", tag, text, heading_level=level))
            self._text.clear()
        elif tag == "p":
            self.paragraphs.append(self._element("paragraph", tag, text))
            self._text.clear()
        elif tag == "a":
            self.links.append(self._element("link", tag, text))
            self._text.clear()

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.css += data
        if self._in_title:
            self.title += data.strip()
        elif data.strip():
            self.full_text += data.strip()
            if len(self._text) < 200:
                self._text.append(data.strip())

    @staticmethod
    def _element(role: str, tag: str, text: str | None, **kwargs) -> PageElement:
        return PageElement(
            role=role,
            tag=tag,
            selector=tag,
            text=(text or "")[:400] or None,
            box={"x": 0, "y": 0, "width": 0, "height": 0},
            **kwargs,
        )

    def structure(self) -> StructureExtraction:
        return StructureExtraction(
            sections=self.sections[:40],
            landmarks=self.landmarks[:20],
            main_containers=[],
            hero=None,
            headings=self.headings[:80],
            paragraphs=self.paragraphs[:40],
            buttons=[],
            links=self.links[:80],
            images=self.images[:80],
            forms=[],
            repeated_groups=[],
            counts={
                "headings": len(self.headings),
                "paragraphs": len(self.paragraphs),
                "images": len(self.images),
                "links": len(self.links),
                "sections": len(self.sections),
                **{f"class:{name}": count for name, count in self.class_counts.most_common(40)},
            },
            heading_outline=self.outline[:80],
        )
