# GaborSight Lab

[在线 Demo](https://pu-007.github.io/gaborsight-lab/) · [视觉科学画廊](https://pu-007.github.io/gaborsight-lab/gallery/) · [Gabor 跨平台复现](https://pu-007.github.io/gaborsight-lab/repro/) · [本地运行](#本地运行) · [使用指南](docs/README.md)

GaborSight 是基于 MoonBit 的跨平台视觉心理物理学实验工具链。Lab 是交互式实验与教学应用，当前版本 0.6.1 使用已发布的 Science 0.6.1 计算库。

## 单图训练

**单图快速体验**　哪一段出现了条纹？试着连续答对三题，观察下一题的条纹变化。请准备支持全屏的桌面浏览器和一张宽 85.60 mm 的标准卡。

1. 在首页选「进入单图练习」。默认打开会话 a，使用「标准练习」。首页并排的两栏只示意位置，预览不计时、不采集作答。
2. 选「全屏校准」。调节滑块，让轮廓与实体卡左右两边对齐。输入眼睛到屏幕的距离（毫米），选「确认校准输入」。
3. 选「开始单图练习」。看完两个时段，等按键提示出现后，按 `1` 或 `2` 选择有条纹的一段。练习题不计入正式记录。
4. 选「开始正式单图」。每题答完看反馈，按 `Enter` 继续。对比度调整方向反转 2 次或有效作答达到 12 次时，会话自动停止。
5. 选「退出全屏查看历史与导出」。核对有效次数、停止原因和阈值或缺失原因。选「导出 JSON」保存整次会话，选「导出 CSV」逐行查看每次尝试。

记录只保存在当前浏览器，换设备前请先[备份](#实验配置历史中心与本地备份)。换屏、调整缩放或移动座位后，请重新校准。[校准图解与键盘操作](docs/training.md#全屏校准图解)

卡宽和视距用于几何校准。浏览器回调只记录软件时序，屏幕亮度和实际发光时间需要仪器测量。Lab 不是医疗器械，不提供诊断或疗效判断。如感不适请停止。

[![GaborSight Lab 首页预览和三步练习引导](docs/images/readme-home-1440.webp)](https://pu-007.github.io/gaborsight-lab/)

*首页的「进入单图练习」打开训练页。「试用校准」只演示校准步骤。*

### 从一次作答到阈值

单图会话 a 的条纹空间频率为 2 cpd（每度视角 2 个周期）。Science 生成 Gabor 条纹和时段计划。Lab 按顺序呈现刺激，把有效作答交给 Science 更新难度。默认从对比度 0.4 开始，连对三题降到 0.2，下一题答错就回到 0.4。失焦或超时会留下无效记录，阶梯停在原处。

![GaborSight Lab 单图训练结果：2 cpd 会话有效 7 次、无效 0 次，达到反转次数停止，阈值估计 0.282843。](docs/images/readme-result-1440.webp)

*合成示例中，7 次有效作答、0 次无效尝试，阈值估计为 0.282843，对比敏感度为 3.535534。两张图均取自 [`0db2a58`](https://github.com/pu-007/gaborsight-lab/tree/0db2a58472328058abbb7af893ebf5375ab56050)，使用隔离无头 Chromium、1440×900、DPR 1 和浅色主题。*

<details>
<summary>复现这组单图结果</summary>

截图使用合成输入，卡宽 401 CSS px、视距 500 mm。练习后依次答对、对、对、错、对、对、对。对比度在第 4 和第 7 次有效回答时改变调整方向。两个反转水平的几何均值给出阈值，log10 SD 为 0.212860。对比敏感度是检测阈值的倒数，不代表视力。

在 CSV 中筛选 `status` 为 `valid` 的行，对照 `contrast_before`、`contrast_after` 和 `transition_reversal`，再与 JSON 的 `result` 核对。

独立复算脚本使用浏览器下载的合成样本。会话 a 特意中断并重试一次，因此有 8 行、7 次有效作答，阈值与图中相同。会话 b 全部无效，`b.json` 的 `result.threshold` 为 `null`，`b.csv` 的 `threshold` 留空，两者的 `threshold_reason` 都是 `no_valid_responses`。按[单图复跑与下载复算](docs/testing.md#复跑与下载复算)设置 `MOON_WORK=off` 和私有临时目录 `TMPDIR`，联网核验 Science 来源后再复算。

</details>

## 五种训练模式与协议

在「实验大厅」可以从单图检测切换到以下四种模式。各协议分别保存配置、尝试和结果。[五种模式与按键](docs/training.md#五种训练模式与长期记录)

### 三图与清晰图像的完整实验模式

- **三图侧向掩蔽**　选出中心目标出现的时段。可固定侧翼间距调中心对比度、固定对比度调间距，或做无侧翼对照。间距变化会同时改变图案重叠和载波相位，间距结果仅作探索性估计。[三图协议](docs/three-target.md)
- **清晰图像**　两段都有条纹，选对比度较高的一段。完整实验估计相对增量 Δ。[清晰图像协议](docs/clear-image.md)

这两种模式的「四题演示」使用固定规则，不估计阈值。「完整实验」使用独立协议和自适应阶梯。配置页的「快速演示」「标准练习」「完整流程」是三种阶梯预设，有效作答上限分别为 4、12、30 次。完整实验也可能因反转不足而缺少阈值。[实验配置](docs/experiment-configuration.md#3-预设)

### 移图与拥挤演示

- **移图**　单个时段显示三个 Gabor，判断中心条纹相对于两侧参考的偏移方向。
- **拥挤与方向识别**　在 5×5 E 视标阵列中，判断哪个时段的中心有 E，或在单个时段辨认中心 E 的开口方向。两种任务独立记录和导出。

## 实验配置、历史中心与本地备份

「历史记录」按协议、配置、单位和校准条件区分趋势，缺失阈值保留原因。非默认配置会保存独立快照。早期固定源码的单图记录及 0.2.0 至 0.6.0 适用协议的会话保留原键，可只读查看和导出。[历史中心](docs/history.md) · [旧会话兼容范围](docs/backup-and-restore.md#兼容范围)

换设备或清除浏览器数据前，打开「备份与恢复」，选「备份本地记录」。导入会先预览并校验 JSON，确认后写入独立的只读历史。未完成的导入记录无法接着作答。重复导入同一记录会跳过已有项，写入失败时尝试回滚。[备份与恢复](docs/backup-and-restore.md)

训练与校准记录保存在当前浏览器的同源 `localStorage`，应用不会自动上传。在线站点与本地服务各有自己的记录。同一 GitHub Pages 账号下的项目共享源，请勿保存身份等敏感信息。静态托管方可能保留访问日志。[托管与数据边界](docs/pages.md#数据与隐私说明)

## 本地运行

准备 [MoonBit](https://www.moonbitlang.com/download)、Node.js 和 Python 3。已验证 `moon 0.1.20261218`、`moonc v1.0.0-rc3`。使用 [Lab 0.6.1 源码包](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.6.1)时，进入含 `moon.mod` 和 `index.html` 的目录，直接从构建步骤开始。要运行主线，先克隆仓库。

```sh
git clone https://github.com/pu-007/gaborsight-lab.git
cd gaborsight-lab
```

在仓库根目录构建并启动本地服务。

```sh
export MOON_WORK=off
moon update
moon tree
moon check --deny-warn
moon test --deny-warn
moon build
python3 -m http.server 4178 --bind 127.0.0.1
```

打开 <http://127.0.0.1:4178/>。修改 `.mbt` 后重新运行 `moon build` 并刷新。依赖见 [moon.mod](moon.mod)。在线 Demo 由 `main` 构建，实际提交和 Science 来源见 [version.json](https://pu-007.github.io/gaborsight-lab/version.json)。

### 复现预览截图

在 Linux 或 WSL 的 Python 虚拟环境中安装 `playwright==1.66.0` 和 Chromium，运行 `python -B tests/preview.py`。可用 `CHROMIUM_PATH` 指定 Linux Chromium。Windows 已验证 RC3 格式、构建和单测，macOS 待验证。[预览截图复现步骤](docs/README.md#复现预览截图)

## MoonBit 和 Rabbita 的分工

Lab 0.6.1 用 MoonBit 和 Rabbita 0.18.0 构建浏览器应用，负责校准、按键、Canvas 呈现、保存与导出。可复用计算库 [GaborSight Science 0.6.1](https://mooncakes.io/docs/pu-007/gaborsight-science@0.6.1) 由 Mooncakes 提供，负责刺激、试次计划、阶梯和估计。Science 的同一套源码可用于原生、JavaScript、Wasm 和 Wasm GC。[实现与验证](docs/application.md#依赖和分工)

Lab 适合用现成协议演示一题怎样影响下一题，再追溯每次尝试。需要自行编排实验流程时，可考察 PsychoPy 等成熟的通用实验设计套件。项目尚未完成同条件比较。

[Gabor 跨平台复现](https://pu-007.github.io/gaborsight-lab/repro/)可切换方向、频率和对比度，把浏览器中 JS、Wasm 和 Wasm GC 的灰度图逐像素与 Native 参考对照，下载 JSON 复算。页面随 `main` 站点提供，已发布的 Lab 0.6.1 源码包不含此页。[本地构建与复验](docs/pages.md#构建跨平台复现页)

Workspace 汇集[复现证据](https://github.com/pu-007/gaborsight-workspace)和[长期路线](https://github.com/pu-007/gaborsight-workspace/blob/main/ROADMAP.md)。

## 用途与许可

Lab 采用 [MIT](LICENSE) 许可。分发构建包时请附 Rabbita 的 Apache-2.0 许可与版权声明。同一作者的 TypeScript + Vue 初版保存在只读 [Archive](https://github.com/pu-007/gaborsight-archive)。[第三方来源与许可](docs/third-party.md) · [画廊图源与复现](docs/visual-gallery.md#素材来源授权固定提交与摘要)
