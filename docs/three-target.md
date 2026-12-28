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

Mooncakes 上的 `pu-007/gaborsight-science@0.1.0` 和固定源码 `0b99240` 的局部帧接口均只接受一个 `Target`，由 `Window` 的中点定位。外部项目安装发布包，导入 `frame`、`geometry`、`photometry`，运行 `moon check --target js --deny-warn`。以下调用返回 `[4014] Expr Type Mismatch: has type Array[Target], wanted Target`。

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

首页提供单图、两套三图协议与三图匹配对照。普通构建解析 Mooncakes Science 0.1.0，可运行原单图。打开三图协议会看到条件和依赖提示。固定源码组合启用同一入口的全屏校准和训练。按 Tab 到校准入口后按 Enter，确认卡宽和视距。完成练习后选择「开始正式三图」。等第二段结束后按 1 或 2。每次正式作答即时显示正误，继续下一题需要单独操作。

| 协议 | 初始值 | 步长及闭区间 | 会话 ID 前缀 |
| --- | --- | --- | --- |
| 固定间距测中心对比度 | 中心 0.4，单翼中心距 3σ（0.6°） | 0.1，无量纲 Michelson 比例，0.1–0.6 | triplet_center_contrast_2ifc |
| 固定对比度调间距 | 中心 0.4、单翼 0.2，单翼中心距 3λ（0.5°） | 0.5λ，2–6λ（约 0.333–1.0°） | triplet_flanker_spacing_2ifc |
| 相同中心参数的无侧翼对照 | 中心 0.4 | 0.1，无量纲 Michelson 比例，0.1–0.6 | triplet_unflanked_control_2ifc |

这些是合成演示条件。三种条件均用 6 cpd、σu = σv = 0.2°、方向与相位 0°、线性背景 0.5、近邻量化和水平布局。侧翼名义对比度各 0.2。两段各 500 ms，间隔 200 ms，应答窗 1500 ms。公开的 `Streak::respond` 判定单个有效作答的方向。连续三次答对下调一步，答错上调一步，调整后连中清零。阶梯到边界时保留请求步长，实际状态截到边界。四次有效作答用尽计划，或在尝试之间主动结束。本次采用同一条三下一上规则来演示间距变化，尚无间距阈值估计或临床验证。对照保留匹配条件，可待估计方法具备后分别比较。

获得校准后，Lab 把每一刺激的 ±0.75° 合成支持边界交给 Science 的角度换算，向外取整为缓冲像素矩形。每段输出覆盖全体支持的局部矩形，画布其余区域用共享背景填充。若支持跨过边缘、采样不足、叠加光度超界或超过局部像素上限，页面提示失败且不会创建尝试。重校准可以改变实际缓冲位置及像素支持，保留同一计划和角度布局。Canvas 按顺序贴入预备好的帧。在重叠区域，加入中心后灰度可改变，同一对侧翼的布局和输入保持一致。[Science 呈现约定](https://github.com/pu-007/gaborsight-science/blob/db05214ff70e81e715b5ec2ae1057fed5aa64835/docs/triplet.md)

## 保存和复算

三图每个协议各有会话 a 与 b。旧源码组合的键为 `gabor-sight:<协议 ID>:v1:<a 或 b>`，保存协议版本 1，固定源码 SHA 和具体计划。当前三模式兼容入口把 :source: 与新固定 SHA 加到键尾，旧会话通过只读入口导出。原单图键、格式与频率保持兼容。旧单图不需要迁移，新增的三图字段可省略。数据均保存在本地。练习通过独立种子 23 生成，无持久化。会话 a 以种子 2147483646 开始（首题中心在第二段），b 用 1（首题中心在第一段）。

失焦和主动退出会保存无效尝试。新页面发现开放检查点时将它恢复为 `PageRestart`。重试前重新校准，旧计划和抽样状态保持，尝试号前进。只有有效作答才提交下一计划。校验恢复记录时从会话种子逐题检查计划、布局和实际阶梯。JSON 和 CSV 的下载按协议及会话命名。CSV 的 `condition_json`、`layout_json`、`plan_json` 和 `timing_json` 是可解析的 JSON 列，与数值列共同保存布局和时序。时序为本页软件回调的毫秒值。

JSON 的 `result.threshold` 为 `null`。零次有效作答原因为 `no_valid_attempts`，有有效作答原因为 `estimator_unavailable`。对比度与间距结果分别记录 `michelson_ratio` 和 `lambda`，间距同时保存角度。下列复算覆盖浏览器实际下载的两种文件，检查计数、原因、校准、坐标、计划、阶梯和空阈值。[复跑步骤](#固定源码组合与浏览器复跑)

## 固定源码组合与浏览器复跑

在 Lab 根目录准备两个可读 Git 仓库。Lab 候选为需要复验的完整 SHA，单图旧格式基线为 `1a09fcaf66540d7d7bb4d7c23921eb2a83b00aa8`，Science 固定为 `db05214ff70e81e715b5ec2ae1057fed5aa64835`。下列各命令的输出目录必须未创建。使用 WSL Linux 的 Python（安装 Playwright）及配套的 Linux Chromium Headless Shell。三个变量分别指向 Science 仓库、Python 可执行文件和 Chromium 可执行文件。

~~~sh
root=$(mktemp -d)
lab_ref=$(git rev-parse HEAD)
old_ref=1a09fcaf66540d7d7bb4d7c23921eb2a83b00aa8
mkdir "$root/old"
git archive --output "$root/old.tar" "$old_ref"
tar -xf "$root/old.tar" -C "$root/old"
moon -C "$root/old" build
moonx tests/single-demo.mbtx "$root/old" "$root/legacy" "$python_bin" "$chromium_bin"
moonx tests/build-triplet.mbtx . "$lab_ref" "$science_repo" "$root/combination"
moonx tests/triplet-browser.mbtx "$root/combination/lab" "$root/browser" \
  "$python_bin" "$chromium_bin" "$root/legacy/1440x900-dpr1/a.json"
moonx tests/recompute-triplet.mbtx "$root/browser" "$python_bin"
~~~

构建脚本在私有目录创建两个 Git 归档和 `moon.work`，以本地 workspace member 解析 Science 源码，原发布清单仍保持 0.1.0。仅把[适配器](../tests/triplet/renderer.mbt.in)及其[渲染测试](../tests/triplet/renderer_wbtest.mbt.in)放入组合目录。Lab 调用公开的 `Spacing::degrees`、几何、`frame.PlacedTarget`、`frame.generate_local_layout` 及 `frame.LayoutError`。Science 正式发布含这些接口的版本后，需要更新依赖和来源锁，启用同一适配器并复跑注册表构建和浏览器测试。

浏览器脚本在回环端口提供入口，禁用外部请求并为每档生成独立的合成档案。1440×900 DPR 1 通过页面重载触发 `pagehide`，走与窗口失焦共用的处理路径。1920×1080 DPR 2 关闭并重新启动进程，恢复未结算的检查点。两个档位都覆盖模式切换、键鼠、两个时段像素、重复应答、主动结束、全无效和两种下载。360×820 测试特意构造截边的视距，核对失败提示和无记录。证据目录含浏览器版本、控制台错误、PNG、原始灰度字节和下载。打开两档的 `03-contrast-first.png`、`03-contrast-second.png` 查看中心出现前后的画面，再查看复校准、焦点、协议切换和结果。原始 4K 画布局部矩形和像素见 `frames.json`。无头页切换未能产生独占窗口焦点的首败应单独保留。实体屏幕切换、发光时序、物理光度、读屏与跨标签并发仍待验证。
