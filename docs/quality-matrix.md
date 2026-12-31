# P2 质量矩阵与回归入口

[文档目录](README.md) · [交互与视觉验收](testing.md) · [应用状态](application.md)

本页记录 2026-12-29 在独立工作树 `work/p2-lab-quality` 上补齐的跨模式、故障恢复、跨标签、可访问性与视觉验收。基线：

- Lab `17271d44d1eca7e8c30133022195ef3247182ad2`（依赖已发布 Science `0.5.0`，注册表 ZIP SHA-256 `44739b47b25f5a021ca83d9e1c8a21d313e17820ea76297964e2ee13eadfa869`）。
- Science `ddcf32b159a00c14213122f7a21757ea053fb902`；Workspace `aa48c42489dfd13dd1c18669d7a5c2b9ba34255e`。
- 本机验证环境：WSL2 Linux（Arch），`moon 0.1.20261207` / `moonc v1.0.0-rc2+ca74ebe6d`，Python 3 + Playwright `1.66.1`，Playwright Chromium Headless Shell（`~/.cache/ms-playwright/chromium_headless_shell-1260`），无显示服务、无桌面连接，所有浏览器上下文均为临时隔离配置。CI 使用 Ubuntu、Playwright `1.66.0` 与 Chromium Headless Shell。

> **P4 更新（2026-12-30）：** 当时 Lab 主线升级到注册表 Science `0.6.0`（ZIP SHA-256 `3d93a390fec88943ae62afce25046cdbdcfb6a5d40a143d06a079dd14ca64ffc`，362 文件）并接入 `photometry.contrast_sensitivity`。在 WSL 隔离环境重新执行十组质量矩阵分组（`smoke,backup,integration,config` 77.9s 与 `cross-mode,resilience,tabs,history,a11y,visual` 200.3s，parallel 2）、`preview.py`、`single-demo`、`modes-browser`、`triplet-browser`、`clear_demo --combined`、`full_modes`、`full_mode_edges` 及 `scripts/release.mbtx check`（本地，未上传）全部通过；本页 P2 基线 SHA、版本与耗时保留为历史记录。

> **P5 更新（2026-12-30）：** Lab 主线新增首页首次使用说明/版本页脚、`scripts/build-site.mbtx`、`tests/public_demo.py` 与 `.github/workflows/pages.yml`。在 WSL 隔离环境重新执行 `preview.py`、`quality_all.py --groups quick`（smoke 22.9s、a11y 5.9s）与 `visual`（29.6s）全部通过；本地 `/gaborsight-lab/` 子路径完整 `public_demo.py`（五模式、快速体验与完整实验、真实 JSON/CSV 下载与独立复算、历史、备份导出/只读导入、配置/自定义/错误提示、深链接、前进后退、同源跨标签冲突、独立上下文、1440×900/1920×1080 DPR2/390×844/200% 缩放与全部请求 GET 审计）通过；详见 [在线 Demo](pages.md)。

> **P6 更新（2026-12-30）：** 首页重构、全局设计系统、视觉科学画廊与独立视觉审计合入 Lab 主线；新增 `tests/home_browser.py`、`tests/ui_controls.py`、`tests/gallery_site.py` 与 `tests/visual_audit_gate.py`。最终候选在 WSL 隔离 Chromium 重跑 `preview.py`、`public_demo.py`（本地 `/gaborsight-lab/` 子路径完整流程）、`home_browser.py`、`ui_controls.py`、`gallery_site.py` 与完整十组质量矩阵；`visual_audit_gate.py` 最终 0 硬失败（advisory 保留给主观评审）。历史版本兼容与下载复算由同提交 CI 与既有脚本继续覆盖；详见 [视觉审计](visual-audit.md) 与 [在线 Demo](pages.md)。

## 一、覆盖矩阵

既有覆盖已经充分的部分不重复实现；新增脚本只补缺口，并复用其下载和状态契约。

| 路径 / 风险 | 既有覆盖（基线已有） | 本轮新增或复核 | 状态 / 边界 |
|---|---|---|---|
| 单图、三图演示、清晰演示的同源切换和两历史槽 | `tests/clear_demo.py --combined` + `recompute_clear_demo.py --combined`：顺序打开五种演示协议、a/b 两槽、失焦/退出/重校准重试、刷新/进程重启、保存失败键盘重试、超时、无效应答停止、真实下载逐字节与逐列复算 | 复核同一来源隔离和下载复算；`quality_cross_mode.py` 把全部 13 条当前路由放进同一持久 profile 交错切换 | 既有覆盖保持；新增覆盖完整实验、移图、拥挤、方向识别和跨模式重复切换 |
| 移图、拥挤中心存在性、拥挤方向识别 | `tests/modes-browser.mbtx` + `recompute_modes_demo.py`：两档视口、7 次线性阶梯、方向/开口序列、超时/重载/失焦恢复、实际下载、12 类篡改拒绝 | `quality_cross_mode.py` 在同源上下文与其它模式交错运行并独立重放；`quality_resilience.py` 补全模式焦点、超时、重复点击/按键与存储失败 | 既有 0.4.0/0.5.0 主路径保持；新增独立 Python 参考也复算其下载 |
| 四个完整实验正常路径（清晰、中心对比度、侧翼间距、无侧翼对照） | `tests/full_modes.py` + `full_mode_reference.py`：两档视口、等待校准、练习隔离、7 次作答到反转停止、下载与逐字段负例 | `quality_cross_mode.py` 覆盖同源交错、历史槽和重启；`quality_resilience.py` 补 `clear-full`/`triplet-*-full` 的超时、重复按键、重复点击、存储写失败、刷新与 DPR/视口变化 | 完整实验两档正常路径仍由原脚本负责；新增边界只在 1440×900 DPR1 |
| 完整实验边界（全屏中断、零有效、最大有效、重复应答） | `tests/full_mode_edges.py`：1440×900 DPR1 的四模式中断→重试同计划→停止、12 次有效上限、重复按键一次提交 | 复核既有步骤；不再重复同一全屏中断路径，改补焦点丢失、超时、写失败和重载 | 既有边界保持 |
| 同源多模式交错切换、历史污染、同名字段复用、错误阈值、重启恢复、历史独立复算 | 既有 `clear_demo.py` 只覆盖单一组协议和两槽；`full_modes.py` 每模式单独上下文 | 新增 `tests/quality_cross_mode.py`：13 条路由（单图 a/b、三图演示 3 + 完整 3、清晰演示/完整、移图、拥挤、方向识别）在同一持久浏览器 profile 中按交错顺序完成练习与 7/4 次正式作答并真实下载 JSON/CSV；每一步核对只新增/更新自身存储键，其他记录字节不变；`quality_reference.py` 独立重放抽题、计划快照、校准、阶梯、阈值/缺失原因、CSV 全部关键列；结束全部 13 条后关闭浏览器进程、以同一 profile 重新启动，逐模式重新打开并再次下载；CSV 逐字节一致，JSON 仅运行期门槛字段差异受控，历史字段完全一致 | 新增；见下方缺陷 Q-3 |
| 移图/拥挤/方向/完整模式下载的独立参考 | 既有 `recompute_*` 脚本对各自固定流程做完整复算和负例 | `tests/quality_reference.py` 以同一份独立 Python 参考覆盖全部协议；`quality_smoke.py --modes ...` 可单独跑任一协议验证 | 新增参考不导入 Lab 或 Science；负例仍由既有 `full_mode_reference.py`、`recompute_*` 脚本覆盖 |
| 页面刷新、浏览器重启、全屏退出、失焦、中途重校准 | 既有 single-demo/modes-browser/clear_demo/full_modes/full_mode_edges 覆盖多种模式；`calibration.py` 覆盖校准界面 DPR/缩放/失焦/退出 | `quality_resilience.py` 补：完整模式活动尝试中刷新（`FocusLost` 或 `PageRestart`）→ 575 mm 重校准重试；完整模式焦点丢失（iframe 真实转移 DOM 焦点）→ 重试；`#restart` 清空校准后重确认；跨模式重启在 `quality_cross_mode.py` | 0.1.0 升级、0.2.0 旧只读仍由 `legacy_registry.mbtx` 等既有脚本负责 |
| 视口变化、DPR 和缩放变化 | `calibration.py` 覆盖校准界面通过 CDP 修改视口、DPR、缓冲宽度；`preview.py` 覆盖窄屏预览 | `quality_resilience.py` 覆盖确认后 DPR 1→1.25→1 和活动作答中视口 1440×900→1200×800：校准失效阶段、作答无效 `CalibrationChanged`、同计划重试和新 epoch；`quality_visual.py` / `quality_a11y.py` 覆盖 200% 缩放等效布局 | 缩放为 CDP/视口等效，不是真实浏览器 UI 菜单缩放 |
| 连续按键、重复点击、作答超时、有效次数和阶梯不重复计数 | 既有 modes-browser/clear_demo/full_mode_edges 覆盖部分应答重复和超时 | `quality_resilience.py`：同步双击开始/结束、作答前连续按键、提示后按正确键+错误键+正确键、完整实验超时→重校准重试同一计划→一次有效；逐项核对 `attempts`、`accepted_responses`、阶梯 `responses`、`plan_id`/`next_plan` | 新增覆盖完整实验清晰图像的上述组合；其它模式已有各自重复按键验证 |
| 存储写入失败、不完整/损坏存储、旧版本状态、运行期与历史不一致 | 既有 `clear_demo.py` 覆盖单图 b 槽保存失败与键盘重试；`persistence_wbtest`/`full_modes_wbtest` 覆盖状态级拒绝；`legacy_registry.mbtx` 覆盖 0.2.0 只读 | `quality_resilience.py`：单图完整记录的 malformed/truncated/null/空串、错误版本/槽/协议版本、缺字段、改目标/结果/接受数/阶梯、旧包版本、跨模式键误放、旧键无注册表后缀和只读旧链接；完整模式在开始/作答/结束三处注入 `QuotaExceededError`，Pending save 不修改旧记录，重试恰好提交一次；运行中外部改写存储后页面导出旧状态、刷新后静默切换 | 恢复校验不证明来源未被伪造；包摘要由构建戳核对；见缺陷 Q-3 |
| 跨标签并发（同槽/异槽、覆盖、回滚、重复保存、结束后旧页） | 基线未实现协调，`testing.md` 原记录为风险 | 新增 `tests/quality_tabs.py`：同一隔离上下文多标签页逐一复现同槽交错、异槽独立、旧页继续、旧快照回滚、重复保存、结束后旧页复活、全屏/焦点竞争；输出 `tabs-report.json` | 基线复现 Q-1 至 Q-4，修复后以 `--expect-fixed` 回归，见第二节 |
| 键盘、焦点、可访问性树、对比度、控件名称和状态、缩放 | `preview.py`、`calibration.py`、`clear_demo.py`、`modes-browser.mbtx`、`full_modes.py` 覆盖部分键盘路径和可见焦点 | 新增 `tests/quality_a11y.py`：Tab 顺序、Enter/Space、方向键、初始焦点、页面切换/结束焦点、历史摘要、无效控件、AX 树、对比度、200% 缩放和 390×844；保存 `a11y-report.json` | 真实屏幕阅读器（NVDA/JAWS/VoiceOver/Orca）未运行；见第四节 |
| 多视口视觉、4K 局部刺激、缩放、全屏/退出全屏、四模式截图 | 既有 `preview.py`、`calibration.py`、`full_modes.py` 提供部分截图 | 新增 `tests/quality_visual.py`：1440×900 DPR1、1920×1080 DPR2 四模式入口/刺激/提示/结果，390×844 辅助窄屏，4K 单图局部 512×512，200% 缩放，全屏与退出；输出压缩 WebP 与 `visual-report.json` | 4K/缩放为无头模拟，不是实体显示器测量；见第五节 |

## 二、跨标签并发：已修复的存储协调

### 原缺陷与最小复现（已保留为历史证据）

基线曾没有跨标签协调：页面挂载时读取一次整份检查点，之后只把内存里的完整 `Trial` 快照写回同一个 `localStorage` 键，没有写前版本检查或 `storage` 事件监听。`tests/quality_tabs.py` 曾在同一个隔离浏览器上下文中记录 Q-1（同槽空会话双写丢失一次尝试）、Q-2（旧页覆盖第 2 次尝试）、Q-3（旧快照停止回滚 2→1 次）、Q-4（已结束会话被旧页复活）；Q-5 重复保存幂等、Q-6 异槽独立、Q-7 无头全屏/焦点竞争受环境限制。原始失败报告保留在对应会话证据中，不再作为通过标准。

### 修复实现（最小存储协调，不重建存储架构）

1. **写入前版本校验与 Web Locks 串行化**：`LabSession` 保存挂载时读到的原始存储原文 `base_raw`，每次成功写入后更新。保存通过 `commit_trial_checkpoint` 在浏览器 `navigator.locks.request('gabor-sight:checkpoint', {mode:'exclusive'})` 内读取当前原文：与 `base_raw` 相同才写入；与目标新原文相同视为幂等成功；否则拒绝写入并返回冲突。锁键有意使用同一把全局检查点锁，使不同槽位的保存与归档索引更新也串行化。不支持 Web Locks 的环境安全降级为同步读比对 + 写入后回读校验，并由下一项的 `storage` 事件提示外部变化。
2. **跨标签 `storage` 订阅与可见冲突**：`session_subscriptions` 始终订阅 `storage` 事件；目标键被其他标签更新时，旧页面立即冻结训练并显示 `#trial-storage-status` 冲突提示（“检测到另一个标签页已更新同一会话记录……”），提供 `#trial-reload`「重新加载最新记录」按钮。发生冲突后旧页不再写检查点、不保存旧内存快照，已结束记录不会被复活；未保存的页面内容不会写入。
3. **显式开始与延迟保存区分**：开始新会话（`BeginTrial`）与旧会话延迟保存都走同一版本校验，旧页面看到不同 `base_raw` 时不会把旧快照覆盖到新会话；相同数据重复保存走幂等分支，不重复计分。
4. **归档索引并发**：历史索引写入改为 merge-before-write（按 id 合并、较新 `updated_at_ms` 覆盖），归档 id 追加来源键哈希降低同毫秒碰撞；记录与索引仍先写记录后写索引。P3 独立验收复现了不同槽位并发归档时两个标签都在锁外读旧索引而丢失一条目录项的问题，因此把归档回调移到检查点写入的同一把独占锁内，并新增可强制两个标签读取同一旧索引的浏览器回归。备份导入使用内容指纹 `record_id` 键和写入后回读校验，同内容幂等、同 id 不同内容冲突不覆盖，写入失败逆序回滚。
5. **失败与重试保持**：写前校验、Web Locks 回调失败和配额异常仍沿用原有 `pending_save`/`#trial-save`「重试保存」流程；不破坏失焦、全屏退出、刷新和重校准恢复。页面卸载（`pagehide`）无法等待异步锁，使用同一原始快照比较与回读的同步写入保存 `FocusLost` 中断，避免刷新丢失结算；普通交互保存仍走 Web Locks。异步保存成功后再起算首帧请求时间并安排呈现，避免锁等待挤占帧延迟上限或截短第一时段（`adopt_saved_trial` 的时间基准重置）。

### 回归与验证

- `tests/quality_tabs.py --expect-fixed` 已作为真正门禁通过：同槽冲突显示并冻结、旧页不得覆盖/回滚/复活、重新加载得到新记录；异槽独立且有真实下载复算；重复停止保持一条幂等记录；`quality_all.py tabs` 自动附带 `--expect-fixed`。P3 新增四个反例：两个槽位在强制旧索引屏障下并发归档仍合并两条索引；另一标签持有延迟异步保存锁时，`pagehide` 同步写入保留一条 `FocusLost` 且异步保存返回冲突；禁用 Web Locks 时同步比较/回读降级仍阻止旧标签覆盖；关闭 `storage` 事件投递后，旧标签操作仍被写前原文比较拒绝。
- `tests/backup_browser.py` P3 新增：同内容标识的本地记录内容不同时预览标为冲突、不覆盖且仍可导入另一条有效记录；保留未验证原件写入中途配额失败时连同已导入记录一起回滚，解除后可重试。
- `tests/integration_acceptance.py` 场景 D 覆盖异槽并发与两个槽的归档索引合并、同槽冲突重新加载，以及作答保存注入配额失败后 `#trial-save` 重试恰好写入一次。
- 残余边界：`storage` 事件只作通知，不能代替锁内写前比较；无 Web Locks 的旧浏览器仅提供降级比较和冲突提示；无头 Chromium 的跨标签全屏/焦点语义不能代表实体浏览器。

## 三、故障与恢复新增结果

`tests/quality_resilience.py` 在 1440×900 DPR1 下通过以下场景，均以真实 JSON/CSV 下载和 `quality_reference.py` 独立重放核对：

1. **存储完整性与旧状态**：合法停止记录可加载并可导出；14 类损坏/不完整/篡改/旧包版本记录和 5 个跨模式键误放均被拒绝，页面显示「本地会话记录无法读取或与当前版本不兼容」，无开始/练习/历史/导出控件，原始 `localStorage` 字节保持不变；旧键（无注册表后缀）不影响当前路由，保留原始字节并显示「查看旧会话」，旧只读入口拒绝不匹配记录。
2. **中途重校准、视口与 DPR/缩放**：确认后打开 `#restart` 清空视距并聚焦滑块；DPR 1→1.25 使校准失效进入「等待校准」且开始禁用；恢复 DPR 并 401 CSS px/500 mm 确认后开始正式尝试；活动作答中视口 1440×900→1200×800 得到 `Invalid/CalibrationChanged`，原计划和阶梯不变、`accepted_responses=0`、`required_calibration_epoch` 前进；恢复视口后在 575 mm 重校准，重试同一计划（尝试 2/新 epoch），作答一次只提交一次；停止后真实下载复算 1 有效/1 无效。
3. **完整模式焦点丢失**：`triplet-contrast-full` 活动作答中把 DOM 焦点移入同源 iframe 触发 `FocusLost`，计划与阶梯保持；移除 iframe、575 mm 重校准后重试同计划并完成 1 次有效，停止后下载复算。
4. **超时、连续按键与重复点击**：`clear-full` 同步双击开始只产生一个活动尝试；应答超时得到 `Invalid/ResponseTimeout` 且不推进阶梯；575 mm 重校准重试同计划，作答前连续按键不改变存储，提示后正确/错误/正确连按只提交一次有效；同步双击停止只提交一个结束状态；下载复算 1 有效/1 无效，阶梯 `responses=[true]`。
5. **存储写入失败**：`triplet-spacing-full` 在开始、作答、结束三处分别注入 `QuotaExceededError`：开始时无记录且提示重试；作答失败时旧活动检查点字节不变，页面显示重试保存，额外按键和重试仍被拒；解除后重试保存恰好写入一次；结束失败不提前显示已结束且旧记录不变；解除后重试保存写入 `stopped=true`，下载复算 1 有效/0 无效。
6. **完整模式页面刷新**：`triplet-control-full` 活动作答中刷新，结算为 `Invalid/FocusLost`（允许 `PageRestart` 时显示对应恢复阶段）；重校准 575 mm 后「重试同一计划」，尝试 2/epoch 前进，完成 1 次有效并停止，下载复算。
7. **运行期页面状态与历史记录不一致**：页面打开一条历史并真实导出 A；外部改写同一键为合法记录 B 后，页面历史和导出仍是 A，而存储已是 B；刷新后页面静默切换为 B。另见 Q-3 的已结束记录重开导出差异。

## 四、键盘、焦点和可访问性结果

下列数字和按键顺序对应 P2 基线。当前首页使用[折叠导航和三步引导](home.md)，训练结果的焦点与导出顺序见[下载复算](testing.md#复跑与下载复算)。

`tests/quality_a11y.py` 在 1440×900 DPR1、200% 缩放等效视口（720×450 CSS px、DPR2）和 390×844 下执行，结果写入 `a11y-report.json`：

- **Tab 顺序**：主页 16 个可聚焦控件按 DOM 顺序（Science ↗ → 全屏校准 → 侧向掩蔽 → 交换时段顺序 → 12 个训练入口）；训练入口页包含 Science、全屏校准、返回协议预览、12 个模式链接及会话 a/b，无隐藏/不可见控件进入 Tab 顺序。主页选中协议按钮从 Tab 顺序移除（disabled）。
- **Enter / Space / 方向键**：Enter 选择协议、Space 交换时段、Enter 进入校准、方向键调整卡片宽度、Space 打开/关闭 `#restart` 与确认校准；无效视距时 `aria-invalid=true`、`#hint` 文本警告、确认按钮 `aria-disabled=true`，Enter 不会确认；有效后 Space 确认并显示缓冲像素和视距。历史摘要在 Tab 顺序内，Enter 可展开/收起。
- **焦点转移**：初始焦点为 `body`；退出校准/退出全屏返回 `#enter`；停止会话后焦点在 `#trial-history`（3px 橙色轮廓完整位于视口）；退出全屏后 `#enter` 获得焦点，`#session-result` 可见且 `tabindex=-1`；历史摘要轮廓完整显示。
- **AX 树与控件名称/状态**：通过 CDP `Accessibility.getFullAXTree` 核对 `导航「训练模式」`、一级/二级标题、状态区域 `live=polite`、按钮可访问名称、禁用的 `导出 JSON/CSV` 暴露 `disabled=true`、滑块名称包含卡片宽度、文本框名称包含观看距离。保存的 AX 摘要见证据 JSON。
- **文字可读性与对比度**：所有启用状态的可见文字/控件计算对比度均 ≥4.5:1（大文本 ≥3:1）；P2 合并后的样式调整使禁用控件也达到 ≥4.5:1（报告 `disabled_below_4_5` 为空），不再保留旧的 3.3:1 观察项。
- **非颜色信息**：阶段、无效原因、导出禁用原因、校准失效/已确认、历史有效/无效均有文字或 `role=status` 文本，不依赖颜色单独传达。
- **缩放与窄屏**：200% 缩放等效视口和 390×844 下首页/训练入口无横向溢出、无控件横向裁切；进入全屏后 `#card-width` 焦点轮廓可见且位于视口；Tab 到确认按钮仍在视口内，`scrollWidth` 不超出。
- **未验证**：真实屏幕阅读器（NVDA/JAWS/VoiceOver/Orca）朗读顺序、焦点播报和表单描述未运行；headless Linux 没有可用真实 AT，本报告不虚构读屏结果。另：历史 `summary` 与链接使用浏览器默认 1px `auto` 焦点轮廓，与项目 3px 橙色 `button/input` 样式不一致但可见（观察项 Q-6）。

## 五、视觉实操与截图

`tests/quality_visual.py` 在独立无头上下文实际截图并逐张记录布局指标（视口、DPR、横向溢出、裁切元素、遮挡、焦点、禁用状态样式、画布 CSS/缓冲尺寸、提示文本），断言：

- 所有核心截图无横向溢出、无控件/文本裁切、无关键控件被遮挡；画布缓冲等于 CSS 尺寸乘 DPR。
- 4 模式在 1440×900 DPR1 与 1920×1080 DPR2 均完成校准（401 CSS px/500 mm，缓冲 401/802 像素）、练习、1 次正式有效和主动停止，结果/历史/导出控件渲染正常。
- 1440×900 练习刺激截图读回非背景像素且背景为 188；4K（3840×2160 DPR1）单图练习第一段读回 `canvas=[3840,2160]`、局部窗口 `[1664,824,512,512]`、非背景像素>0，并保存无损 512×512 裁剪。
- 390×844 辅助窄屏：首页和单图入口无横向溢出；300 CSS px 卡片确认后缓冲 300 像素，点击练习不写记录、不开始，提示见缺陷 Q-2。
- 200% 缩放等效（720×450 CSS px/DPR2）：首页、单图入口、全屏确认（802 缓冲像素）和练习提示均无横向裁切。
- 全屏与退出全屏：练习/提示截图处于全屏，结果截图已退出全屏显示历史与导出。

实际逐图查看的发现：

- 未发现不可见焦点、控件互相遮挡、文字截断、实验区域错误缩放或意外横向滚动；结果页长内容可正常纵向滚动；1920 DPR2 与缩放 200% 的文字和画布清晰。
- **Q-2（已修复）**：390×844 缓冲不足时原提示只说「Science 渲染器不可用」。现在单图、移图、拥挤、方向识别与完整模式共用 `minimum_buffer_notice`，显示当前缓冲宽高和 512 像素最低要求；最小复现保留在 `tests/quality_visual.py` 窄屏截图。
- **Q-3（运行期契约，非历史污染）**：已结束会话刷新后重新导出 JSON，只有 `checkpoint.trial.required_calibration_epoch` 从首次导出的运行期值变为重新计算值（`quality_cross_mode.py` 的 13/13 路由均只出现该单字段差异）；CSV 逐字节一致，历史尝试/阶梯/结果、`calibration_epoch`、原始存储与作答保持不变。该字段是当前页面启动门槛，不用于历史判定；文档与 UI 继续保留该字段，独立数值复算不受影响。
- **Q-5（已修复）**：禁用按钮改用显式高对比文字并保留禁用背景/边框；历史页禁用控件不再降低不透明度。
- **Q-6（已修复）**：`a`、`summary`、`#session-result`、按钮、输入框与历史页控件统一 3px 橙色焦点轮廓。

### 提交的压缩 WebP

[Git 历史图库](https://github.com/pu-007/gaborsight-lab/tree/02cbff04b7c4024aec1ef24fbbc688f70ac1f7a0/docs/images/quality)中的图片均由 `tests/quality_visual.py` 在 WSL Linux 无头 Chromium、合成校准值（401 CSS px/500 mm）、合成作答（一次有效后主动停止）下生成；PNG 原件在每次运行的证据目录 `_build/quality/visual/`。WebP 用 Pillow 以 quality=82 压缩，4K 局部刺激保留无损 WebP。图注中的「演示」指演示流程截图，不代表真实训练结果或实体显示条件。

| 文件 | 内容 | 图注 / 检查点 |
|---|---|---|
| `images/quality/single-1440x900-dpr1-entry.webp` | 1440×900 DPR1 单图入口 | 未校准阶段、12 次有效/2 反转说明、禁用导出提示可见 |
| `images/quality/single-1440x900-dpr1-stimulus.webp` | 单图练习第一段 | 中央 Gabor 位于 512×512 局部窗口，背景 188，无裁切 |
| `images/quality/single-1440x900-dpr1-prompt.webp` | 单图练习提示 | 全屏校准面板、提示「按 1 选择时段 01，按 2 选择时段 02」完整 |
| `images/quality/single-1440x900-dpr1-result.webp` | 单图停止结果 | 已结束、有效 1/无效 0、历史摘要和导出按钮可见 |
| `images/quality/moving-1440x900-dpr1-entry.webp` | 1440×900 DPR1 移图入口 | 移图标题、协议说明和单时段提示入口 |
| `images/quality/moving-1440x900-dpr1-stimulus.webp` | 移图练习第一段 | 三个 Gabor 单时段画面，中央视标偏移，无裁切 |
| `images/quality/moving-1440x900-dpr1-prompt.webp` | 移图练习提示 | 方向键/数字键映射提示完整，全屏控件焦点可见 |
| `images/quality/moving-1440x900-dpr1-result.webp` | 移图停止结果 | 移图结果、有效次数、历史摘要和禁用/启用导出状态 |
| `images/quality/crowding-1440x900-dpr1-entry.webp` | 1440×900 DPR1 拥挤入口 | 5×5 E 阵列说明、范围与单位 |
| `images/quality/crowding-1440x900-dpr1-stimulus.webp` | 拥挤练习第一段 | 5×5 Tumbling E 阵列中心目标可见，背景 188 |
| `images/quality/crowding-1440x900-dpr1-prompt.webp` | 拥挤练习提示 | 「中心格有 E」提示完整 |
| `images/quality/crowding-1440x900-dpr1-result.webp` | 拥挤停止结果 | 结果与历史 |
| `images/quality/direction-1440x900-dpr1-entry.webp` | 1440×900 DPR1 方向识别入口 | 中心 E 开口 4 个键位说明完整 |
| `images/quality/direction-1440x900-dpr1-stimulus.webp` | 方向识别练习第一段 | 单时段 5×5 阵列 |
| `images/quality/direction-1440x900-dpr1-prompt.webp` | 方向识别练习提示 | 四向开口键位提示换行完整、不截断 |
| `images/quality/direction-1440x900-dpr1-result.webp` | 方向识别停止结果 | 结果、历史摘要和导出 |
| `images/quality/single-1920x1080-dpr2-result.webp` | 1920×1080 DPR2 单图结果 | 高 DPR 下文字清晰，布局与 DPR1 一致 |
| `images/quality/moving-1920x1080-dpr2-result.webp` | 1920×1080 DPR2 移图结果 | 高 DPR 下结果/历史无裁切 |
| `images/quality/crowding-1920x1080-dpr2-result.webp` | 1920×1080 DPR2 拥挤结果 | 高 DPR 下结果/历史无裁切 |
| `images/quality/direction-1920x1080-dpr2-result.webp` | 1920×1080 DPR2 方向识别结果 | 高 DPR 下结果/历史无裁切 |
| `images/quality/narrow-390x844-home.webp` | 390×844 辅助窄屏首页 | 窄屏两列预览无横向溢出 |
| `images/quality/narrow-390x844-single-entry.webp` | 390×844 单图入口 | 训练入口换行无裁切 |
| `images/quality/narrow-390x844-window-too-small.webp` | 390×844 缓冲不足 | 300 缓冲像素提示与练习未开始的现状（Q-2 文案偏泛） |
| `images/quality/zoom-200-home.webp` | 200% 缩放等效首页 | 720×450 CSS px/DPR2，无横向裁切 |
| `images/quality/zoom-200-single-prompt.webp` | 200% 缩放等效练习提示 | 802 缓冲像素确认与提示可见 |
| `images/quality/4k-local-stimulus.webp` | 4K 局部刺激（无损） | 3840×2160 画布中心 512×512 窗口，非背景像素>0 |
| `images/quality/4k-fullscreen.webp` | 4K 全屏总览 | 3840×2160 DPR1 全屏，局部 512×512 刺激位于中心 |
| `images/quality/single-1440x900-dpr1-calibration-confirmed.webp` | 1440×900 全屏校准确认 | 401 CSS px/500 mm 对应 401 缓冲像素，橙色焦点框可见 |
| `images/quality/zoom-200-calibration-confirmed.webp` | 200% 缩放等效全屏校准确认 | 401 CSS px/500 mm 对应 802 缓冲像素，窄布局无横向裁切 |

## 六、命令入口、耗时和 CI 评估

在 WSL Linux 的 Lab 根目录按[注册表构建](testing.md#注册表构建与五模式验收)准备环境，执行到 `moon build`。为 `python3` 安装 Playwright，使用配套的 Linux 无头 Chromium，或用 `CHROMIUM_PATH` 指定 Linux Chromium 路径。使用 `--webp-out` 另需 Pillow。联网生成来源戳后，在同一终端选择要运行的分组。

```sh
export TMPDIR=$(mktemp -d /var/tmp/gs.XXXXXX)
stamp=$(mktemp /var/tmp/gs-stamp.XXXXXX.json)
MOON_WORK=off moonx scripts/science-stamp.mbtx check-registry "$PWD" "$stamp"
python3 -B tests/quality_all.py "$PWD" _build/quality/quick \
  --stamp "$stamp" --groups quick --parallel 2
python3 -B tests/quality_all.py "$PWD" _build/quality/cross \
  --stamp "$stamp" --groups cross-mode
python3 -B tests/quality_all.py "$PWD" _build/quality/rest \
  --stamp "$stamp" --groups resilience,tabs --parallel 2
python3 -B tests/quality_all.py "$PWD" _build/quality/visual \
  --groups visual --webp-out _build/quality/webp
```

| 分组 / 脚本 | 估计耗时（本机实测见日志） | 定位 | 并行性 |
|---|---|---|---|
| 基础提交检查 | `moon fmt --check`、`moon check --deny-warn`、`moon build`、`moon test --target js --deny-warn`、原有 CI 约 11 分钟 | 必选；不改原有 `ci.yml` | 与现有 `verify` job 并行可另立 job |
| `smoke`（`quality_smoke.py`，默认单图+清晰演示；`--modes` 可做重点协议回归） | 约 20 秒（两协议；单协议约 2–12 秒） | 快速冒烟 / 重点协议下载复算 | 与 a11y 并行 |
| `a11y` | 约 30–50 秒 | 键盘/AX/对比度/缩放 | 与 smoke 并行 |
| `tabs` | 约 45–70 秒 | 跨标签复现与异槽安全 | 与 resilience 并行 |
| `resilience` | 约 1.5–2.5 分钟（7 组场景，含多次下载） | 故障/存储/刷新/写失败 | 与 tabs 并行 |
| `cross-mode` | 约 4–5 分钟（13 路由 × 7/4 次尝试 + 重启重导出） | 完整矩阵，建议定时/手工 | 与 visual 并行 |
| `visual` | 约 2–3 分钟（4 模式 × 两视口 + 4K/缩放/窄屏，约 40 张 PNG） | 可选耗时视觉证据，建议手工或 nightly | 与 cross-mode 并行 |

实际 CI：原 `ci.yml` 的 `verify` 保留所有主线测试；`.github/workflows/quality.yml` 在 push main、pull_request 和 workflow_dispatch 上运行 `quick`（smoke + a11y）、`concurrency`（tabs `--expect-fixed`）、`integration`（A–E 跨模块验收）与 `modules` 矩阵（config、history、backup 浏览器回归，含 backup 参考校验），各 job 独立构建/安装并上传各自证据；重型 `full` 矩阵（cross-mode、resilience、visual）保留为 workflow_dispatch 手动分组并行。配置/历史/备份不再重复串到 `ci.yml` 的 11 分钟 `verify` job 末尾。

## 七、未验证项与平台边界

- 真实屏幕阅读器朗读和实体键盘/触屏辅助技术未验证（WSL 无 AT）；自动 AX 树和 DOM 检查不能替代。
- 物理全屏、实体显示器 4K、真实设备像素比/浏览器菜单缩放、发光时序、亮度和观看距离未测量；4K 与 200% 缩放是无头视口/CDP 等效。
- 跨标签焦点/全屏语义在无头 Playwright 中受后台页焦点模拟影响，需实体浏览器复核；存储覆盖/回滚/复活是真实 `localStorage` 行为。
- 无 Firefox/Safari/Windows 浏览器实测；本轮只跑 WSL Linux Chromium。
- 旧 0.4.0 移图/拥挤只读浏览器路径仍由既有 `legacy_registry.mbtx` 0.2.0 夹具覆盖，未新增 0.4.0 真实包重建。
- 完整实验边界新增场景只在 1440×900 DPR1；两档正常路径由 `full_modes.py` 继续覆盖。
- 恢复校验不证明来源未被本机伪造；包摘要由构建戳核对。
