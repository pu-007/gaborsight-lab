# GaborSight P6-D 独立 UI/UX 审计与视觉回归

[文档目录](README.md) · [交互与视觉验收](testing.md) · [质量矩阵](quality-matrix.md) · [在线 Demo](https://pu-007.github.io/gaborsight-lab/)

审计日期：2026-12-30。**历史基线说明：** 第一至第六节记录 P6-D 当时的只读审计对象（P5 基线 `48de18a`，即当时线上部署）；第七节记录 P6 最终集成候选（`dc51642`）同一门禁的复验结果，基线证据与最终证据分开保留。审计者只读取产品源码与样式，不修改产品代码，不删除既有质量断言。本文包含真实优先级问题、可复现截图、布局自动化门禁、各视口结果和建议的 CI 命令。**审美/信息架构判断与自动化硬性失败分开报告**；自动化门禁不要求不同功能的按钮等宽。

## 一、审计对象、分支与边界

- 在线基线：<https://pu-007.github.io/gaborsight-lab/>，实际读取 `version.json` / `build-info.js` 确认 Lab `0.6.0`、Science `0.6.0`（registry ZIP SHA-256 `3d93a390…64ffc`）、部署提交 `48de18a3a90efa7e776783b99bcbd5843ff641f4`。
- 正式主线参考：`48de18a3a90efa7e776783b99bcbd5843ff641f4`。
- 交付分支：`p6-lab-visual-qa`（独立 Lab worktree，起点同为 `48de18a3a90efa7e776783b99bcbd5843ff641f4`）。交付范围仅 `tests/visual_audit_*`、`docs/visual-audit.md`、`docs/images/visual-audit/`。
- 其他并行工作树：审计时 Lab 仅存在 `p6-lab-home` 工作树，且其 HEAD 仍为 `48de18a`、无新增提交；`p6-lab-ui` 与 `p6-lab-gallery` 尚未出现。因此本报告只交付当前线上版本的固定基线、可复用测试与复现证据；合并后的最终候选由主对话运行同一套门禁，必要时再复验。
- 真实环境：WSL2 Arch Linux（`Linux 6.18.58.1-microsoft-standard-WSL2`），Python 3.14.10，Playwright 1.66.1，Playwright Chromium Headless Shell 161.0.8219.4，`headless=True`。所有测试使用临时非持久化上下文，只发送页面内键盘/鼠标事件，不连接桌面浏览器或真实用户配置；合成训练数据，不触碰真实数据。
- 在线基线截图全部从在线 URL 以 WSL 无头 Chromium 捕获（`tests/visual_audit_capture.py --base-url …`）。全视口门禁在本地以同一提交、从在线下载的同一份 `web.js`（3,425,312 字节）运行，避免 40 余次上下文重复下载 3.4 MB 脚本；二者代码与样式逐字节同一提交。在线状态与全部截图为人工实际打开查看，非仅读 DOM。
- 边界：本文的对比度和 AX 树/DOM 检查是**自动化 DOM 审计**，不是真实读屏器（NVDA/JAWS/VoiceOver/Orca）验证；无头全屏不等同物理全屏、亮度、实际设备像素与光学时延；Windows/macOS 字体差异通过布局容差处理，未在本次实机覆盖。当前基线没有画廊页面，画廊图片/ALT/对话框关闭/返回检查已在门禁中就绪并在缺失时记录 `absent`，待 `p6-lab-gallery` 合并后启用。

## 二、问题优先级表

P0：未发现阻断核心训练、数据保存、导出/复算或导致数据错误的问题。以下为视觉、信息架构、可访问性与极端状态问题。既有质量测试通过不等于界面设计良好。

| ID | 级别 | 页面 / 范围 | 问题摘要 | 证据截图 |
|---|---|---|---|---|
| V-01 | P1 | 首页 | 最强主按钮「全屏校准」只校准预览且无后续训练控件；5 个等权快捷入口 + 21 个平铺链接竞争，首次用户不知道先点什么 | `01-home-1440-top.webp`、`02-home-390.webp` |
| V-02 | P1 | 首页、全部训练/结果页 | 21 个训练/配置/备份链接以纯文本链接墙重复出现，标签命名不一致，无分组/折叠；390 宽占 15 行 | `01`、`02`、`03`、`05` |
| V-03 | P1 | 训练入口（单图、清晰图像等） | 未校准的先显示「有效 0 次 / 阈值缺失 / 会话历史 / 禁用导出」的 0 结果面板；清晰图像入口指引重复两次 | `03-single-entry-empty-result-1440.webp`、`04-clear-full-duplicate-instructions-1440.webp` |
| V-04 | P1 | 结果页（训练结束后） | 结果和阈值被 21 链接墙、配置卡片、会话块压到首屏下方；`h1` 仍是任务问题而不是结果；结果没有卡片层级 | `05-result-buried-1440.webp` |
| V-05 | P1 | 校准（200% 缩放） | 720×450 CSS（1440×900@200%）时卡片对齐区与卡片宽度滑块不能同屏；聚焦滑块后 `#ruler`、`#exit` 移出视口 | `06-calibration-zoom200-full.webp`、`07-calibration-zoom200-focused-slider.webp` |
| V-06 | P1 | 历史中心（窄屏/200%） | 390 与 200% 缩放下 `.history-page` 横向溢出 24px；卡片被右缘裁切，并连带 6 个焦点目标越界 | `08-history-390-overflow.webp`、`09-history-zoom200-overflow.webp` |
| V-07 | P1 | 历史中心图表 | 固定 760 宽 viewBox 的 SVG 随容器缩到 390/200% 时文字仅 4.2–5.2 / 8.1–9.0 CSS px；768/1280/1366 也低于 9.5px | `10-history-trend-390-tiny-chart.webp`、`11-history-staircase-390-tiny.webp`、`12-history-two-sessions-1440.webp` |
| V-08 | P1 | 历史中心深色模式 | 深色页脚沿用了浅色文字 `#465e60`，在 `#0e1719` 上对比度 2.62:1，免责声明几乎不可见 | `14-dark-history-full.webp`、`15-dark-history-footer-contrast.webp` |
| V-09 | P2 | 历史中心徽章/图例 | 旧版只读/主动停止徽章 4.23:1，无效图例 4.47:1，均低于 4.5:1 | `16b-legacy-badges-crop.webp`、`13-history-detail-chart-1440.webp` |
| V-10 | P2 | 深色模式（全站） | 仅 `history.css` 定义 `prefers-color-scheme: dark`；首页/训练/配置/备份保持浅色，历史↔其他页面产生亮度跳变和两套主题 | `26-dark-home-unchanged-1440.webp`、`14-dark-history-full.webp` |
| V-11 | P2 | 备份与恢复（长文件名） | 180 字符无空格备份文件名撑宽页面：1440 溢出 467px、390 溢出 1257px | `17-backup-long-filename-1440.webp`、`18-backup-long-filename-390.webp` |
| V-12 | P2 | 窄屏操作组 | `@media (max-width:480px)` 的 `.tools` 规则未限定在 header，导致备份按钮、导出按钮、会话切换被 `space-between` 推到两端 | `19-backup-390-actions-split.webp`、`02-home-390.webp` |
| V-13 | P2 | 备份与恢复 | 缺少全站 header/footer/nav 外壳；预览/结果继承全局 `p { margin-bottom:1.5rem }`，相邻说明行间距约 50–67px，记录间无卡片分组 | `20-backup-empty-chrome-1440.webp`、`21-backup-preview-spacing-1440.webp` |
| V-14 | P2 | 键盘焦点 | 底部边缘聚焦时锚点焦点轮廓被视口下缘裁切（1440 首页 5.8px；390 首页/入口/历史多处）；`scroll-margin-block` 未覆盖 `a` | `25-focus-outline-clipped-1440.webp` |
| V-15 | P2 | 点击区域 | 纯链接高 26.4px、`summary` 20.8px、390 下快捷入口 39.6px（低于 44px 触控建议）、页脚内联链接 19px | `01`、`02` |
| V-16 | P2 | 错误状态（损坏存储） | `#trial-storage-status` 纯正文样式、`role=status`、无警告底色/恢复入口，位于链接墙与配置块之后 | `23-storage-blocked-unstyled-1440.webp` |
| V-17 | P2 | 历史详情面板 | 1440 下 `.history-detail` 为 `max-height:88vh; overflow:auto` 的嵌套滚动，阶梯图与逐题内容藏在内部滚动；长 hash/键名断成 5–6 行；元信息 11.8–13.4px 偏小 | `12`、`13-history-detail-chart-1440.webp` |
| V-18 | P2 | 历史空状态 | 空状态只有说明文字，无就地「开始训练 / 导入备份」入口，仅右上角返回链接 | `24-history-empty-1440.webp` |

## 三、逐项问题与可自动化验收

本节截图均位于 `docs/images/visual-audit/`（相对本页 `images/visual-audit/`），文件名为各条所见；均为在线基线 `48de18a` 实拍或由同一提交捕获后裁切，未修饰内容。

以下每项给出：截图、页面/选择器、复现尺寸、观察、影响、建议修改、可自动化验收条件。除特别注明外，尺寸为 CSS px。

### V-01 · P1 · 首页主行动不明确，按钮/入口互相竞争

- 截图：`docs/images/visual-audit/01-home-1440-top.webp`、`02-home-390.webp`。
- 页面/选择器：`/`；`header .tools #enter`、`.first-visit .quick-actions a`、`.options button`、`nav.training-entry a`。
- 复现尺寸：1440×900 DPR1、390×844 DPR1。
- 观察：页面最大标题是预览问题「哪一段出现了中心目标？」（40px），最显眼的绿色主按钮是右上角「全屏校准」。该按钮只进入预览校准，`main.mbt` 中 `training` 为 `None` 时不渲染 `#trial-practice`/`#trial-start`，确认后没有训练下一步，属于首次用户的死路。真正进入训练的是 `.first-visit` 里 5 个相同样式、39.6px 高的快捷 chip（开始单图体验、选择快速演示或完整流程、查看历史与趋势、导入或导出备份、使用说明），以及下方 21 个纯文本链接。首屏没有任何「开始训练」的明确主 CTA。
- 影响：首次使用者不知道应点右上角绿色按钮、预览模式按钮、还是「第一次使用？」里的 chip；容易先做一次无后续的预览校准后再寻找入口，增加流失和迷失感。
- 建议修改：首页主内容只保留一个主 CTA（例如「开始单图体验」/「选择训练模式」）；把右上角改为「预览校准」并弱化为次级按钮或移到预览卡片内；快捷入口收敛为 2–3 个；把历史/备份/说明放到次级导航；训练模式的说明与选择放进独立的分组卡片。
- 自动化验收：首页 `main` 内恰好存在一个 `.primary` 且其可访问名称匹配 `/开始|训练/`；`#enter` 不作为首页主 CTA（要么改名含「预览」，要么 `main` 内不出现）；`.first-visit .quick-actions a` 数量 ≤ 3；`nav.training-entry a` 不在首页默认展开（折叠 `details` 或独立模式页）。门禁当前以 advisory `competing-primary-actions`、`link-wall` 记录计数（首页每视口 5 个快捷入口、21 个训练链接）。

### V-02 · P1 · 21 个平铺链接墙在所有页面重复

- 截图：`01`、`02`、`03`、`05`。
- 页面/选择器：`/`、`?mode=single&session=a` 等所有非校准页的 `nav.training-entry`。
- 复现尺寸：1440×900、390×844、1024×768、768×1024、200%。
- 观察：`nav.training-entry` 固定渲染 21 个 `<a>`（`cmd/web/triplet_view.mbt`），全部为 16px 下划线文本链接、行高 26.4px、无分组。命名不统一：同一模式出现「三图 · 固定间距测中心对比度」「三图实验 · 固定间距测中心对比度」「单图 · 三图匹配对照」「单图实验 · 三图匹配对照」等。1440 下占约 7 行；390 下换成 15 行，放在所有训练/结果页正文中，连完成后的结果页也在结果前面出现。
- 影响：训练模式的入口层级被链接墙淹没；用户难以区分「演示 vs 完整实验 vs 配置」；命名不一致导致选择错误；在窄屏占用大量纵向空间，把真正的当前任务与结果推离首屏。
- 建议修改：按任务族分组（单图 / 三图 / 清晰图像 / 移图 / 拥挤与方向）和按用途分组（进入训练 / 实验配置 / 备份）；每个模式只保留统一的显示名（与协议 label 一致），配置入口收进「实验配置」折叠区；训练会话页只保留当前模式相关入口（切换模式/返回首页/本模式配置），不重复列全站 21 项。全部放进 `<details>` 或单独的模式选择页。
- 自动化验收：任何页面默认（未展开 details）可见的 `nav.training-entry a` ≤ 10；同一页面不出现「三图 · …」与「三图实验 · …」两套同义标签；390 宽时该导航高度不超过约 240px（或处于折叠状态）。门禁现有 advisory `link-wall` 现在每次都为 21（记录在 `visual-audit-report.json` 的 `ia.trainingLinks`）。

### V-03 · P1 · 训练入口预渲染 0 次结果与空历史，清晰图像指引重复

- 截图：`03-single-entry-empty-result-1440.webp`（单图入口首次打开）、`04-clear-full-duplicate-instructions-1440.webp`（清晰图像完整实验入口）。
- 页面/选择器：`?mode=single&session=a`、`?mode=clear-full&session=a`；`#session-result`、`#session-history`、`#trial-result`、`#export-unavailable`、结果区前的说明段落。
- 复现尺寸：1440×900、390×844。
- 观察：尚未校准、尝试数为 0 时，页面已完整渲染「单图结果 · 2 cpd / 有效 0 次，无效 0 次。/ 等待校准：请完成本次全屏校准后继续。/ 阈值缺失：没有有效作答。/ 对比敏感度（1/C）：未提供…/ 阶梯 staircase-session-v1：有效 0 次…」以及「会话历史」说明和两个禁用的「导出 JSON/CSV」按钮。清晰图像完整实验入口把同一段 100+ 字操作指引在 `h1` 下与「清晰图像实验结果」中重复渲染（`两段各呈现一个中心条纹视标` 出现 2 次）。1440 下入口页高 1620px，清晰图像完整入口高 1726px；390 下单图入口高 2175px。
- 影响：用户看到「结果」「阈值缺失」「导出禁用」会误以为已经做过实验或出错；大量空状态和重复长文把真正的「全屏校准」入口和模式说明拆散，窄屏页面极长。
- 建议修改：`session_history`/`result_view` 仅在 `attempts.length > 0` 或阶段为正式训练/已结束时渲染；入口态显示精简的「本会话说明 + 当前配置摘要 + 主行动」；历史与导出放进折叠 `<details>`；`result_view` 不要再次渲染协议指引（协议说明已在页面标题下出现一次）。
- 自动化验收：未校准入口页中不存在可见的 `#session-result`、`#session-history` 及「有效 0 次」文本（或它们位于关闭的 `details` 内）；单页同一指引段落出现次数 = 1；入口页首屏（900px）内可见主校准按钮与当前模式配置摘要。门禁 advisory `premature-result-panel`、`duplicate-instructions` 当前记录到该状态。

### V-04 · P1 · 结果区被埋到首屏下方，标题与层级仍停留在入口问题

- 截图：`05-result-buried-1440.webp`。
- 页面/选择器：完成正式训练后的 `?mode=single&session=a`；`main > h1`、`#session-result`、`#session-history`、`nav.training-entry`。
- 复现尺寸：1440×900（完整页 1860px）、390×844。
- 观察：退出全屏后焦点回到右上角 `#enter`，页面顶部先出现黄色提示「已退出全屏…」、问题式 `h1`、协议说明、21 链接墙、配置卡片和「单图训练 · 会话 a」块，真正的「单图结果 · 2 cpd」在 1440 下约 y≈760 才出现；结果只是无边框的普通段落（有效/停止/阈值/对比敏感度/阶梯），与说明文字无视觉区分；`h1` 仍是「哪一段出现了中心目标？」。
- 影响：完成一次耗时训练后，用户首先看到导航和配置而不是结果/阈值/下一步；手机或小窗口需要滚动很久；难以确认是否成功保存、下一步该做什么。
- 建议修改：结束时将主区域切换为结果态：结果卡片置顶（阈值、有效/无效、停止原因、对比敏感度）、主操作（导出 JSON/CSV、查看历史、开始新会话/切换会话）在结果卡内；折叠协议说明与模式入口；`h1` 在完成后改为结果标题或给结果卡 `h2` 足够层级；保留一次性退出全屏提示在结果卡上方。
- 自动化验收：训练完成后 `#session-result` 的 `getBoundingClientRect().top` 按视口滚动归零后应 < 350px（1440）且位于 `nav.training-entry` 之前；结果卡包含至少 2 个可用主操作按钮；页面只有 1 个可见 `h1`。建议后续把「结果前置」加入门禁的完成态检查。

### V-05 · P1 · 200% 缩放校准：卡片对齐区与宽度滑块不能同屏

- 截图：`06-calibration-zoom200-full.webp`（完整页）、`07-calibration-zoom200-focused-slider.webp`（聚焦滑块后的视口）。
- 页面/选择器：`?mode=single&session=a` 全屏校准；`#ruler`、`#card`、`#card-width`、`#exit`、`#confirm`。
- 复现尺寸：720×450 CSS px @ DPR2（等同 1440×900 屏幕 200% 页面缩放）；对照 390×844。
- 观察：`@media (max-width:860px)` 把 `.workspace` 改为单列，校准面板堆在卡片舞台下方；200% 缩放时视口只有 450 CSS px 高，文档高 1206 CSS px。键盘聚焦 `#card-width` 后浏览器滚动到 `scrollY=402`，测量 `#ruler` 为 `top=-199, bottom=-7`（完全离开视口）、`#exit` 为 `top=-389, bottom=-342`，而 `#card-width` 在 `top=206`；`rulerAndSliderTogether=false`。390×844 下 `#ruler` 203–395 与滑块 608–646 可同屏，说明是短视口/缩放问题而非必然堆叠问题。
- 影响：需要 200% 缩放的视力障碍用户必须上下滚动才能看卡片参考与拖动宽度，无法边对齐标准卡边调滑块；退出全屏按钮也被滚出视口，增加操作风险。
- 建议修改：对短高视口（例如 `(max-height: 620px)` 或 `(max-width: 860px) and (orientation: landscape)`）保留紧凑两列或把卡片舞台压缩为横向小卡并让右侧控制面板滚动；把 `#ruler`/`#card` 设为 sticky 或提供可键盘微调＋舞台内实时数值；将退出全屏 header sticky 顶部。避免在 720 CSS 宽直接退化为整页长滚动。
- 自动化验收：720×450 CSS 且 `#card-width` 获得焦点时，`#ruler`（或 `#card`）与 `#card-width` 的矩形均与视口相交且同时可见，`#exit` 也可见；或提供等效的行内滑块/数字输入。门禁可加：`rulerAndSliderTogether === true` 且 `exitVisible === true`。

### V-06 · P1 · 历史中心窄屏与 200% 缩放横向溢出 24px

- 截图：`08-history-390-overflow.webp`、`09-history-zoom200-overflow.webp`。
- 页面/选择器：`?view=history`；`main.history-page`（`history.css:436-438` 的 `@media (max-width:720px) { .history-page { width:100%; padding:.9rem .75rem 3rem; } }`）。
- 复现尺寸：390×844 DPR1、720×450 DPR2（200%）、带旧版记录的 390×844。
- 观察：`document.documentElement.scrollWidth - innerWidth = 24`（390→414，720→744），60 个元素右缘超出视口；原因：≤720px 时 `width:100%` 覆盖了宽屏的 `min(95%,1380px)`，但 `.history-page` 默认 `box-sizing:content-box`，左右各 `.75rem`（12px）内边距额外加到 100% 外，合计溢出 24px。右侧统计卡与筛选列被裁切；`#filter-sort` 焦点轮廓被右缘裁切；6 个控件焦点目标落在视口外（`#trend-group`、`#compare-group`、多个 `summary`）。
- 影响：窄屏和放大视图必然出现页面级横向滚动，卡片/表单右侧被切，键盘焦点移出屏幕，触控横向拖动与纵向阅读冲突。
- 建议修改：给 `.history-page`（或全局）设置 `box-sizing:border-box`，或在该 media query 改为 `width:auto; max-width:100%;` 并保留内边距；同时保证 `body:has(.history-page)` 无意外宽度。
- 自动化验收：390×844 与 720×450 下 `documentElement.scrollWidth <= innerWidth + 1`；`.history-page` 的 `getBoundingClientRect().right <= innerWidth + 1`；所有可见焦点控件 `right <= innerWidth + 1`。门禁 `horizontal-overflow`、`elements-outside-viewport`、`focus-outside-viewport` 当前在此失败。

### V-07 · P1 · 历史图表在窄屏/缩放/小桌面宽度下不可读

- 截图：`10-history-trend-390-tiny-chart.webp`、`11-history-staircase-390-tiny.webp`、`12-history-two-sessions-1440.webp`、`13-history-detail-chart-1440.webp`。
- 页面/选择器：`?view=history`；`svg.history-chart`（`#staircase-chart`、`#trend-chart`、`#condition-chart`），字典 `history.css:337-382` 的 9–10.5px SVG 字体与 `.history-chart { width:100%; height:auto }`。
- 复现尺寸：390×844、720×450@200%、768×1024、1280×720、1366×768（对照 1440×900、1920×1080）。
- 观察：SVG viewBox 固定 760×300（对比图 760×202），容器变窄时整幅缩放，文字按同比例缩小。门禁实测最小渲染字号：390 staircase 0.469×→**4.22px**、trend 0.516×→**4.90px**、condition 0.516×→**5.16px**；200% zoom staircase 8.13px、trend 9.03px；768 staircase 8.24px、trend 9.14px；1280 staircase 8.72px；1366 staircase 9.35px。390 截图中轴刻度/图例/节点标签已无法辨认。1440/1920 下比例 ≥1.04–1.8，无文字重叠或裁切（门禁 `chart-label-overlap`/`chart-label-clipped` 均 0）。
- 影响：历史趋势、阶梯曲线、并列对比在窄屏和 200% 缩放下无法读取，损害低视力用户和移动/分屏复核；数据表虽在 details 中，但图形本身是历史中心的主展示。
- 建议修改：给图表容器设置最小可读宽度（如 640–720px）并放进独立 `overflow-x:auto` 的 `.history-chart-scroll`（页面本身不横向溢出）；或做响应式图表：窄屏减少刻度/换行标签/放大基准字号到 11–12px，并将纵轴标题与图例移出 SVG 用 HTML 布局。节点标签需做碰撞避让，保证多点时不相交。
- 自动化验收：所有视口（含 390 与 200%）每个 `svg.history-chart` 的实际渲染最小字号 ≥ 11px（过渡阈值 9.5px 已用于门禁），且没有标签互相重叠或超出 SVG 边界；图表可在自身容器横向滚动而页面 `scrollWidth <= innerWidth + 1`。门禁当前 `chart-text-too-small` 共 9 个失败点；`chart-label-overlap`/`chart-label-clipped` 为 0。

### V-08 · P1 · 深色模式历史页脚文字对比度 2.62:1

- 截图：`14-dark-history-full.webp`、`15-dark-history-footer-contrast.webp`。
- 页面/选择器：`?view=history`，`prefers-color-scheme: dark`；`.history-page footer`（`history.css` 深色变量未覆盖 `footer` 颜色，`lab.css:21` 的 `footer { color:#465e60 }` 仍在生效）。
- 复现尺寸：1440×900，`color_scheme='dark'`。
- 观察：页脚文字计算色 `rgb(70,94,96)`，背景 `rgb(14,23,25)`，对比度 **2.62:1**，低于正文 4.5:1；截图中页脚「记录仅保存在本浏览器；本页不导入或清除数据…」几乎不可见，而它包含隐私/免责声明信息。
- 影响：深色模式用户无法阅读底部数据边界/免责声明；对比度失败也意味着不满足 WCAG AA。
- 建议修改：在深色块给 `.history-page footer` 设置 `color: var(--history-muted)`（当前 `#a5bab6`，对比度足够），并复查深色下所有继承自 `lab.css` 的颜色（`small`、`a`、`footer`、`p`）都走 history 变量。
- 自动化验收：深色模式 `?view=history` 全部可见文字（含 footer）≥ 4.5:1（大字号 3:1）；门禁 `contrast-below-threshold` 在 `dark-history` 下 0 失败。

### V-09 · P2 · 历史徽章与图例对比度临界失败

- 截图：`16-legacy-history-badges-1440.webp`（旧版历史整体）、`16b-legacy-badges-crop.webp`（旧版/主动停止徽章）、`13-history-detail-chart-1440.webp`（图例）。
- 页面/选择器：`.history-badge-legacy`、`.history-status-user_stopped`（`--history-open:#a96912` 配 `--history-surface-2:#f6faf7` 或白底）、`.history-legend-mark.invalid`（`--history-invalid:#687b78` 配白底）。
- 复现尺寸：所有视口（门禁在 1440/390/200%/1920 等均复现），以及导入旧版备份后的历史页。
- 观察：徽章文字 11.52px 粗体色 `rgb(169,105,18)` on `rgb(246,250,247)` = **4.23:1**；无效图例 12.48px 粗体 `rgb(104,123,120)` on `#fff` = **4.47:1**，都仅差不到 0.3 但低于 4.5:1 AA。
- 影响：状态/有效性的小字号提示对低视力用户更难辨认；图例是正确/错误/无效身份的唯一颜色+符号线索之一，低对比削弱区分。
- 建议修改：调整浅色 token（例如把 `--history-open` 调深到约 `#8a5208`，`--history-invalid` 调到约 `#5c6f6c`），确保白底/`surface-2` 上都 ≥4.5:1；同时检查深色下对应颜色。
- 自动化验收：所有历史页视口与旧版极端状态 `contrast-below-threshold` 为 0；本类当前 11 个失败点（8 个视口的普通历史页 + 2 个旧版历史 + 1 个深色页脚）。

### V-10 · P2 · 深色主题只覆盖历史页

- 截图：`26-dark-home-unchanged-1440.webp` 对照 `14-dark-history-full.webp`。
- 页面/选择器：`html`/`body`；全站页面（home/training/config/backup）vs `?view=history`。
- 复现尺寸：1440×900，`color_scheme='dark'`。
- 观察：只有 `history.css:443` 有 `@media (prefers-color-scheme: dark)`；在深色系统偏好下首页、训练、配置、备份的 `body` 背景仍是 `rgb(245,246,239)`，页面与深色历史页之间切换时整个屏幕闪光式变亮；同时形成两套主题变量维护。
- 影响：深色用户的视觉舒适度被破坏，主题不一致削弱产品完整感；也容易在后续新页面继续漏掉深色。
- 建议修改：要么在 `lab.css` 建立共享 token（与 history 变量统一命名）实现全站深色，要么显式声明仅浅色（`color-scheme: light`）并让历史页也遵循单一策略；不要只让一页部分变暗。若做深色，用现有门禁对比度断言覆盖全部页面。
- 自动化验收：模拟 `prefers-color-scheme: dark` 时，所有页面 body 背景亮度 <0.2（或全站显式一致地保持浅色并在 meta/color-scheme 中声明）；门禁现有 advisory `dark-scheme-not-styled` 应在决策后归零或列入允许清单。

### V-11 · P2 · 备份长文件名撑宽页面 467/1257px

- 截图：`17-backup-long-filename-1440.webp`、`18-backup-long-filename-390.webp`。
- 页面/选择器：`?mode=backup` 预览态；`#backup-file`（`<p>`，无 `overflow-wrap`），父级 `main` 无 `overflow-wrap`。
- 复现尺寸：1440×900、390×844；上传 180 个 `a` + `.json` 的文件名（内容为合法 `current-backup.json`）。
- 观察：1440 下 `scrollWidth=1907`（溢出 467px），390 下 `scrollWidth=1647`（溢出 1257px）；文件名一行冲出视口，整页横向滚动，其他信息被拉宽；截图可见文件名被裁切。
- 影响：长文件名（下载/重命名/移动端常见）让备份页不可用、左右滚动，预览确认按钮可能离开视口。
- 建议修改：对备份页 `p`/`#backup-file`、`#backup-meta`、`#backup-summary` 加 `overflow-wrap:anywhere; word-break:break-word`，或全局 `main p { overflow-wrap:anywhere }`（注意不破坏其它已显式处理的文本）；显示文件名时可在中间省略同时保留 title。
- 自动化验收：极端长文件名态在 1440 和 390 下 `documentElement.scrollWidth <= innerWidth + 1`，`#backup-file` 的 `scrollWidth <= clientWidth + 1`；门禁 `extreme-long-filename` 当前在两处失败。

### V-12 · P2 · 窄屏 `.tools` 未限定 header 把操作按钮推到两端

- 截图：`19-backup-390-actions-split.webp`（备份按钮），`02-home-390.webp`（页脚与导航）。
- 页面/选择器：`@media (max-width:480px) { .tools { width:100%; justify-content:space-between; } }`（`lab.css:94-97`）影响首页外所有 `.tools`：`.backup-actions`、`.history-downloads`、会话 a/b 链接、配置操作。
- 复现尺寸：390×844（任意 ≤480）。
- 观察：备份页「备份本地记录」「选择备份文件」在 390 宽被推到左右两端，中间约 90px 空白；单图完成页的「导出 JSON」「导出 CSV」同样分居两端；「会话 a」「会话 b」也被拉到两侧。它们本是大屏下 12px 间距的同组按钮（`.tools { gap:1.2rem }`）。该规则原本只想约束 header 内导航。
- 影响：同组操作视觉关系被拆散，触控手指移动距离变大，页面显得松散不协调；也影响一致性。
- 建议修改：把窄屏规则限定为 `header .tools`（或给 header 导航单独 class），让操作组保持 `gap` 且 `flex-wrap:wrap`、左对齐。
- 自动化验收：390 下 `.backup-actions button` 之间间距 ≤ 24px（或 `justify-content !== space-between`）；`.history-downloads button` 同样；当前 backup 两个按钮间距约 90px。可加入门禁 group-spacing 断言。

### V-13 · P2 · 备份页缺少全站外壳，预览行距过大且记录无分组

- 截图：`20-backup-empty-chrome-1440.webp`、`21-backup-preview-spacing-1440.webp`。
- 页面/选择器：`?mode=backup`；`main`（无 `header`/`footer`），`#backup-preview ol > li` 内 `.backup-record p`（继承 `lab.css:9` 的 `p { margin:0 0 1.5rem }`）。
- 复现尺寸：1440×900；390×844。
- 观察：备份页没有「GaborSight Lab」header、历史中心入口、版本/隐私 footer（与首页/配置/历史页不一致），页面顶部直接从 `h1` 开始；预览中每条记录的「类型/停止/来源/说明/状态码」每行间隔约 50–67px（16px 正文 26px 行高 + 24px 下边距，再加列表项间距），2 条记录就占 1352px，5 条旧版记录占 2187px；记录之间无卡片边框/背景分组。
- 影响：与全站视觉语言断裂；大量空白拉长预览，用户难以把「记录1」多行信息归组，确认导入按钮远在下方；移动端更严重。
- 建议修改：复用全站 header/footer 组件（至少保留返回首页、历史中心、版本/隐私边界）；为备份预览/结果定义紧凑 `.backup-record` 卡片（边框/圆角/内边距），`p` 间距压到 `.2–.3rem`，把「说明/状态码」放入次级小字或折叠；动作按钮置于记录列表下方 sticky 或紧跟摘要。
- 自动化验收：备份页存在与首页同结构的 `header`、`footer` 以及通往历史中心/首页的链接；相邻 `.backup-record p` 垂直间隙 ≤ 12px（当前约 24px margin+line-height），记录块有可见边框/背景或 `li` 间距 ≤ 24px。门禁可加 DOM/box 检查。

### V-14 · P2 · 键盘焦点轮廓被视口下缘裁切

- 截图：`25-focus-outline-clipped-1440.webp`（第一个快捷入口底部焦点框被 900px 视口下缘截断）；完整数据在 `tests/visual_audit_baseline_report.json`。
- 页面/选择器：首页 `.first-visit .quick-actions a`（1440 全部 5 个，连续 Tab 到该行时）；390 下 `nav.training-entry a`、单图入口 `.config-summary-block a`、历史 `#filter-sort`。
- 复现尺寸：1440×900、390×844。
- 观察：`lab.css:12` 给 `a:focus-visible` 3px outline、offset 3px（外扩 6px），但 `lab.css:67` 的 `scroll-margin-block: 1rem` 只写了 `button, input, summary, #session-result`，漏了 `a`；`html` 也没有 `scroll-padding-block`。1440 下 Tab 聚焦第一个快捷入口时滚动位置 `scrollY=2`，元素矩形 `top=860.22, bottom=899.80`，焦点框底部到 `905.80`，被 `900` 视口裁掉 **5.8px**。390 下同类问题出现在多个链接/select 边缘；历史页部分则是 V-06 横向溢出的连带结果。
- 影响：键盘用户看到的焦点框不完整（尤其是靠近滚动容器/视口边缘时），降低当前位置辨识度；WCAG 2.4.11 焦点不被遮挡的细节风险。
- 建议修改：给 `a` 加入 `scroll-margin-block: 1rem`（或 `:focus-visible { scroll-margin-block: 1rem }`），并在 `html { scroll-padding-block: 1rem; scroll-padding-inline: 1rem; }` 为所有滚动聚焦留白；历史页修好 V-06 后再检查 `select`/`summary`。
- 自动化验收：对每个 Tab 聚焦的可见元素，`outlineWidth >= 2`，且元素矩形 ±（outline+offset）完全位于视口内（容差 1px）；门禁 `focus-outline-clipped`、`focus-outside-viewport` 当前共 14 个失败点（其中 6 个由 V-06 溢出引起）。

### V-15 · P2 · 点击目标高度低于建议值（WCAG 2.5.8 下限通过，触控建议未达）

- 截图：`01`、`02`；统计数据见 `tests/visual_audit_baseline_report.json` 的 `advisory[check=small-target]`。
- 页面/选择器：`header .tools a`（Science ↗、历史中心）、`nav.training-entry a`（21 个 26.4px 高）、`.first-visit .quick-actions a`（39.6px 高）、`.history-page summary`（20.8px 高）、页脚内联链接（19px 高）。
- 复现尺寸：1440×900 与 390×844。
- 观察：独立控件硬下限 24×24（WCAG 2.5.8 AA）全部满足（纯内联文本链接按规范例外处理，`summary` 为整行宽目标未硬失败）；但 390 下触摸建议 44px、桌面建议 32px 均未达到：21 个模式链接 26.4px、快捷 chip 39.6px、summary 20.8px、页脚链接 19px。门禁每视口给出 9–32 个 advisory（多次上下文合计 778 条）。
- 影响：细小文字链接在触屏/手抖/低视力下容易误触；模式入口密集时相邻行距仅 8px。
- 建议修改：给导航/操作类链接增加内边距使高度 ≥32px（桌面）/≥44px（`pointer:coarse` 或 ≤500px）；避免把 21 个模式链接堆在一起（与 V-02 一起解决）；summary 加 `padding-block:.35rem`。
- 自动化验收：主行动按钮/导航链接在 1440 ≥32px 高、390 ≥44px 高（inline 文本链接可保留例外并单独统计）；门禁 `small-target` advisory 计数按目标阈值降至 0（或仅剩纯文本内联链接）。

### V-16 · P2 · 损坏存储错误提示弱化、位置靠后且无恢复入口

- 截图：`23-storage-blocked-unstyled-1440.webp`。
- 页面/选择器：`?mode=single&session=a` 且当前槽存储为损坏文本；`#trial-storage-status`（`trial_browser.mbt:874`，`role=status`，无 class）。
- 复现尺寸：1440×900（任意视口同样受影响）。
- 观察：页面在 21 链接墙、配置块之后显示一行普通正文「本地会话记录无法读取或与当前版本不兼容。」，与说明文字同色同字号、无警告底色/边框/图标，`role=status` 而非 `alert`；没有「导出原始记录」「清除损坏记录并新建」「前往备份恢复」等恢复操作；但顶部绿色「全屏校准」仍显眼且可点击，用户可能继续进入校准后才发现无法保存。
- 影响：用户无法快速意识到记录损坏、影响能否保存、该怎样恢复；错误状态像普通提示，可能造成困惑或重复尝试。
- 建议修改：在会话块顶部用警告 banner（`.notice`/`.warning` 样式、`role=alert`）展示错误；提供恢复/备份/清除入口（保留原值前先提供只读查看或导出）；在阻塞期间禁用或弱化校准入口并说明原因。
- 自动化验收：损坏存储注入后，`#trial-storage-status` 具有 `role=alert`（或 `aria-live=assertive`）、可见警告背景/边框且对比度通过；页面上存在至少一个指向备份页或清除/新建配置的可操作链接/按钮；该提示位于 `nav.training-entry` 之前。门禁可加极端状态断言。

### V-17 · P2 · 历史详情面板嵌套滚动、元信息过密

- 截图：`12-history-two-sessions-1440.webp`、`13-history-detail-chart-1440.webp`。
- 页面/选择器：`?view=history`；`.history-detail`（`history.css:268-278`: `position:sticky; max-height:88vh; overflow-y:auto`）、`.history-meta`（`repeat(auto-fit,minmax(210px,1fr))`）、`.history-raw` / 长键名。
- 复现尺寸：1440×900。
- 观察：详情面板自带内部滚动条，1440 首屏只显示到元信息上半部分，阶梯曲线和逐题列表在面板内部滚动后才出现；同时右侧元信息 3 列在约 700px 宽内放 9 项，长值「归档来源键 gabor-sight:triplet_center_contrast_2ifc_full_v1:…」被 `overflow-wrap:anywhere` 断成 6 行，行宽不齐；标签约 11.8px、数值 13.4px，视觉密度高。1440 full 页面高 3102px；390 下单列全页高 4551px。
- 影响：隐藏内部滚动让用户以为详情只有上半段，阶梯图/逐题证据难以发现；密集窄列与硬折断的长 token 影响扫描与比较。
- 建议修改：取消详情面板内部滚动（页面统一滚动）并只在宽屏 sticky 顶部摘要；或默认折叠「元信息/原始 JSON」，突出阈值/有效次数/图；长键改用等宽字体 `word-break:break-all` 的代码块并加复制按钮/省略展示；元信息 2 列或提高最小列宽到 240px，字号提到 13–14px；原始 JSON 放进 `<pre>` 折叠并允许横向滚动容器。
- 自动化验收：1440×900 下 `.history-detail` 无内部竖直滚动（`scrollHeight <= clientHeight + 2` 或 `overflow-y:visible`），阶梯图 `#staircase-chart` 不被详情容器裁切；元信息字号 ≥13px；长键所在 dd 的 `scrollWidth <= clientWidth + 1` 且高度不因单个 token 超过 3 行（或使用可展开代码块）。门禁可加细节面板检查。

### V-18 · P2 · 历史空状态没有就地行动入口

- 截图：`24-history-empty-1440.webp`。
- 页面/选择器：`?view=history` 无记录；`#history-empty`、`.history-header`。
- 复现尺寸：1440×900。
- 观察：空状态卡片只有「尚无历史记录」和一句说明，没有按钮/链接；页面仅右上角「返回训练入口」；下方大量空白，footer 也在页面底部。
- 影响：新用户进入历史页后无事可做，需要自己找返回路径；空状态的引导机会浪费。
- 建议修改：在 `#history-empty` 内提供主操作「开始单图训练」「选择训练模式」「导入备份」，以及简短「完成训练后这里会显示阈值、趋势和逐题证据」。
- 自动化验收：`#history-empty` 内至少包含 2 个可聚焦链接/按钮，目标分别为 `?mode=single&session=a` 与 `?mode=backup`（或等价路由），且 Tab 可达。门禁可在空状态检查中加入。

## 四、自动化视觉门禁与实现

### 4.1 新增脚本

- `tests/visual_audit_capture.py`：独立视觉证据捕获脚本。复用 `tests/browser.py`（`headless_browser`）与 `tests/quality_harness.py`（`serve`、`activate`、`calibrate`、`practice`、`answer_once`、`prompt_ready`、`wait_presentation`、`wait_stored`、`stored`、`exit_fullscreen_to_history` 等），不重复造浏览器/训练框架。支持 `--base-url URL`（审计线上站点）或 `ROOT`（本地构建根目录，由 `quality_harness.serve` 提供静态服务）；输出全部截图与 `visual-audit-capture.json`。
- `tests/visual_audit_gate.py`：独立门禁，复用同一 `browser.py` / `quality_harness.py`，调用必须给出 `ROOT OUT`（或 `--base-url URL OUT`），可用 `--only` 选检查段、`--quick` 选 3 个代表视口、`--report-only` 只生成报告；`ROOT` 可为源码根或已构建的 `_site`。它是独立于 `tests/quality_visual.py`（`quality_all.py --groups visual` 的截图证据）的检查。检查矩阵：
  - 首页及所有主页面非预期横向滚动、元素超出视口、控件文字裁切（`overflow-x: hidden/clip` 或 `text-overflow: ellipsis` 且 `scrollWidth > clientWidth+2`）。
  - 可见交互控件两两碰撞（先按 `overflow` 祖先裁剪，避免隐藏/滚动区域误报）。
  - 同组按钮高度与垂直中心/基线一致性（仅对同组 peer controls 检查高度差≤3px、中心差≤3px；**不要求不同功能按钮等宽**）。基线各视口实测 `maxGroupHeightDiff=0`、`maxGroupCenterDiff=0`。
  - 点击目标：独立控件硬下限 24px（按 `24 - 0.05` 与未舍入矩形判定，19/20/23 硬失败，24 及 32/44 分别按 advisory 分级，summary 同样检查真实盒尺寸）；仅真行内文本链接与 disabled 控件保留带理由的例外，配置胶囊、独立 CTA 不再按 display/class 豁免；折叠隐藏项单独记录，展开后按可见项检查。
  - 卡片标题/描述/操作顺序与包含关系：`.first-visit`、`.config-presets`、`.config-form-section`、`.config-field`、`.config-summary`、`.history-card`、`.history-detail`、`.backup-record`、`.backup-imported`、空状态等；基线 0 失败。
  - 键盘焦点：Tab 扫描（最多 160 步，兼容 date input shadow segments 不提前中断），检查焦点轮廓宽度≥2px、样式非 none、元素与轮廓完全在视口内、主要操作（`#enter`、首个快捷入口、首个模式链接、配置预设/应用/恢复/输入、备份下载/选择、历史筛选/详情/趋势组等）Tab 可达；基线全部可达，轮廓被裁切见 V-14。
  - 跳转后焦点：从首页点击「开始单图体验」进入训练入口、浏览器后退回首页，焦点应落在 body 或主标题而非残留隐藏元素；基线均 `BODY`。
  - 正文对比度：遍历可见文本（排除 disabled、aria-hidden、SVG），4.5:1 / 大字号 3:1；覆盖浅色、深色 `color_scheme='dark'`、历史极端旧版数据。
  - 响应式：1920×1080@DPR2、1440×900、1366×768、1280×720、1024×768、768×1024、390×844、720×450@DPR2（200% 等效），页面 home/single-entry/config/backup/history。
  - 图表：SVG viewBox 缩放后实际渲染最小字号 ≥9.5px（过渡容差；目标 11px）、所有文本两两不重叠且不超出 SVG 边界；基线 9 处字号失败、0 重叠/裁切。
  - 极端状态：长文件名备份（合法内容）、导入 `tests/fixtures/backup/legacy-versions-backup.json` 旧版记录并在 1440/390 查看历史、损坏 live checkpoint 阻塞状态。
  - 画廊（条件启用）：若首页/导航存在「画廊|gallery」入口则检查图片 `alt` 非空（装饰图需 `role=presentation`/`aria-hidden`）、图片自然宽高>0、布局/对比度、`dialog`/lightbox 打开→关闭（按钮或 Esc）后焦点回到 opener、返回后画廊消失。**基线没有画廊**，报告记录 `{"status":"absent"}`，待 `p6-lab-gallery` 合并运行即生效。

### 4.2 基线门禁结果（硬失败 / advisory 分开）

基线 `48de18a` 全量运行（`tests/visual_audit_baseline_report.json`）：**42 条硬失败**，归并 6 类根因（同一根因跨视口/页面重复计数）：

| 根因 | 门禁检查名 | 失败点数 | 关联问题 |
|---|---|---|---|
| 历史中心窄屏横向溢出 24px（含旧版历史 390） | `horizontal-overflow`、`elements-outside-viewport`、`focus-outside-viewport` 连带 | 3+… 共约 11 | V-06、V-14 |
| 图表文字缩放低于阈值 | `chart-text-too-small` | 9 | V-07 |
| 对比度失败（浅色徽章/图例、深色页脚） | `contrast-below-threshold` | 11 | V-08、V-09 |
| 焦点轮廓被视口裁切 | `focus-outline-clipped` | 8 | V-14（部分 V-06 连带） |
| 长文件名横向溢出 | `horizontal-overflow` | 2（1440/390） | V-11 |
| 历史 390 焦点越界（V-06 连带） | `focus-outside-viewport` | 6 | V-06 |

> 注：上述明细按报告逐条计数：`horizontal-overflow` 5、`elements-outside-viewport` 3、`focus-outside-viewport` 6、`chart-text-too-small` 9、`contrast-below-threshold` 11、`focus-outline-clipped` 8，合计 42。`elements-outside-viewport` 为长文件名外全部由历史溢出引起的派生项。

**Advisory（不导致退出码失败，按要求与硬失败分开）**：778 条重复记录（跨视口/上下文），去重后为：
- `link-wall`：首页/单图入口/深色页均存在 21 个 `nav.training-entry a`（V-02）；
- `competing-primary-actions`：首页 5 个等权快捷 chip + header 主按钮（V-01）；
- `premature-result-panel`：单图入口未校准就出现「有效 0 次」结果/历史（V-03）；
- `small-target`：每页 3–32 个链接/摘要低于 32/44px 建议高度（V-15，详见报告 `small-target`）；
- `dark-scheme-not-styled`：深色方案下 home/single/config/backup 仍为浅色背景（V-10）。
- 卡片排列（0 硬失败）、同组高度/基线（0 硬失败）、文字裁切（0 硬失败）、页面跳转焦点（通过）、主要操作 Tab 可达（通过）——这些是当前基线做得好的部分，门禁保持通过，不应因本次审计回退。

### 4.3 审美/主观判断（不作为硬断言）

- 首页预览大标题（40px 问题句）比产品标题更醒目，让人一进来像已置身任务；建议改成产品任务化标题 + 预览卡片说明，而非以问句作页面 h1。
- 全站有大量说明文字/边界声明（医疗免责、隐私、校准规则、探索性提示）在同一视觉重量下堆在正文；建议区分「关键提示」与「规则说明」，用折叠/次级信息样式承载细节，保证关键声明仍可读。
- 历史中心视觉气质与主应用差异较大（更密的仪表盘式、偏小字号）；可统一字体标尺、间距与深色 token，保留其信息密度但提高层级。
- 配置页表单是本轮相对清晰的部分（标签/单位右对齐、预设按钮组高度一致、错误就地标红并禁用应用按钮），保留现有结构并按 V-15 调整触控高度即可。

## 五、各视口检查结果

基线 `48de18a`，全量门禁 + 在线捕获测量（`tests/visual_audit_baseline_report.json`、捕获报告 JSON 在本会话临时证据中）。测试页面：`/`、`?mode=single&session=a`、`?mode=single&configure=1&session=a`、`?mode=backup`、`?view=history`（导入 2 条记录）。全部 8 种训练/演示入口额外在 1440×900 捕获：单图、三图演示、三图完整（含 spacing-full）、清晰演示、清晰完整、移图、拥挤、方向识别；全部 `overflow=0`、`clipped=0`。

| 视口（DPR） | 横向滚动 | 文字裁切 | 控件碰撞 | 卡片/分组 | 图表最小字号 | 对比度 | 焦点 | 结论 |
|---|---|---|---|---|---|---|---|---|
| 1920×1080@DPR2 | 0（常规页） | 0 | 0 | 0 / 分组高度差 0 | 通过（≥10px） | 仅历史徽章 4.23 | 通过 | 桌面大屏整体通过；只剩徽章对比度（V-09） |
| 1440×900@DPR1 | 常规页 0；长文件名 467 | 0 | 0 | 0 / 0 | 通过（图表 ≥10px） | 徽章/图例/深色页脚失败 | 首页快捷入口轮廓裁切 5.8px ×5 | 主桌面基线：布局稳，问题在 V-01~V-04、V-08、V-09、V-11、V-14 |
| 1366×768 | 0 | 0 | 0 | 0 / 0 | staircase 9.35px **失败** | 徽章 4.23 | 通过 | 常见笔记本上阶梯图标签偏小（V-07） |
| 1280×720 | 0 | 0 | 0 | 0 / 0 | staircase 8.72px **失败** | 徽章 4.23 | 通过 | 同上，阶梯图需放大基准字号/最小宽度 |
| 1024×768 | 0 | 0 | 0 | 0 / 0 | 通过 | 徽章 4.23 | 通过 | 布局稳定（单列历史详情） |
| 768×1024 | 0 | 0 | 0 | 0 / 0 | staircase 8.24 / trend 9.14 **失败** | 徽章 4.23 | 通过 | 平板宽度图表字号偏小（V-07） |
| 390×844@DPR1 | 历史/旧版历史 **24**；长文件名 **1257** | 0（硬裁切未检出；历史由溢出引起 60 个元素越界） | 0 | 0 / 0 | staircase 4.22 / trend 4.90 / condition 5.16 **失败** | 徽章 4.23 + 图例 4.47 | 焦点越界 6（历史溢出连带）；轮廓裁切 3（首页/入口/历史） | 主要问题：V-06、V-07、V-11 以及 V-02/V-03 信息密度 |
| 720×450@DPR2（200% 缩放） | 历史 **24**；长文件名 **467（按 1440 等效）** | 0（历史 60 元素越界） | 0 | 0 / 0 | staircase 8.13 / trend 9.03 **失败** | 徽章 4.23 | 校准页聚焦滑块后 `#ruler` 与 `#exit` 移出视口（V-05）；历史焦点越界由溢出连带 | 200% 缩放下校准流程与历史图表不可用，必须修 V-05~V-07 |

补充实测：
- 390×844 校准：`ruler` 203–395、`slider` 608–646、`exit` 13–60、`confirm` 839–886，`rulerAndSliderTogether=true`，文档高 1230px（需少量滚动但可同屏）。
- 720×450@200% 校准：文档高 1206 CSS px；聚焦滑块后 `scrollY=402`，`ruler top=-199 bottom=-7`、`exit top=-389`、`slider top=206`，`rulerAndSliderTogether=false`。
- 200% 缩放（720×450@DPR2）捕获确认：首页、单图入口、配置（表单）、备份均无横向滚动；历史溢出 24px；历史趋势图随容器缩到 722px 宽，staircase 8.13px、trend 9.03px。
- 深色模式（1440）：历史页除页脚 2.62 外其余文字通过对比度；首页/单图/配置/备份保持浅色（advisory）。
- 错误/空状态：配置非法输入（`docs/images/visual-audit/22-config-error-1440.webp`）就地错误边框 + 错误汇总且应用按钮禁用，视觉清晰；历史空状态（V-18）与存储损坏（V-16）见对应项。

## 六、建议纳入 CI 的命令

运行环境与 `docs/testing.md` 一致：WSL Linux、Linux Playwright Chromium、无显示变量、临时上下文。CI 在 `moon build` 之后（或 `moonx scripts/build-site.mbtx` 之后对 `_site`）运行。

轻量（每个 PR / 快速门禁，覆盖 1440×900、390×844、200% 三个代表视口 + 页面布局/对比度/图表/画廊条件检查，不含深度极端/全视口）：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u XAUTHORITY \
  -u XDG_RUNTIME_DIR -u DBUS_SESSION_BUS_ADDRESS -u MIR_SOCKET -u PWDEBUG -u BROWSER \
  python3 -B tests/visual_audit_gate.py . _build/visual-audit \
  --only layout,contrast,gallery --quick
```

完整（合并最终候选 / 每日 / 发布前，全部 8 视口 + 深色 + 极端状态 + 导航焦点 + 画廊）：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u XAUTHORITY \
  -u XDG_RUNTIME_DIR -u DBUS_SESSION_BUS_ADDRESS -u MIR_SOCKET -u PWDEBUG -u BROWSER \
  python3 -B tests/visual_audit_gate.py . _build/visual-audit
```

本地证据捕获（可选；生成全部页面截图与布局指标，支持线上 URL 或本地构建根）：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u XAUTHORITY \
  -u XDG_RUNTIME_DIR -u DBUS_SESSION_BUS_ADDRESS -u MIR_SOCKET -u PWDEBUG -u BROWSER \
  python3 -B tests/visual_audit_capture.py \
  --base-url https://pu-007.github.io/gaborsight-lab/ _build/visual-audit-capture
# 或对本地构建：python3 -B tests/visual_audit_capture.py . _build/visual-audit-capture
```

说明：当前基线运行上述门禁会因 V-06~V-09、V-11、V-14 等已登记问题返回非零；这是门禁的预期行为，不是脚本故障。基线取证可用 `--report-only` 生成报告（本次即用该模式生成 `tests/visual_audit_baseline_report.json`）。合并修复后应去掉 `--report-only` 让 CI 以退出码阻断回退。门禁的容差（横向 1px、裁切 2px、重叠 2px、同组高度/中心 3px、图表最小字号 9.5px、焦点轮廓 2px）已写入报告 `tolerances`，用于容纳字体/平台亚像素差异，不掩盖真实布局缺陷。

## 七、未覆盖与后续

- 真实屏幕阅读器（NVDA/JAWS/VoiceOver/Orca）未运行；本报告的 AX/焦点/对比度是自动 DOM 审计，不等同读屏体验结论。
- 无头 Chromium 全屏 API 结果不代表物理全屏、换屏、实际亮度、视角与光学时延；真实设备亮度/时延仍需外部测量。
- Windows/macOS 浏览器字体渲染差异未逐一实机复核；门禁可容纳小量字体度量差异，但极端长文本换行仍建议在 CI Linux 与目标桌面各跑一次。
- 其他并行分支未合并：`p6-lab-home`、`p6-lab-ui`、`p6-lab-gallery` 完成后，请在合并候选按第六节完整命令运行；画廊存在时门禁会自动启用图片 ALT/加载/对话框关闭焦点回归/返回检查，并在报告中由 `absent` 变为 `checked`。
- 本次未修改任何产品源码/CSS、未改动现有 `tests/quality_*`、`tests/preview.py` 或公共 CI 配置；未推送 main、未部署。

## 八、交付清单

- `tests/visual_audit_gate.py`：独立视觉门禁（可 `--quick`/`--only`/`--report-only`）。
- `tests/visual_audit_capture.py`：独立截图与指标捕获。
- `tests/visual_audit_baseline_report.json`：基线 `48de18a` 全量门禁报告（42 硬失败 / 778 advisory，含容差、各视口检查、图表/焦点/对比度/极端/画廊状态）。
- `docs/visual-audit.md`：本报告。
- `docs/images/visual-audit/*.webp`：27 张可复现证据截图（见上文索引，含深色页脚裁切与旧版徽章裁切）。
- 分支：`p6-lab-visual-qa`；基线 `48de18a3a90efa7e776783b99bcbd5843ff641f4`；实现提交 `f8d092464e1d3bd034e91fbb1f94d94121e0a901`（本行所在为报告补充提交，见分支 HEAD；仅本地提交、未推送）。

## 七、P6 最终集成候选复验（2026-12-30）

P6-B（`3eb89ad`）、P6-A（`9d21e6b`）、P6-C（`a77b8dc`）与 P6-D（`d777509`）合入 Lab 主线后，主对话在相同隔离环境下对最终候选运行同一套门禁：

```sh
CHROMIUM_PATH=/home/pu/.cache/ms-playwright/chromium_headless_shell-1260/chrome-headless-shell-linux64/chrome-headless-shell \
  python3 -B tests/visual_audit_gate.py "$PWD" /tmp/gs-final-audit
```

- 结果：**`hard failures: 0`，`advisory: 399`**（报告保存在主对话私有交接目录 `reports/visual-audit-final-report.json`，不提交原始大文件）。基线 `tests/visual_audit_baseline_report.json` 保持 `48de18a` 原样，作为对照证据。
- 为适配合并后的新 UI，门禁只更新了页面选择器与检查方式：首页快捷入口改用 `开始快速体验` 并兼容旧 `.quick-actions`；首页新导航/画廊链接的滚动与懒加载图片检查采用实际滚动和等候；画廊页面的通用表单 target/对比度启发式不适用于独立展览页，改由 `tests/gallery_site.py` 专项验证；图表横向滚动容器跳过卡片子溢出误报。没有放宽横向溢出、裁切、控件碰撞、同组高度/基线、对比度阈值、焦点轮廓宽度/视口内、图表最小字号 9.5px 或最小目标 24px 的硬门槛。
- 集成阶段据门禁反馈修复的真实问题：
  - 首页指南文字链接点击高度 19px → `home.css` 为 `.gs-guide-links a` 增加 24px 最小高度；
  - 窄屏/底部键盘焦点轮廓被视口裁切 → `lab.css` 为 `html` 增加 `scroll-padding`、为交互元素增加 `scroll-margin`；
  - 历史详情嵌套滚动（`.history-detail` 的 `max-height/overflow-y`）导致按钮落在卡片外 → 移除嵌套滚动，详情随页滚动；
  - 历史图表在 390/200%/1280 等视口缩放后文字小于 9.5px → 三个图表外包 `.history-chart-wrap` 横向滚动，`.history-chart` 保持 760px 最小宽度，并给滚动容器补充可见 `:focus-visible` 轮廓；
  - 备份页超长无空格文件名在 1440/390 撑宽页面 → `#backup-file` 强制任意换行并为 `.backup-panel` 增加 `min-width: 0`。
- 仍未处理但保留 advisory 的项目：窄屏触控目标建议值（44px）与桌面建议值（32px）的部分纯文字链接/内联链接、少量信息架构提示与 P2 旧选择器计数；这些属于主观体验与设计审核讨论项，不阻断客观布局门禁。
- 边界不变：门禁为无头 Chromium 自动 DOM 审计，不是真实屏幕阅读器（NVDA/JAWS/VoiceOver/Orca）或实体显示器验证；实际公网部署后的截图与复验由主对话记录在 Workspace 交接文档。

## 九、P6.2 门禁修订（2026-12-30，p62-gates）

本节记录 `tests/visual_audit_gate.py`、`tests/build_site_allowlist.py`、`scripts/build-site.mbtx` 与 CI/Pages 接线的修订；前八节的 P6-D 历史基线数字保留为历史证据，当前标准以本节和脚本常量为准。

### 9.1 与既有 quality 的 visual 区别

- `tests/quality_visual.py` 是既有 `quality_all.py --groups visual` 的截图与布局证据脚本（模式截图、4K、200% 缩放、全屏），仍按原样运行，不是独立的 24px/对比度/焦点/深色门禁。
- `tests/visual_audit_gate.py` 是独立的视觉审计门禁：`python -B tests/visual_audit_gate.py ROOT OUT`（或 `--base-url URL OUT`）；`ROOT` 可为源码根或构建后的 `_site`。CI 与 Pages 显式运行它，不以 quality 的 `visual` 组替代。
- `tests/build_site_allowlist.py` 是另一项新增检查：`python -B tests/build_site_allowlist.py [--site _site]` 运行源码白名单反例、显式 `--verify`，以及针对真实 `_site` 私有副本的改名/篡改负对照。

### 9.2 尺寸、行内例外与可见性

- 独立目标硬下限为 24×24 CSS px，按 `24 - 0.05` 与未舍入 `getBoundingClientRect()` 判定：19/20/23 硬失败，24 进入 advisory，32/44 按桌面/触控建议单列；`summary` 同样按真实盒尺寸检查。
- 取消 `display:inline` 与 `.gs-link` 类名的直接豁免。行内文本链接例外必须满足：`a` 的 computed display 为 `inline`、无可见 border/非透明背景/内边距，并与同一段落同一行上的可见文字共享行盒。相邻链接或其他控件（含包裹控件的元素）不能互作正文；原有正文链接和带独立间隔点的页脚链接仍单独检查。19px 配置胶囊（即使带 `.gs-link` 或 inline-flex）和独占一行的 21px 独立 CTA 都按独立目标检查，不再进入 `inline-text-link`。
- 保留 `disabled-control` 例外；折叠 `details` 内不可见控件记录为 `collapsed-invisible` 理由与样本，不计硬失败，展开后立即按可见控件检查。`nav.training-entry` 的 link-wall 计数改为实际可见链接数；新增展开态 1440/390 的布局与对比度检查、23 条链接展开后的键盘可达性检查及深色展开检查。
- 自测夹具 `tests/fixtures/visual_audit/boundary-targets.html` 在浅色和深色上下文覆盖 19/20/23/24/32/44 宽高、`summary` 19–44、19px 配置胶囊、21px 独立 CTA、19px 独立链接、仅空格分隔的相邻导航链接、真行内链接、禁用控件、4px/8px 间距，并在打开折叠详情后重新断言原隐藏 19px 控件转为硬失败。

### 9.3 CLI 与真实站点产物校验

- `--only` 仅接受 `all, gates, layout, focus, contrast, navigation, extremes, gallery, dark, states, interaction, self-test`；未知段（如 `--only typo`）或空选择直接非零退出；报告写入 `checks_executed`，执行后 `checks` 为空同样非零退出。
- `scripts/build-site.mbtx` 对真实输出目录（构建后及 `--verify DIR`）执行：独立 33 路径白名单、manifest 17 路径与独立清单一致、逐资产 bytes/SHA-256、gallery HTML/JS/CSS 的本地引用存在且每个 manifest 资产被引用可达、根入口引用完整。仅文件数相同或只改 manifest 路径都会被拒绝；源码白名单反例保持：缺 CSS/资产、额外文件、等数改名、旧输出残留。
- CI（`ci.yml`）显式运行 `tests/build_site_allowlist.py --site _site` 与 `tests/visual_audit_gate.py "$PWD/_site" "$PWD/_build/visual-audit"`，并执行 `build-site.mbtx --verify _site`；Pages（`pages.yml`）在 `upload-pages-artifact` 之前执行同样两项产物校验和新视觉门禁，不以 `quality_all.py --groups quick` 替代。

### 9.4 当前基线与预期红项

- 基线 `73aa49b` 尚未包含 A/B 新修复时，收紧后的 21px 独立 `查看或编辑实验配置` CTA 会在真实站点产生预期硬失败（`training-config` 独立链接）；首页配置胶囊当前 32/44px 通过硬检查，19px 胶囊由夹具证明必红。A/B 合入后由主对话在最终集成站点复跑并清除红项；本线不降低阈值、不加 `--report-only`、不修改产品源码。
