# 三图协议交接

[五模式与训练数据](training.md) · [Workspace GS-014](https://github.com/pu-007/gaborsight-workspace/blob/1ddb040/tasks/active/GS-014.md)

三图沿用同一画布的两时段检测。两侧 Gabor 在两个时段都出现，按 1 或 2 选择含中心 Gabor 的时段。两翼同轴、对称、等距。间距为中心到一侧的中心距，两翼跨度为其两倍。

| 协议 | 固定量 | 调节量及结果单位 |
| --- | --- | --- |
| 固定间距测中心对比度 | 两翼位置及刺激参数，中心载频、方向、相位、包络，背景、时序 | 中心名义 Michelson 对比度，无量纲。匹配的无侧翼单图作为独立基线，达到估计条件后可报告阈值比。 |
| 固定对比度调间距 | 中心、两翼各自的对比度及其余刺激参数，布局轴、背景、时序 | 对称的中心距。记录原输入的度、σ 或 λ 倍数及换算后的度数。 |

两协议分别使用协议 ID、版本、会话、条件、阶梯游标和结果。每次尝试保存试次 ID、尝试 ID、校准快照和 epoch、两时段目标标记、被试选择、有效性及原因、计划抽样前后状态、阶梯实际前后状态、时间、固定量及当题使用的调节量。刺激快照保存布局轴、原间距及单位、单翼中心距和双翼跨度、三个目标的中心坐标、频率（cpd）、方向及相位（度）、各轴 σ（度）和名义对比度，以及参考背景、量化、缓冲和局部窗口。结果保存有效和无效数、停止原因、阈值单位及估计方法或缺失原因。JSON 和 CSV 应能按协议、会话和尝试关联并独立复算。

## Science 调用边界

- 输入为已确认的设备几何（卡长 mm、缓冲像素、视距 mm）、全幅缓冲宽高、背景线性亮度、量化模式、布局轴、原始间距值和单位、中心与两翼的载频、σ、方向、相位和对比度，以及计划给出的中心时段。间距换算可使用现有 `Spacing::degrees`，σ 取排列轴上的定义值。
- 每段返回可重放的实际布局与局部帧。布局包含全幅参考下的目标中心、换算后的间距、局部窗口原点及尺寸。帧包含共享背景灰度和原坐标下的逐点灰度字节。重叠区的调制在共享背景的线性光域组合，再编码量化。两翼的输入布局及调制贡献应逐项相等。
- 几何越界、截断、欠采样、光度越界和面积超限需返回可区分的错误，拒绝部分结果。Lab 负责时段调度、作答有效性、Canvas 写入和记录。当前 `Training` 绑定试次计划、练习、渲染器和阶梯推进，模式由入口选择。接入三图时需在计划和存储边界加入其协议快照与独立键。

## 最小合成用例

1. 用 3840×2160 缓冲、卡 85.6 mm 对应 802 缓冲像素、视距 500 mm、线性背景 0.5、近邻量化。取水平布局、载频 6 cpd、沿排列轴 σ=0.2°、方向及相位为 0°、中心对比度 0.4、两翼各 0.2。固定间距 3σ 时三个中心为 −0.6°、0°、+0.6°，跨度 1.2°。固定对比度的 3λ 对照为 −0.5°、0°、+0.5°，跨度 1.0°。
2. 中心置于第二段。核对第一段仅有两翼、第二段有同样两翼和中心。交换中心时段再复跑。离轴局部窗口用全幅坐标核对量化和贴图，重叠处比较独立的线性参考。加入越界、欠采样和光度超界输入，各自应返回明确失败。
3. 第一段后打断，重校准后重试，按 2 并额外重复提交一次。原题和随机状态保持，尝试号、校准批次前进，阶梯只推进一次。切换另一种三图协议时读取其独立历史，两个结果按各自单位导出。

0.1.0 的历史接口缺口如下：Mooncakes 上的 `pu-007/gaborsight-science@0.1.0` 和固定源码 `0b99240` 的局部帧接口均只接受一个 `Target`，由 `Window` 的中点定位。外部项目安装发布包，导入 `frame`、`geometry`、`photometry`，运行 `moon check --target js --deny-warn`。以下调用返回 `[4014] Expr Type Mismatch: has type Array[Target], wanted Target`。

~~~moonbit
fn main {
  let target : @frame.Target = {
    frequency_cpd: 6, sigma_u_deg: 0.2, sigma_v_deg: 0.2,
    direction_deg: 0, phase_deg: 0, contrast: 0.2,
  }
  let display = try! @geometry.Display::new(reference_mm=85.6, reference_px=802, distance_mm=500)
  ignore(try! @frame.generate_local_stimulus(
    display~, canvas_width_px=3840, canvas_height_px=2160,
    window={ left_px: 1664, top_px: 824, width_px: 512, height_px: 512 },
    target=[target, target], background=try! @photometry.LinearLight::new(0.5), mode=Nearest,
  ))
}
~~~

多个已量化帧各含背景。三图呈现需要共享背景的线性叠加接口。独立的对比度和间距停止与估计方法仍需确定。

## 从模式入口开始

首页提供单图、两套三图演示协议、三图匹配对照、三个三图完整实验入口及清晰图像演示/完整实验。普通构建解析 Mooncakes Science 0.6.1，核对来源戳后启用同一入口的全屏校准和训练。按 Tab 到校准入口后按 Enter，确认卡宽和视距。完成练习后选择「开始正式三图」。等第二段结束后按 1 或 2。每次正式作答即时显示正误，继续下一题需要单独操作。

| 协议 | 初始值 | 步长及闭区间 | 会话 ID 前缀 |
| --- | --- | --- | --- |
| 固定间距测中心对比度 | 中心 0.4，单翼中心距 3σ（0.6°） | 0.1，无量纲 Michelson 比例，0.1–0.6 | triplet_center_contrast_2ifc |
| 固定对比度调间距 | 中心 0.4、单翼 0.2，单翼中心距 3λ（0.5°） | 0.5λ，2–6λ（约 0.333–1.0°） | triplet_flanker_spacing_2ifc |
| 相同中心参数的无侧翼对照 | 中心 0.4 | 0.1，无量纲 Michelson 比例，0.1–0.6 | triplet_unflanked_control_2ifc |

这些是四题演示的合成条件。三种条件均用 6 cpd、σu = σv = 0.2°、方向与相位 0°、线性背景 0.5、近邻量化和水平布局。演示模式每个会话最多 4 次有效作答，保留 `estimator_unavailable` 缺阈值语义；完整实验模式见下节。侧翼名义对比度各 0.2。两段各 500 ms，间隔 200 ms，应答窗 1500 ms。公开的 `Streak::respond` 判定单个有效作答的方向。连续三次答对下调一步，答错上调一步，调整后连中清零。阶梯到边界时保留请求步长，实际状态截到边界。四次有效作答用尽计划，或在尝试之间主动结束。本次采用同一条三下一上规则来演示间距变化，尚无间距阈值估计或临床验证。对照保留匹配条件，可待估计方法具备后分别比较。

获得校准后，Lab 把每一刺激的 ±0.75° 合成支持边界交给 Science 的角度换算，向外取整为缓冲像素矩形。每段输出覆盖全体支持的局部矩形，画布其余区域用共享背景填充。若支持跨过边缘、采样不足、叠加光度超界或超过局部像素上限，页面提示失败且不会创建尝试。重校准可以改变实际缓冲位置及像素支持，保留同一计划和角度布局。Canvas 按顺序贴入预备好的帧。在重叠区域，加入中心后灰度可改变，同一对侧翼的布局和输入保持一致。[Science 呈现约定](https://github.com/pu-007/gaborsight-science/blob/db05214ff70e81e715b5ec2ae1057fed5aa64835/docs/triplet.md)

## 保存和复算

三图每个协议各有会话 a 与 b。旧源码组合的键为 `gabor-sight:<协议 ID>:v1:<a 或 b>`，保留协议版本 1、固定源码 SHA 和原计划，并以只读入口查看。0.2.0/0.3.0 注册表构建在键尾追加 `:registry:<ZIP SHA-256>`，计划和尝试记录依赖版本、解析方式与摘要；0.2.0 记录通过独立只读入口查看。原单图键、格式与频率保持兼容，旧单图不需要迁移；新增的三图字段可省略。数据均保存在本地。练习通过独立种子 23 生成，无持久化。会话 a 以种子 2147483646 开始（首题中心在第二段），b 用 1（首题中心在第一段）。

失焦和主动退出会保存无效尝试。新页面发现开放检查点时将它恢复为 `PageRestart`。重试前重新校准，旧计划和抽样状态保持，尝试号前进。只有有效作答才提交下一计划。校验恢复记录时从会话种子逐题检查计划、布局和实际阶梯。JSON 和 CSV 的下载按协议及会话命名。CSV 的 `condition_json`、`layout_json`、`plan_json` 和 `timing_json` 是可解析的 JSON 列，与数值列共同保存布局和时序。时序为本页软件回调的毫秒值。

四题演示的 JSON 中 `result.threshold` 为 `null`。零次有效作答原因为 `no_valid_attempts`，有有效作答原因为 `estimator_unavailable`。完整实验模式改用 Science `staircase.Session` 估计，见下节。对比度与间距结果分别记录 `michelson_ratio` 和 `lambda`，间距同时保存角度。下列复算覆盖浏览器实际下载的两种文件，检查计数、原因、校准、坐标、计划、阶梯和空阈值。[复跑步骤](#正式依赖与浏览器复跑)

## 完整实验模式（与演示分开）

首页新增三个完整实验入口，与四题演示共享校准、练习、作答、恢复、历史和导出路径，但协议 ID、存储键、会话配置与结果均独立：

| 协议 | 协议 ID | 会话配置（Science 0.6.1 `staircase.Session`，三下一上） | 阈值单位 |
|---|---|---|---|
| 固定间距测中心对比度（完整） | `triplet_center_contrast_2ifc_full_v1` | 线性：起始 0.4，范围 0.1–0.9，步长 0.1，反转目标 2，有效上限 12 | `michelson_ratio` |
| 固定对比度调间距（完整） | `triplet_flanker_spacing_2ifc_full_v1` | 线性：起始 3λ，范围 2–8λ，步长 0.5λ，反转目标 2，有效上限 12 | `lambda`，JSON 另含 `threshold_deg` |
| 无侧翼匹配对照（完整） | `triplet_unflanked_control_2ifc_full_v1` | 同中心对比度线性配置 | `michelson_ratio` |

- 记录：每次有效作答保存 `Session` 配置、应答序列、`session_step`、`transition_moved`、`transition_reversal`、停止原因和估计。阈值取所用反转水平的 log10 几何均值，`log10_sd` 为样本标准差；估计前要求会话已停止且至少使用 2 次反转，并检查边界命中占比。
- 存储键：`gabor-sight:<完整协议 ID>:v1:<a 或 b>:registry:<ZIP SHA-256>`，与演示键和彼此独立。校验时重放每个计划、布局、校准与阶梯转移；切换协议或槽、篡改步长或计划均拒绝恢复。
- 导出：JSON 的 `protocol` 为完整协议 ID，`result.threshold_unit` 按协议给出 `michelson_ratio` 或 `lambda`；侧翼间距另输出 `threshold_deg`。CSV 追加同样的阶梯与估计列，`staircase_config_json` 保留可独立复算的配置。零有效作答返回 `no_valid_responses`，不会写出数值阈值。当前 0.6.1 构建为无侧翼对照（完整）的适用结果另导出 `contrast_sensitivity*` 四字段（见[对比敏感度边界](application.md#对比敏感度展示的适用边界与依赖)），侧翼间距与中心对比度标为不适用且不改变原阈值与单位。
- 解释边界：完整侧翼间距条件仅作**探索性估计**。6 cpd、σ = 0.2°、支持半径 0.75° 时 2–4λ 的包络支持重叠明显，0.5λ 步长还会同时在中心翻转载波相位；三下一上假设的“越近越难”与掩蔽/促进的非单调关系不一致。结果不能当作标准心理物理阈值、感受野大小或临床指标。固定间距中心对比度与无侧翼匹配对照仍是主要可解释条件。详见 Science [三图侧向掩蔽说明](https://github.com/pu-007/gaborsight-science/blob/main/docs/lateral-masking.md)。
- 测试：`moon test cmd/web --target js --deny-warn` 覆盖完整模式的独立键、会话推进与反转停止、阈值/单位、导出字段、重启恢复、篡改拒绝和零有效作答缺失；WSL 无头 Chromium 运行 `python3 -B tests/full_modes.py <Lab 根> <证据目录> [--stamp <science-stamp.json>]`，覆盖中心对比度、侧翼间距、无侧翼对照和清晰图像四个完整模式，验证未校准状态、同源入口与范围文案、校准、练习、7 次合成作答到反转停止、实际下载 JSON/CSV、独立复算与逐字段负例，并保存截图。文档使用该脚本生成的 1440×900 DPR 1 合成截图（WebP，质量 82）：

![三图完整实验（固定对比度调间距）结果页，显示阈值估计 2.738613λ 与 7 条历史。](images/full-spacing-result.webp)

四题演示的旧协议、存储键和行为保持不变。

## 正式依赖与浏览器复跑

当前三图由 Mooncakes Science 0.6.1 的 `frame.generate_local_layout`、`frame.PlacedTarget`、几何和 `Spacing::degrees` 生成。`cmd/web/science_stamp.mbt` 保存经 `scripts/science-stamp.mbtx` 核验的依赖版本、解析方式和 ZIP 摘要；CI 在 `MOON_WORK=off` 下运行 `check-registry`，使用实际下载的归档生成 `stamp.json`。

在 WSL Linux 的 Lab 根目录按[注册表构建](testing.md#注册表构建与五模式验收)准备环境，执行到 `moon build`。请使用包含 `f43a27c` 的 Git 检出。将下方两个路径替换为实际绝对路径。脚本先生成旧版单图下载，供三图回归检查只读兼容性。

~~~sh
export TMPDIR=$(mktemp -d /var/tmp/gs.XXXXXX)
stamp=$(mktemp /var/tmp/gs-stamp.XXXXXX.json)
MOON_WORK=off moonx scripts/science-stamp.mbtx check-registry "$PWD" "$stamp"
python_bin=/absolute/path/to/python
chromium_bin=/absolute/path/to/linux/chrome-headless-shell
events=$(mktemp -d /var/tmp/gs-events.XXXXXX)
legacy=$(mktemp -d /var/tmp/gsl.XXXXXX)
git archive f43a27ca06af3fc129d0ceaa25ba3f06b16b0e3f | tar -x -C "$legacy"
moon -C "$legacy" build
moonx tests/single-demo.mbtx "$legacy" "$events/legacy-single" "$python_bin" "$chromium_bin"
moonx tests/triplet-browser.mbtx "$PWD" "$events/triplet" "$python_bin" "$chromium_bin" \
  "$events/legacy-single/1440x900-dpr1/a.json" "$stamp"
moonx tests/recompute-triplet.mbtx "$events/triplet" "$python_bin" "$stamp"
~~~

旧 0.1.0 单图记录可从 Lab `f43a27ca06af3fc129d0ceaa25ba3f06b16b0e3f` 的普通构建生成；`tests/science-upgrade.mbtx` 在当前构建重开旧单图并导出，验证只读与来源拒绝。`tests/legacy_registry.mbtx` 用 `tests/fixtures/science-020` 回归 0.2.0 单图、清晰图像与三图协议的只读入口。0.5.0 和 0.6.0 三图与完整实验记录由对应版本入口只读打开。更早的固定源码组合（Lab `4968899` × Science `db05214`）只在对应归档中复现。

浏览器脚本使用回环地址和独立合成档案。1440×900 DPR 1 重载触发 pagehide，走与窗口失焦共用的处理；1920×1080 DPR 2 重启后恢复开放检查点。360×820 复验截边。输出保存版本、PNG、原始灰度字节、实际局部矩形及下载，可直接查看两个时段、协议切换、焦点和结果。实体失焦、物理光度、发光时间、读屏和跨标签并发另需测量或操作验证。
