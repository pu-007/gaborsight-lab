# Lab 文档目录

[首页与运行命令](../README.md) · [开发入口](../AGENTS.md) · [主线 CI](https://github.com/pu-007/gaborsight-lab/blob/main/.github/workflows/ci.yml)

1. 打开[默认预览](../README.md#本地运行)，看[单目标、侧翼与时段交换](training.md#预览操作对照)和[全屏校准图解](training.md#全屏校准图解)。
2. [从首页进入单图训练](../README.md#单图训练)，按[键盘流程](training.md#单图键盘操作)走完练习、正式作答、恢复和导出，再[复算下载](testing.md#复跑与下载复算)。
3. 阅读[应用状态和适配器](application.md)与[五种模式与记录要求](training.md#五种训练模式与长期记录)。修改 [Rabbita 视图](../cmd/web/main.mbt) 或[预览状态](../cmd/web/preview.mbt)时按[交互与视觉验收](testing.md)执行。
4. [三图两种协议及 Science 接口交接](three-target.md)。
5. [清晰图像演示与完整实验](clear-image.md) · [注册表构建与五模式验收](testing.md#注册表构建与五模式验收) · [完整实验模式测试](testing.md#三图与清晰图像完整实验模式)。
6. [实验配置、训练预设与参数契约](experiment-configuration.md)。
7. [长期历史中心、趋势与归档](history.md)。
8. [本地备份、导入与恢复](backup-and-restore.md)：格式 v1、兼容版本、预览与回滚、存储适配接口和迁移限制。
9. [P2 质量矩阵与回归入口](quality-matrix.md)：跨模式交错、故障恢复、跨标签协调与负例、可访问性、多视口截图和未验证项。
10. [检查候选源码包、回查已发布版本或执行发布](release.md)。
11. [版本变更与兼容性](changelog.md)：已发布 `0.6.0` 的数据迁移、已知限制与发布后主线变更。
12. [贡献与开发入口](contributing.md)：本地验证、反例补充、数据与文档规则。
13. [第三方来源与许可](third-party.md)：MIT、Rabbita Apache-2.0、Science 依赖与截图来源。
14. [在线 Demo 与 GitHub Pages](pages.md)：公开静态站点、构建/部署门禁、子路径、版本来源、隐私边界与公网复验。
15. [视觉设计系统](design-system.md)：UI token、按钮/表单/提示、历史/备份/结果页规范、深浅色模式、科学边界与样式加载和打包验证。
16. [首页与实验大厅](home.md)：首页信息架构、品牌导航、五模式卡片、入口映射、视觉画廊入口与首页浏览器验收。
17. [视觉科学画廊](visual-gallery.md)：`/gaborsight-lab/gallery/` 的固定提交素材、内容结构、品牌更新与子路径验证。
18. [P6 独立视觉审计与布局门禁](visual-audit.md)：基线问题、复现截图、独立布局/焦点/对比度/响应式门禁与未验证边界。

## 复现预览截图

新版首页及结果见[首页实拍](../README.md)，当前键盘与多视口采集步骤见[首页验证](home.md#验证)。下列命令在完整 Git 检出中，从固定的 Git 归档重建七张预览图和一张校准图。原图来自 [375f8df](https://github.com/pu-007/gaborsight-lab/commit/375f8df)，复跑选用 [3a73545](https://github.com/pu-007/gaborsight-lab/tree/3a73545b50529c45b1e2c7ed6fe3a71bc11937a9) 的[截图脚本](preview.mbtx)，该版改用回环 HTTP 采图。运行环境需要 WSL 内的 Linux 版 MoonBit、Python 3、Fontconfig、支持 WebP 的 ImageMagick 7 和 Chromium 所需的系统库，并确保 Linux 字体目录中有 Noto Sans、DejaVu Sans Mono 和 Noto Sans CJK SC。

```sh
capture_dir=$(mktemp -d /tmp/lab-capture.XXXXXXXX)
git archive --output "$capture_dir/source.tar" 3a73545b50529c45b1e2c7ed6fe3a71bc11937a9
tar -xf "$capture_dir/source.tar" -C "$capture_dir"
cd "$capture_dir"
moon build
tools=$(mktemp -d /tmp/lab-tools.XXXXXXXX)
python3 -m venv "$tools/venv"
"$tools/venv/bin/python" -m pip install playwright==1.66.0
env -i HOME="$tools" PATH=/usr/bin:/bin LANG=C.UTF-8 \
  PLAYWRIGHT_BROWSERS_PATH="$tools/pw" \
  "$tools/venv/bin/python" -m playwright install chromium --only-shell
moonx docs/preview.mbtx "$tools"
```

脚本在 `127.0.0.1` 临时端口提供入口、样式和构建出的 JS，采集结束后关闭服务。字体检查需要同源 HTTP，见[Chromium 148 对照](testing.md#字体采集与本地来源)。

入口使用 Playwright 配套的 Linux Chromium Headless Shell（本次为 160.0.8195.19）。采集进程只传入临时 `HOME`、Linux `PATH`、`LANG`、字体配置和浏览器安装目录，清空显示与调试变量。显式设置 `headless=True`，使用独立非持久上下文，结束时关闭。无头启动失败即停止，不连接桌面或个人浏览器。

1. 屏幕和视口均为 1440×900，DPR 1，缩放 100%。等待 `document.fonts.ready`，核对英文页眉使用 Noto Sans、等宽数字使用 DejaVu Sans Mono、中文标题使用 Noto Sans CJK SC。字体、浏览器或页面版本变化可能影响像素位置，先检查输出的字体名、图形区域坐标和原图。
2. 从本地 `index.html` 依次截取[初始单目标](images/preview/single.webp)、[点击「侧向掩蔽」后](images/preview/masked.webp)、[按 Tab 聚焦交换按钮并按 Enter 后](images/preview/swapped.webp)的视口 PNG（`full_page=False`）。[默认回归](../tests/preview.py)用 `focus()` 直接聚焦，采集 360 和 1200 像素宽的全页图，不能代替这次键盘操作和宽屏采集。
3. 以视口左上角为原点，按两栏图形区的外缘裁出 834×198 的对照图。首页图从任务选择区上方到交换按钮下方，保留键盘焦点框，尺寸为 928×510。脚本实测这两处区域的边界，核对三个预览状态的位置一致。本版两处裁切起点分别为 `(303, 425)` 和 `(256, 270)`；[旧版](https://github.com/pu-007/gaborsight-lab/tree/7d13bfc32299ba2c93044327cf60b8f85e7c260f)没有全屏入口，两处都比本版高 13 像素。实际复现时，请以本次输出的 `fields`、`controls` 和 PNG 为准。
4. 脚本在另一个独立的浏览器上下文中，按[图解的键序](training.md#全屏校准图解)通过键盘请求原生全屏。本次使用一组示例数据：卡宽 428 CSS px、视距 500 mm。脚本用方向键调节卡宽滑块，再输入视距。接着确认根元素 `HTML` 已全屏、确认按钮有焦点，并在截图前后核对画布尺寸和确认结果（显示 428 缓冲像素）。这一步在 WSL Linux 的无头 Chromium 160.0.8195.19（Playwright 1.66.0）里模拟 1440×900、DPR 1 的宽屏浏览器环境，调用的是 Chromium 自带的全屏接口，未测实机全屏、实体尺寸、光度或时序。
5. 脚本把四张裁图和浏览器直接截取的同一区域逐像素比对，再将全部八张图编码为无损 WebP；`AE=0` 表示解码后与本次 PNG 一致。原始 PNG、`-ref.png` 参照图、裁切坐标和 WebP 都会保留在脚本输出的独立目录里，不会覆盖仓库图片。

下表记录仓内插图的原始文件大小，单位为字节。`single`、`masked`、`swapped` 依次对应初始、掩蔽、交换三个预览状态，`confirmed` 是[校准确认画面](images/confirmed.webp)。复跑时字体和浏览器版本可能改变文件大小，以画面与裁切比对结果为准。

| 文件名 | 尺寸（像素） | PNG | WebP |
|---|---|---:|---:|
| single | 1440×900 | 55210 | 21856 |
| masked | 1440×900 | 58290 | 23632 |
| swapped | 1440×900 | 59062 | 24180 |
| single-fields | 834×198 | 2967 | 994 |
| masked-fields | 834×198 | 5558 | 2170 |
| swapped-fields | 834×198 | 5329 | 2128 |
| swapped-controls | 928×510 | 21380 | 9176 |
| confirmed | 1440×900 | 85446 | 35200 |

## 更新功能配图

复核新功能时，可推荐已打开检查、能说明操作或结果的截图，并注明适合放在首页还是具体步骤旁。只用脱敏的合成示例，另存原始证据。入库前压缩图片，在文档实际显示宽度检查文字和关键差异，补齐替代文本、图注、来源与复现步骤。需要精确比对的图保留原始像素。
