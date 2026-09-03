from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw
import pytest

from renderer import (
    CLOSING_PUNCTUATION,
    MAX_CONTENT_LENGTH,
    SAFE_CENTER,
    SAFE_RADIUS,
    ContentTooLongError,
    ThinkBubbleRenderer,
)


PLUGIN_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def renderer() -> ThinkBubbleRenderer:
    return ThinkBubbleRenderer(
        PLUGIN_DIR / "assets" / "think_bubble_template.png",
        PLUGIN_DIR / "assets" / "fonts" / "NotoSansCJKsc-Regular.otf",
    )


@pytest.mark.parametrize(
    "content",
    [
        "今天也要好好打鼓！",
        "这是一段包含 English words、数字 12345 和中文标点的多语言测试内容。",
        "第一行由用户指定\n第二行也必须完整保留",
        "想" * 120,
    ],
)
def test_layout_stays_inside_safe_ellipse(renderer: ThinkBubbleRenderer, content: str):
    layout = renderer.calculate_layout(content)
    font = renderer._font(layout.font_size)
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    center_x, center_y = SAFE_CENTER
    radius_x, radius_y = SAFE_RADIUS

    for line in layout.lines:
        actual_width = draw.textlength(line.text, font=font)
        assert actual_width <= line.max_width
        half_height = layout.line_height / 2
        for edge_y in (line.center_y - half_height, line.center_y + half_height):
            ratio = abs(edge_y - center_y) / radius_y
            allowed_width = 2 * radius_x * math.sqrt(max(0.0, 1 - ratio * ratio))
            assert actual_width < allowed_width
        assert center_x - actual_width / 2 > center_x - radius_x
        assert center_x + actual_width / 2 < center_x + radius_x


def test_longer_text_uses_smaller_font(renderer: ThinkBubbleRenderer):
    short = renderer.calculate_layout("今天练鼓")
    long = renderer.calculate_layout("这是需要自动换行并根据文字数量逐步缩小字号的较长测试内容。" * 3)
    assert long.font_size < short.font_size
    assert len(long.lines) > len(short.lines)


def test_chinese_closing_punctuation_does_not_start_a_line(renderer: ThinkBubbleRenderer):
    content = (
        "有时候并不是练得越久越好，而是要先找到真正不稳定的节奏型，降低速度、固定换手，"
        "确认每一个落点之后再逐步加速。今天先把目标拆小，一项一项完成。"
    )
    layout = renderer.calculate_layout(content)
    assert all(not line.text.startswith(tuple(CLOSING_PUNCTUATION)) for line in layout.lines)


def test_render_preserves_template_size(renderer: ThinkBubbleRenderer, tmp_path: Path):
    output = renderer.render("脑内正在认真思考……", tmp_path / "preview.png")
    with Image.open(output) as image:
        assert image.size == (1254, 1254)
        assert image.mode == "RGB"


def test_rejects_blank_and_over_limit(renderer: ThinkBubbleRenderer):
    with pytest.raises(ValueError, match="不能为空"):
        renderer.calculate_layout("  ")
    with pytest.raises(ContentTooLongError, match=str(MAX_CONTENT_LENGTH)):
        renderer.calculate_layout("想" * (MAX_CONTENT_LENGTH + 1))


def test_custom_content_limit_is_used():
    renderer = ThinkBubbleRenderer(
        PLUGIN_DIR / "assets" / "think_bubble_template.png",
        PLUGIN_DIR / "assets" / "fonts" / "NotoSansCJKsc-Regular.otf",
        max_content_length=10,
    )
    renderer.calculate_layout("刚好十个字符以内")
    with pytest.raises(ContentTooLongError, match="10"):
        renderer.calculate_layout("这段内容肯定超过十个字符")
