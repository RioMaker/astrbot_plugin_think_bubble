"""Generate local short/medium/long layout previews."""

from __future__ import annotations

from pathlib import Path
import sys

from PIL import Image, ImageDraw


PLUGIN_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_DIR))

from renderer import ThinkBubbleRenderer  # noqa: E402


SAMPLES = {
    "short": "今天也要好好打鼓！",
    "medium": "原来如此，这就是今天要认真练习的目标。先从稳定节奏开始，再慢慢提高速度。",
    "long": (
        "有时候并不是练得越久越好，而是要先找到真正不稳定的节奏型，降低速度、固定换手，"
        "确认每一个落点之后再逐步加速。今天先把目标拆小，一项一项完成。"
    ),
}


def render_template_set(output_dir: Path, template_name: str, prefix: str) -> Path:
    renderer = ThinkBubbleRenderer(
        PLUGIN_DIR / "assets" / template_name,
        PLUGIN_DIR / "assets" / "fonts" / "NotoSansCJKsc-Regular.otf",
    )

    rendered: list[tuple[str, Path, int, int]] = []
    for name, content in SAMPLES.items():
        path = output_dir / f"{prefix}_{name}.png"
        renderer.render(content, path)
        layout = renderer.calculate_layout(content)
        rendered.append((name, path, layout.font_size, len(layout.lines)))

    thumb_size = (502, 502)
    sheet = Image.new("RGB", (thumb_size[0] * 3, thumb_size[1] + 74), "#eef2fa")
    draw = ImageDraw.Draw(sheet)
    for index, (name, path, font_size, line_count) in enumerate(rendered):
        with Image.open(path) as source:
            thumb = source.convert("RGB").resize(thumb_size, Image.Resampling.LANCZOS)
        x = index * thumb_size[0]
        sheet.paste(thumb, (x, 0))
        draw.text(
            (x + 18, thumb_size[1] + 18),
            f"{name} | font {font_size}px | {line_count} lines",
            fill="#1d3569",
        )
    sheet_path = output_dir / f"{prefix}_contact_sheet.png"
    sheet.save(sheet_path, format="PNG", compress_level=6)
    return sheet_path


def main() -> None:
    output_dir = PLUGIN_DIR / "preview"
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = (
        render_template_set(output_dir, "think_bubble_template.png", "default"),
        render_template_set(output_dir, "kkz_think_bubble_template.jpg", "kkz"),
    )
    for path in paths:
        print(path.resolve())


if __name__ == "__main__":
    main()
