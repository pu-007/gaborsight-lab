# GaborSight Lab

[![Lab CI](https://github.com/pu-007/gaborsight-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pu-007/gaborsight-lab/actions/workflows/ci.yml)
[![Lab quality](https://github.com/pu-007/gaborsight-lab/actions/workflows/quality.yml/badge.svg?branch=main)](https://github.com/pu-007/gaborsight-lab/actions/workflows/quality.yml)
[![Lab Pages](https://github.com/pu-007/gaborsight-lab/actions/workflows/pages.yml/badge.svg?branch=main)](https://github.com/pu-007/gaborsight-lab/actions/workflows/pages.yml)
[![Mooncakes](https://img.shields.io/badge/Mooncakes-0.6.0-155d52)](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.6.0)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**在线体验（GitHub Pages）：<https://pu-007.github.io/gaborsight-lab/>** · [视觉科学画廊](https://pu-007.github.io/gaborsight-lab/gallery/) · [使用说明](docs/README.md) · [Mooncakes 0.6.0](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.6.0) · [GitHub Release v0.6.0](https://github.com/pu-007/gaborsight-lab/releases/tag/v0.6.0) · [0.6.0 发布源](https://github.com/pu-007/gaborsight-lab/tree/12fa03529962718606214f534bcd47a3a263fad4) · [Science](https://github.com/pu-007/gaborsight-science) · [在线 Demo 说明](docs/pages.md)

**GaborSight Lab** 是基于 MoonBit 和 [Rabbita](https://mooncakes.io/docs/moonbit-community/rabbita) 开发的实验性 Web 应用，面向成人弱视视觉感知训练、视觉实验教学和训练数据复核。它在本地浏览器里完成从实验配置、全屏校准、练习、正式作答，到中断恢复、结果估计、历史/趋势和备份恢复的完整流程。数据只保存在当前浏览器配置中，不上传个人记录。

视觉训练记录需要说明分数是怎样得来的。换一块屏幕，同样宽的条纹可能占据不同的视角。切换一次窗口，使用者可能只看到两个时段中的一个。如果只保存答对了几题，事后就无法区分观看条件变化、呈现中断和真正的辨别错误。

Lab 将画布尺寸、校准条件、题目计划和每次尝试关联起来。**同一道题可以有多次尝试，只有有效回答才改变难度。** 这也是一个可供 MoonBit 开发者参考的 Rabbita 实例：用消息驱动全屏与键盘交互，在独立绘制路径中呈现刺激，通过本地记录恢复任务。类似的处理方式也适用于限时辨别任务和在线实验教学。

| 使用场景 | 入口 | 可操作的内容 |
|---|---|---|
| 讲解两时段任务，检查屏幕尺度 | [默认入口](#本地运行) | 并排看位置示意图，交换时段，全屏确认卡宽和视距。不计时，不记录作答。 |
| 练习、作答、打断一题再恢复 | [单图训练](#单图训练) | 按时间顺序显示条纹，查看反馈、分频结果和可下载的历史。 |
| 开发自己的实验界面 | [应用状态](docs/application.md) · [回归方法](docs/testing.md) | 查看 Rabbita 如何处理页面事件，区分呈现失败、输入无效和保存失败。 |

[GaborSight Science](https://github.com/pu-007/gaborsight-science) 计算刺激、抽题计划和阶梯动作。Lab 决定这次呈现是否完整、按键是否有效、结果是否已保存。[GaborSight Workspace](https://github.com/pu-007/gaborsight-workspace) 记录两仓的设计取舍、失败样本和独立复验。

[本地运行](#本地运行) · [五种模式](#五种训练模式与协议) · [配置/历史/备份](#实验配置历史中心与本地备份) · [历史中心](docs/history.md) · [备份恢复](docs/backup-and-restore.md) · [在线 Demo](docs/pages.md) · [用途与限制](#用途与许可) · [贡献](docs/contributing.md) · [版本变更](docs/changelog.md)

## 五种训练模式与协议

| 模式 | 任务 | 演示与完整实验 | 阈值单位 | 说明 |
|---|---|---|---|---|
| 单图检测 | 两时段中选择出现 Gabor 的时段 | 单图练习/正式会话；配置预设可选标准或完整流程 | Michelson 对比度 | 几何阶梯，按空间频率保存 |
| 三图侧向掩蔽 | 两时段都有侧翼时，选择出现中心目标的时段 | 四题演示 + 三个独立完整协议（固定间距测中心对比度、固定对比度调间距、无侧翼对照） | Michelson 对比度或 λ | 侧翼间距完整实验是探索性估计 |
| 清晰图像 | 选择两个同几何 Gabor 中对比度较高的时段 | 四题线性演示 + 清晰图像完整实验 | 相对增量 Δ | 完整实验使用几何阶梯 |
| 移图 | 单时段判断中心 Gabor 相对两侧参考的偏移方向 | 四向单时段练习/正式会话 | 度（°） | 左/下与右/上映射到四个方向 |
| 拥挤与方向识别 | 判断 5×5 Tumbling E 阵列中心是否存在；或单独判断中心 E 开口方向 | 中心存在性两时段；开口方向为独立 4AFC 协议 | Michelson 对比度 | 方向识别使用独立协议 ID、存储键和导出 |

**演示不是正式测量。** 四题演示保留固定规则、原协议 ID 和 `estimator_unavailable` 缺阈值语义；完整实验与配置预设使用独立协议 ID、存储键、阶梯配置和结果字段，不能与演示混算。短阶梯（标准练习）定位为流程和教学配置；完整流程采用更长反转/有效上限配置，但模拟结果不等于临床测量。[训练与记录要求](docs/training.md)

**五种模式共用一条路径：** 在配置页选预设或自定义参数 → 保存配置与不可变快照 → 全屏校准（卡宽、视距、DPR/缩放）→ 练习（不写入正式记录）→ 正式作答（失焦、超时、重复按键和保存失败都保留原因）→ 结果与阈值/缺失原因 → 退出全屏查看历史、趋势与 JSON/CSV 导出 → 本地备份、只读导入和恢复。配置、历史、备份和恢复的契约分别见[实验配置](docs/experiment-configuration.md)、[历史中心](docs/history.md)、[备份与恢复](docs/backup-and-restore.md)。

![GaborSight Lab 首页（五种训练入口与当前会话状态），1440×900 合成无头截图。](docs/images/quality/single-1440x900-dpr1-entry.webp)

*首页同时提供五种训练模式的演示/完整入口和当前会话状态；截图由隔离无头 Chromium 用合成数据生成，不代表实机亮度或临床效果。*

## 课堂预览：对照中心目标与侧翼

初始目标在时段 01。下图是选择「侧向掩蔽」后，用 `Tab` 聚焦「交换时段顺序」并按 `Enter` 的结果。橙框标出键盘焦点。

[![侧向掩蔽预览中，时段 01 仅有侧翼，时段 02 的两个侧翼之间多了中心目标。交换按钮带有橙色焦点框。](docs/images/preview/swapped-controls.webp)](docs/images/preview/swapped.webp)

交换后，中心目标出现在时段 02，四个侧翼仍在原位。[查看操作前后对照](docs/training.md#预览操作对照) · [查看完整截图](docs/images/preview/swapped.webp)

## 在线体验

公开在线 Demo：<https://pu-007.github.io/gaborsight-lab/>（GitHub Pages，静态站点，记录只保存在当前浏览器本地）；视觉科学画廊：<https://pu-007.github.io/gaborsight-lab/gallery/>。P6 首页重构后以「探索视觉感知」为首屏主行动（开始快速体验/浏览实验模式）、三步首次使用指南、五种模式实验大厅与项目探索区组织，配合统一品牌导航、全局设计系统与深浅色主题；页脚与 `version.json` 仍显示 Lab/Science 版本、实际部署提交与源码/文档/第三方许可入口。静态站点由 `.github/workflows/pages.yml` 在检查、测试、画廊与 `/gaborsight-lab/` 子路径浏览器验证通过后部署；回退方式与数据边界见[在线 Demo 与 GitHub Pages](docs/pages.md) 与[视觉画廊](docs/visual-gallery.md)。

![GaborSight Lab P6 首页（1440×900 合成无头截图，含统一品牌导航与实验原理预览）](docs/images/online-demo-home.webp)

*P6 首页截图：1440×900、DPR 1 的隔离无头 Chromium 合成画面；顶部导航中的「视觉画廊」链接到 `/gaborsight-lab/gallery/`。实际部署提交、Lab 与 Science 版本见页脚；在线 Demo 由发布后的 `main` 构建，不与 Mooncakes `0.6.0` 源码包逐字节相同。*

## 本地运行

使用 [MoonBit](https://www.moonbitlang.com/download)（已验证 `moon 0.1.20261218`、`moonc v1.0.0-rc3`）、Node.js 和 Python 3。

~~~sh
git clone https://github.com/pu-007/gaborsight-lab.git
cd gaborsight-lab
moon update
moon tree
moon check --deny-warn
moon test --deny-warn
moon build
python3 -m http.server 4178 --bind 127.0.0.1
~~~

打开 <http://127.0.0.1:4178/>。修改 `.mbt` 后重新运行 `moon build` 并刷新。构建从 Mooncakes 解析 Science 0.6.0 和 Rabbita 0.18.0；`cmd/web/science_stamp.mbt` 记录经核验的依赖版本、解析方式和 ZIP 摘要。旧 0.1.0、0.2.0、0.3.0、0.4.0 与 0.5.0 会话保留只读查看入口（0.3.0 之前不含移图与拥挤模式）。

浏览器回归在 WSL Linux 或 Linux CI 中进行。使用 Python 虚拟环境安装 `playwright==1.66.0` 和 Chromium，运行 `python tests/preview.py`。也可用 `CHROMIUM_PATH` 指定 Linux Chromium 二进制文件。测试使用无头浏览器和隔离的临时配置。Linux/WSL 是构建、浏览器验证与 CI 的已验证平台；Windows 已记录 RC3 格式检查和构建，macOS 未验证，不作通过声明。[复跑与视觉检查](docs/testing.md) · [贡献与验证入口](docs/contributing.md)

[Mooncakes Lab 0.6.0 源码包](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.6.0) 已发布（2026-12-30，发布源 `12fa035`，注册表 ZIP SHA-256 `4dcd82a0…`），包含三图与清晰图像完整实验模式、对比敏感度接入和 Science `0.6.0` 依赖。公开[在线 Demo](https://pu-007.github.io/gaborsight-lab/) 由发布后的 `main` 构建，页脚与 `version.json` 记录实际部署提交；它包含首页首次使用引导与静态站点打包脚本，不与 Mooncakes `0.6.0` 源码包逐字节相同。[首发与安装范围](docs/release.md#首发与安装范围) · [在线 Demo 说明](docs/pages.md#版本来源与边界)

## 全屏校准：从页面尺寸换算到绘图像素

1. 在电脑上打开「全屏校准」，把宽 **85.60 mm** 的标准卡横放在屏幕前。拖动滑块或按左右方向键，让轮廓的左右外缘对齐卡片两边。
2. 按 `Tab`，输入眼睛到屏幕的距离（毫米），再按 `Tab`、`Enter`。看右下角绿色的「输入已确认」，核对卡宽和视距。
3. 换屏、调整缩放或移动座位后重新校准。点击「退出全屏」或按 `Esc` 会清空本次表单，回到预览。演示中已经保存的尝试仍保留各自的校准条件。

[![校准合成示例：页面和缓冲均为 1440×900，卡宽 428 CSS 像素对应 428 缓冲像素，视距为 500 毫米。](docs/images/confirmed.webp)](docs/images/confirmed.webp)

网页用 **CSS 像素**摆放卡片轮廓，画布用**缓冲像素**绘图。图中两者一一对应。若画布宽度变为页面宽度的两倍，同样的 428 CSS 像素就对应 856 个缓冲像素。把 428 直接交给计算库，画出的条纹就会用错尺度。示例数字只供复跑，请按自己的屏幕和坐姿重新量取。[宽屏校准图解](docs/training.md#全屏校准图解) · [换算与失效条件](docs/application.md#全屏校准输入)

## 单图训练

从首页选择「进入单图训练」，或打开 <http://127.0.0.1:4178/?mode=single&session=a>。恢复时使用同一个浏览器配置、地址和端口。两会话槽分别使用 2 和 4 cpd，阶梯从对比度 0.4 开始，几何乘数 0.5 与 2.0，范围 0.1–0.9；达到 2 次实际反转或 12 次有效试次时停止，历史保存在当前浏览器。

单图（几何步长）与移图/拥挤/方向识别（线性步长）阶梯都使用 Mooncakes Science 0.6.0 的公开 `staircase.Session`。每个有效回答记录请求动作、移动前后水平、是否移动与是否反转；计划与尝试同时保存 `step_domain` 会话配置、有效应答序列和可重放的估计状态。阈值取所用反转水平的 log10 几何均值，`log10_sd` 为样本 log10 标准差，至少需要 2 次反转。

### 用键盘走完一题

1. **练习。** 全屏确认校准后按两次 `Tab`，聚焦「开始单图练习」，按 `Enter`。练习有自己的抽题状态，不改变正式题号、连对次数或起始难度。
2. **观察。** 第一段 500 ms，灰色间隔 200 ms，第二段 500 ms。等提示出现，在 1,500 ms 内按 `1` 或 `2`。提前输入、按键连发和输入法组合键不算回答。这里的时间是程序设定，不是屏幕实测发光时间。
3. **正式作答。** 练习反馈后，焦点落在「开始正式单图」。按 `Enter` 开始。每次有效回答后查看正误、下一题对比度及阶梯状态。有效回答交给 Science `Session::respond`，Lab 记录返回的 `Transition`；连续正确三次降低，答错提高，达到 2 次实际反转或 12 次有效试次时停止。
4. **检查历史。** 会话停止后退出全屏，或在两次尝试之间选择「结束本会话」。用 `Tab` 和 `Enter` 展开尝试，下载 JSON、CSV，或切换到独立的会话 b。结果页显示阈值估计或具体缺失原因（如没有有效作答、尚未由阶梯规则停止、反转不足或边界命中主导）。[完整键盘路径](docs/training.md#单图键盘操作)

### 中断恢复：保留原题，分开记录每次尝试

[![早期恢复演示中，第 2 题的尝试 2 无效，尝试 3 仍是第 2 题。第 1 题已展开，CSV 按钮有橙色焦点框。](docs/images/single-session-history.webp)](docs/images/single-session-history.webp)

图来自[早期恢复演示](docs/testing.md#单图双会话和跨重启恢复)，用来读题号和尝试号，不是下方分频结果的截图。看第 2、3 行：两次的目标都在第一段，第一次中断，第二次才有有效回答。展开第 1 行还能看到视距、卡宽、作答前后游标和连对计数。

| 事件 | 应用处理 | 恢复时的检查项 |
|---|---|---|
| 呈现中失焦、迟帧或超时 | 保留一条无效尝试，不把它当作答错 | 计划、抽题状态和难度不变，重试用新尝试号 |
| 刷新前旧页已经保存失焦 | 新页读到待重试状态，保留 `FocusLost` | 不再追加进程中断 |
| 浏览器退出，重开时只读到未结算的呈现 | 按 `PageRestart` 恢复，在下次成功保存时写入 | 重新确认校准后重试原题，已答题不重计 |
| 作答后保存失败 | 保留待写入的记录，按 `Tab` 聚焦「重试保存」，再按 `Enter` | 重试的是写入，不是题目，不再次调整难度 |

恢复以**上一次成功保存的状态**为准，不能只看用户按了刷新还是关了浏览器。拒写与纯键盘重试另有早期固定源码回归。[恢复记录](docs/application.md#单图恢复记录) · [键盘保存回归](docs/testing.md#重试提示与键盘保存)

### 两组结果的阈值与缺失原因

下面是单图训练的合成下载样例。cpd 表示每度视角内的条纹周期数。

| 会话 | 空间频率 | 有效 / 无效 | 停止原因 | 阈值结果 |
|---|---|---|---|---|
| a | 2 cpd | 7 / 1 | `reversal_target`（达到 2 次实际反转） | 阈值 0.282843（log10 SD 0.212860，使用 2 次反转） |
| b | 4 cpd | 0 / 1 | `user_stopped`（使用者主动结束） | 阈值为 `null`，原因 `no_valid_responses` |

会话 a 从对比度 0.4 开始，有效回答依次为 0.4、0.4、0.2、0.4、0.4、0.4、0.2；反转为 0.2 和 0.4，几何均值 `sqrt(0.2 × 0.4) ≈ 0.282843`；中断那一行留在历史中，不参加阶梯更新。会话 b 没有有效作答，抽题与阶梯状态不变；退出全屏本身不等于主动结束。

[下载复算](docs/testing.md#复跑与下载复算)读取浏览器实际下载的四个文件，用独立脚本重放抽题、Science 阶梯选择、反转、停止原因与估计值，并逐次校验观看条件、无效尝试、重试和校准批次。

当前 `0.6.0` 依赖还调用已发布 Science `0.6.0` 的 `@photometry.contrast_sensitivity`，仅为单图检测和三图无侧翼对照的有效 Michelson 阈值显示并导出“对比敏感度（1/C）”，保留原 `threshold` 与单位不变，并明确标注不表示视力或临床结果。三图侧翼间距、清晰图像、移图与拥挤/方向识别不换算；缺失或非法阈值给出具体原因。结果页的对比敏感度段落为 `#contrast-sensitivity`，JSON/CSV 最后四列为 `contrast_sensitivity`、`contrast_sensitivity_unit`、`contrast_sensitivity_source`、`contrast_sensitivity_reason`。[对比敏感度边界](docs/application.md#对比敏感度展示的适用边界与依赖)

## 三图与清晰图像的完整实验模式

首页在四题演示之外提供三图三个完整实验入口和「进入清晰图像实验」。完整实验与演示使用不同的协议 ID、存储键、导出字段和停止规则，不能混在一起统计。

| 模式 | 协议 ID | 会话配置（Science `staircase.Session`，三下一上） | 阈值单位 |
|---|---|---|---|
| 三图实验 · 固定间距测中心对比度 | `triplet_center_contrast_2ifc_full_v1` | 线性，起始 0.4，范围 0.1–0.9，步长 0.1，反转目标 2，有效上限 12 | `michelson_ratio` |
| 三图实验 · 固定对比度调间距 | `triplet_flanker_spacing_2ifc_full_v1` | 线性，起始 3，范围 2–8，步长 0.5λ，反转目标 2，有效上限 12 | `lambda`（导出另含 `threshold_deg`） |
| 单图实验 · 三图匹配对照 | `triplet_unflanked_control_2ifc_full_v1` | 同中心对比度线性配置 | `michelson_ratio` |
| 清晰图像实验 | `clear_image_2ifc_full_v1` | 几何，起始 Δ 0.4，范围 0.02–1.0，乘数 0.8 与 1.25，反转目标 2，有效上限 12 | `relative_increment` |

![清晰图像完整实验结果页：有效 7 次，达到 2 次反转停止，阈值估计 0.357771（相对增量 Δ），下方是 7 条会话历史与导出按钮。](docs/images/full-clear-result.webp)

*清晰图像完整实验的真实无头截图（1440×900，DPR 1，合成校准 401 CSS px / 500 mm；7 次合成作答顺序为 对、对、对、错、对、对、对；脚本 `tests/full_modes.py` 由 `--quality 82` WebP 转换，见[完整模式测试](docs/testing.md#三图与清晰图像完整实验模式)。)*

完整模式从首页进入后使用同一校准、练习、作答、恢复、历史和 JSON/CSV 导出路径；练习不写入记录。导出包含可重放的 `staircase_config` 与阈值、`log10_sd`、反转数及缺失原因；零有效作答返回 `no_valid_responses`，不会生成数值阈值。**侧翼间距完整实验仅作探索性估计**：2–4λ 支持重叠与 0.5λ 步长的载波相位变化会混淆间距难度，不能解释为标准心理物理阈值或感受野大小；固定间距中心对比度与无侧翼匹配对照是主要可解释条件，详见 Science [三图侧向掩蔽说明](https://github.com/pu-007/gaborsight-science/blob/main/docs/lateral-masking.md)。原四题演示仍使用原协议 ID、四题固定规则与无阈值字段，可对照 [三图协议](docs/three-target.md) 和[清晰图像](docs/clear-image.md)。[完整模式记录与测试](docs/testing.md#三图与清晰图像完整实验模式)

![三图完整实验（固定对比度调间距）结果页：有效 7 次，达到 2 次反转停止，阈值估计 2.738613λ。](docs/images/full-spacing-result.webp)

*三图固定对比度调间距完整实验的合成结果截图（同一脚本与视口；JSON 同时给出 `threshold_deg`，CSV 含协议列与 `staircase_config_json`）。[三图协议](docs/three-target.md#完整实验模式与演示分开)*

## 移图与拥挤演示

默认构建首页提供「进入移图训练」「进入拥挤训练」与「进入拥挤方向识别」。移图在单时段呈现三个 6 cpd Gabor：两个参考固定在偏移轴的垂直方向，中间视标向四个方向之一偏移（0.2–1.5°，步长 0.1°，从 1.0° 开始，线性阶梯反转目标 2、有效试次上限 12）；左／下对应左键（← 或 1），右／上对应右键（→ 或 2），阈值单位 `deg`。拥挤在两时段各呈现 5×5 Tumbling E 阵列（视标 0.75°、中心距 1.275°、边缘间隔 0.525°，开口按试次循环右／下／左／上），中心格仅在目标时段有 E；中心对比度（Michelson，`Lmin = L0·(1−C)/(1+C)`）0.5 起，每步 0.1，范围 0.1–0.9，线性阶梯反转目标 2、有效试次上限 12，阈值单位 `michelson_ratio`。方向识别使用独立协议 `crowding_opening_direction_4afc_v1`、独立存储键和独立导出：单时段显示同向开口的 5×5 阵列，按方向键或 1/2/3/4（右/下/左/上）选择中心 E 开口，使用同样的线性对比度阶梯；JSON/CSV 记录正确开口、作答开口、键位映射和阈值。三者条件、向外取整布局和帧渲染由 Science 0.6.0 的 `moving_gabor` 与 `crowding` 包提供，Lab 保留校准、键盘、存储与宿主持久化，并都支持练习、会话历史、失焦/超时/重载恢复和 JSON/CSV 下载。[移图与拥挤回归](docs/testing.md#移图与拥挤回归)

## 实验配置、历史中心与本地备份

从首页训练入口旁的「实验配置」可进入配置页，选择快速演示、标准练习、完整流程或自定义实验。标准默认配置保持原有存储键、旧记录解释和导出格式；非默认配置在检查点中保存不可变 `config_snapshot`，并使用追加 `:cfg:<fingerprint>` 的独立存储键，不会覆盖或改变已有历史。配置页在已有会话时显示锁定快照，可点「新建配置（保留旧历史）」修改草稿；改草稿、切换预设或重新校准都不会改变过去记录的结果。[实验配置说明](docs/experiment-configuration.md)

[历史中心](docs/history.md)（`?view=history`）汇总当前检查点、长期归档快照以及经过校验的导入只读记录，支持按模式/协议/类型/状态/日期筛选、单次详情与阶梯轨迹、多次实验趋势与条件对照。读取自定义配置时从记录内的 `config_snapshot` 和归档键重建配置身份，不读取当前草稿；旧的 `:cfg:` 键也会被发现和归档；不同配置、校准或单位不会被强行合并到同一趋势，缺失阈值不补零。演示记录、旧版只读记录和探索性侧翼间距均有明确标记。

[本地备份与恢复](docs/backup-and-restore.md)（`?mode=backup`）导出包含当前槽位、长期归档记录和导入记录的 `gabor-sight-backup` v1 文件；导入先在浏览器内校验和预览，可取消，只写入只读导入命名空间，不覆盖实时训练槽位，重复导入幂等，校验失败原件隔离且不进入历史/趋势，写入中途失败会回滚。

![本地备份只读导入预览：2 条可验证记录、协议与阈值摘要，确认和取消按钮；确认前不修改本地存储。](docs/images/backup-preview.webp)

*本地备份页的只读预览截图（1440×900 合成夹具，`tests/backup_browser.py` 生成）；已存在、冲突、损坏和未验证原件不会覆盖已有的实时训练记录。*

## MoonBit 和 Rabbita 的分工

同一作者的 [TypeScript + Vue 初版](https://github.com/pu-007/gaborsight-archive) 已有五种训练模式。新旧应用都运行在浏览器里。初版有一条路径从呈现程序向训练页面传递结果时，[漏传了无效标记](https://github.com/pu-007/gaborsight-science/blob/main/docs/provenance.md)。现在每次尝试都保留有效性判断和中断原因，开发者能分开测试页面事件、作答规则和保存结果。

- **把输入交给状态判断。** MoonBit 枚举描述阶段，Rabbita 消息把按键、全屏变化和保存结果送给更新函数。上一道题迟到的回调不能推进新尝试。状态转移可用合成事件测试。
- **把绘制留给浏览器。** MoonBit 编译为 JavaScript，通过外部接口调用 Canvas、全屏、帧调度和本地存储。实验呈现由专门的绘制路径控制，普通页面更新不负责计算刺激。
- **让算法只写一次。** Science 在原生程序中检查的计算也能编译到网页。Lab 只把有效回答交给阶梯，再用返回的动作更新下一题。中断后重试沿用原计划，已经保存的回答不会因页面重载再提交一次。可以在浏览器外用 [Science 的内存示例](https://github.com/pu-007/gaborsight-science/blob/main/two_interval/commit.mbt.md)核对这一过程。

### 高分屏测试推动 Science 支持局部绘制

在设备像素比为 2 的宽屏测试中，1920×1080 的页面对应 3840×2160 的缓冲。旧接口为一个小目标请求整帧 8,294,400 个像素，超过 4,194,304 的上限。Lab 把这个输入交给 Science，后者增加了局部窗口接口，按全幅坐标计算位置和抖动。

跨仓复测先在中心贴入一个 2×2 的测试窗口，四点灰度码都为 218，背景为 188。再把窗口移到偏离中心的位置，检查抖动相位与贴图。单图训练实际准备 512×512 的局部帧。[跨仓复测](https://github.com/pu-007/gaborsight-workspace/blob/main/docs/feedback/01-frame-area.md)

### 自动回归与实际读图

校准成功的提示曾把操作区向上推了约 45 像素。按按钮名称点击两次，测试仍能找到正确按钮；手指停在原坐标，第二次点击却可能命中「重新校准」。现在回归会在同一位置连击，检查输入有没有丢失，并对照操作前后的焦点和画面。[问题记录 I-09](https://github.com/pu-007/gaborsight-workspace/blob/main/docs/verification/incidents.md)

Lab 的 JS 测试覆盖预览、校准、试次状态、发布包的局部帧、三图/清晰图像完整实验模式的梯度会话、校验和导出、实验配置/历史/备份数据契约及跨标签协调（当前 99 项，含对比敏感度换算、导出与备份兼容测试）。跨模块联合验收另由 `tests/integration_acceptance.py` 覆盖配置→实验→历史→导出、多次实验趋势、备份恢复、跨标签故障与旧版本兼容。浏览器回归在 Linux 无头 Chromium 中从首页走到训练、恢复和下载，分别检查 1440×900（DPR 1）与 1920×1080（DPR 2）的交互、焦点和画布；完整模式另做同源练习、首次正式作答与独立存储键的无头验证。实体尺寸、亮度和发光时序需单独测量。[浏览器回归](docs/testing.md#复跑与下载复算)

## 从预览到长期训练

| 模式 | 任务 | 当前范围 |
|---|---|---|
| 单图 | 选择出现 Gabor 条纹的时段 | 位置预览、练习、正式作答、Science 几何阶梯会话、阈值估计、恢复和导出 |
| 三图 | 在两段都保留侧翼时，选择含中心目标的时段 | 普通构建解析 Science 0.6.0，支持两套协议及无侧翼对照：四题演示与独立完整实验模式并存，后者使用线性 `staircase.Session`、反转/有效上限停止和阈值估计（λ 或 Michelson 对比度） |
| 清晰图像 | 选择两个同几何 Gabor 中对比度较高的时段 | 提供[固定参考的四题线性演示](docs/clear-image.md)与独立完整实验模式；完整模式对相对增量 Δ 使用几何阶梯会话（0.8/1.25，2 反转/12 有效）并报告对比度辨别阈值或明确缺失原因 |
| 移图 | 判断中心图案相对两侧参照物的偏移方向 | 单时段线性阶梯会话与阈值估计（deg）已实现，协议布局与帧渲染使用 Science `moving_gabor` |
| 拥挤 | 判断 E 视标阵列中是否有中心目标 | 两时段 5×5 阵列线性阶梯会话与阈值估计已实现，协议布局与帧渲染使用 Science `crowding` |
| 拥挤方向识别 | 判断中心 E 的开口方向 | 独立单时段 4AFC 协议、线性阶梯阈值估计（michelson_ratio）、独立存储键与导出已实现，使用 Science `crowding` 呈现 |

在[注册表构建与五模式验收](docs/testing.md#注册表构建与五模式验收)中，从同一首页进入五种模式；`0.6.0` 已补实验配置、历史/趋势、本地备份与恢复和跨标签保存协调，并依赖已发布 Science `0.6.0` 接入对比敏感度展示与导出。旧 0.5.0 记录仍由「查看 0.5.0 旧会话」只读打开。真实长期训练编排、实体设备亮度/时序、真实读屏和临床解释未验证；短协议仅作流程/教学，完整流程也不是医疗器械。[五种模式与训练数据](docs/training.md#五种训练模式与长期记录) · [三图协议与 Science 接口交接](docs/three-target.md) · [文档目录](docs/README.md) · [贡献](docs/contributing.md) · [版本变更](docs/changelog.md)

## 用途与许可

[MIT](LICENSE)。初版原创代码同样采用 MIT 许可，未复用旧应用的第三方素材。Rabbita 采用 Apache-2.0，分发构建包时应附相应许可及适用的版权声明，详见[第三方来源与许可](docs/third-party.md)。Lab 供研究、教学与训练辅助，不是医疗器械，不提供诊断或疗效保证。[实现边界](docs/application.md) · [贡献](docs/contributing.md) · [版本变更](docs/changelog.md)
