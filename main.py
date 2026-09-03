"""Render command text into the bundled thought-bubble template."""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, StarTools, register
from astrbot.core.star.filter.command import GreedyStr

if __package__:
    from .renderer import (
        MAX_CONFIGURABLE_CONTENT_LENGTH,
        MAX_CONTENT_LENGTH,
        ContentTooLongError,
        ThinkBubbleRenderer,
    )
else:  # pragma: no cover - direct script execution fallback
    from renderer import (
        MAX_CONFIGURABLE_CONTENT_LENGTH,
        MAX_CONTENT_LENGTH,
        ContentTooLongError,
        ThinkBubbleRenderer,
    )


PLUGIN_NAME = "astrbot_plugin_think_bubble"
PLUGIN_DISPLAY_NAME = "think_bubble"
PLUGIN_AUTHOR = "Rio"
PLUGIN_DESC = "将 /think、/想法 或 /t 后的文字自动排版到思考气泡图片中"
PLUGIN_VERSION = "1.1.0"
OUTPUT_RETAIN_COUNT = 3


@register(PLUGIN_NAME, PLUGIN_AUTHOR, PLUGIN_DESC, PLUGIN_VERSION)
class ThinkBubblePlugin(Star):
    """Create a thought-bubble image from a message command."""

    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config
        self.plugin_dir = Path(__file__).resolve().parent
        try:
            self.data_dir = Path(StarTools.get_data_dir(PLUGIN_NAME))
        except Exception:
            self.data_dir = self.plugin_dir / "data"
        self.output_dir = self.data_dir / "generated"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.renderer = ThinkBubbleRenderer(
            self.plugin_dir / "assets" / "think_bubble_template.png",
            self.plugin_dir / "assets" / "fonts" / "NotoSansCJKsc-Regular.otf",
            max_content_length=self._configured_content_limit(
                self.config.get("max_content_length", MAX_CONTENT_LENGTH)
            ),
        )

    @staticmethod
    def _configured_content_limit(value: object) -> int:
        try:
            limit = int(value)
        except (TypeError, ValueError):
            limit = MAX_CONTENT_LENGTH
        if not 1 <= limit <= MAX_CONFIGURABLE_CONTENT_LENGTH:
            logger.warning(
                "think_bubble：max_content_length 超出 1–%d，已回退到默认值 %d",
                MAX_CONFIGURABLE_CONTENT_LENGTH,
                MAX_CONTENT_LENGTH,
            )
            return MAX_CONTENT_LENGTH
        return limit

    @filter.command("think", alias={"想法", "t"})
    async def think(self, event: AstrMessageEvent, content: GreedyStr = ""):
        """把文字填入思考气泡；支持 /think、/想法 和 /t。"""
        text = str(content or "").strip()
        if not text:
            yield event.plain_result(
                "请提供要写入气泡的内容。\n"
                "用法：/think 内容（兼容 /想法 内容、/t 内容）"
            )
            return

        sender_key = self._safe_sender_key(event.get_sender_id())
        output_path = self.output_dir / f"think_{sender_key}_{time.time_ns()}.png"
        try:
            await asyncio.to_thread(self.renderer.render, text, output_path)
            await asyncio.to_thread(self._prune_outputs, sender_key, output_path)
        except ContentTooLongError as exc:
            yield event.plain_result(str(exc))
            return
        except Exception as exc:
            logger.exception("think_bubble：生成图片失败")
            yield event.plain_result(f"气泡图片生成失败：{exc}")
            return

        yield event.image_result(str(output_path.absolute()))

    @staticmethod
    def _safe_sender_key(sender_id: object) -> str:
        value = re.sub(r"[^0-9A-Za-z_-]+", "_", str(sender_id or "unknown"))
        return value[:64] or "unknown"

    def _prune_outputs(self, sender_key: str, keep_path: Path) -> None:
        prefix = f"think_{sender_key}_"
        candidates = sorted(
            (
                path
                for path in self.output_dir.glob(f"{prefix}*.png")
                if path.resolve() != keep_path.resolve()
            ),
            key=lambda path: path.stat().st_mtime_ns,
            reverse=True,
        )
        for old_path in candidates[max(OUTPUT_RETAIN_COUNT - 1, 0) :]:
            try:
                old_path.unlink()
            except OSError as exc:
                logger.warning(f"think_bubble：清理旧图片失败：{exc}")
