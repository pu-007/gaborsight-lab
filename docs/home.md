# 首页与实验大厅

[文档目录](README.md) · [训练与应用状态](application.md) · [交互与视觉验收](testing.md) · [五种模式与记录要求](training.md)

从首页可直接进入单图练习，或在实验大厅选择模式、协议和配置。预览只说明刺激位置，正式任务在全屏校准确认后启动。

## 页面结构

1. **统一品牌导航**（`cmd/web/home_view.mbt`）
   - 品牌：Gabor 纹理标记 + `GaborSight Lab` + “视觉心理物理实验平台”。
   - 主导航：实验大厅、历史记录、备份与恢复、视觉科学画廊、使用说明、GitHub。
   - 桌面端横向展示；宽度 ≤ 860px 时折叠为原生 `<details>`「导航菜单」。P6.1 通过 `home_view.mbt` 内的幂等 FFI 监听实现菜单 Esc 收起并还焦、点外部/跳转收起与页内跳转聚焦 `#modes-title`，不新增脚本文件、不产生横向滚动。
   - 正式实验全屏（`calibration_view`）不渲染首页导航，只保留实验标题与退出全屏。
2. **首屏**
   - P6.1 标题“探索视觉感知”（桌面 57.6px、字距 −0.02em），删去重复的平台/技术栈眉题与副标题，只保留一句任务“观察两个时段，找出有条纹的那一段。”及“需全屏校准 · 记录仅存本地 · 如感不适请立即停止”提示。
   - 主按钮“进入单图练习”进入现有单图训练 `?mode=single&session=a`，保留真实校准、练习、正式作答与保存路径，不跳过校准、不伪造结果。
   - 次按钮“选其他模式”定位到实验大厅。
   - 右侧保留“实验原理预览”：单目标检测 / 侧向掩蔽切换、双时段对照、交换时段顺序、全屏校准入口（名为“试用校准”）；标注“示意 · 不计时 · 不保存”。
   - 当前选中协议同时使用 `disabled`、`aria-pressed="true"` 和“当前”文字标记，不只依赖颜色。
3. **首次使用指南**（`.first-visit.gs-guide`）
   - 三步：01 选择实验、02 校准屏幕、03 完成作答并查看结果。
   - 保留非医疗/不适停止提示、本地存储与托管日志边界、设备要求。
   - 长说明折叠为原生 `<details>`：五种模式与演示/完整实验区别、为什么需要校准、设备要求与数据边界。
   - 原“一排不同宽度按钮”改为一行普通文字链接。
4. **实验大厅**（`#modes`）
   - 五种模式卡片：单图检测、三图实验、清晰图像、移图实验、拥挤实验。
   - 每张卡片包含编号、范式标签、刺激示意图、名称、一句话任务说明、主要实验入口与配置/协议入口。
   - 桌面端 3 + 2 均衡布局（CSS 6 列网格，前三张各跨 2 列，后两张各跨 3 列），避免末行孤立空白；≤1099px 改为 2 列、最后一张通栏；≤760px 单列。
   - 卡片视觉为示意图形，不是可计时/可保存的实验刺激；真正的刺激仍由 Science 0.6.1 渲染。
   - 三图实验：主按钮“进入三图实验 · 中心对比度”指向完整中心对比度协议；用局部 `<details class="gs-protocols gs-triplet-details">` 按「中心对比度 / 侧翼间距（探索性）/ 无侧翼对照」三组展开，每组「演示 4 题 / 完整实验 / 配置」三个动作，可访问名称含组名；桌面详情跨栏置于首排三卡之下，窄屏在卡下展开，并保留“侧翼间距为探索性估计”说明。协议链接桌面 36px、窄屏/粗指针 44px 高、间距 20px；共享页头深/浅色默认、hover、focus-visible、active 对比度均 ≥4.5:1。
   - 清晰图像区分“进入清晰图像实验”（完整自适应）与“进入清晰图像演示”（四题）。
   - 拥挤实验区分中心存在性（两时段）与开口方向识别（独立 4AFC 协议）。
5. **项目探索**
   - Science 科学计算库、视觉设计与品牌画廊、项目故事与开发过程。
   - 顶部导航和项目探索共用[视觉画廊入口](#视觉画廊接入位置)。
6. **页脚**
   - 保留原有非医疗声明、Lab/Science 版本、部署提交、源码/使用说明/第三方许可链接与本地存储/托管日志边界。

## 入口映射

旧首页训练链接墙的 21 个公开入口全部保留，URL 与查询参数不变；P6.1 把训练/结果页的 `nav.training-entry` 改为折叠的 `<details>`「切换实验与设置」（默认 0 个可见链接，展开后 23 条：入口、12 训练模式、8 配置，含返回/历史/备份与当前模式标记），新会话统一显示紧凑空态。旧首页“快速操作”与页眉链接映射如下：

| 旧入口 / 文案 | 新位置 | 目标 URL |
|---|---|---|
| `开始单图体验` | 首屏主按钮“进入单图练习” | `?mode=single&session=a` |
| `选择快速演示或完整流程` | 单图检测卡片“实验配置 · 单图检测” | `?mode=single&session=a&configure=1` |
| `进入单图训练` | 单图检测卡片主按钮（原文案保留） | `?mode=single&session=a` |
| `三图 · 固定间距测中心对比度` / `三图实验 · 固定间距测中心对比度` | 三图主按钮“进入三图实验 · 中心对比度”+ 协议面板「中心对比度」 | `?mode=triplet&protocol=contrast&session=a` / `contrast-full` |
| `三图 · 固定对比度调间距` / `三图实验 · 固定对比度调间距` | 三图协议面板「侧翼间距（探索性）」 | `?mode=triplet&protocol=spacing&session=a` / `spacing-full` |
| `单图 · 三图匹配对照` / `单图实验 · 三图匹配对照` | 三图协议面板「无侧翼对照」 | `?mode=triplet&protocol=control&session=a` / `control-full` |
| `进入清晰图像演示` | 清晰图像卡片次按钮（原文案保留） | `?mode=clear&session=a` |
| `进入清晰图像实验` | 清晰图像卡片主按钮（原文案保留） | `?mode=clear-full&session=a` |
| `进入移图训练` | 移图实验卡片主按钮（原文案保留） | `?mode=moving&session=a` |
| `进入拥挤训练` | 拥挤实验卡片主按钮（原文案保留） | `?mode=crowding&session=a` |
| `进入拥挤方向识别` | 拥挤实验卡片次按钮（原文案保留） | `?mode=crowding-direction&session=a` |
| `实验配置 · 单图检测` | 单图检测卡片可见配置链接 | `?mode=single&session=a&configure=1` |
| `实验配置 · 清晰图像实验` | 清晰图像卡片“实验配置”折叠面板 | `?mode=clear-full&session=a&configure=1` |
| `实验配置 · 移图训练` | 移图实验卡片“实验配置”折叠面板 | `?mode=moving&session=a&configure=1` |
| `实验配置 · 拥挤训练（中心存在性）` / `实验配置 · 拥挤方向识别` | 拥挤实验卡片配置行（可展开为折叠面板） | `?mode=crowding…` / `?mode=crowding-direction…` |
| 三图三个配置链接 | 三图协议面板各组「配置」按钮（可访问名称含组名） | `?mode=triplet&protocol=…-full&session=a&configure=1` |
| `备份与恢复` | 顶部导航、指南文字链接、训练页折叠「切换实验与设置」 | `?mode=backup` |
| `历史中心`（页眉） | 顶部导航“历史记录”；页面标题仍为“历史中心” | `?view=history` |
| `查看历史与趋势` | 首次使用指南文字链接 | `?view=history` |
| `导入或导出备份` | 首次使用指南“备份与恢复” / 顶部导航 | `?mode=backup` |
| `使用说明（GitHub）` | 顶部导航“使用说明” + 指南文字链接 | README（GitHub） |
| `Science ↗`（页眉） | 项目探索“Science 科学计算库” + 页脚 | `https://github.com/pu-007/gaborsight-science` |

旧版本只读入口与深链接保持不变，仍由 `cmd/web/main.mbt` 原路由处理：`?history=legacy`、`?history=triplet-source`、`?history=registry-020|030|040|050`、`?view=history`、`?mode=backup`、各 `?mode=...&session=a|b` 与 `&configure=1` 配置页。训练页面的会话 a/b、旧版本“查看旧会话”链接、配置摘要与历史/导出功能未改动。

## 视觉与设计令牌

`home.css` 限定在 `.gs-home` 与 `.gs-site-header` 作用域，消费公共变量并提供 fallback：

`--gs-paper` · `--gs-surface` · `--gs-ink` · `--gs-muted` · `--gs-primary` · `--gs-border` · `--gs-accent` · `--gs-radius` · `--gs-focus`

- 暖白 `#F3F0E7`、纸面 `#FBF9F2`、深墨 `#101826`、深绿 `#155D52`、青色 `#2FB5B2`、琥珀 `#E7A33C`。
- 首页仅实验大厅使用带细边框和顶部强调线的模式卡片；首屏、指南、项目探索保持开放版式与分隔线，不堆叠玻璃卡片。
- 真实 Gabor 纹理用于品牌标记、预览刺激与模式示意图；不使用 emoji 图标、紫色渐变或发光描边。
- 所有可交互元素具备 hover、focus-visible、active、disabled/selected 状态；聚焦轮廓使用 `--gs-focus` fallback。
- `prefers-color-scheme: dark` 下提供低眩光的深墨绿配色，仍消费同名公共变量 fallback；全局 token 由 P6-B 的 `ui-tokens.css` 提供，首页、训练、配置、历史与备份统一跟随主题（校准测量区域固定浅色测量调色板）。

## 视觉画廊接入位置

`cmd/web/home_catalog.mbt` 的 `home_gallery_href` 为 `./gallery/`。在 Pages 项目子路径下，导航和项目探索都指向 `/gaborsight-lab/gallery/`。[画廊资产与复现](visual-gallery.md) · [站点文件清单](pages.md#静态站点内容)

## 截图对照

[新版首页和单图结果](../README.md)使用隔离无头 Chromium 和合成数据。早期导航、引导、深色与窄屏布局见 [P6 首页对照图库](https://github.com/pu-007/gaborsight-lab/tree/02cbff04b7c4024aec1ef24fbbc688f70ac1f7a0/docs/images/home)。当前界面可用下方命令采集。

## 验证

新增/更新的自动化：

- `cmd/web/home_wbtest.mbt`：保留全部 21 个公开训练/配置/备份 URL 且标签与 URL 无重复。
- `cmd/web/home_fix_wbtest.mbt`：P6.1 三组协议标题/动作/9 URL 唯一性、渲染后的新文案/键位与 `#modes-title` 可聚焦标题。
- `tests/home_fix_browser.py`：P6.2 专测（12/12，`HOMEFIX_OK`）覆盖布局/折叠/三图目标尺寸、菜单 Esc/外部/跳转与跨页聚焦、深浅色六项四态对比度、桌面 32px 与 390 粗指针 44px 尺寸；新增菜单 `focusin` 离焦即关闭且不抢焦（2 视口×首页/训练×浅深×正反 16 组）、390/720 三图详情 DOM 与视觉顺序一致及断点切换保留展开与焦点、1440/1920 移图与拥挤各跨三列且右缘贴齐、20 个唯一地址×4 视口真实点击（80/80）、390 粗指针触摸内缘 36/36 与间隙中点 6/6、相邻外侧点 27/27 为浏览器触摸吸附而非 DOM 串路、独立 CTA 33/38 个尺寸（桌面≥32、粗指针/窄屏≥44）。
- `tests/home_browser.py`：独立本地 HTTP + 无头 Chromium，覆盖 1440×900 DPR1、1920×1080 DPR2、1280×720、1024×768、390×844、200% 缩放等效视口（720×450 DPR2）与 `prefers-color-scheme: dark`；验证预览切换/交换、键盘焦点、三图协议展开、刷新与前进后退、全屏隐藏导航、窄屏菜单、卡片对齐与无横向滚动，并输出截图与 `report.json`。
- `tests/preview.py`、`tests/calibration.py`：验证原有预览/校准确认流程；P6.2 改为按页面上下文区分入口按钮（首页 `main.gs-home` 内 `#enter` 名称精确为按钮「试用校准」，训练页为「全屏校准」，断言数量 1、tag 为 BUTTON、无模糊或另一名称），先聚焦再真实按 Enter 进入全屏，保留 Esc 还焦、重入与失焦清空；listener 计数计入持久共享 header 的 Escape 监听；`queued_change` 重入允许浏览器原生退全屏后的 `card-width`/`enter` 两个真实焦点目标。`preview.py` 在 P6.2 候选上 exit 0 / `PREVIEW_OK`（283 项证据）；校准界面、选择器与刺激不变。
- `tests/quality_a11y.py`：首页 AX 断言更新为“主导航 / 探索视觉感知 / 进入单图练习 / 试用校准”，训练页面验证折叠 `nav.training-entry` 23 条链接默认 0 可见与紧凑空态。
- `tests/public_demo.py` 检查首页入口、页脚、站点资源与本地子路径。默认构建和源码包构建共 33 项，Pages 加入 8 项复现资产后共 41 项。见[静态站点内容](pages.md#静态站点内容)。
- `tests/gallery_site.py` 核对实际站点的画廊、17 项资产与 FIG.04 复现入口。
- `tests/visual_audit_gate.py` 检查布局、焦点、对比度、交互目标尺寸和折叠状态，详见[独立视觉审计](visual-audit.md)。

训练页的折叠导航、结果焦点、显示条件和协议说明见[训练回归](testing.md#p6-视觉首页画廊与独立布局门禁)。历史配图的固定版本和裁切坐标见[截图复现](README.md#复现预览截图)。

本地运行：

```sh
moon fmt --check
moon check --target js --deny-warn
moon build --target js
moon test --target js --deny-warn
moon info --target js
python3 -B tests/home_browser.py
python3 -B tests/home_fix_browser.py
```
