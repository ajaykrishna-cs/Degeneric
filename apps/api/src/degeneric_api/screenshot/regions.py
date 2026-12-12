"""Content block detection over a screenshot, with no DOM and no OCR.

The detector finds pixels that differ from the page background, splits them
into rows and columns, and reports geometry only. It answers "where is the
content and how much of the image does it cover" without judging the layout.
"""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

from degeneric_api.screenshot.pixels import RGB

#: A pixel counts as content when one channel differs from the background by
#: more than this. The value tolerates JPEG noise and soft shadows.
BG_TOLERANCE = 28
ROW_THRESHOLD = 0.006
COLUMN_THRESHOLD = 0.012


@dataclass(frozen=True)
class Block:
    """One content region, in analysis-image pixels."""

    x: int
    y: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def area(self) -> int:
        return self.width * self.height

    def label(self) -> str:
        return f"region {self.x},{self.y} {self.width}x{self.height}"


@dataclass(frozen=True)
class RegionMap:
    """Every content block found, plus the share of the image they cover.

    ``left_share`` and ``right_share`` are ink shares on each side of the
    vertical centre line. They describe where the weight of the image sits.
    """

    blocks: tuple[Block, ...]
    ink_share: float
    left_share: float
    right_share: float
    width: int
    height: int


def is_ink(pixel: RGB, background: RGB) -> bool:
    return max(
        abs(pixel[0] - background[0]),
        abs(pixel[1] - background[1]),
        abs(pixel[2] - background[2]),
    ) > BG_TOLERANCE


def _runs(flags: list[bool], *, max_gap: int) -> list[tuple[int, int]]:
    """Group consecutive true flags, joining runs separated by short gaps."""
    runs: list[tuple[int, int]] = []
    start: int | None = None
    last = 0
    for index, flag in enumerate(flags):
        if flag:
            if start is None:
                start = index
            last = index
        elif start is not None and index - last > max_gap:
            runs.append((start, last))
            start = None
    if start is not None:
        runs.append((start, last))
    return runs


def detect_regions(
    image: Image.Image, background: RGB, *, min_width: int = 8, min_height: int = 4
) -> RegionMap:
    """Find content blocks by row and column projections of the ink mask."""
    width, height = image.size
    pixels = image.load()
    column_gap = max(5, width // 120)
    # Lines inside one paragraph sit a few pixels apart, so a small row gap is
    # bridged. The line structure is measured again inside each block.
    row_gap = min(16, max(4, height // 70))

    ink_total = 0
    left_ink = 0
    boundary = width // 2
    row_counts = [0] * height
    for y in range(height):
        count = 0
        for x in range(width):
            if is_ink(pixels[x, y], background):
                count += 1
                if x < boundary:
                    left_ink += 1
        row_counts[y] = count
        ink_total += count

    row_flags = [count >= 2 and count / width >= ROW_THRESHOLD for count in row_counts]
    blocks: list[Block] = []
    for top, bottom in _runs(row_flags, max_gap=row_gap):
        band_height = bottom - top + 1
        if band_height < min_height:
            continue
        column_counts = [0] * width
        for y in range(top, bottom + 1):
            for x in range(width):
                if is_ink(pixels[x, y], background):
                    column_counts[x] += 1
        flags = [count / band_height >= COLUMN_THRESHOLD for count in column_counts]
        for left, right in _runs(flags, max_gap=column_gap):
            block_width = right - left + 1
            if block_width < min_width:
                continue
            blocks.append(Block(x=left, y=top, width=block_width, height=band_height))

    left_share = round(left_ink / ink_total, 4) if ink_total else 0.0
    return RegionMap(
        blocks=tuple(sorted(blocks, key=lambda block: (block.y, block.x))),
        ink_share=round(ink_total / (width * height), 4),
        left_share=left_share,
        right_share=round(1 - left_share, 4) if ink_total else 0.0,
        width=width,
        height=height,
    )


def text_lines(
    image: Image.Image, block: Block, background: RGB
) -> list[tuple[int, int]]:
    """Rows inside a block that carry dense ink, grouped into text lines.

    Each entry is ``(offset from block top, line height)``. A line is one
    horizontal band of glyphs, so its height approximates the cap-to-descender
    height of the text on that line.
    """
    pixels = image.load()
    counts: list[int] = []
    for y in range(block.y, block.bottom):
        count = 0
        for x in range(block.x, block.right):
            if is_ink(pixels[x, y], background):
                count += 1
        counts.append(count)
    threshold = max(2, int(block.width * 0.05))
    flags = [count >= threshold for count in counts]
    return [(top, bottom - top + 1) for top, bottom in _runs(flags, max_gap=1)]


def photographic_regions(
    image: Image.Image,
    background: RGB,
    *,
    tile: int = 48,
    min_share: float = 0.02,
    max_regions: int = 8,
) -> tuple[Block, ...]:
    """Rough image-region detection from tile colour variety.

    A tile is treated as photographic when it is mostly not background and
    holds many distinct colours. Line art and flat cards fail that test, so
    the result is a hint for the report, never a measurement of image quality.
    """
    width, height = image.size
    columns = max(1, width // tile)
    rows = max(1, height // tile)
    grid: list[list[bool]] = []
    for row in range(rows):
        line: list[bool] = []
        for column in range(columns):
            box = (
                column * tile,
                row * tile,
                min(width, (column + 1) * tile),
                min(height, (row + 1) * tile),
            )
            colours = [
                (count, rgb)
                for count, rgb in image.crop(box).quantize(colors=8).getcolors(maxcolors=8) or []
            ]
            total = sum(count for count, _ in colours) or 1
            distinct = sum(1 for count, _ in colours if count / total >= 0.05)
            ink = 1.0 - next(
                (count for count, rgb in colours if rgb == background), 0
            ) / total
            line.append(distinct >= 5 and ink >= 0.4)
        grid.append(line)

    regions: list[Block] = []
    seen: set[tuple[int, int]] = set()
    for row in range(rows):
        for column in range(columns):
            if not grid[row][column] or (row, column) in seen:
                continue
            stack = [(row, column)]
            cells: list[tuple[int, int]] = []
            while stack:
                current = stack.pop()
                if current in seen:
                    continue
                current_row, current_column = current
                if not grid[current_row][current_column]:
                    continue
                seen.add(current)
                cells.append(current)
                for next_row, next_column in (
                    (current_row + 1, current_column),
                    (current_row - 1, current_column),
                    (current_row, current_column + 1),
                    (current_row, current_column - 1),
                ):
                    if 0 <= next_row < rows and 0 <= next_column < columns:
                        stack.append((next_row, next_column))
            top = min(cell[0] for cell in cells) * tile
            left = min(cell[1] for cell in cells) * tile
            bottom = min(height, (max(cell[0] for cell in cells) + 1) * tile)
            right = min(width, (max(cell[1] for cell in cells) + 1) * tile)
            region = Block(x=left, y=top, width=right - left, height=bottom - top)
            if region.area / (width * height) >= min_share:
                regions.append(region)

    regions.sort(key=lambda region: -region.area)
    return tuple(regions[:max_regions])
