# think_bubble

AstrBot 思考气泡图片插件。把指令后的完整文字写入固定模板，并根据实际文字宽高自动换行、缩小字号，避免文字越出气泡。

## 指令

```text
/think 内容
```

兼容中文别名：

```text
/想法 内容
```

以及简化指令：

```text
/t 内容
```

示例：

```text
/think 今天也要好好打鼓！
/想法 原来如此，这就是今天的练习目标。
/t 我在想今天先练哪一首歌。
```

可可子模板支持以下等价指令：

```text
/可可子思考 内容
/可可子think 内容
/可可子t 内容
/kkzt 内容
/kt 内容
```

未提供内容时会返回用法提示。输入上限默认是 240 个字符，可在插件配置中修改；若文字缩小到最低可读字号后仍无法完整放入气泡，插件会提示缩短内容，不会输出越界图片。

## 配置

- `max_content_length`：气泡内容最大字符数，默认 `240`，允许范围 `1–2000`。

空格、标点和换行都计入字符数。此配置控制输入校验上限，不会绕过气泡的实际排版边界：内容即使未超过配置值，但无法在最低可读字号下完整放入气泡时，仍会提示缩短。

## 安装与要求

- AstrBot `>=4.24.0`
- Python 依赖：Pillow `>=10.0,<12`

将整个 `astrbot_plugin_think_bubble` 目录放入 AstrBot 的 `data/plugins/`，然后在 WebUI 的插件管理中重载或启用插件。AstrBot 会根据 `requirements.txt` 安装 Pillow。

## 排版与文件

- 普通和可可子模板均为固定 `1254 × 1254` 图片。
- 使用随插件打包的 Noto Sans CJK SC 字体测量每一行的真实宽度。
- 每行可用宽度按气泡内部安全椭圆的弦长计算，而不是只使用一个可能越出弧边的矩形。
- 输出写入 AstrBot 的 `data/plugin_data/astrbot_plugin_think_bubble/generated/`。
- 为避免缓存复用，每次使用唯一文件名；每位用户只保留最近 3 张生成图。

开发时可运行 `python tools/preview.py`，在 `preview/` 为两套模板分别生成短、中、长文本及对比预览。

## 资源说明

- `assets/think_bubble_template.png` 来自本插件需求中提供的图片。公开发布插件前，请确认图片的使用和再分发授权。
- `assets/kkz_think_bubble_template.jpg` 来自本插件需求中提供的可可子图片，同样应在公开发布前确认使用和再分发授权。
- `assets/fonts/NotoSansCJKsc-Regular.otf` 按 SIL Open Font License 1.1 分发，许可证见 `assets/fonts/LICENSE.txt`。
