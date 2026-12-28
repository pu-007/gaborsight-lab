# 清晰图像四题演示

[训练模式](training.md) · [应用状态](application.md) · [三图协议交接](three-target.md)

同一画布依次呈现两个中心 Gabor。两段使用相同中心、载频、方向、相位、包络和曝光时长，只改变名义 Michelson 对比度。观察者选择条纹对比度更高的一段。第一段按 ←、`1` 或鼠标左键，第二段按 →、`2` 或鼠标右键。应答窗在两段结束后开放。Esc 退出全屏。

## 运行与恢复

Lab 从 Mooncakes 拉取的 Science `0.1.0` 可运行单图和课堂预览。清晰图像入口会提示当前构建的依赖情况。要启用演示，准备能解析固定提交 `c1694687b784927f93ce15d4f0751a7bf0060c40` 的 Science Git 仓库。从 Lab 根目录运行以下命令，脚本从固定提交提取两仓源码，只在全新目录中装入 `ContrastPair` 适配器。

~~~sh
lab_repo="$PWD"
science_repo=/absolute/path/to/gaborsight-science
scratch=$(mktemp -d /tmp/clear-image.XXXXXXXX)
moonx tests/build-clear-demo.mbtx "$lab_repo" HEAD "$science_repo" "$scratch/source"
python -m http.server 4178 --bind 127.0.0.1 --directory "$scratch/source"
~~~

打开 <http://127.0.0.1:4178/lab/>，选择「进入清晰图像演示」。先进入全屏并确认当次卡宽与视距，然后完成一题练习。练习用独立种子，完成后焦点移到「开始正式清晰图像」。两个会话槽的载频为 2 和 4 cpd，固定视角包络 σᵤ 0.25°、σᵥ 0.5°、方向和相位 0°。两段各 500 ms，灰间隔 200 ms，应答窗 1500 ms。每段事先由 Science 生成 512×512 缓冲像素的居中窗口，灰底线性亮度 0.5，近邻量化。缓冲任一边小于 512 像素或刺激准备失败时，界面提示重试，检查点不会新增尝试。

失焦、退出全屏、超时或呈现无效时保存原因。刷新读到已经结算的失焦时保留 `FocusLost`。若只读到开放检查点，则恢复为 `PageRestart`。恢复后重新校准，以新尝试号重试同一题。只有有效作答提交游标和阶梯。四次有效作答完成四题，也可在尝试之间主动结束。有有效作答时阈值缺失原因为 `estimator_unavailable`，全无效会话为 `no_valid_attempts`。

## 演示参数与归档对照

演示固定参考值为 0.4，初始相对增量 Δ 为 0.6，下限 0.04，上限 1。Science `ContrastPair` 计算 `high = reference * (1 + delta)` 与 `low = reference / (1 + delta)`，起始两值为 0.64 和 0.25。若参考为 0.75 且 Δ 为 0.6，理论高值 1.2 超出范围，构造失败。`two_interval` 选择高对比段，`frame.generate_local_stimulus` 分别渲染两幅图。`staircase.Streak` 决定保持、升或降，Lab 演示每步取线性 0.1。第三次连中时下降并清空连中次数，答错时上升并清空连中次数。

| 作答序列或边界 | Lab 四题演示 | Vue 归档 |
| --- | --- | --- |
| 三次正确后一次错误，逐次作答后的 Δ | 0.6 → 0.6 → 0.5 → 0.6 | 0.6 → 0.6 → 0.4150985825513619 → 0.4990582626616026 |
| 连续四次正确，逐次作答后的 Δ | 0.6 → 0.6 → 0.5 → 0.5 | 0.6 → 0.6 → 0.4150985825513619 → 0.287178055393583 |
| 在 0.04 触发下降 | 请求 −0.1，应用后 0.04 | 初始阶段请求减 0.16 log₁₀ 单位，应用后 0.04 |
| 在 1 答错 | 请求 +0.1，应用后 1 | 初始阶段请求加 0.16 log₁₀ 单位，应用后 1 |

Vue `4f2a801` 的 `single:clear` 路径默认 30 题。参考值默认 0.4，有单图阈值记忆时取其两倍，限制在 [0.2, 0.5]。方向按 0°、45°、90°、135° 抽取，包络 σ 按 0.7、1、1.4 倍抽取。阶梯按 log₁₀(Δ) 运算，步长初始 0.16，第 1 至 3 次反转时用 0.08，第 4 次起用 0.04。每次改变方向先记录当时的 Δ，触界也更新方向。第三次正确后持续连中会继续下降。呈现无效时跳过阶梯与试次落盘，反馈后仍会推进试次；呈现有效后的超时计错。结果有两次以上反转时取最近最多六次反转的线性均值，否则取最近最多十个已呈现 Δ 的均值。四次及以上反转会标高信心，并写入历史阈值。Lab 演示使用上表自己的线性规则、有效作答计数和停止条件，阈值始终为空。[归档 clear 协议](https://github.com/pu-007/gaborsight-archive/blob/4f2a8015618bddd58967801729bee731f097fd1a/src/core/protocols/index.ts#L169) · [归档阶梯](https://github.com/pu-007/gaborsight-archive/blob/4f2a8015618bddd58967801729bee731f097fd1a/src/core/staircase.ts)

## 记录和复算

每槽使用 `gabor-sight:clear:linear-demo:v1:` 前缀。JSON 与 CSV 的协议 ID 为 `clear_image_2ifc_linear_demo_v1`。每次尝试保存对应的计划、校准、呈现时间和正误或无效原因。JSON 计划的历史通用字段 `contrast` 在此协议指 Δ，`clear_stimulus` 给出参考值和按时段排列的实际名义对比度。CSV 用 `relative_increment` 和显式的两段列名。完整浮点值保留在导出中，历史界面的显示值舍入到六位小数。

清晰演示使用独立的 Science 来源 SHA。单图仍用原来的检查点键和 `science_revision`，三图的侧翼、相对位置和间距协议由三图集成单独接入。[单图恢复记录](application.md#单图恢复记录) · [三图协议](three-target.md)

~~~sh
export CHROMIUM_PATH=/absolute/path/to/linux/chrome-headless-shell
python -B tests/clear_demo.py "$scratch/source" "$scratch/browser"
python -B tests/recompute_clear_demo.py \
  "$scratch/browser/1440x900-dpr1" "$scratch/browser/1920x1080-dpr2" \
  --revision c1694687b784927f93ce15d4f0751a7bf0060c40
~~~

无头浏览器用独立临时上下文和真实键鼠输入。两档宽屏各下载两槽的 JSON/CSV。复算脚本单独重放两值计算、抽题、阶梯、有效性和本轮合成校准，核对两种导出。脚本另修改 CSV 的高低值、参考、Δ、时段、校准和协议列，验证拒绝。窄屏 390×844 DPR 1 只检查入口、校准和缓冲过小提示。截图和 Canvas 裁片保存在独立测试目录。实体尺寸、亮度、发光延迟与临床效应未测量。
