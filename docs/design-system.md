# GaborSight Lab 视觉设计系统

[文档目录](README.md) · [应用状态](application.md) · [历史中心](history.md) · [备份与恢复](backup-and-restore.md) · [测试入口](testing.md)

本页说明 P6-B 建立的全局视觉基础：色板、字体层级、间距、按钮与表单控件、提示和状态、深色模式，以及配置、历史、备份和训练结果页的统一规则。首页结构与导航内容由独立的首页工作流维护；本层提供它也会复用的 token 和基础控件样式。

设计目标是**专业、精致、简洁的科学实验工具**：清晰的层级、稳定的控件尺寸、可读的数字与单位、明确的可用/禁用状态，以及不干扰测量区域的主题切换。

## 1. Token 层（`ui-tokens.css`）

`ui-tokens.css` 是唯一的颜色、字体、间距和圆角来源，不引用远程字体、图片或 CDN。`lab.css` 和 `history.css` 在文件首行通过相对导入使用它：

```css
@import url("ui-tokens.css");
```

### 1.1 约定基础变量

| 变量 | 浅色 | 深色 | 用途 |
| --- | --- | --- | --- |
| `--gs-paper` | `#F3F0E7` | `#0E1417` | 页面底色（暖纸 / 深色纸面） |
| `--gs-surface` | `#FFFDF9` | `#151F23` | 卡片、输入框、面板 |
| `--gs-ink` | `#101826` | `#EAF1EE` | 主文字（深墨） |
| `--gs-muted` | `#4F5D64` | `#A6BAB4` | 说明文字、标签 |
| `--gs-primary` | `#155D52` | `#45C2B9` | 主操作、链接（品牌深绿 / 深色青绿） |
| `--gs-border` | `#D8D1C1` | `#2A3E43` | 分隔线、卡片边框 |
| `--gs-accent` | `#2FB5B2` | `#5AD0C9` | 青色强调（只用于装饰、焦点外圈背景或图形，不单独承担文字） |
| `--gs-radius` | `10px` | `10px` | 默认圆角 |
| `--gs-focus` | `#A44A1D` | `#FFC38B` | `:focus-visible` 轮廓（浅色琥珀棕 / 深色浅琥珀） |

品牌起点为暖纸 `#F3F0E7`、深墨 `#101826`、深绿 `#155D52`、青色 `#2FB5B2` 和琥珀 `#E7A33C`。可读性所需的衍生色阶：

- 表面：`--gs-surface-2`、`--gs-surface-3`，以及深色下的更暗纸面 `--gs-paper-2`。
- 主色：`--gs-primary-strong`（悬停/按下）、`--gs-primary-soft`（选中/柔和背景）、`--gs-on-primary`（按钮文字）。深色模式主按钮改为浅青绿底配深墨字，保证白字对比度不下降。
- 语义状态：`--gs-ok-*`、`--gs-warn-*`、`--gs-bad-*`、`--gs-info-*`，每组包含 `-ink` / `-bg` / `-border`，深色模式单独校准。
- 图表：`--gs-grid`、`--gs-chart-1` … `--gs-chart-6`（只作填充/线条，标签始终使用 ink/muted）。

### 1.2 版式与数字策略

- 字体栈：`system-ui, -apple-system, "Segoe UI", "Noto Sans", "Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif`；中文与英文系统字体均有回退。
- 等宽：`ui-monospace, "SFMono-Regular", "Cascadia Mono", "DejaVu Sans Mono", Consolas, "Liberation Mono", monospace`，用于时间戳、卡片来源、配置摘要值和 SVG 坐标标签。
- 字号层级：`0.8125rem`（小标签）、`0.875rem`（控件/正文辅助）、`0.9375rem`（正文段落）、`1rem`、`1.125rem`、`1.25–1.5rem`（章节标题）、`1.6–2.15rem`（页面标题，流式缩放）；行高 1.22 / 1.4 / 1.55。
- **数字策略**：数值输入（`inputmode="decimal"`）、日期、历史统计、表格、配置摘要、备份统计和结果指标统一使用 `font-variant-numeric: tabular-nums` 与 `font-feature-settings: "tnum" 1`，保证列对齐与扫描不跳动。
- 长协议名、哈希和来源键使用 `overflow-wrap: anywhere`，不撑破窄屏或卡片。

### 1.3 间距、圆角与阴影

- 间距以 4/8px 为基础：`--gs-space-1` 到 `--gs-space-16` 分别为 4/8/12/16/20/24/32/40/48/64px。
- 圆角：`--gs-radius-sm: 6px`（徽标、小标记）、`--gs-radius: 10px`（按钮、输入框、面板内块）、`--gs-radius-lg: 14px`（卡片/主要分区）、`--gs-radius-xl: 18px`（全屏面板）。
- 边框 1px；极轻阴影 `--gs-shadow-xs` / `--gs-shadow-sm` 只用于突出主要面板和结果卡，避免厚重投影、渐变和夸张动效。控件不使用 transform 动画。

## 2. 组件系统

### 2.1 按钮

| 类型 | class | 外观与用途 |
| --- | --- | --- |
| Primary | `primary` | 深绿实底（深色为浅青绿实底配深墨字），用于当前视图的主要操作：保存并进入训练、确认导入、确认校准、开始练习/正式、退出全屏查看历史。 |
| Secondary | 默认或 `secondary` | 浅色面板底 + 清晰边框，用于返回、重新校准、配置、取消、导出、继续等普通操作。 |
| Tertiary | `tertiary` | 透明底文字按钮，用于恢复默认配置这类低强调操作。 |
| Danger | `danger` | 柔和红底 + 红字边框，仅用于“结束本会话”等确实破坏当前流程的操作。取消导入、关闭提示不使用危险样式。 |

统一规则：

- 基础高度 `--gs-control-h: 44px`，主要操作 44–48px；同组普通按钮高度统一。
- 左右内边距统一为 `16px`（tertiary 为 12px）；文本过长时按钮可增高，不出现同排高低不齐。
- 按钮允许自然换行，窄屏整行布局；不强制所有按钮等宽，仅配置预设网格、成对操作等语义场景等宽或等网格。
- 图标/文字通过 inline-flex 垂直居中；不使用大量胶囊、厚阴影或渐变。
- 状态：`hover`、`active`、`:disabled`、`[aria-disabled="true"]` 都有独立样式；禁用态保留可读原因文本（例如配置错误、缺少导入记录、窗口过小），不通过隐藏或仅降低透明度表达。
- 键盘焦点：`:focus-visible` 使用 3px 实线 `--gs-focus`、3px 偏移，按钮、链接、输入、下拉、`summary`、滑块和程序聚焦的结果卡都可见。`#enter`、`#confirm`、`#trial-history`、配置主按钮均有自动化验证。

### 2.2 输入框、选择器与表单

- 输入框、下拉和按钮统一 `min-height: 44px`、圆角 10px；输入框与按钮并排时基线对齐。
- 表单字段按“标签 + 单位 + 控件 + 就近错误 + 范围/默认值/帮助”的节奏排列；错误提示紧贴对应输入框（在帮助文字之前），`aria-invalid` 与 `aria-describedby` 保留。
- 配置页分为预设、简单配置、高级参数、开始前摘要四个清晰面板。简单配置和高级参数采用两列字段网格（窄屏一列），每个字段不再套独立小卡片，减少边框噪音。
- 预设是四张可换行的选择卡，包含名称、简短说明和 `aria-pressed`；选中态使用 `--gs-primary-soft` + 主色边框/内描边。
- 高级参数折叠在 `<details>` 中，步长域与间距单位使用两列分段按钮，保持 `aria-pressed`。
- 摘要由键值行组成（标签列 + 值列），长内容自动换行；错误项数汇总和保存错误使用独立警示条，不自动裁剪非法输入。

### 2.3 提示条、徽标与状态

- 提示（`.notice`）使用琥珀语义色，成功（`.success`）使用绿色语义色，错误（`.config-alert` / `.backup-alert`）使用红色语义色，信息（`.result-sensitivity`）使用蓝色语义色；每种都有左边框、图标/前缀或明确文案，不仅依赖颜色。
- 状态徽标使用 6px 圆角而非大量胶囊；历史中心的状态、旧版只读、导入只读、探索性估计都有独立文本与语义配色。
- 阶段/状态（`.session-phase`）使用浅底小徽标；可用与禁用操作在视觉和 `disabled` / `aria-disabled` 语义上都保持区分。

## 3. 页面级调整

### 3.1 配置界面（`experiment_config_view.mbt`）

- 预设选择卡 + 选中说明；简单配置/高级参数分区和网格；字段单位右对齐、允许范围/默认值/帮助分层展示；错误靠近字段。
- 摘要变成可读键值表；动作区恢复默认（tertiary）与保存并进入训练（primary）主次分明，窄屏主按钮整行。
- 锁定态、不可读记录、未保存旧历史等提示统一样式，保留原文与语义。

### 3.2 历史中心（`history.css` / `history_view.mbt`）

- 筛选区在宽屏四列、1180px 三列、760px 两列、480px 单列，控件与按钮统一 44px，不再拥挤。
- 九个汇总指标合并到一个带分隔线的面板，去掉九张小卡片的边框噪音。
- 记录卡片、详情面板、元数据、图表和表格层级重排：标题/单位/Y 轴/X 轴/图例字号与对比度提升，表格横滚限制在 `.history-table-wrap`，长协议名和哈希可换行。
- 空状态、数据损坏提示、旧版/导入/探索性徽标统一语义色与文本标记；图表网格与类别色随深浅色 token 切换。
- 详情里的阶梯曲线、趋势图、对照图、图例和数据表全部复用同一套 ink/surface/chart token。

### 3.3 备份与恢复（`backup_view.mbt` / `lab.css`）

- 页面头部与返回链接统一；导出备份与导入备份分成两个并列面板（窄屏堆叠），预览、结果、已导入历史各自为独立面板。
- 文件选择 → 只读预览 → 确认/取消 → 结果 → 已导入历史形成清楚的分区与动作层级；“取消”为 secondary，不是 danger。
- 记录状态除颜色外都有不同符号标记：`↓` 可导入、`=` 已存在、`↻` 重复记录、`!` 冲突、`–` 不支持、`×` 损坏；并保留原有文字标签、状态码和说明。
- 导入成功、部分损坏、冲突、隔离原件和回滚失败分别由结果摘要、错误条和记录卡片文案说明，不靠单一颜色。

### 3.4 正式训练、校准与结果页（`calibration_view.mbt`、`session_history.mbt`、`trial_browser.mbt`、`lab.css`）

- 校准面板字段分组（01 卡片宽度、02 观看距离），主操作确认按钮在未确认时为 primary，已确认后让位给“开始练习”，重新校准/退出全屏为 secondary。
- 校准提示区固定 `3lh` 高度，确认后不推动“重新校准”按钮；状态颜色与文本（guidance/success/notice）同时变化。
- 训练状态条、阶段徽标、保存冲突/重试提示和结束会话按钮（danger）有明确语义；`#trial-status` 在清晰图像回答阶段仍切换为不可主题化的 `.clear-answer`。
- 结果卡统一为 `.result-card`：标题、说明、计数、停止原因、阈值块（有效阈值绿色、缺失阈值琥珀）、对比敏感度信息块和阶梯摘要；导出 JSON/CSV 按钮同高同基线，查看历史按钮为 primary。
- 训练期间保持界面简洁；结果页会话历史面板统一排版。

## 4. 深色模式

- 由 `@media (prefers-color-scheme: dark)` 在 `ui-tokens.css` 覆盖 token；页面 CSS 不重复硬编码深色值，历史中心原先独立的深色变量改为映射到全局 token。
- 深色下主按钮使用浅青绿底 + 深墨字，链接、焦点、警示、图表类别色都重新校准；自动化 `tests/ui_controls.py` 检查配置、备份、历史、结果页面的文本对比度。
- **校准页面固定使用浅色测量调色板**：`.calibration` 局部把 token 映射到 `--gs-measure-*`，`:root:fullscreen` 与 `body:has(.calibration)` 固定暖纸背景。深色模式不会改变卡片对齐画面的明暗关系。
- 历史、配置、备份、训练的普通界面跟随主题；科学测量区域不跟随。

## 5. 可访问性与科学边界

### 5.1 可访问性

- 所有启用控件文本与摘要文字按 WCAG AA 对比度（普通文字 4.5:1、大文字 3:1）在浅色/深色模式验证；禁用控件仍保留可读文字和 `disabled`/`aria-disabled` 语义。
- `:focus-visible` 3px 轮廓覆盖按钮、链接、输入、下拉、`summary`、滑块；历史摘要和结果卡的程序聚焦轮廓保留。
- 状态不单靠颜色：备份有符号 + 文本 + 状态码；历史有文本徽标；告警有 `!` 前缀或角色 `alert`/`status`。
- 验证范围：无头 Chromium 的 DOM/键盘/缩放/AX 检查；真实屏幕阅读器（NVDA/JAWS/VoiceOver/Orca）未运行。

### 5.2 科学边界（样式禁止项）

以下选择器在主题和页面重构中保持固定，自动化测试逐项验证：

| 区域 | 固定要求 |
| --- | --- |
| `#surface`（刺激 canvas） | `position: fixed; inset: 0; width: 100%; height: 100%; z-index: -1`（试验呈现期间由既有渲染器临时提升为 5）；无 `filter`、`opacity`、`transform`、`animation`、`transition`；CSS 尺寸等于视口，绘制缓冲宽度等于 CSS 宽度 × DPR。 |
| `.clear-answer`（清晰图像回答提示） | `position: fixed; inset: 0; z-index: 6; background: #bcbcbc; color: #142f34`，固定字号与居中；不被 `#trial-status` 的新样式覆盖，不随深色主题改变。 |
| `#ruler` / `#card`（校准参考） | 固定网格背景、白色卡片、3px 内描边和边缘标记；无 `filter`、`opacity`、`transform`、`animation`、`transition`；`#card` 的 CSS 宽度继续严格等于校准输入的卡片宽度（测试设为 401 CSS px 验证）。 |
| 刺激绘制 | 不触碰 Gabor 渲染、阶梯、作答时序、DPR/采样、数据结构、协议、键盘映射；样式不改变 canvas 属性或像素数据（测试检查帧背景 188、局部非背景像素 > 0、缓冲尺寸 `width×dpr`）。 |

## 6. 公共接线清单（由主对话集中更新）

本分支新增了 `ui-tokens.css`，但不修改 `index.html`、`scripts/build-site.mbtx`、`scripts/release.mbtx`、`tests/public_demo.py` 或 GitHub Actions。合并前需要完成的最小接线：

1. **`scripts/build-site.mbtx`**
   - 在 `copy_file("lab.css", ...)` / `copy_file("history.css", ...)` 旁增加 `copy_file("ui-tokens.css", "\{output}/ui-tokens.css")`。
   - 在静态站 `expected` 文件列表中加入 `"ui-tokens.css"`（白名单从 10 个文件变为 11 个）。
   - 在 `check_public_text` 的静态文本检查列表中加入 `"ui-tokens.css"`（确认无本机路径/sourcemap 引用）。
2. **`scripts/release.mbtx`**
   - 在发布包允许文件分支中加入 `| "ui-tokens.css"`（与 `lab.css` / `history.css` 同级）。
   - 在必需文件列表中加入 `"ui-tokens.css"`，确保 Mooncakes 源码包包含该文件。
3. **`tests/public_demo.py`**
   - `ALLOWED_FILES` 增加 `'ui-tokens.css'`。
   - `assert_site_files` 的静态资源抓取列表增加 `'ui-tokens.css'`。
4. **`.github/workflows/pages.yml`**
   - 无需改变构建命令；`build-site.mbtx` 的白名单会强制校验。可在 “Check static site inventory” 中追加 `test -f _site/ui-tokens.css` 作为显式存在性检查（可选）。
5. **文档**
   - `docs/pages.md` 将“输出白名单固定为 10 个文件”更新为 11 个并加入 `ui-tokens.css` 行。
6. **`index.html`**
   - 不需要改动：`lab.css` 与 `history.css` 已通过相对 `@import url("ui-tokens.css")` 引用同目录文件；`scripts/build-site.mbtx` 输出到 `_site/` 后路径仍成立。
7. **本地/CI 验证入口**
   - `python3 -B tests/ui_controls.py "$PWD" <out-dir>`（新增，覆盖设计 token、按钮/表单/备份/结果/深色/响应式与科学边界）。
   - 既有 `tests/quality_all.py --groups quick`、`config_browser.py`、`history_browser.py`、`backup_browser.py`、`quality_visual.py` 和 `preview.py` 继续作为回归入口。
   - 新增截图位于 `docs/images/ui/`（修改前后对照，含 1440×900、1920×1080 DPR2、390×844、200% 缩放、深浅色）。截图只用合成数据。

## 7. 已知边界

- 无头 Chromium 和 CDP 验证不等同于真实显示器、实体亮度、屏幕阅读器或临床效果。
- 首页与导航的新布局由并行工作流负责；本系统为其提供 token 与基础控件样式，未修改 `main.mbt`、`home.css` 或首页专用资源。
- 页面截图中的字体取决于运行环境的系统字体回退；不加载远程字体。

## 8. 修改前后对照截图（`docs/images/ui/`）

所有截图来自隔离无头 Linux Chromium、合成数据，修改前后使用同一组合成记录、视口和 DPR。`before` 为基线 `48de18a` 的界面，`after` 为 P6-B 分支。可直接对照以下配对：

| 场景 | 修改前 | 修改后 |
| --- | --- | --- |
| 配置页 1440×900 浅色 | `config-before-1440.webp` | `config-after-1440.webp` |
| 配置页 1440×900 错误态 | `config-before-error-1440.webp` | `config-after-error-1440.webp` |
| 配置页 390×844 | `config-before-390.webp` | `config-after-390.webp` |
| 配置页 200% 缩放（720 CSS px @ DPR2） | `config-before-zoom200.webp` | `config-after-zoom200.webp` |
| 配置页 1920×1080 DPR2 | `config-before-1920x1080-dpr2.webp` | `config-after-1920x1080-dpr2.webp` |
| 配置页 1440×900 深色 | `config-before-dark-1440.webp` | `config-after-dark-1440.webp` |
| 备份预览 1440×900 浅色 | `backup-before-1440.webp` | `backup-after-1440.webp` |
| 备份预览 390×844 | `backup-before-390.webp` | `backup-after-390.webp` |
| 备份预览 1440×900 深色 | `backup-before-dark-1440.webp` | `backup-after-dark-1440.webp` |
| 历史中心 1440×900 浅色 | `history-before-1440.webp` | `history-after-1440.webp` |
| 历史中心 1440×900 深色 | `history-before-dark-1440.webp` | `history-after-dark-1440.webp` |
| 历史详情与阶梯图 1440×900 | `history-before-detail-1440.webp` | `history-after-detail-1440.webp` |
| 历史中心 1920×1080 DPR2 | `history-before-1920x1080-dpr2.webp` | `history-after-1920x1080-dpr2.webp` |
| 校准确认画面 1440×900 | `training-before-calibration.webp` | `training-after-calibration.webp` |
| 训练结果页 1440×900 浅色 | `training-before-result.webp` | `training-after-result.webp` |
| 训练结果页 1440×900 深色 | `training-before-result-dark.webp` | `training-after-result-dark.webp` |

修正后的窄屏/缩放历史中心另存 `history-after-390.webp` 与 `history-after-zoom200.webp`：基线历史提示区与备份记录中的长键在 390 宽会撑出横向滚动，P6-B 通过 `overflow-wrap: anywhere` 与响应式列数修复；上表对应的基线窄屏备份截图（`backup-before-390.webp`）也保留了该溢出证据。

主要视觉问题与对应修复：

1. **按钮同质化**：基线所有操作都是细边框绿色文字；现区分 primary / secondary / tertiary / danger，并统一 44px 高度、内边距与焦点环。
2. **表单过长且字段间缺少节奏**：简单/高级配置改成两列字段网格，错误紧贴输入框，单位右对齐，配置摘要改为键值行。
3. **摘要与提示小卡片过多**：历史中心九个统计卡片合并为单一面板，问题提示、空状态、导入/旧版徽标统一语义 token。
4. **备份页缺少导航与状态层级**：增加统一页头、导出/导入双面板、预览/结果/已导入分区和六种非颜色状态符号。
5. **结果页只有裸段落**：结果卡集中展示计数、停止原因、阈值（缺失/有效不同底色）、对比敏感度和阶梯摘要；导出按钮同高对齐。
6. **深色模式不协调且缺少页面支持**：基线只有历史中心有独立深色变量；现全站使用 token，校准测量页面固定浅色调色板，历史、配置、备份、结果页深色对比度均通过测试。
7. **窄屏横向溢出**：基线的损坏记录长键和备份记录长来源在 390px 下撑宽页面；现均可在卡片内换行，页面无横向滚动。
