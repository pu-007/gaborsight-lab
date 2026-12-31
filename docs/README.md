# Lab 文档目录

第一次使用，打开[在线 Demo](https://pu-007.github.io/gaborsight-lab/)，选「进入单图练习」。照着[单图训练](../README.md#单图训练)完成校准、作答和导出。也可以[在本地运行](../README.md#本地运行)。

## 做一次实验

- **先看懂画面**　[预览操作对照](training.md#预览操作对照)说明两个时段里条纹的位置。[全屏校准图解](training.md#全屏校准图解)演示如何对齐实体卡、填写视距。
- **完成单图**　[键盘操作](training.md#单图键盘操作)包括开始、重试和下载。按[单图复跑与下载复算](testing.md#复跑与下载复算)设置注册表与临时目录，核对两组合成记录的阈值和缺失原因。
- **更换任务**　从[五种模式](training.md#五种训练模式与长期记录)选择要辨别的特征。查看[三图侧向掩蔽](three-target.md)和[清晰图像](clear-image.md)的四题演示与完整实验，或在[实验配置](experiment-configuration.md)里调整参数。
- **保存记录**　用[历史中心](history.md)查看尝试和趋势。换设备前先读[备份与恢复](backup-and-restore.md)，了解旧版兼容范围、导入预览和只读限制。

## 看图与核对结果

[视觉科学画廊](https://pu-007.github.io/gaborsight-lab/gallery/)展示刺激图版、实验截图与阶梯轨迹。每项素材都有[固定来源与摘要](visual-gallery.md#素材来源授权固定提交与摘要)。早期预览截图可按[下方步骤](#复现预览截图)重建。

打开 [Gabor 跨平台复现](https://pu-007.github.io/gaborsight-lab/repro/)，从 12 组参数中选一组，比较三种浏览器后端与 Native 的灰度值。页面随主线站点提供。下载 JSON 后，按 `labCommit` 定位对应的 Lab 源码，再按[构建与复验步骤](pages.md#构建跨平台复现页)独立核对差异。

Lab 0.6.1 使用已发布的 Science 0.6.1。查[版本变更](changelog.md)了解数据兼容性，查[在线 Demo 说明](pages.md)核对部署版本和本地存储边界。Workspace 的[路线图](https://github.com/pu-007/gaborsight-workspace/blob/main/ROADMAP.md)列出已验证的能力与后续规划。

## 开发与验证

- 从[应用状态与恢复](application.md)了解一次尝试的生命周期。按[交互与视觉验收](testing.md)复跑，按[质量矩阵](quality-matrix.md)查找各模式的覆盖范围与已知限制。
- [4K 画布上的局部刺激](https://github.com/pu-007/gaborsight-workspace/blob/main/docs/feedback/01-frame-area.md)记录了早期接口在 2×2 窗口仍触发整帧像素上限的案例，以及局部输出接口的复测。
- [首页与实验大厅](home.md)记录各按钮的去向。[视觉设计系统](design-system.md)说明控件和布局规则，[视觉审计](visual-audit.md)保留历史反例与复验。
- [贡献指南](contributing.md)列出本地验证和文档要求。[发布手册](release.md)说明源码包检查，分发前请核对[第三方来源与许可](third-party.md)。

## 复现预览截图

首页与单图结果见[合成会话截图](../README.md#单图训练)，当前键盘与多视口采集步骤见[首页验证](home.md#验证)。下列命令在完整 Git 检出中，从固定的 Git 归档重建七张预览图和一张校准图。原图来自 [375f8df](https://github.com/pu-007/gaborsight-lab/commit/375f8df)，复跑选用 [3a73545](https://github.com/pu-007/gaborsight-lab/tree/3a73545b50529c45b1e2c7ed6fe3a71bc11937a9) 的[截图脚本](preview.mbtx)，该版改用回环 HTTP 采图。运行环境需要 WSL 内的 Linux 版 MoonBit、Python 3、Fontconfig、支持 WebP 的 ImageMagick 7 和 Chromium 所需的系统库，并确保 Linux 字体目录中有 Noto Sans、DejaVu Sans Mono 和 Noto Sans CJK SC。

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
