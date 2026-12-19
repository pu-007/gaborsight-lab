# Lab 文档目录

[首页与运行命令](../README.md) · [开发入口](../AGENTS.md) · [预览版 CI](https://github.com/pu-007/gaborsight-lab/blob/7d13bfc32299ba2c93044327cf60b8f85e7c260f/.github/workflows/ci.yml)

1. 先看[单目标、侧翼与时段交换](training.md#预览操作对照)，再读[五种训练模式与记录要求](training.md#计划中的五种训练模式)，区分当前预览与后续计划。
2. 再读[应用状态和适配器](application.md)，确认由谁生成刺激、计时、判定和持久化。
3. 修改 [Rabbita 视图](../cmd/web/main.mbt) 或 [状态](../cmd/web/preview.mbt) 时，按[交互与视觉验收](testing.md)执行。界面文字、DOM 断言、截图和物理测量分开报告。

## 复现预览截图

首页和训练文档的七张图来自本仓 `7d13bfc` 的[预览页面](../index.html)，只使用页面自带的 CSS 位置标记。下列命令从包含[截图入口](preview.mbtx)的仓库根目录运行。需要 WSL 内的 Linux 版 MoonBit、Python 3、Fontconfig、支持 WebP 的 ImageMagick 7 和 Chromium 所需的系统库。确保 Linux 字体目录中有 Noto Sans、DejaVu Sans Mono 和 Noto Sans CJK SC。

```sh
moon build
tools=$(mktemp -d /tmp/lab-tools.XXXXXXXX)
python3 -m venv "$tools/venv"
"$tools/venv/bin/python" -m pip install playwright==1.66.0
env -i HOME="$tools" PATH=/usr/bin:/bin LANG=C.UTF-8 \
  PLAYWRIGHT_BROWSERS_PATH="$tools/pw" \
  "$tools/venv/bin/python" -m playwright install chromium --only-shell
moonx docs/preview.mbtx "$tools"
```

入口使用 Playwright 配套的 Linux Chromium Headless Shell（本次为 160.0.8195.19）。采集进程只传入临时 `HOME`、Linux `PATH`、`LANG`、字体配置和浏览器安装目录，清空显示与调试变量。显式设置 `headless=True`，使用独立非持久上下文，结束时关闭。无头启动失败即停止，不连接桌面或个人浏览器。

1. 屏幕和视口均为 1440×900，DPR 1，缩放 100%。等待 `document.fonts.ready`，核对英文页眉使用 Noto Sans、等宽数字使用 DejaVu Sans Mono、中文标题使用 Noto Sans CJK SC。字体、浏览器或页面版本变化可能影响像素位置，先检查输出的字体名、图形区域坐标和原图。
2. 从本地 `index.html` 依次截取[初始单目标](images/preview/single.webp)、[点击「侧向掩蔽」后](images/preview/masked.webp)、[按 Tab 聚焦交换按钮并按 Enter 后](images/preview/swapped.webp)的视口 PNG（`full_page=False`）。[默认回归](../tests/preview.py)用 `focus()` 直接聚焦，采集 360 和 1200 像素宽的全页图，不能代替这次键盘操作和宽屏采集。
3. 以视口左上角为原点，按两栏图形区的外缘裁出 834×198 的对照图。首页图从任务选择区上方到交换按钮下方，保留键盘焦点框，尺寸为 928×510。脚本实测边界，检查三态位置一致。入库版本的两个起点分别为 `(303, 412)` 和 `(256, 257)`。页眉高度变化时，以本次输出的 `fields` 和 `controls` 坐标为准。
4. 脚本把原始 PNG 的裁图与浏览器直接截取的同一区域逐像素比对，再将三张原图和四张局部图编码为无损 WebP。`AE=0` 表示解码后与本次 PNG 一致。原始 PNG、`-ref.png` 参照图、裁切坐标和 WebP 保留在打印的独立目录，仓库图片不会被覆盖。

## 更新功能配图

复核新功能时，可推荐已打开检查、能说明操作或结果的截图，并注明适合放在首页还是具体步骤旁。只用脱敏的合成示例，另存原始证据。入库前压缩图片，在文档实际显示宽度检查文字和关键差异，补齐替代文本、图注、来源与复现步骤。需要精确比对的图保留原始像素。
