# 从协议预览到可用实验

`cmd/web/preview.mbt` 定义预览状态和消息，`main.mbt` 组织 Rabbita 视图。`index.html` 只挂载入口，`lab.css` 控制版式。示意图两栏并列，正式实验需要在同一画面按时间依次呈现。预览数据绝不能进入实验导出。

默认入口提供并列示意和全屏校准。首页在示意图下方提供「第一次使用？」说明：应用用途与安全边界、快速体验/配置/历史/备份入口、五种模式及演示与完整实验的区别、校准原因和本地数据/托管日志边界；页脚显示 Lab 版本、Science `0.6.0` 注册表摘要前缀、实际部署提交及源码/文档/第三方许可入口。从首页进入[单图训练](../README.md#单图训练)后，在同一画布按时序呈现 Mooncakes Science 0.6.0 生成的刺激。公开在线 Demo、静态站点构建与隐私边界见[在线 Demo 与 GitHub Pages](pages.md)。长期设计见[五模式与训练数据](training.md)。

[注册表构建](testing.md#注册表构建与五模式验收)沿用同一试次宿主。两套三图协议和匹配对照各自存储，渲染器回写每次尝试的实际局部布局。[清晰图像演示](clear-image.md)独立保存参考、相对增量和两段名义对比度。普通构建解析 Science 0.6.0 并核对来源戳后，从首页启用单图、三图、清晰图像、移图、拥挤与拥挤方向识别训练。单图、移图、拥挤、方向识别，以及三图与清晰图像的完整实验模式都由 Science `staircase.Session` 驱动并计算阈值；四题演示保留各自固定的线性演示阶梯。完整模式使用独立协议 ID（`triplet_*_full_v1`、`clear_image_2ifc_full_v1`）与独立存储键，配置为：三图中心对比度/无侧翼对照线性 0.4 起、0.1–0.9、步长 0.1；三图侧翼间距线性 3λ 起、2–8λ、步长 0.5λ；清晰图像相对增量 Δ 几何 0.4 起、0.02–1.0、乘数 0.8/1.25；均为三下一上、反转目标 2、有效上限 12、至少使用 2 次反转。移图使用单时段和三个 Gabor（两侧参考固定，中心按方向偏移，线性阶梯从 1.0° 起、0.1° 步长、0.2–1.5°，反转目标 2、有效上限 12）；拥挤使用两时段 5×5 Tumbling E 阵列（中心格按目标出现在一个时段，线性阶梯中心对比度 0.5 起、0.1 步长、0.1–0.9，反转目标 2、有效上限 12，字母按 Michelson 对比度加深：`Lmin = L0 * (1 - contrast) / (1 + contrast)`，`L0 = 0.5` 线性背景）；方向识别另设独立协议 `crowding_opening_direction_4afc_v1`，单时段呈现同向开口的 5×5 阵列，按方向键或数字键 1/2/3/4 选择中心 E 开口，使用同样的线性对比度阶梯，单独保存。三者的条件校验、布局和帧渲染调用 Science 0.6.0 的 `moving_gabor` 与 `crowding` 包并传播显式错误；分别使用独立存储键 `gabor-sight:moving_gabor:v1:<slot>:registry:<ZIP SHA-256>`、`gabor-sight:crowding:v1:<slot>:registry:<ZIP SHA-256>` 与 `gabor-sight:crowding-direction:v1:<slot>:registry:<ZIP SHA-256>`。JSON/CSV 保存 `moving_condition`/`crowding_condition`、阶梯转移、阈值、估计原因和按键映射；移图阈值单位为 `deg`，拥挤与方向识别为 `michelson_ratio`；方向识别 CSV 另记 `response_opening` 与 `opening_key_mapping`，JSON 记录 `opening_key_mapping` 与 `response_definition`。移图偏移与拥挤中心对比度仍由通用 `stimulus_contrast` 列记录，不重复条件列。旧固定源码组合见[历史记录](three-target.md#正式依赖与浏览器复跑)。

## 全屏校准输入

预览和校准各自保存一份内存状态，Rabbita 合并视图。`calibration_spec.mbt` 定义输入与消息，`calibration.mbt` 纯函数处理校验、确认和失效，`calibration_view.mbt` 提供滑块、视距输入及状态提示。默认预览退出全屏时丢弃校准输入，并返回之前的协议和顺序。单图训练把当次确认条件和正式尝试一起保存在本地。

`display.mbt` 用 Rabbita 订阅和命令封装必要的浏览器调用。用户手势触发根元素 `requestFullscreen()`，核对 `document.fullscreenElement` 后才显示校准页。MoonBit 给每次进入或退出请求编号，未决时忽略重复进入。键盘订阅在发起请求时生效。请求未决或浏览器已全屏但首帧尚未渲染时，按一次 Esc 即可取消，保留预览，清空校准输入并聚焦入口，可立即重试。进入失败、取消和退出后释放订阅。

浏览器没有撤回已发出全屏请求的接口。取消后若旧请求才成功，页面仍在空闲预览时会主动退出全屏。已有新请求或会话时，旧回调不能触发退出或改变新确认。`fullscreenchange` 没有请求编号，即使旧 Promise 已结算，也可能仍有旧事件排队。只有当前编号的进入 Promise 成功且根元素仍在全屏，才能打开校准页。等待期间保留预览，按 Esc 可取消。进入被拒后恢复入口焦点，若根元素仍在全屏则请求退出。失败时显示恢复提示。校准期间用 `fullscreenchange` 复读显示条件，浏览器自行退出也会清空会话。

按 Esc 取消进入或结束校准时，立即清空会话并释放显示监听，不等浏览器退出或下一帧渲染。即使退出失败，也不能使用上次的输入。入口重新获焦前，单次 Enter 可能落在旧滑块上。滑块将它转交给与入口相同的进入逻辑，只有回到空闲预览才会发起请求。正常校准、请求未决时滑块上的 Enter 不改变状态，视距框不转交按键。点击「退出全屏」则等待退出结果，失败时可按 Esc 取消校准。

进入后先测量卡片对齐区，等滑块上限更新到可用宽度再自动聚焦。否则初始值和临时上限同为 400，刚获焦时按右键不会触发输入。确认按钮使用 `aria-disabled` 保留固定的 Tab 顺序，避免输入后下一帧尚未渲染时焦点跳到「重新校准」。每次激活都在状态更新时验证最新输入和显示条件，无效输入不能确认。全屏会话在 `document` 监听 Esc，覆盖点击卡片或空白后焦点落到 `body` 的情况，忽略输入法组合和按住重复事件。退出后聚焦入口按钮。

画布覆盖视口，无边框、内边距或变换。CSS 尺寸或 DPR 改变时分配 2D 缓冲，再读回实际宽高。确认在 Rabbita 本轮 DOM 更新后复读当前条件与卡片外缘宽度。卡宽（缓冲像素）等于卡宽（CSS 像素）乘以 `canvas.width / canvas.getBoundingClientRect().width`，DPR 只用于分配。保留小数，界面最多显示三位。宽高为零、上下文不可用、卡片超出对齐区、视距为空、非有限或非正时无法确认。单图适配器把卡宽 85.60 mm、卡宽对应的缓冲像素和视距 mm 交给发布版 Science 几何与刺激接口。[快速调宽后的确认观察](testing.md#快速调宽后立即确认)

卡宽或视距编辑撤销确认。全屏期间监听失焦、可见性、尺寸、方向、分辨率和可视视口变化，并每 500 ms 比较浏览器可见的屏幕尺寸、窗口位置、缩放和缓冲等条件，弥补部分换屏操作没有 resize 事件的问题。`MutationObserver` 逐条比较画布宽高属性的旧值与最终值，同一任务内变为零再恢复也会撤销确认。同值写入不触发失效。变化或失焦会撤销确认并清空视距，恢复焦点也需重新核对。退出全屏后移除监听。

轮询可能受后台节流影响。没有可观察事件或属性记录的短暂变化可能被漏掉。浏览器无法可靠识别相同参数的显示器互换、面板物理尺寸、实际座位变化、系统合成后的图像或光度。发现这些变化时请主动重新校准。卡片轮廓只作宽度对齐，未测量发光时间或研究刺激。

### 取消后立即重入

按 Esc 后立即按 Enter 时，旧的退出请求可能还没完成。Chromium 148 有时先让第二次进入成功，再由旧退出移除全屏根。只有旧退出成功、根已退出且紧邻的重入已获准时，页面才清空输入并重新请求一次全屏。如果用户再次取消、正在退出或已进入更晚的会话，就不补发。若浏览器拒绝，按页面提示手动重试。Chromium 160 在本次复测中先完成退出再完成进入，无需补发。

校准首帧替换预览后，如果焦点落到页面主体，标题会暂接焦点，等显示采样更新滑块范围后再移交。标题和滑块都可把 Esc 后的单次 Enter 交给校准入口，适用同一请求状态检查。标题仅接受程序聚焦，Tab 顺序从原有控件继续。[交接回归](testing.md#重入后的监听与首帧焦点)

## 后续状态与验收

### 单图试次

[试次宿主](../cmd/web/trial_spec.mbt)接收计划和渲染适配器。单图适配器用 Science 的 `two_interval` 生成计划，再用 `frame.generate_local_stimulus` 生成居中的局部刺激。当前适配器准备 512×512 像素的局部帧，使用 Science 量化的背景灰填充整个画布，开始前检查缓冲尺寸和采样条件。两段各 500 ms，中间保留 200 ms 灰色间隔。应答窗在第二段结束回调后开放 1500 ms，接受 `1` 或 `2`。段间、长按重复和输入法组合键均不作答。[键盘操作](training.md#单图键盘操作)

首次任务先走练习，采用独立的种子和任务状态。练习完成显示正误，焦点移到「开始正式单图」。正式游标、阶梯、尝试历史和汇总的数据源保持独立。恢复已有正式尝试时直接回到该会话的待做位置，仍须重新做当前全屏的校准。

正式尝试记录编号、计划来源、请求与回调时刻、时段边界和作答。计划保存 Science 来源（依赖版本、解析方式和归档摘要，或旧记录中的源码提交）、算法版本和抽题前后的随机状态。开放尝试遇到失焦、退出全屏、呈现失败、迟帧、计时边界迟到或超时会结算为无效。开始前若帧准备失败，页面提示渲染不可用，本次未开始。重试使用原计划与新的尝试号。旧回调和重复应答不会多记。确认键的原位操作见[历史复测](testing.md#单图预演确认键原位连击)。

单图正式阶梯由 Mooncakes Science 0.6.0 的 `staircase.Session` 驱动。Lab 的固定配置为：起始 0.4、范围 0.1–0.9、步长域 `geometric`（乘数 0.5 与 2.0）、反转目标 2、有效试次上限 12、丢弃初始反转 0、至少使用 2 次反转；移图、拥挤中心存在性与拥挤方向识别使用步长域 `linear`（步长 0.1/0.1，参数分别见[训练说明](training.md)）；三图完整实验使用线性中心对比度（0.4 起、0.1–0.9、步长 0.1）或线性侧翼间距（3λ 起、2–8λ、步长 0.5λ）；清晰图像完整实验使用几何 Δ（0.4 起、0.02–1.0、乘数 0.8/1.25），均为反转目标 2、有效上限 12。每个有效回答调用 `Session::respond`，把 `Transition` 的请求动作、前后水平、是否移动和是否反转直接写入尝试，并保存可重放的有效应答序列与配置；读取和导出前重放校验这些转移字段。连续命中第三次降低，答错提高；达到反转目标或有效上限分别记录 `reversal_target` 与 `valid_trial_limit`。主动结束仍由 Lab 记录 `user_stopped`，此时 Science 估计报告 `not_stopped`。估计器要求已停止且非边界主导，至少使用 2 次反转，给出阈值的 log10 几何均值与样本 `log10_sd`；缺失原因区分 `no_valid_responses`、`not_stopped`、`insufficient_reversals`、`bound_dominated` 和 `unrepresentable_threshold`。接受答案时一并保存后继游标、阶梯状态及下一计划。结束后显示空间频率、有效和无效数、停止原因、阈值或缺失原因。[复跑与下载复算](testing.md#复跑与下载复算)

在 Lab 根目录运行 `moon test cmd/web --target js --deny-warn` 验证顺序、应答窗口、中断、重试和去重，运行 `python tests/preview.py` 复核默认预览和校准。

下表为长期训练的验收目标。当前演示的持久化与导出格式见[单图恢复记录](#单图恢复记录)。

| 状态 | 用户操作与约束 | 退出条件 |
|---|---|---|
| 准备 | 选择协议、了解数据用途与停止方式 | 明确开始，默认不采集身份信息 |
| 校准 | 对齐 85.60 mm 卡片，输入视距，核实缩放、屏幕和采样范围 | 显示条件有效，改变设备或缩放则要求重新校准 |
| 练习 | 演示时段顺序和键位，允许退出 | 明确进入正式实验，练习另记 |
| 呈现 | 注视、时段一、间隔、时段二。事先准备像素缓冲，帧内不做界面重排、I/O 或随机抽样 | 上报每个时段的软件起止、丢帧、失焦和中断 |
| 回答 | 键盘或可访问按钮选择第一或第二时段，记录过早、超时和重复输入 | 一次尝试只提交一次，交给库判定有效性 |
| 保存与恢复 | IndexedDB 原子保存尝试和库快照，存储失败可见且可重试 | 版本、显示环境及未完成计划一致后继续 |
| 结果 | 分条件显示有效数、无效原因和可估计的阈值，展示缺失原因 | 本地导出 CSV/JSON，提供清除方式 |

## 依赖和分工

应用逻辑、页面和消息使用 MoonBit，浏览器目标 JS。独立构建从 Mooncakes 解析 Rabbita 0.18.0 和 Science 0.6.0。单图渲染器从发布包拿到灰度字节，浏览器绑定负责缓冲转换和贴到 Canvas。渲染准备失败时仍在校准页提示，未开始计时或保存尝试。

科学库生成带单位的计划、参考刺激和状态变换。Lab 负责输入、Canvas 像素显示、时钟、持久化和下载。必要 FFI 或 GLSL 放在平台适配层，记录接口、调用成本、跨端回归和授权。开始先使用已验证的参考帧，GPU 优化要证明数值误差和帧时序符合预设范围。

浏览器帧回调只能作软件时序证据。未做硬件验证不得使用“实测发光时间”“临床准确度”等表述。实验中允许立即停止。数据默认留在设备，不收集医疗身份信息，测试和截图只用合成记录。

跨标签并发已通过 Web Locks/原始快照比对、`storage` 冲突冻结和重新加载入口修复，并由 `tests/quality_tabs.py --expect-fixed` 与 `tests/integration_acceptance.py` 验证；无头 Chromium 的跨标签全屏/焦点语义、实体设备、实机失焦及发光时序仍待验证。正式入口的键盘导航、全无效、重复提交、恢复和下载已有[合成回归](testing.md#复跑与下载复算)。评分、成长曲线、冷却、音效、PWA 和其他旧模式排在基础流程之后。

### 单图恢复记录

单图训练在同源 `localStorage` 中为每个会话槽保存一份版本 1 检查点。0.6.0 构建的键为 `gabor-sight:single:training:v1:<a 或 b>:registry:<0.6.0 ZIP SHA-256>`；0.5.0、0.4.0、0.3.0、0.2.0 的注册表键和 0.1.0 的基础键都保留只读入口，其中 0.5.0 由「查看 0.5.0 旧会话」打开。它包含频率、当前或待用计划、已提交游标、阶梯和有序尝试记录。0.3.0 单图的阶梯状态含 Science 会话配置、有效应答序列、计数与停止原因，用于校验和重放。开始时写入计划和当次校准条件。尝试的开始、结算与主动结束都在对应写入成功后生效。失败时保留原检查点并提示重试。

旧隔离组合使用 `gabor-sight:single:demo:v1:` 和 `gabor-sight:single:v1:`。旧记录留在原键，可用当时的固定源码读取。损坏或 Science 来源不匹配的训练检查点会阻止继续。

页面离开时，`pagehide` 与 `window.blur` 共用适配路径，可把开放尝试结算为 `FocusLost`，保存 `Retry` 检查点。若新页面读到 `Rendering` 等仍未结算的检查点，恢复时生成 `PageRestart`，并随下一次成功的边界写入保存。两条路径都保留原计划、已提交游标和阶梯。重新校准后用新尝试号重试，已提交的有效应答仍只保留一次。浏览器回归用刷新触发 `pagehide`，物理换屏或窗口切换失焦仍待验证。

单图训练的会话链接使用浏览器原生导航。切换会加载目标 URL 的新页面、读取目标槽历史，并要求重新确认校准。两个槽分别存储。默认预览使用同样的原生导航打开可见的 Science 链接。

JSON 的 `export_version` 是下载格式版本。`checkpoint` 内保留计划与尝试字段。演示的 `result` 包含 `frequency_cpd`、`valid_count`、`invalid_count` 和 `stop_reason`。0.3.0 起的单图会话额外记录 `estimate_reason`、`threshold`、`threshold_reason`、`log10_sd`、`reversal_count`、`used_reversal_count`、`bound_hit_count`、`staircase_stop_reason`、`staircase_algorithm_version`、`threshold_unit`（`michelson_ratio`）与 `staircase_config`；停止原因使用 `reversal_target`、`valid_trial_limit` 或 `user_stopped`。0.5.0 的移图、拥挤与方向识别结果同样记录会话估计字段，`threshold_unit` 分别为 `deg` 或 `michelson_ratio`；三图完整实验的 `threshold_unit` 为 `michelson_ratio` 或 `lambda`（间距另输出 `threshold_deg`），清晰图像完整实验为 `relative_increment`；方向识别另记 `opening_key_mapping` 与 `response_definition`，其尝试答案为 `selected_opening`（`ValidOpening`），与中心存在性检测的 `selected` 分开。其余旧演示保持 `plan_exhausted`、`user_stopped` 及原有阈值缺失原因（`estimator_unavailable` 或 `no_valid_attempts`）。当前 0.6.0 构建另为单图和三图无侧翼对照的 `result` 导出 `contrast_sensitivity`（数值或 `null`）、`contrast_sensitivity_unit`（`contrast_sensitivity`）、`contrast_sensitivity_source`（`pu-007/gaborsight-science@0.6.0/photometry.contrast_sensitivity`）与 `contrast_sensitivity_reason`（`estimated`、`threshold_missing`、`invalid_threshold`、`out_of_range`、`conversion_error` 或 `not_applicable_protocol`）；原始 `threshold`、`threshold_unit` 和其他结果字段不变。JSON 导入、版本化历史备份与只读恢复见[本地备份、导入与恢复](backup-and-restore.md)。

CSV 每个尝试一行，按会话槽与尝试号标识，`plan` 可因重试重复出现。演示行包含 `frequency_cpd`。`status` 为 `valid` 或 `invalid`，无效行给出 `invalid_reason`。`target` 和 `selected` 用 1 或 2 表示时段。`draw_before`、`draw_after` 是计划的抽样前后状态。`cursor_before`、`cursor_after` 是已提交的阶梯边界，游标以十进制记录。对比度表示无量纲比例。固定线性协议记录请求步长；0.3.0 单图会话的 `applied_level_step` 记录实际水平变化（几何乘数步），请求方向见 `session_step`。连中按次计。卡宽用 mm 与缓冲像素记录，视距用 mm，显示尺寸用 CSS 像素与缓冲像素。JSON 的事件时间以本页 `performance.now()` 的毫秒计，CSV 的 `response_ms` 是同一应答窗内的用时。未发生的事件、未记载的校准和无效尝试未提交的后阶梯在 JSON 尝试对象中可省略，CSV 为空字段。CSV 对逗号、双引号或换行进行双引号转义。

0.3.0 单图的 CSV 第 18 列改名为 `applied_level_step`，并在行尾追加 `staircase_algorithm_version`、`session_step`、`transition_moved`、`transition_reversal`、`session_valid_count`、`session_reversal_count`、`session_bound_hit_count`、`session_stop_reason`、`estimate_reason`、`threshold`、`log10_sd`、`used_reversal_count` 与 `staircase_config_json`。无效尝试的转移列为空，估计列取会话最终估计。JSON 和 CSV 均记录每次尝试的 `calibration_epoch`。重新确认开启新批次。重启时从最后一次已保存的尝试接续批次，并再次校准。训练从 `?mode=single&session=a` 和 `?mode=single&session=b` 恢复。[浏览器回归](testing.md#复跑与下载复算)覆盖刷新、进程重启、两槽和下载。0.5.0 的移图、拥挤与方向识别均使用 Science 阶梯会话：CSV 第 18 列为 `applied_level_step`（实际水平变化），并追加同一组 13 个 `staircase_*`/估计列；移图、拥挤与方向识别在协议列后分别追加方向、轴、排列、条纹方向、间隔、按键映射或开口、视标大小、中心距、边缘间隔、阵列与对比度定义列，方向识别再追加 `response_opening` 与 `opening_key_mapping`；偏移量与中心对比度仍由通用 `stimulus_contrast` 列表示。0.4.0 的移图与拥挤记录是没有会话的四题线性演示，可由只读入口查看并按其原规则校验。当前 0.6.0 构建在每行原有列之后追加对比敏感度四列 `contrast_sensitivity`、`contrast_sensitivity_unit`、`contrast_sensitivity_source`、`contrast_sensitivity_reason`（数值缺失时为空字符串），原有列名、顺序和取值不变。

单图、三图和清晰图像共用正式检查点的校准校验。同一批次的尝试必须记录相同观看条件。卡宽的缓冲像素值须能由正整数 CSS 卡宽乘以记录的横向缓冲比例得到，允许非整数缓冲像素。读到矛盾时暂停该会话，原检查点留在浏览器。能够自洽的视距或显示参数仍需与原始观测比对才能确认。

### 配置快照、历史与备份的数据契约

标准默认配置保持旧存储键、旧检查点解释和旧导出格式；非默认配置在检查点中保存不可变 `config_snapshot`，并使用追加 `:cfg:<fingerprint>` 的独立存储键。历史中心读取记录内快照/阶梯会话配置而不是当前草稿，动态发现 `:cfg:` 键并归档；不同配置指纹不会合并到同一趋势。备份构建包含当前槽位、长期归档记录与已导入只读记录并按 `record_id` 去重；导入校验使用快照重建存储身份，只写入只读导入命名空间，重复导入幂等、失败回滚、隔离原件不参与阈值/趋势/恢复。存储写入采用 Web Locks（不可用时降级读比对+回读）与原始快照校验；`storage` 事件触发可见冲突和「重新加载最新记录」入口；归档索引 merge-before-write，备份键按内容指纹去重。实现与回归见 `cmd/web/persistence.mbt`、`trial_browser.mbt`、`history_store.mbt`、`backup_*.mbt`、`tests/quality_tabs.py` 与 `tests/integration_acceptance.py`。

### 校准批次与运行门槛

`calibration_epoch` 记录每次尝试实际使用的校准批次，属于历史事实，重载、导出或重新校准都不会改写已有尝试中的值。`required_calibration_epoch` 是当前页面为下一次尝试设置的最低校准门槛（运行时状态）。打开检查点时它由最后一条已保存尝试的 `calibration_epoch` 加一计算，因此历史完成 2 个校准批次后页面值可能为 3，而尝试中的历史批次仍是 1、2。这个差异不是数据污染，也不要求两份 JSON 字节相同；校验和复算应比较历史尝试字段与可重放状态，不把页面运行门槛当作历史记录。

### 完整模式校验职责与边界

- **应用恢复校验（`decode_trial` / `restore_trial`）**：读取本地检查点时检查格式版本、槽位、协议 ID 与模式、计划与随机游标重放、校准快照、三图布局、阶梯会话配置与应答重放、每次尝试的有效性/选择/前后状态和后继计划。完整模式的 `plan_snapshot` 中 clear 参考值与两段实际对比度、三图条件间距与单位、恒定值均由 `checkpoint_plan` 重新构造并逐字段比较；矛盾检查点被拒绝并暂停会话，浏览器原件保持原样，不覆盖。
- **导出校验（`session_json` / `session_csv` + 独立 Python `tests/full_mode_reference.py`）**：JSON 与 CSV 从通过校验的检查点派生。独立 Python 以固定种子重放两时段抽题、三下一上阶梯、反转停止、阈值/`log10_sd`、清晰图像相对增量到高低实际对比度、三图侧距 λ 到度的换算、校准与检查点字段，并逐字段拒绝单字段改动（含 `reference_source`、首末对比度、初始配置、参考对比度、阈值、`threshold_deg`、缺失原因、侧距与单位、协议 ID 与来源字段）。
- **静态声明与外部事实**：`protocol`、`reference_source`、`science_package` 版本/摘要是由构建记录并写入计划与结果的来源声明。Python 复算可以核对它们与当前协议规范、存储键 `:registry:<SHA>` 和 `--stamp` 来源戳一致，却不能仅凭应答序列证明某个 Science 包真的生成了那些像素，也不能从数学上证明来源未被伪造；包摘要由构建脚本和 CI 在安装时独立核对。应用恢复也不验证导出文件自身（导出为生成文件）；JSON 导入时的结构、检查点重放、结果重算和来源边界见[本地备份、导入与恢复](backup-and-restore.md)。完整模式从 0.5.0 起才有会话估计记录；0.5.0 及更早记录继续由既有只读入口与测试覆盖。

### 对比敏感度展示的适用边界与依赖

Science 的 `photometry.contrast_sensitivity(threshold~ C)` 返回检测对比度阈值 `C ∈ (0,1]` 的倒数 `1/C`。Lab 正式依赖已升级到已发布的 Science 0.6.0，在 `cmd/web/contrast_sensitivity.mbt` 直接调用该公开 API，不在 Lab 重写 1/C 公式。只对**单图检测**和**三图匹配无侧翼对照**（演示与完整实验）的有效 Michelson 检测对比度阈值显示“对比敏感度（1/C）”，并保留原阈值、协议 ID 与校准；三图固定间距测中心对比度（含掩蔽下的中心对比度阈值）、三图侧翼间距（λ）的探索性估计、清晰图像的相对增量 Δ、移图的度数、拥挤存在性与方向识别的其他量都标为不适用，不取倒数。页面在适用协议的结果区渲染 `#contrast-sensitivity`，文案明确「不表示视力或临床结果」；历史详情为适用协议显示该派生值。阈值缺失时记录 `threshold_missing`，阈值不在 `(0,1]` 或非有限时记录 `invalid_threshold`，倒数溢出时记录 `out_of_range`，Science 换算失败时记录 `conversion_error`，非适用协议记录 `not_applicable_protocol` 且页面不渲染该段落。JSON/CSV 的四个字段与备份、历史兼容规则见下文；旧 0.5.0 记录仍只读并能按其原阈值显示派生值，不改写原存储。Science 的独立 Python 参考与教程见 `docs/tutorials/contrast-sensitivity.md`。

### Science 来源与旧会话

单图原有 v1 键识别 Science 0.1.0 首发源码 1c5ae7764b2d479d2c2916fbb76e544935b936f0；三图 v1 键按对比度、间距、无侧翼对照分别识别固定源码 db05214ff70e81e715b5ec2ae1057fed5aa64835。0.2.0 注册表键在协议键尾追加 `:registry:303d302d…`，由「查看 0.2.0 旧会话」只读打开；0.3.0 新键追加 `:registry:b2720daf…`，由「查看 0.3.0 旧会话」只读打开；0.4.0 新键追加 `:registry:f4b89570…`，由「查看 0.4.0 旧会话」只读打开；0.5.0 新键追加 `:registry:44739b47…`，由「查看 0.5.0 旧会话」只读打开；0.6.0 新键追加 `:registry:3d93a390…`，为当前构建。读入时按同一会话的种子、计划、应答、校准和阶梯复算：0.3.0–0.6.0 单图重放 Science 会话（旧配置缺 `step_domain` 时按 `geometric` 归一化比较），0.5.0/0.6.0 移图、拥挤与方向识别重放线性会话，0.4.0 移图与拥挤按原四题线性规则、无会话重放，并检查计划及每次尝试的来源。不同协议、槽位、来源、未知算法或重放不符的记录会被拒绝。0.3.0–0.6.0 单图记录的配置须与当前固定 Lab 配置等价；后续调整配置时仍需保留独立的只读入口，不能静默接受不同配置。旧 0.1.0/0.2.0 清晰图像记录继续用当前 `ContrastPair` 校验，改变其数值规则时也需保留旧入口。

0.3.0 构建把实际依赖版本、解析方式和 ZIP 摘要写入所有模式的新计划，并在键尾追加对应的 `:registry:<ZIP SHA-256>`；单图计划与尝试还保存 `SessionConfig`、有效应答序列和转移。0.4.0 构建使用该版 ZIP 摘要并把移图/拥挤布局渲染切到 Science 0.4.0 协议包，但两模式仍为四题线性演示；0.5.0 构建使用新 ZIP 摘要，把单图改为 `geometric` 步长域，并把移图、拥挤与新增的方向识别连接入线性阶梯会话和阈值估计；0.6.0 构建使用新 ZIP 摘要 `:registry:3d93a390…` 并接入 Science 0.6.0 的 `photometry.contrast_sensitivity`，为单图与三图无侧翼对照派生对比敏感度字段，同时保留 0.5.0 及更早的只读入口；三图与清晰图像完整实验使用独立协议 ID、`gabor-sight:clear:full:v1:<slot>:registry:<SHA>` / `gabor-sight:<完整三图协议 ID>:v1:<slot>:registry:<SHA>` 键和各自会话配置，与四题演示隔离；0.5.0 及更早的单图、三图、清晰图像、移图和拥挤记录通过只读入口查看（0.3.0 不含移图与拥挤模式）。0.2.0 构建记录同一来源字段但不含 Science 会话；旧固定源码组合把 Science SHA 写入计划并追加 `:source:`，清晰演示使用 `gabor-sight:clear:linear-demo:v1:`；这些旧键保留原值。界面通过「查看旧会话」「查看 0.2.0 旧会话」「查看 0.3.0 旧会话」「查看 0.4.0 旧会话」或「查看 0.5.0 旧会话」打开通过校验的旧记录，并提供原始检查点和整理后的 JSON/CSV。旧构建留下开放尝试时，只读导出标为 PageRestart，原件仍保留开放状态。要续跑需回到相同来源的原构建。实际依赖版本、解析方式及 ZIP 摘要与发布 Git 提交证据分别记录。
