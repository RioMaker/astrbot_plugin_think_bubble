"""Measured text layout for the fixed thought-bubble PNG template."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


MAX_CONTENT_LENGTH = 240
MAX_CONFIGURABLE_CONTENT_LENGTH = 2000
MAX_FONT_SIZE = 82
MIN_FONT_SIZE = 24
FONT_STEP = 2
TEXT_COLOR = "#1d3569"

# A conservative ellipse completely inside the white thought bubble. Line
# widths are calculated from its chord at the top and bottom of every line.
SAFE_CENTER = (390.0, 292.0)
SAFE_RADIUS = (300.0, 160.0)
HORIZONTAL_PADDING = 18.0
CLOSING_PUNCTUATION = frozenset("，。；：！？、）」》】〕〉”’…")


class ContentTooLongError(ValueError):
    """Raised when text cannot remain readable while staying in the bubble."""


@dataclass(frozen=True)
class TextLine:
    text: str
    center_y: float
    max_width: float


@dataclass(frozen=True)
class TextLayout:
    font_size: int
    line_height: int
    lines: tuple[TextLine, ...]


class ThinkBubbleRenderer:
    """Render measured, centered text without crossing the bubble boundary."""

    def __init__(
        self,
        template_path: str | Path,
        font_path: str | Path,
        max_content_length: int = MAX_CONTENT_LENGTH,
    ):
        self.template_path = Path(template_path)
        self.font_path = Path(font_path)
        self.max_content_length = int(max_content_length)
        if not 1 <= self.max_content_length <= MAX_CONFIGURABLE_CONTENT_LENGTH:
            raise ValueError(
                "max_content_length 必须在 "
                f"1 到 {MAX_CONFIGURABLE_CONTENT_LENGTH} 之间"
            )
        if not self.template_path.is_file():
            raise FileNotFoundError(f"缺少气泡模板：{self.template_path}")
        if not self.font_path.is_file():
            raise FileNotFoundError(f"缺少中文字体：{self.font_path}")

        with Image.open(self.template_path) as template:
            if template.size != (1254, 1254):
                raise ValueError(
                    f"气泡模板尺寸应为 1254×1254，实际为 {template.width}×{template.height}"
                )

    @lru_cache(maxsize=32)
    def _font(self, size: int) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(str(self.font_path), size=size)

    def _normalize_content(self, content: object) -> str:
        text = str(content or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        if not text:
            raise ValueError("内容不能为空")
        if len(text) > self.max_content_length:
            raise ContentTooLongError(
                f"内容过长，请控制在 {self.max_content_length} 个字符以内。"
            )
        return text

    @staticmethod
    def _measure(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> float:
        return float(draw.textlength(text, font=font))

    @staticmethod
    def _line_geometry(font_size: int, line_count: int) -> tuple[int, list[float], list[float]] | None:
        center_x, center_y = SAFE_CENTER
        radius_x, radius_y = SAFE_RADIUS
        del center_x
        line_height = max(font_size + 6, round(font_size * 1.24))
        total_height = line_height * line_count
        if total_height > radius_y * 2:
            return None

        top = center_y - total_height / 2
        centers = [top + line_height * (index + 0.5) for index in range(line_count)]
        widths: list[float] = []
        half_line = line_height / 2
        for line_center in centers:
            furthest_y = max(
                abs(line_center - half_line - center_y),
                abs(line_center + half_line - center_y),
            )
            ratio = furthest_y / radius_y
            if ratio >= 1:
                return None
            chord_width = 2 * radius_x * math.sqrt(1 - ratio * ratio)
            widths.append(chord_width - HORIZONTAL_PADDING * 2)
        return line_height, centers, widths

    def _wrap_exact(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        font: ImageFont.FreeTypeFont,
        widths: list[float],
    ) -> list[str] | None:
        lines = [""]
        line_index = 0
        for char in text:
            if char == "\n":
                if line_index + 1 >= len(widths):
                    return None
                line_index += 1
                lines.append("")
                continue

            if not lines[line_index] and char.isspace():
                continue
            candidate = lines[line_index] + char
            if self._measure(draw, candidate, font) <= widths[line_index]:
                lines[line_index] = candidate
                continue

            lines[line_index] = lines[line_index].rstrip()
            if line_index + 1 >= len(widths):
                return None
            carry = ""
            if char in CLOSING_PUNCTUATION and lines[line_index]:
                carry = lines[line_index][-1]
                lines[line_index] = lines[line_index][:-1].rstrip()
            line_index += 1
            lines.append((carry + char).lstrip())
            if lines[line_index] and self._measure(draw, lines[line_index], font) > widths[line_index]:
                return None

        while len(lines) > 1 and not lines[-1]:
            lines.pop()
        return lines if len(lines) == len(widths) else None

    def calculate_layout(self, content: object) -> TextLayout:
        text = self._normalize_content(content)
        measuring_image = Image.new("RGB", (1, 1))
        draw = ImageDraw.Draw(measuring_image)

        for font_size in range(MAX_FONT_SIZE, MIN_FONT_SIZE - 1, -FONT_STEP):
            font = self._font(font_size)
            max_lines = int((SAFE_RADIUS[1] * 2) // max(font_size + 6, round(font_size * 1.24)))
            for line_count in range(1, max_lines + 1):
                geometry = self._line_geometry(font_size, line_count)
                if geometry is None:
                    continue
                line_height, centers, widths = geometry
                wrapped = self._wrap_exact(draw, text, font, widths)
                if wrapped is None:
                    continue
                return TextLayout(
                    font_size=font_size,
                    line_height=line_height,
                    lines=tuple(
                        TextLine(value, centers[index], widths[index])
                        for index, value in enumerate(wrapped)
                    ),
                )

        raise ContentTooLongError("内容过长，缩小到最低可读字号后仍无法完整放入气泡。")

    def render(self, content: object, output_path: str | Path) -> str:
        layout = self.calculate_layout(content)
        with Image.open(self.template_path) as template:
            image = template.convert("RGBA")
        draw = ImageDraw.Draw(image)
        font = self._font(layout.font_size)
        for line in layout.lines:
            draw.text(
                (SAFE_CENTER[0], line.center_y),
                line.text,
                font=font,
                fill=TEXT_COLOR,
                anchor="mm",
                align="center",
            )

        destination = Path(output_path).resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        image.convert("RGB").save(destination, format="PNG", compress_level=6)
        return str(destination)
