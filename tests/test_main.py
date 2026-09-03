from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
import sys
import types


PLUGIN_DIR = Path(__file__).resolve().parents[1]


def _load_plugin_module(tmp_path: Path):
    astrbot_module = types.ModuleType("astrbot")
    api_module = types.ModuleType("astrbot.api")
    event_module = types.ModuleType("astrbot.api.event")
    star_module = types.ModuleType("astrbot.api.star")
    core_module = types.ModuleType("astrbot.core")
    core_star_module = types.ModuleType("astrbot.core.star")
    core_filter_module = types.ModuleType("astrbot.core.star.filter")
    command_module = types.ModuleType("astrbot.core.star.filter.command")

    class _Logger:
        def exception(self, *_args, **_kwargs):
            pass

        def warning(self, *_args, **_kwargs):
            pass

    class AstrBotConfig(dict):
        pass

    class AstrMessageEvent:
        pass

    class Context:
        pass

    class Star:
        def __init__(self, context):
            self.context = context

    class StarTools:
        @staticmethod
        def get_data_dir(_name):
            return str(tmp_path)

    class GreedyStr(str):
        pass

    def command(name, **kwargs):
        def decorator(func):
            func._test_command = {"name": name, **kwargs}
            return func

        return decorator

    def register(*_args, **_kwargs):
        return lambda cls: cls

    api_module.logger = _Logger()
    api_module.AstrBotConfig = AstrBotConfig
    event_module.AstrMessageEvent = AstrMessageEvent
    event_module.filter = types.SimpleNamespace(command=command)
    star_module.Context = Context
    star_module.Star = Star
    star_module.StarTools = StarTools
    star_module.register = register
    command_module.GreedyStr = GreedyStr

    modules = {
        "astrbot": astrbot_module,
        "astrbot.api": api_module,
        "astrbot.api.event": event_module,
        "astrbot.api.star": star_module,
        "astrbot.core": core_module,
        "astrbot.core.star": core_star_module,
        "astrbot.core.star.filter": core_filter_module,
        "astrbot.core.star.filter.command": command_module,
    }
    old_modules = {name: sys.modules.get(name) for name in modules}
    sys.modules.update(modules)
    sys.path.insert(0, str(PLUGIN_DIR))
    try:
        spec = importlib.util.spec_from_file_location("think_bubble_main", PLUGIN_DIR / "main.py")
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(PLUGIN_DIR))
        for name, old_module in old_modules.items():
            if old_module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old_module


class _Event:
    def __init__(self, sender_id="10001"):
        self.sender_id = sender_id

    def get_sender_id(self):
        return self.sender_id

    def plain_result(self, text):
        return {"text": text}

    def image_result(self, path):
        return {"image": path}


async def _collect(async_generator):
    return [item async for item in async_generator]


def test_command_and_alias_are_registered(tmp_path: Path):
    module = _load_plugin_module(tmp_path)
    command = module.ThinkBubblePlugin.think._test_command
    assert command["name"] == "think"
    assert command["alias"] == {"想法", "t"}


def test_blank_content_returns_usage(tmp_path: Path):
    module = _load_plugin_module(tmp_path)
    plugin = module.ThinkBubblePlugin(object(), {})
    results = asyncio.run(_collect(plugin.think(_Event(), "")))
    assert results == [
        {
            "text": (
                "请提供要写入气泡的内容。\n"
                "用法：/think 内容（兼容 /想法 内容、/t 内容）"
            )
        }
    ]


def test_command_renders_image(tmp_path: Path):
    module = _load_plugin_module(tmp_path)
    plugin = module.ThinkBubblePlugin(object(), {})
    results = asyncio.run(_collect(plugin.think(_Event(), "今天也要好好打鼓！")))
    assert len(results) == 1
    output = Path(results[0]["image"])
    assert output.is_file()
    assert output.parent == tmp_path / "generated"


def test_configured_content_limit_is_applied(tmp_path: Path):
    module = _load_plugin_module(tmp_path)
    plugin = module.ThinkBubblePlugin(object(), {"max_content_length": 5})
    results = asyncio.run(_collect(plugin.think(_Event(), "超过五个字符了")))
    assert results == [{"text": "内容过长，请控制在 5 个字符以内。"}]


def test_invalid_content_limit_falls_back_to_default(tmp_path: Path):
    module = _load_plugin_module(tmp_path)
    plugin = module.ThinkBubblePlugin(object(), {"max_content_length": 0})
    assert plugin.renderer.max_content_length == module.MAX_CONTENT_LENGTH
