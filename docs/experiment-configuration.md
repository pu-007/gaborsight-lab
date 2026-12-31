# 实验配置、训练预设与参数契约

[文档目录](README.md) · [应用状态](application.md) · [训练说明](training.md) · [测试与视觉验收](testing.md)

本文说明 GaborSight Lab 的实验配置模型、分层预设、校验规则、配置快照和用户界面。配置系统是现有固定协议之上的参数层：Science 仍负责刺激、阶梯、停止原因与阈值估计；Lab 只负责参数输入、校验、快照、持久化和界面。默认的「标准练习」配置与基线固定协议逐项一致，存储键与导出格式保持兼容。

## 1. 现有参数清单（基线 17271d44）

配置系统建立前，Lab 的正式会话参数分散在各模式的固定构造器中。下表是完整清单，单位为 Science 公开接口定义的量。

| 模式 | 协议 ID / 存储前缀 | 阶梯（Science `staircase.Session`） | 阈值单位 | 固定刺激与几何 | 时序（软件设定） | 其它 |
|---|---|---|---|---|---|---|
| 单图检测 | `single_target_2ifc`，键前缀 `gabor-sight:single:training:v1:<a\|b>` | 几何 0.5 / 2.0，起始 0.4，范围 0.1–0.9，反转 2，有效上限 12，丢弃 0，至少使用 2 | `michelson_ratio` | 空间频率会话 a = 2 cpd、b = 4 cpd；Gabor 局部窗口 512×512 缓冲像素；σu=0.25°、σv=0.5°、方向 0°、相位 0°、背景线性光 0.5、最近邻量化 | 刺激 500 ms、间隔 200 ms、作答 1500 ms、迟帧 80 ms、计时迟到 80 ms | 种子 a=1、b=30000；练习 1 题（种子 23，对比度 0.6）；两时段 2IFC |
| 三图实验 · 中心对比度（完整） | `triplet_center_contrast_2ifc_full_v1`，键 `gabor-sight:<协议ID>:v1:<slot>` | 线性 0.1 / 0.1，起始 0.4，范围 0.1–0.9，反转 2，上限 12，丢弃 0，至少 2 | `michelson_ratio` | 6 cpd，σ=0.2°，支撑半径 0.75°，固定侧翼 3σ（=0.6°），侧翼对比度 0.2，方向 0°、相位 0°、背景 0.5 | 500 / 200 / 1500 / 80 / 80 ms | 演示与完整共用同一几何构造器；演示会话 4 题、无会话估计器 |
| 三图实验 · 侧翼间距（完整） | `triplet_flanker_spacing_2ifc_full_v1` | 线性 0.5λ / 0.5λ，起始 3λ，范围 2–8λ，反转 2，上限 12，丢弃 0，至少 2 | `lambda`（导出含 `threshold_deg`） | 6 cpd，σ=0.2°，支撑半径 0.75°，中心固定 0.4、侧翼 0.2，方向 0°、相位 0° | 500 / 200 / 1500 / 80 / 80 ms | 探索性估计；2–4λ 支持重叠与 0.5λ 载波相位变化见 Science 三图说明 |
| 三图实验 · 无侧翼匹配对照（完整） | `triplet_unflanked_control_2ifc_full_v1` | 线性 0.1 / 0.1，起始 0.4，0.1–0.9 | `michelson_ratio` | 无侧翼；6 cpd、σ=0.2°、支撑半径 0.75°、方向 0°、相位 0° | 500 / 200 / 1500 / 80 / 80 ms | 与中心对比度实验匹配 |
| 清晰图像完整实验 | `clear_image_2ifc_full_v1`，键 `gabor-sight:clear:full:v1:<slot>` | 几何 0.8 / 1.25，起始 Δ 0.4，范围 0.02–1.0，反转 2，上限 12，丢弃 0，至少 2 | `relative_increment` | 参考对比度 0.4（`fixed_protocol_reference`）；`high = reference * (1 + Δ)`，`low = reference / (1 + Δ)`；频率会话 a=2、b=4 cpd；512×512 窗口；σu=0.25°、σv=0.5°、方向 0°、相位 0° | 500 / 200 / 1500 / 80 / 80 ms | 教材演示 `clear_image_2ifc_linear_demo_v1` 仍固定 4 题、参考 0.4、Δ 线性 0.1、0.04–1.0 |
| 移图训练 | `moving_gabor_direction_1afc_v1`，键 `gabor-sight:moving_gabor:v1:<slot>` | 线性 0.1° / 0.1°，起始 1.0°，范围 0.2–1.5°，反转 2，上限 12，丢弃 0，至少 2 | `deg` | 单时段 3 个 Gabor：6 cpd、σu=σv=0.2°、支撑半径 0.75°、参考间隔 0.6°、对比度 0.4、相位 0°；方向按题号循环 Left/Right/Up/Down；背景 0.5 | 500 / 0（单时段）/ 1500 / 80 / 80 ms | 种子 a=2147483646、b=1；练习 1 题（0.8°） |
| 拥挤训练（中心存在性） | `crowding_letter_array_2ifc_v1`，键 `gabor-sight:crowding:v1:<slot>` | 线性 0.1 / 0.1，起始 0.5，范围 0.1–0.9，反转 2，上限 12，丢弃 0，至少 2 | `michelson_ratio` | 5×5 Tumbling E，边长 0.75°、间隔比 1.7（中心距 1.275°、边缘间隔 0.525°），背景线性光 0.5，`Lmin = L0*(1−C)/(1+C)`，最近邻；两时段 | 500 / 200 / 1500 / 80 / 80 ms | 种子 a=2147483646、b=1；练习 1 题（0.5） |
| 拥挤方向识别 | `crowding_opening_direction_4afc_v1`，键 `gabor-sight:crowding-direction:v1:<slot>` | 线性 0.1 / 0.1，起始 0.5，0.1–0.9 | `michelson_ratio` | 同上 5×5 Tumbling E；单时段同向开口，按题号循环 Right/Down/Left/Up；4AFC 按键映射 | 500 / 0 / 1500 / 80 / 80 ms | 键位：右 →/1，下 ↓/2，左 ←/3，上 ↑/4 |

未列入配置器的固定内容：四题演示协议（三图三个演示、清晰图像演示）保持原 ID、键和固定四题规则；Gabor 量化固定为 `Nearest`，背景默认固定线性光 0.5（校验仍检查其值）；实际观看条件（卡宽、视距、视口、DPR）仍由每次全屏校准产生并写入尝试记录。校准批次 `calibration_epoch`、恢复/中断、存储失败重试与导出的语义不变。

### 评估较长试次与更多反转

Science 0.6.0 文档的 `staircase_robustness` 使用确定性模拟观察者（基线阈值 0.4、斜率 2、猜测 0.5、失误 0.02，8 种观察者 × 4 配置 × 200 种子 = 32 组）：

| 模拟配置 | 得到估计 | 平均有效试次 | RMSE | 平均 log10 SD |
|---|---:|---:|---:|---:|
| `lab-short-linear`（0.1 步长、2 反转、12 上限） | 158/200 (79.0%) | 9.74 | 0.0667 | 0.127 |
| `lab-short-geometric`（0.5/2.0 乘数、2 反转、12 上限） | 177/200 (88.5%) | 9.21 | 0.1115 | 0.325 |
| `research-linear-30`（0.05 步长、4 反转、30 上限、丢弃 1、至少 3） | 191/200 (95.5%) | 19.26 | 0.0623 | 0.0647 |
| `research-linear-60`（0.025 步长、6 反转、60 上限、丢弃 1、至少 5） | 199/200 (99.5%) | 29.77 | 0.0420 | 0.0381 |

据此，Lab 的「标准练习」保持基线短配置（12 次有效 / 2 次反转），定位为流程、教学与日常练习；「完整流程」采用 `research-linear-30` 的形式：线性步长 0.05（三图间距为 0.25λ、移图为 0.05°），最多 30 次有效作答、4 次反转、丢弃首次反转、至少使用 3 次反转。该依据来自线性阶梯的模拟观察者，不自动等同于清晰图像 Δ、三图间距或其它单位的独立精度验证；Lab 不复制模拟或估计公式，也不把 `log10_sd` 当作置信区间。界面与导出均明确不提供临床认可、诊断或疗效结论。

四题演示保持固定演示协议；配置器只作用于上表的正式会话模式。演示记录与正式记录继续使用不同协议 ID、存储键和导出字段。

## 2. 配置模型与公开接口

新增文件：`cmd/web/experiment_config.mbt`（模型、预设、校验、说明、草稿）与 `cmd/web/experiment_config_view.mbt`（配置页与表单）。

配置模型（均为同包私有类型，如需跨模块读取请以导出 JSON 快照为准）：

- `ExperimentConfig`：`schema_version`、`config_version`（当前 `lab-config-v1`）、`protocol_id`、`protocol_version`（当前 1）、`kind`、`preset`、`staircase`、`stimulus`、`timing`、`practice_trials`、`session_seed: Int64?`、`practice_seed: Int64`。
- `ExperimentKind`：`Single`、`TripletCenterContrast`、`TripletFlankerSpacing`、`TripletUnflankedControl`、`ClearFull`、`Moving`、`Crowding`、`CrowdingDirection`。
- `ConfigPreset`：`QuickDemo`（快速演示）、`StandardPractice`（标准练习）、`FullFlow`（完整流程）、`Custom`（自定义实验）。
- `StaircaseConfig` + `ConfigStepDomain`：`Geometric(decrease_ratio, increase_ratio)` 或 `Linear(decrease_step, increase_step)`，以及起始、范围、反转目标、有效上限、丢弃初始反转、最少使用反转。转换为既有 `SessionConfigRecord` 后交给 Science `SessionConfig::new` 校验和运行。
- `StimulusConfig`：`frequency_cpd`、`direction_deg`、`phase_deg`、`sigma_u_deg`、`sigma_v_deg`、`support_radius_deg`、`spacing_value` + `spacing_unit`（`Sigma`/`Lambda`）、`target_contrast`、`flank_contrast`、`reference_contrast`、`gap_deg`、`letter_size_deg`、`gap_ratio`、`grid_n`、`background_linear`。每种模式只显示和读取其适用字段，其余字段保持中性默认值；同一份快照仍是一种完整的类型结构。
- `TimingConfig`：`stimulus_ms`、`gap_ms`、`response_ms`、`max_frame_ms`、`max_lateness_ms`。单时段模式（移图、拥挤方向识别）`gap_ms` 必须为 0，计划中 `gap_ms = 0`。
- `ConfigIssue { field, message }`：校验失败携带字段键与中文说明，不抛出、不静默裁剪，供表单就地显示和测试断言。

关键函数：

- `default_config_for(kind, slot)`：默认标准配置；单图/清晰图像的默认频率按会话槽为 2/4 cpd。
- `preset_config(kind, slot, preset)`：预设构造器。
- `validate_config(config) -> Array[ConfigIssue]`：唯一校验入口，供配置页、训练接线和测试共用。
- `config_needs_suffix(config, slot)`、`ExperimentConfig::fingerprint()`：配置身份与存储键分流。
- `config_summary_lines(config)`：由真实配置生成的摘要行（模式、协议版本、预设、配置版本、阈值单位、停止条件、刺激、时序、练习与种子、用途警告）。
- `config_display_issues(config, inputs, display)` / `config_display_notice(...)`：获得真实校准后再次检查显示采样与视口范围。
- `load_config_draft` / `save_config_draft` / `clear_config_draft`、`resolve_config_for_training`：配置草稿（按模式与槽位）和无效草稿的显式提示。
- `trial_with_config_snapshot(trial, config, slot)`：仅在配置偏离标准默认值时把快照写入新会话检查点，从而保持旧格式兼容。

## 3. 预设

| 预设 | 参数 | 适用说明 |
|---|---|---|
| 快速演示 | 保留该模式标准步长域与范围，最多 4 次有效作答、2 次反转、丢弃 0、至少使用 2 | 流程/教学演示；可能缺少阈值估计，不用于可靠测量。名称不使用「临床」「诊疗」等字样 |
| 标准练习 | 与基线固定配置完全一致（默认标准配置） | 旧行为与旧导出格式完全保留；默认入口 |
| 完整流程 | 线性步长（对比度模式 0.05；三图间距 0.25λ；移图 0.05°），最多 30 次有效作答、4 次反转、丢弃 1、至少使用 3 | 参考 `research-linear-30` 模拟评估；不提供置信区间或临床结论 |
| 自定义实验 | 用户编辑任意适用字段 | 所有字段仍经同一 `validate_config`；输入非法时保留原文本并在字段旁报错 |

选择非默认预设或修改任意字段后，配置会增加 `:cfg:<fingerprint>` 存储后缀并保存完整快照。精确等于标准默认的配置不增加后缀、不写 `config_snapshot`，以保持既有键和导出结构。

## 4. 校验规则

`validate_config` 调用发布的 Science 0.6.1 公开构造器，并以显式规则补齐 Lab 侧约束：

- 架构/版本：`schema_version == 1`、`config_version == "lab-config-v1"`、`protocol_id` 与模式匹配、`protocol_version == 1`。
- 阶梯（Science `staircase.SessionConfig::new`）：水平有限且为正、`min < max`、起始在闭区间内、几何乘数 `0 < decrease < 1` 与 `increase > 1`、线性步长有限且为正、目标反转 ≥1、有效上限 ≥1、丢弃 ≥0、最少使用 ≥1、丢弃 + 最少使用 ≤ 目标反转。另检查 `target_reversals <= max_valid_trials`；线性步长须小于范围宽度且起始处至少一个方向能移动；几何乘数在起始处至少一个方向能改变水平。
- 物理定义域：Michelson 对比度水平不超过 1；清晰图像对起始、最小、最大 Δ 逐一调用 `photometry.ContrastPair::new`，拒绝非法参考对比度、非法增量与最高对比度超过 1；三图间距用 `science.Wavelengths(...).degrees` 检查换算；移图用 `moving_gabor.Condition::new` 检查偏移/间隔/支撑/频率/σ/对比度/相位与 `(0,90)` 角度域；拥挤用 `crowding.Condition::new` 检查边长、间隔比、奇数格数与对比度；Gabor 模式用 `gabor.Gabor::new` 检查频率、σ、方向、相位和背景。
- 时序与计数（Lab 规则）：刺激 50–5000 ms；两时段间隔 1–5000 ms（单时段必须 0）；作答 200–10000 ms；迟帧与计时迟到 0–2000 ms；练习题数 0–5；会话种子（若填）与练习种子 1–2147483646（与 Science `two_interval.State` 域一致）。
- 显示采样与视口（校准确认后）：用 `geometry.Display::new`、`geometry.Display::check_sampling`、三图布局、`moving_gabor.layout`、`crowding.window` 与 `frame.pixel_limit()` 检查局部分辨率、Nyquist、支撑窗口截断与单帧像素上限。单图/清晰图像还要求缓冲双轴 ≥512 像素。页面在开始前再检查；失败时不开始并显示具体提示，不修改配置。

所有输入保持字符串原文；错误集中返回。不存在自动取整、夹取到范围或忽略非法字段的分支。

## 5. 配置快照、历史与版本兼容

### 存储键

- 标准默认配置：与基线完全相同。例如 `gabor-sight:single:training:v1:a:registry:<ZIP SHA-256>`、`gabor-sight:clear:full:v1:a:registry:<ZIP SHA-256>`、`gabor-sight:moving_gabor:v1:a:registry:<ZIP SHA-256>` 等（具体由 `TrialStorage::key` 与构建来源戳决定）。
- 偏离标准默认的配置：在既有构建来源后缀之后追加 `:cfg:<fingerprint>`。指纹是配置规范 JSON 的确定性滚动哈希（两个 31 位素数模）。不同预设/参数的键不同，互不覆盖。
- 草稿：`gabor-sight:config:draft:v1:<kind-key>:<a|b>`，只在实验开始前存在；标准默认配置不保留草稿。

### 快照与导出

- 新实验的配置由训练构造器接收并驱动计划、阶梯会话、渲染几何、时序、练习与种子；配置在检查点形成后不再可改。
- 偏离标准默认的会话把 `config_snapshot` 写入 `checkpoint.trial`；标准默认会话省略该字段，保持既有检查点 JSON 形状。
- 恢复/导出时，`storage_config_state` 校验快照：模式、协议 ID/版本、`validate_config`、存储频率、配置后缀与指纹必须一致；任何矛盾都拒绝记录（原 localStorage 不覆盖），不会把历史按新配置重新解释。
- 自定义会话的 JSON 导出在 `result` 增加 `config_version`、`config_preset`、`config_preset_label`、`config_protocol_id`、`config_protocol_version`、`config_fingerprint`、`config_summary`、`experiment_config`；CSV 在末尾追加 `config_version`、`config_preset`、`config_protocol_id`、`config_protocol_version`、`config_fingerprint`、`config_snapshot_json` 六列。标准默认会话不增加这些字段/列，既有独立复算脚本保持原键集。
- 结果页与训练页从快照（或标准默认派生配置）生成配置说明；`protocol_copy` 的限制、步长、范围、空间频率、σ、对比度、间距、时序和练习题数均由实际配置生成，不在文案里硬编码另一套数值。
- 历史记录可追溯：协议 ID 与版本、阶梯配置与算法版本、阈值单位、停止原因、刺激条件/布局/时序（计划快照）、练习与种子策略、预设与配置版本。旧记录没有 `config_snapshot` 时按该模式/槽位的标准默认配置解释，这与旧构建的固定配置逐项等价（旧 0.3.0/0.4.0/0.5.0 记录的既有只读/重放入口继续工作）。

### 迁移策略

当前扩展不需要改写旧记录：新增字段为可选，旧 JSON 缺少时解码为 `None`。若未来需要改变某个既有协议的数值规则或字段含义：

1. 递增 `protocol_version`（以及需要时的协议 ID/存储键），保留旧协议版本的只读读取与重放分支，不把不同配置接入同一键；
2. 在 `validate_config` 与恢复校验中明确区分新旧版本，旧记录继续按原规则解释；
3. 为旧记录保留独立导出/只读入口，并把新的默认预设写入文档与测试。

### 供其它模块读取

历史分析、备份恢复和导入模块应只读取 `checkpoint.trial.config_snapshot`（若存在）：
- 存在：以快照中的 `protocol_id`、`protocol_version`、`preset`、`staircase`、`stimulus`、`timing`、`practice_trials`、种子和 `config_fingerprint` 为准；
- 不存在：按协议 ID/模式与会话槽位推导 `default_config_for`（即标准练习），不要读取当前配置草稿。

列表/索引模块可按存储键判断 `:cfg:` 后缀：无后缀是标准默认记录，有后缀的非默认记录应以快照指纹对应，不能仅凭键前缀合并不同配置的数据。实验进行中的配置锁定：配置页读取当前配置键下已校验的检查点后隐藏编辑表单，只显示锁定快照摘要；「新建配置（保留旧历史）」只允许创建不同配置标识的新会话，保存时再次检查目标键是否已有记录，绝不覆盖。

## 6. 配置界面

- 路由：`?mode=<模式>&protocol=<协议可选>&session=<a|b>&configure=1`，或在训练页/首页的「实验配置」链接进入。真实训练入口 URL 不变；未配置时使用标准默认配置。
- 页面包含：当前模式、协议与版本、阈值单位、会话槽；配置预设按钮（含说明）；「简单配置」可见分组（练习数、起始难度、最大有效试次、反转停止、刺激时长、作答超时，以及适用的频率/视标边长/参考对比度/移图对比度）；折叠的「高级参数」（步长域与步长、最小/最大值、丢弃/最少使用反转、Gabor 方向/相位/σ/支撑半径、间距及单位、侧翼/目标对比度、参考对比度、移图间隔、时段间隔、迟帧/迟到上限、会话/练习种子、拥挤间隔比与阵列格数）；每项显示单位、允许范围、默认值与简短说明；就地字段错误与错误汇总；非法时「保存并进入训练」带 `aria-disabled`；「恢复默认配置」；开始前配置摘要（由真实配置生成，含用途警告）；一个纯数字的首题抽题预览（不是刺激呈现，也不影响校准）。
- 配置合法时进入训练页，训练页显示当前配置快照摘要、配置版本与协议版本；全屏校准确认后再次检查显示采样与视口，超出范围会在开始前显示原因并阻止开始。
- 实验开始后（当前配置键下存在有效检查点），配置页显示「实验已开始，配置已锁定」与锁定摘要；不能修改该会话含义。可「新建配置（保留旧历史）」；保存时若目标配置键已有记录则拒绝覆盖并提示。同一配置的不同槽位仍相互隔离。
- 草稿无法解析或校验失败时，训练页/配置页显示明确警告，不会静默使用旧配置解释；非法输入始终留在输入框中。

### 界面截图与证据

下列截图来自 `tests/config_browser.py` 在 WSL Linux 无头 Chromium 中实际打开页面后的 `1440×900 DPR 1` 全页 PNG，经 ImageMagick `-quality 82` 转为 WebP；同一脚本也在 `1920×1080 DPR 2` 执行同一流程并保存全套 PNG 与 `*.json`（`_build/config-visual/`，未入库的临时证据）。

![实验配置页默认状态：配置预设按钮、简单配置字段及范围/默认值/说明、折叠的高级参数和由配置生成的开始前摘要。](images/config-page-default.webp)

*默认配置页（1440×900 DPR 1）：当前模式与协议版本、四档预设、简单配置、高级参数折叠区、字段允许范围/默认值/帮助、开始前配置摘要及纯数字首题预览。*

![展开高级参数后的实验配置页：步长域选择、范围、Gabor 参数、时序与随机种子。](images/config-page-advanced.webp)

*高级参数展开状态：步长域、范围、Gabor 包络、方向和相位、时序与种子均在同一表单中。*

![配置非法状态：起始难度 0.95 超出 0.1–0.9，字段旁红色错误提示，保存按钮 aria-disabled。](images/config-page-error.webp)

*非法输入就地报错：原文保留为 `0.95`，字段旁显示错误、摘要占位、保存按钮标记 `aria-disabled`，键盘激活也不会导航。*

![自定义配置的合法状态：摘要显示 3.5 cpd、400 ms、2 题练习、方向 15° 与最多 4 次有效作答。](images/config-page-custom.webp)

*自定义配置摘要由实际参数生成；数字预览来自 Science 两时段状态抽题，不是正式刺激呈现。*

![实验开始后的配置页：显示「实验已开始，配置已锁定」及已锁定的配置摘要，仅保留「新建配置（保留旧历史）」。](images/config-page-locked.webp)

*正式实验已保存一次有效作答后重新打开配置页：表单隐藏，显示锁定快照，原 localStorage 记录字节保持不变。*

## 7. 测试与验证

新增 `cmd/web/experiment_config_wbtest.mbt`（8 组测试）覆盖：

- 8 种模式 × 2 个会话槽 × 4 个预设的合法默认正例、协议/版本与计划校验；
- 起始越界、范围倒置、步长跨满范围、几何乘数非法、反转/试次数关系、丢弃+使用矛盾、对比度超过物理上限、清晰图像高低对比度组合、单位换算、非有限/负频率与 σ、时序边界、极端输入、种子边界、协议/配置版本不一致；
- 序列化往返、指纹稳定性与变更敏感、摘要与真实配置一致、表单往返、非法输入保留原文不被裁剪；
- 文案与单位从配置生成（快速/完整/自定义、λ、Δ、°、Michelson）；
- 每种模式的自定义配置驱动计划/条件/时序/存储键/快照，且标准默认不写快照、不加后缀；
- 校准确认后的显示采样/视口/512 像素/像素上限检查；
- 快速演示、标准默认、完整流程三条端到端会话路径（含恢复、JSON/CSV 字段、阈值缺失与估计语义）；
- 修改配置后旧历史字节/快照/尝试保持不可解释为另一配置。

运行：

```sh
moon fmt --check
moon check --deny-warn
moon build
moon test --target js --deny-warn
```

浏览器验收（WSL Linux 无头 Chromium、隔离临时上下文）：

```sh
python3 -B tests/config_browser.py "$PWD" "$PWD/_build/config-visual"
```

`tests/config_browser.py` 在 1440×900 DPR 1 与 1920×1080 DPR 2 下实测配置页：

1. 直接打开配置页，检查模式/协议/版本、预设按钮与说明、简单/高级分组、单位/范围/默认值显示；
2. 非法输入（如起始难度越界、对比度超过 1、非数字）在字段旁显示错误且保存被阻止，原文保留；错误概要逐项列出字段、原因、当前允许范围与当前输入，字段帮助显示随当前最小值/最大值实时更新的上下界（如 `[0.1, 0.9]`）；键盘/点击激活保存被拒后焦点定位到按表单顺序的第一个错误输入（必要时自动展开高级参数），不会跌落至 BODY，也不清空用户输入；
3. 选择预设与自定义修改（含高级参数展开），检查摘要随配置变化并与实际参数一致，恢复默认配置可用；
4. 保存自定义配置后进入训练页，验证摘要与指令文案；未校准/未开始时配置仍锁定于已保存草稿；开始前校准后再检查显示采样/视口；
5. 开始正式实验后回到配置页，表单锁定并显示快照；修改配置不影响已保存历史（通过 localStorage 原始字节与恢复页核对）；新建不同配置使用不同存储键并保留旧历史；
6. 截图保存两档视口的配置页（简单/高级、错误状态、摘要、锁定状态）与训练页快照摘要；浏览器测试只作软件与界面证据，不代表实体校准、亮度或临床精度。

## 8. 限制与约定

- 配置中的 `max_frame_ms`、`max_lateness_ms`、刺激/间隔/作答时长是软件调度设定，不是屏幕发光实测。
- 显示采样与视口检查依赖校准确认后的几何输入，不替代实机测量；换屏、缩放、移动座位仍需重新校准。
- `QuickDemo`、`FullFlow` 的说明只引用 Science 确定性模拟观察者结果；不宣称临床认可、诊断或疗效。
- 四题演示（三图演示、清晰图像演示）、0.1.0–0.4.0 旧会话只读入口、历史中心/备份导入的既有功能保持原边界；本任务未重写历史与导入模块。
- 边界情况：输入极端大数在解析/校验阶段返回显式错误；未实现跨标签并发协调（沿用现有风险）。

## 与其他模块的数据契约

标准默认配置保持旧存储键、旧导出格式和旧记录默认解释；非默认配置以 `:cfg:<fingerprint>` 追加独立键并在检查点保存不可变 `config_snapshot`。历史中心动态发现 `:cfg:` 键并从记录内快照/阶梯会话配置重建显示与可比性，不同配置指纹不会合并为同一趋势；修改草稿/切换预设/重新校准不改变已有记录。备份校验和导入也通过快照重建存储身份，备份构建包含长期归档与自定义键；导入只写只读命名空间，隔离原件不进入历史或趋势。完整模式每个会话的配置在开始后锁定，配置页提供「新建配置（保留旧历史）」而非改写旧记录。
