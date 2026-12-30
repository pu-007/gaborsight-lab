# GaborSight Lab

[在线体验](https://pu-007.github.io/gaborsight-lab/) · [视觉科学画廊](https://pu-007.github.io/gaborsight-lab/gallery/) · [运行源码](#本地运行)

[![Lab CI](https://github.com/pu-007/gaborsight-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pu-007/gaborsight-lab/actions/workflows/ci.yml) [![Lab quality](https://github.com/pu-007/gaborsight-lab/actions/workflows/quality.yml/badge.svg?branch=main)](https://github.com/pu-007/gaborsight-lab/actions/workflows/quality.yml) [![Lab Pages](https://github.com/pu-007/gaborsight-lab/actions/workflows/pages.yml/badge.svg?branch=main)](https://github.com/pu-007/gaborsight-lab/actions/workflows/pages.yml) [![Mooncakes](https://img.shields.io/badge/Mooncakes-0.6.0-155d52)](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.6.0) [![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

用两个时段做一次视觉辨别练习，看看每次作答怎样改变下一题的难度。GaborSight Lab 用 MoonBit 和 [Rabbita](https://mooncakes.io/docs/moonbit-community/rabbita) 构建，科学计算来自 GaborSight Science。

[![GaborSight Lab 首页：探索视觉感知、三步首次练习与五种模式入口（1440×900，浅色，隔离无头 Chromium 合成截图）。](docs/images/readme-home-1440.webp)](https://pu-007.github.io/gaborsight-lab/)

*首页：标题、主要操作、预览、三步首次练习与实验大厅入口。1440×900、DPR 1、浅色，隔离无头 Chromium 合成画面，不含用户记录。*

> **第一次练习**
>
> 1. **选任务。** 从单图练习开始，或在实验大厅选择其他模式。
> 2. **校准并作答。** 按提示全屏校准，再判断哪个时段出现了条纹。练习题不计入正式记录。
> 3. **看结果。** 退出全屏后查看每题变化，或下载 JSON、CSV。记录保存在当前浏览器，换设备前请先备份。
>
> 本应用用于实验与教学，不提供诊断或疗效判断。建议使用桌面浏览器。

![GaborSight Lab 单图训练结果：2 cpd 会话有效 7 次、无效 0 次，达到反转次数停止，阈值估计 0.282843。](docs/images/readme-result-1440.webp)

*单图训练合成结果（1440×900、DPR 1、浅色）：校准 401 CSS px / 500 mm 后练习，正式作答 7 次有效（对、对、对、错、对、对、对）达到 2 次反转停止，阈值估计 0.282843（log10 SD 0.212860），并显示对比敏感度 3.535534（不表示视力或临床结果）。结果区与历史同页，可直接导出 JSON/CSV；合成数据不代表实体显示器或临床效果。*

## 五种训练模式与协议

| 模式 | 任务 | 演示与可配置 |
|---|---|---|
| 单图检测 | 两个时段中选出出现 Gabor 的时段 | 单图练习/正式会话；配置预设可选标准练习或完整流程，也可在实验配置中自定义参数 |
| 三图侧向掩蔽 | 两段都有侧翼时，选出出现中心目标的时段 | 四题演示（固定间距测中心对比度）与三个完整协议（固定间距中心对比度、固定对比度调间距、无侧翼对照）；侧翼间距完整实验是探索性估计，可按配置自定义 |
| 清晰图像 | 选出两段中对比度较高的 Gabor | 四题线性演示与完整实验，可按配置自定义逐步参数 |
| 移图 | 单时段判断中心 Gabor 相对两侧参考的偏移方向 | 可自定义线性阶梯的练习/正式会话 |
| 拥挤与方向识别 | 判断 5×5 Tumbling E 阵列中心是否有目标，或单独判断中心 E 的开口方向 | 两种任务均可自定义线性阶梯；方向识别使用独立协议 ID、存储键和导出 |

**演示不是正式测量。** 四题演示保留固定规则、原协议 ID 与 `estimator_unavailable` 缺阈值语义；完整实验与配置预设使用独立协议 ID、存储键、阶梯配置和结果字段，不能与演示混算。短阶梯（标准练习）定位为流程与教学配置；完整流程也不是临床测量。

协议 ID、恢复、异常原因、校准几何与精度等完整细节见各手册：[训练与记录](docs/training.md) · [应用状态与恢复](docs/application.md) · [三图协议](docs/three-target.md) · [清晰图像](docs/clear-image.md) · [实验配置](docs/experiment-configuration.md) · [历史中心](docs/history.md) · [备份与恢复](docs/backup-and-restore.md)。术语与帮助入口：[使用说明](docs/README.md) 与[质量矩阵](docs/quality-matrix.md)。

## 本地运行

使用 [MoonBit](https://www.moonbitlang.com/download)（已验证 `moon 0.1.20261218`、`moonc v1.0.0-rc3`）、Node.js 和 Python 3。

Lab `0.6.0` 已发布。发布源 `12fa035` 的归档 README 第 64 行仍推荐 `0.5.0`，该提示已过期。请使用 [Mooncakes Lab 0.6.0 源码包](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.6.0)。[归档原文](https://github.com/pu-007/gaborsight-lab/blob/12fa03529962718606214f534bcd47a3a263fad4/README.md#L64)

```sh
git clone https://github.com/pu-007/gaborsight-lab.git
cd gaborsight-lab
moon update
moon tree
moon check --deny-warn
moon test --deny-warn
moon build
python3 -m http.server 4178 --bind 127.0.0.1
```

打开 <http://127.0.0.1:4178/>。修改 `.mbt` 后重新运行 `moon build` 并刷新。构建从 Mooncakes 解析 Science `0.6.0` 和 Rabbita `0.18.0`；`cmd/web/science_stamp.mbt` 记录经核验的依赖版本、解析方式和 ZIP 摘要。旧 `0.1.0`、`0.2.0`、`0.3.0`、`0.4.0` 与 `0.5.0` 会话保留只读查看入口（0.3.0 之前不含移图与拥挤模式）。

浏览器回归在 WSL Linux 或 Linux CI 中进行。用 Python 虚拟环境安装 `playwright==1.66.0` 和 Chromium，再运行 `python -B tests/preview.py` 与 `python -B tests/quality_all.py "$PWD" /tmp/gs-quality --stamp <stamp> --groups all --parallel 2`；也可用 `CHROMIUM_PATH` 指定 Linux Chromium 二进制文件。测试使用无头浏览器和隔离的临时配置。Linux/WSL 是构建、浏览器验证与 CI 的已验证平台；Windows 已记录 RC3 格式检查、构建和单测，macOS 未验证，不作通过声明。当前 JS 单测 **110/110**，完整方法见[测试指南](docs/testing.md)与[质量矩阵](docs/quality-matrix.md)、[贡献与验证入口](docs/contributing.md)。

### 复现预览截图

预览与校准截图的重建步骤见[文档入口](docs/README.md#复现预览截图)；`docs/preview.mbtx` 保留固定旧提交的配图复现，不用于当前首页布局。

## 单图训练

单图训练按时间顺序显示两个时段，用 `1` / `2` 选择出现 Gabor 的时段。每道题可以因失焦、迟帧、超时或页面重启留下多次尝试，只有有效回答才更新阶梯；阈值取所用反转水平的几何均值，至少需要 2 次反转，缺失时保留具体原因（如 `no_valid_responses`、`user_stopped`、`insufficient_reversals`）。当前依赖调用已发布 Science `0.6.0` 的公开 `staircase.Session` 与 `photometry.contrast_sensitivity`（仅为单图检测与三图无侧翼对照展示/导出 1/C 对比敏感度，不表示视力或临床结果）。键盘路径、中断恢复与下载复算见[单图键盘操作](docs/training.md#单图键盘操作)、[恢复记录](docs/application.md#单图恢复记录)与[复跑与下载复算](docs/testing.md#复跑与下载复算)。

## 三图与清晰图像的完整实验模式

首页在四题演示之外提供三图三个完整实验入口和「进入清晰图像实验」。完整实验与演示使用不同的协议 ID、存储键、导出字段和停止规则，不能混在一起统计；演示任务卡也提供折叠的「本次设置」，完整协议任务卡直接显示自身停止条件。**侧翼间距完整实验仅作探索性估计**：2–4λ 支持重叠与 0.5λ 步长的载波相位变化会混淆间距难度，不能解释为标准心理物理阈值或感受野大小。协议配置与停止条件见[三图协议](docs/three-target.md)与[清晰图像](docs/clear-image.md)；完整模式的两档无头验证、实际下载与独立复算见[完整模式测试](docs/testing.md#三图与清晰图像完整实验模式)。

## 移图与拥挤演示

移图在单时段呈现三个 Gabor：两个参考固定在偏移轴的垂直方向，中心视标向四个方向之一偏移；拥挤在两时段各呈现 5×5 Tumbling E 阵列，中心格仅在目标时段有 Tumbling E。方向识别使用独立 4AFC 协议、独立存储键和独立导出。三者均支持练习、会话历史、失焦/超时/重载恢复和 JSON/CSV 下载；条件、布局和帧渲染调用 Science `0.6.0` 的 `moving_gabor` 与 `crowding` 公开接口。操作映射与回归见[移图与拥挤回归](docs/testing.md#移图与拥挤回归)。

## 实验配置、历史中心与本地备份

从训练入口旁的「实验配置」进入配置页，可选预设或自定义实验；非默认配置在检查点保存不可变 `config_snapshot` 并使用独立存储键，不覆盖已有历史。历史中心（`?view=history`）汇总当前检查点、长期归档快照和校验过的导入只读记录，支持筛选、单次详情、阶梯轨迹、多次实验趋势与条件对照；不同配置、校准或单位不会合并到同一趋势，缺失阈值不补零。本地备份（`?mode=backup`）导出 `gabor-sight-backup` v1 文件，导入先在浏览器内校验预览，只写入只读导入命名空间，不覆盖实时训练槽位，重复导入幂等，失败可回滚。详见[实验配置](docs/experiment-configuration.md)、[历史中心](docs/history.md)与[备份与恢复](docs/backup-and-restore.md)。

## MoonBit 和 Rabbita 的分工

| 层 | 位置 | 实现/工具 | 职责 |
|---|---|---|---|
| 生产应用 | `cmd/web/*.mbt` → `web.js` | MoonBit + Rabbita 0.18.0 | 配置快照、校准流程、阶段与消息状态机、练习/正式隔离、恢复、历史和导出 |
| 科学计算 | 已发布 `pu-007/gaborsight-science@0.6.0` | MoonBit（native / JavaScript / Wasm / Wasm GC 共用源码） | 显示几何、刺激帧、试次计划、阶梯动作与阈值估计、对比敏感度 |
| 独立参考与下载复算 | `tests/*reference.py`、`tests/recompute*.mbtx` | 独立 Python 实现与 MoonBit 脚本 | 不共享产品实现，复算实际下载的 JSON/CSV 并拒绝篡改 |
| 浏览器回归 | `tests/*.py` | Python Playwright + Linux 无头 Chromium | 真实键盘/焦点、触屏模拟、下载、恢复与视觉检查 |

同一作者的 TypeScript + Vue 初版保留在只读 [Archive](https://github.com/pu-007/gaborsight-archive)。MoonBit 枚举表达阶段，Rabbita 消息把按键、全屏变化和保存结果交给更新函数；绘制路径通过平台 FFI 调用 Canvas、全屏、帧调度和本地存储，普通页面更新不负责计算刺激。定位与分层验证见 [Workspace 决策 0003](https://github.com/pu-007/gaborsight-workspace/blob/main/docs/decisions/0003-moonbit-first.md)；历史案例见[高分屏局部绘制](https://github.com/pu-007/gaborsight-workspace/blob/main/docs/feedback/01-frame-area.md)与[问题记录](https://github.com/pu-007/gaborsight-workspace/blob/main/docs/verification/incidents.md)。

## 用途与许可

[MIT](LICENSE)。初版原创代码同样采用 MIT 许可，未复用旧应用的第三方素材。Rabbita 采用 Apache-2.0，分发构建包时应附相应许可及版权声明，详见[第三方来源与许可](docs/third-party.md)。Lab 供研究、教学与训练辅助，不是医疗器械，不提供诊断或疗效保证。

**版本与证据**

- [在线 Demo](https://pu-007.github.io/gaborsight-lab/) 由 `main` 构建。实际部署提交、Lab 版本与 Science 来源戳见 [version.json](https://pu-007.github.io/gaborsight-lab/version.json)。
- 本页两张截图均来自 [UI 提交 `0db2a58`](https://github.com/pu-007/gaborsight-lab/tree/0db2a58472328058abbb7af893ebf5375ab56050)。历史验收记录见 [docs](docs/README.md) 与 Workspace。
- [Mooncakes Lab 0.6.0](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.6.0) 于 2026-12-30 发布，发布源为 `12fa035`，注册表 ZIP SHA-256 为 `4dcd82a0…97ef5`，依赖 Science `0.6.0`。

**隐私与托管边界：** 训练与校准记录只保存在当前浏览器的本地存储（localStorage），应用不会自动上传；同一 `github.io` 账号下的项目共享 origin（同源边界），本地存储不是敏感数据的安全隔离边界；静态托管服务（如 GitHub Pages）可能保留访问日志。换设备前请用本地备份导出；[在线 Demo 说明](docs/pages.md)记录部署与数据边界。

[贡献](docs/contributing.md) · [版本变更](docs/changelog.md) · [实现边界](docs/application.md)
