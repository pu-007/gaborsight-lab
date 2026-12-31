# 交互与视觉验收

[文档目录](README.md) · [默认预览](../README.md#本地运行) · [单图训练](#复跑与下载复算)

五种模式使用同一试次宿主和同一首页。[三图条件与截边](three-target.md)与[清晰图像参数及归档对照](clear-image.md)有各自的刺激说明。

## 注册表构建与五模式验收

Lab 0.6.1 从 Mooncakes 解析 Science 0.6.1。使用 WSL Linux、MoonBit RC3、Node.js、`unzip`、`diff`、`sha256sum` 和装有 Playwright 1.66.0 的 Python 3.10 或更高版本。联网后在 Lab 根目录先执行 `export MOON_WORK=off`，再依次运行 `moon update`、`moon tree`、`moon check --deny-warn` 和 `moon build`。下面的脚本用 `moon view` 核对 ZIP 摘要，在私有临时目录比对已安装源码，并检查 `cmd/web/science_stamp.mbt`。

~~~sh
export TMPDIR=$(mktemp -d /var/tmp/gs.XXXXXX)
stamp=$(mktemp /var/tmp/gs-stamp.XXXXXX.json)
MOON_WORK=off moonx scripts/science-stamp.mbtx check-registry "$PWD" "$stamp"
python -m http.server 4178 --bind 127.0.0.1
~~~

打开 <http://127.0.0.1:4178/>。全屏确认观看条件后，完成所选条件的练习与正式作答。切换条件时使用训练链接重新进入会话。0.3.0 起构建使用带 `:registry:<ZIP SHA-256>` 后缀的独立存储键；早期固定源码和 0.2.0 至 0.6.0 各适用协议的记录保留原键，并从对应只读入口查看、导出原始检查点与 JSON/CSV（0.4.0 的移图/拥挤为无会话四题演练，0.3.0 不含移图与拥挤模式）。失焦或退出全屏后重试要求重新校准。详见[恢复与旧会话](application.md#science-来源与旧会话)。

仅手动体验时需要上面的 HTTP 服务。自动化脚本会启动独立回环服务。保留同一终端的 `stamp` 和 `TMPDIR`，若已启动手动服务，先按 `Ctrl+C` 停止它。把下方的 `python_bin` 和 `chromium_bin` 换成 Linux Python 和 Chromium Headless Shell 的绝对路径。旧版兼容与三图检查需要包含 `f43a27c` 的 Git 检出，先生成旧单图样本（4 次有效、1 次无效）。

~~~sh
python_bin=/absolute/path/to/python
chromium_bin=/absolute/path/to/linux/chrome-headless-shell
events=$(mktemp -d /var/tmp/gs-events.XXXXXX)
moonx tests/single-demo.mbtx "$PWD" "$events/single" "$python_bin" "$chromium_bin" "$stamp"
"$python_bin" -B tests/recompute_single_session.py \
  "$events/single/1440x900-dpr1" "$events/single/1920x1080-dpr2" \
  --stamp "$stamp" --mutations
moonx tests/modes-browser.mbtx "$PWD" "$events/modes" "$python_bin" "$chromium_bin" "$stamp"
"$python_bin" -B tests/recompute_modes_demo.py \
  "$events/modes/1440x900-dpr1" "$events/modes/1920x1080-dpr2" \
  --stamp "$stamp" --mutations

legacy=$(mktemp -d /var/tmp/gsl.XXXXXX)
git archive f43a27ca06af3fc129d0ceaa25ba3f06b16b0e3f | tar -x -C "$legacy"
moon -C "$legacy" build
moonx tests/single-demo.mbtx "$legacy" "$events/legacy-single" "$python_bin" "$chromium_bin"
moonx tests/triplet-browser.mbtx "$PWD" "$events/triplet" "$python_bin" "$chromium_bin" \
  "$events/legacy-single/1440x900-dpr1/a.json" "$stamp"
moonx tests/recompute-triplet.mbtx "$events/triplet" "$python_bin" "$stamp"
moonx tests/science-upgrade.mbtx "$PWD" "$events/upgrade" "$python_bin" "$chromium_bin" \
  "$events/legacy-single/1440x900-dpr1" "$stamp"
moonx tests/recompute-single-demo.mbtx "$events/upgrade/finished" "$python_bin" 1440 900 1 --mutations
moonx tests/legacy_registry.mbtx "$PWD" "$events/registry-020" "$python_bin" "$chromium_bin" \
  "$PWD/tests/fixtures/science-020"

CHROMIUM_PATH="$chromium_bin" "$python_bin" -B tests/clear_demo.py \
  "$PWD" "$events/combined" --combined --historical-single "$events/legacy-single" --stamp "$stamp"
"$python_bin" -B tests/recompute_clear_demo.py \
  "$events/combined/1440x900-dpr1" "$events/combined/1920x1080-dpr2" \
  --combined --stamp "$stamp"
~~~

旧三图输出可由归档 Lab `4968899` 与其固定 Science `db05214` 的源码组合生成；`clear_demo.py` 可用 `--historical-triplet` 追加旧三图只读导出检查。旧提交树保留当时的源码组合脚本。`tests/legacy_registry.mbtx` 使用 `tests/fixtures/science-020` 中由 0.2.0 构建产生的合成导出，核对单图、清晰图像和三图协议的「查看 0.2.0 旧会话」链接及只读导出。旧 0.1.0 构建没有会话对象；当前 `tests/single-demo.mbtx` 会按旧记录分支写出开放检查点，供升级和旧单图步骤读取。

每档宽屏在一个临时持久浏览器配置内依次操作五个条件。会话 a 练习、开启并退出全屏中断，再逆序重新校准、沿用原题重试和主动停止；会话 b 分别覆盖窗口失焦、保存失败后键盘重试保存、应答超时、刷新保留 `FocusLost`、关闭并重启浏览器进程恢复 `PageRestart`，以及全无效应答后主动停止。练习前后的检查点应相同；失效、刷新和重启后重新校准沿用原题，新尝试号与校准 epoch 前进，计划和阶梯保持。停止后 `#trial-history` 焦点框须完整可见，键盘可切换历史并下载；返回各会话不写回、不重复计分。旧记录要求原始下载与浏览器原件逐字节一致。独立复算核对两槽十组下载的 JSON 计划、结果与全部 CSV 列，包含各尝试结果、计数、停止原因、阈值缺失原因、校准、来源、程序时序以及三图布局。两档分别保留 1440×900 DPR 1 和 1920×1080 DPR 2 的导航、恢复、进程重启、历史和下载证据。390×844 DPR 1 另查入口与缓冲不足提示。

旧固定源码组合（`c1694687b784927f93ce15d4f0751a7bf0060c40`）不再属于当前验证路径；需要复现时使用对应旧提交中的源码组合脚本和 Science 仓库。

清晰图像四题的完整流程与复算见[清晰图像记录和复算](clear-image.md#记录和复算)。本组试验使用合成观看条件，设备实宽、亮度和发光时序需单独测量。

在仓库根运行 `moon build`、`moon test --deny-warn`、`python tests/preview.py`。Playwright 读取本地 `index.html`，无需启动 Web 服务。`_build/visual` 写入按视口标记的 JSON 和 PNG。CI 将其作为 `lab-browser-<SHA>` 附件保留 14 天。检查前确认本次命令成功并核对本次产物，不采用历史截图。

本地仅在 WSL 内使用 Linux Playwright Chromium，CI 同样使用 Linux。默认预览和校准测试共用[无头启动器](../tests/browser.py)，显式设置 `headless=True`，每种视口新建并关闭独立的临时上下文。启动前只从测试进程移除显示、会话和调试变量。默认使用 Playwright 安装的 Chromium。也可将 `CHROMIUM` 指向 Linux Chromium ELF 文件，按下面的命令运行。

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u XAUTHORITY \
  -u XDG_RUNTIME_DIR -u DBUS_SESSION_BUS_ADDRESS -u MIR_SOCKET -u PWDEBUG -u BROWSER \
  CHROMIUM_PATH="$CHROMIUM" python tests/preview.py
```

| 操作顺序 | 时段一 / 二的图标数量 | 看图时检查 |
|---|---|---|
| 初始单图 | 1 / 0 | 中心目标、空白背景，选中项与标题一致 |
| 点击侧向掩蔽 | 3 / 2 | 两侧位置共享，空位保持居中 |
| 聚焦交换按钮并按 Enter | 2 / 3 | 键盘焦点可见，图形与文字一同交换 |
| 切回单图 | 0 / 1 | 顺序保留，无残留侧翼或遮挡 |

2026-12-18 在 Chromium 159.0.8154.58、DPR 1、360×820 与 1200×820 的本地检查中，八张图均已由多模态模型查看。窄屏两列标签完整，交换后橙色焦点框可见，宽屏两种侧翼条件位置一致。控制台错误和页面异常均为零。该证据只覆盖预览，未测试校准、计时、保存或训练效果。

## 重建隔离单图演示

本节保留首次单图源码演示的运行方式。以下重建命令在固定 Lab 提交中执行。当前入口使用[正式接包的回归](#复跑与下载复算)。

从公开仓库固定 [Lab c02fb9a](https://github.com/pu-007/gaborsight-lab/tree/c02fb9a292b865c7e898b58174b88975799c51f0) 与 [Science a7e2eb6](https://github.com/pu-007/gaborsight-science/tree/a7e2eb67f425977c47166d312fecab11138bbc31)。构建使用 `moon 0.1.20261207`、`moonc v1.0.0-rc2`、Node.js、Git 与 tar。`moonx` 脚本从两个 Git 归档创建隔离工作区，检查并构建 JS 入口。Science 源码清单为 0.1.0。Rabbita 等依赖仍经 Mooncakes 解析。

先从[本地运行步骤](../README.md#本地运行)克隆 Lab，在 Lab 根目录运行：

~~~sh
lab_sha=c02fb9a292b865c7e898b58174b88975799c51f0
science_sha=a7e2eb67f425977c47166d312fecab11138bbc31
demo_dir=$(mktemp -d /tmp/lab-demo.XXXXXXXX)
science_repo="$demo_dir/science-git"
git clone https://github.com/pu-007/gaborsight-science.git "$science_repo"
git -C "$science_repo" cat-file -e "$science_sha^{commit}"
git cat-file -e "$lab_sha^{commit}"
lab_repo="$PWD"
git archive "$lab_sha" | tar -x -C "$demo_dir"
build_dir="$demo_dir/build"
moonx "$demo_dir/tests/build-single-demo.mbtx" "$lab_repo" "$lab_sha" "$science_repo" "$build_dir"
~~~

`build_dir` 必须是尚未创建的绝对路径。成功时 `moon tree` 显示两个工作区成员。默认 Lab 仓仍可单独构建，演示的清单和入口改动都在输出目录。手工操作时运行以下命令，在终端保持服务；按 `Ctrl+C` 停止。

~~~sh
python3 -m http.server 4178 --bind 127.0.0.1 --directory "$build_dir"
~~~

打开 <http://127.0.0.1:4178/lab/?session=a>，进入全屏校准，接着开始练习及正式作答。恢复时回到同一浏览器配置和同一演示地址。[固定版本的键盘流程](https://github.com/pu-007/gaborsight-lab/blob/21268a5d77cd5134c77cf6be3e0f4cadd141e6a5/docs/training.md#隔离单图键盘操作)

## 复跑与下载复算

在 WSL Linux 的 Lab 根目录准备 MoonBit RC3、Node.js、`unzip`、`diff` 和 `sha256sum`。下列步骤需要联网访问 Mooncakes。把 `PYTHON` 设为安装了 Playwright 1.66.0 的 Linux Python 3.10 或更高版本的绝对路径，把 `CHROMIUM` 设为 Linux Chromium Headless Shell 的绝对路径。

在同一终端先执行 `export MOON_WORK=off`，再依次运行 `moon update`、`moon tree`、`moon fmt --check`、`moon check --deny-warn`、`moon build` 和 `moon test --deny-warn`。确认 `moon tree` 列出 Science 0.6.1。来源戳脚本用 `moon view` 核对注册表摘要，在 `TMPDIR` 下解压 ZIP 并与安装目录比对。

~~~sh
export TMPDIR=$(mktemp -d /var/tmp/gs.XXXXXX)
stamp=$(mktemp /var/tmp/gs-stamp.XXXXXX.json)
MOON_WORK=off moonx scripts/science-stamp.mbtx check-registry "$PWD" "$stamp"
lab_test=$(mktemp -d /var/tmp/lab-training.XXXXXXXX)
evidence="$lab_test/evidence"
moonx tests/single-demo.mbtx "$PWD" "$evidence" "$PYTHON" "$CHROMIUM" "$stamp"
"$PYTHON" -B tests/recompute_single_session.py \
  "$evidence/1440x900-dpr1" "$evidence/1920x1080-dpr2" --stamp "$stamp" --mutations
~~~

脚本在两档隔离的无头浏览器中生成合成记录，每档只在重启时复用自己的配置。打开 `$evidence/1440x900-dpr1` 和 `$evidence/1920x1080-dpr2`，分别检查 `a.json`、`a.csv`、`b.json`、`b.csv`。`recompute_single_session.py` 对照两种下载格式复算以下结果。

| 会话 | 空间频率 | 有效 / 无效 | 停止原因 | 阈值结果 |
| --- | --- | --- | --- | --- |
| a | 2 cpd | 7 / 1 | `reversal_target` | `Estimated`，阈值约 0.28284271247461906，log10 SD 约 0.21286035127455802，使用 2 次反转 |
| b | 4 cpd | 0 / 1 | `user_stopped` | `b.json` 的 `result.threshold` 为 `null`，`b.csv` 的 `threshold` 字段为空。两份文件的 `threshold_reason` 均为 `no_valid_responses` |

在 `a.csv` 中筛选 `transition_reversal` 为 `true` 的行。第 5、8 次尝试的 `contrast_before` 分别为 0.2 和 0.4。取几何均值 `√(0.2 × 0.4) ≈ 0.282843`，再取倒数得到对比敏感度约 3.535534，与 `a.json` 的 `result` 核对。

软件回归在 1440×900 DPR 1 和 1920×1080 DPR 2 下分别走完首页、预览校准、独立练习、正式作答至反转目标、重启、重新校准、历史和真实下载。默认预览用 428 CSS px 检查快速调宽后第一次确认，训练初次用 401 CSS px，重试用 428 CSS px、550 mm。DPR 1 通过实际刷新触发 `pagehide`，写入 `FocusLost`。DPR 2 关闭进程时留住开放尝试，重启将它结算为 `PageRestart`。两档均检查校准前按钮禁用、原题和阶梯保持及新的尝试号。会话 b 退出全屏后按「结束本会话」。

每档对真实下载逐条复算。固定合成输入给出每次尝试的 7 个校准字段与 epoch，对 JSON 和 CSV 分别比对；两份同时改成相同值也会被拒绝。每档 9 次尝试（会话 a 8 次、b 1 次）× 8 个字段 × 3 种改法，共 216 个反例；另核对会话状态与转移字段的拒绝路径。合法重校准保留首次两次尝试的 500 mm 及原卡宽，后续六次使用 550 mm 和新卡宽。脚本还复算抽题、Science 阶梯会话、有效数、停止理由、阈值与缺失原因、无效尝试与响应窗；0.6.0 起另由 `tests/contrast_reference.py` 独立核对对比敏感度四字段、1/C 换算、适用/不适用协议与缺失原因。这是固定合成回归，任意真实会话的校准真值需要独立记录。

检查每档的 `a-focus-csv.png`，展开八条尝试后 CSV 的橙色焦点框须完整。单图在进入全屏前按训练配置区识别界面版本。当前版从「查看历史」退出时，`#enter` 可能短暂获焦，须等全屏结束、`#session-result` 获焦且轮廓完整位于视口，下一次 Tab 到 `#export-json`。移图与两种拥挤任务也检查结果焦点和这一步 Tab。旧版 `f43a27c` 退出后焦点停在 `#enter`，下一次 Tab 到「返回协议预览」，从末条尝试摘要按一次 Tab 才到「导出 JSON」。用 `03-formal-first.png` 查看中央条纹、用 `05-retry.png` 查看重新校准和重试提示。

两档 `frames.json` 的画布宽高均为偶数，读回点在两轴上各偏离几何中心半个缓冲像素。首题目标在 DPR 1、2 下分别读回 217、218，空段、间隔和两处外缘均为 188。DPR 2 下的 3840×2160 缓冲中，512×512 局部帧的左上角为 (1664, 824)。另有 MoonBit 测试覆盖 2×2 的四点、背景、局部面积上限及欠采样。

**首发接入记录（2026-12-23）**　Lab 的 [21268a5 基线](https://github.com/pu-007/gaborsight-lab/blob/21268a5d77cd5134c77cf6be3e0f4cadd141e6a5/moon.mod)缺少 Science 声明。当时在空注册表缓存中运行了 `moon add pu-007/gaborsight-science@0.1.0`。下载的 144 个文件与[首发源码 1c5ae77](https://github.com/pu-007/gaborsight-science/tree/1c5ae7764b2d479d2c2916fbb76e544935b936f0)逐一匹配，其中所需接口均通过 JS 严格检查。Science 主线基线 `0b99240` 是后续版本的源码快照。Lab 0.1.0 正式包只提供预览与校准。旧单图升级样本来自另一个源码提交 `f43a27c`，由 `recompute-single-demo.mbtx` 复算。

## 移图与拥挤回归

`tests/modes-browser.mbtx` 在 1440×900 DPR 1 与 1920×1080 DPR 2 下分别检查移图、拥挤中心存在性和拥挤方向识别页面：校准后完成练习，再按 `[对, 对, 对, 错, 对, 对, 对]` 做 7 次正式尝试直到反转目标 2，读取 Canvas 局部帧确认存在非背景像素与背景 188，核对移图方向序列（Left/Right/Up/Down/Left/Right/Up）、单时段无间隔和第二时段时间字段缺席，拥挤开口序列（Right/Down/Left/Up/…）、两时段时序，以及方向识别单时段、`crowding_direction`、正确/作答开口与键位映射；三个页面分别显示估计阈值约 `0.948683°`、`0.447214（Michelson 对比度）` 与 `0.447214（Michelson 对比度）`。会话 b 覆盖移图窗口失焦后重新校准并重试同一计划、重载后的开放尝试结算，拥挤应答超时后的无效尝试与原计划保留，以及方向识别应答超时后重载仍保留原计划和阶梯。真实下载的 JSON/CSV 由 `tests/recompute_modes_demo.py` 独立重放：从显式种子检查抽题、线性阶梯会话的 Hold/Decrease/Increase、反转、边界、停止与估计，校验方向/开口序列、目标映射、校准、响应窗、条件 JSON、全部 CSV 列（含末尾对比敏感度四列）、Science 0.6.1 来源戳，并拒绝 12 类 JSON/CSV 篡改。`cmd/web/moving_crowding_wbtest.mbt` 另外覆盖计划生成、会话推进与重放、旧 0.4.0 无会话路径、单时段状态机、方向键与数字键映射、无效重试、PageRestart 恢复、超时、重放与篡改拒绝、方向识别独立存储键和拥挤帧窗口与中心有无差异。

窄屏预览由 `python tests/preview.py` 覆盖。训练渲染要求缓冲双轴至少 512 像素，360×820 DPR 1 下练习提示未开始并且未写入记录。浏览器记录软件时间和画布字节。每轮证据可用 `python -B tests/evidence_manifest.py OUTPUT_ROOT` 生成 `case.json` 与根 `summary.json`，自动扫描并登记实际 PNG（含 `00-entry`、`07-history`、`08-all-invalid` 等晚出现截图），不靠手维护列表。未验实体观看条件、发光时间、光度、屏幕阅读器或跨标签竞争。按 MoonBit 证明技能评估，递增编号、校准批次和一次提交属于纯规则，可用契约建模。Lab JS 包当前无非空证明目标，以上结论来自状态测试和浏览器回归。

## 字体采集与本地来源

在 WSL Linux、Playwright 1.66.0 和 Chromium Headless Shell 148.0.7778.96 上，用 `file:` 打开构建后的 `index.html`，附加页面 CDP 会话，依次发出 `DOM.enable` 和 `CSS.enable`。第二条命令触发 Chromium 的 `security/error`，位置为入口第 0 行第 0 列。仅停在初始预览也可复现。两处 URL 都指向同一入口，以下省略本机目录。

~~~text
Unsafe attempt to load URL file:///…/index.html from frame with URL file:///…/index.html. 'file:' URLs are treated as unique security origins.
~~~

在 `375f8df` 和 `deb7b03` 上，原按键脚本在右移 28 步、左移一步并截图后查询字体。148 两版各 26 例都报错，160.0.8195.19 共 52 例无错误。补采时仅按键和截图可正常完成，查字体会使 148 的零错误断言失败。跳过 `CSS.enable` 会使 `CSS.getPlatformFontsForNode` 报 `CSS agent was not enabled`。

[采图脚本](preview.mbtx)使用回环 HTTP 保留字体检查和控制台断言。按[采图步骤](README.md#复现预览截图)核对字体名、焦点和八张图。相同按键矩阵改用回环 HTTP 后，104 例控制台错误均为零。两浏览器中 `deb7b03` 即时组共 40/40 通过，`375f8df` 即时组共 40/40 仍漏步，两版等待 200 ms 后共 24/24 通过。常规预览和校准回归继续直接读取文件。

## GS-002 全屏校准

基线 `7d13bfc` 在 1920×1080、DPR 2 下找不到「全屏校准」按钮。新增[状态测试](../cmd/web/calibration_wbtest.mbt)以 428 CSS 像素的标准卡为输入，1920 CSS 像素的画布分别对应 1920、2400、3840 缓冲像素时应得到 428、535、856。2401 缓冲像素时独立分数为 256907/480，绝对误差小于 `1e-10` 缓冲像素。测非法视距、零尺寸、焦点、过期确认和退出重入。

`python tests/preview.py` 保留以上预览检查，再运行[校准脚本](../tests/calibration.py)。可单独运行 `python tests/calibration.py`。新图与每组 JSON 在 `_build/visual/calibration/<UTC 运行时间>/`，以命令打印的目录为准。每张图按 CSS 像素截取，前后对比屏幕、窗口、视口、DPR、可视视口缩放、全屏元素、焦点、字体栈、卡片和画布尺寸，读取 PNG 文件头核对像素宽高。缩放样例通过同一 CDP 会话截图，避免 Playwright 在截图时还原初始 DPR。仅采用对应提交的干净构建和成功运行，失败目录中的 `failure` 图仅供排障。CI 附件只含无头浏览器场景。

| 文件前缀 | 显示环境 | 关键检查 |
|---|---|---|
| `wide` | 模拟 1920×1080，DPR 2 | 3840×2160 缓冲，确认后显示 856 缓冲像素 |
| `laptop` | 模拟 1440×900，DPR 1.25 | 1800×1125 缓冲，确认后显示 535 缓冲像素 |
| `narrow` | 模拟 360×820，DPR 1 | 注入 API 缺失和拒绝，恢复原生接口后重试，检查单栏和焦点 |
| `desktop` | 模拟 2560×1440，DPR 1 | 2560×1440 缓冲，确认后显示 428 缓冲像素 |
| `baseline` | 模拟 1440×900，DPR 1 | 1440×900 缓冲，确认后显示 428 缓冲像素 |

四个宽屏场景均用 Enter 请求浏览器全屏，向右 28 次，Tab 到视距，先输入非法值再填合成值 500 mm。检查对齐区中心偏差不超过 0.5 CSS 像素，目视核查轮廓、焦点框、错误和确认提示。用临时空白 iframe 转移 DOM 焦点再返回。确认后通过 CDP 分别改变 DPR、视口及可见屏幕宽度，另直接改变缓冲宽度并置零。全屏下 Chromium 可能忽略页面缩放指令，也可能拒绝调整窗口大小，因此脚本核对每次模拟的实际读数。测试通过 `document.exitFullscreen()`、Esc 和键盘操作退出按钮三条路径离开，重新进入时必须清除视距和确认，预览保留侧翼选择。

初版在 1920×1080、DPR 2 下，填写 `500` 并点击确认中心 (1536, 712.71)，面板随结果出现上移 44.86 CSS 像素。再次点击原坐标会误触「重新校准」，输入丢失。修复后面板固定预留三行反馈。回归脚本取一次确认中心坐标，首次确认后仍点原坐标，核对按钮位置、视距及确认状态。对照 `before-click`、`after-click` 和 JSON 的 `click`。窄屏另用 End 滚到底部查看 `scrolled`，再用 Shift+Tab 逐项返回退出按钮。

### Esc 后何时截图

[主线运行 50511084644](https://github.com/pu-007/gaborsight-lab/actions/runs/50511084644) 的 `wide` 用例在 `f00b3d5` 上失败。按 Esc 后，入口已经获焦，画布和视距框都已移除，但 `document.fullscreenElement` 在截图前仍为 `HTML`，截图后才是 `null`。`wide-escape.png` 与 `wide-failure.png` 的像素差为零，单看图片发现不了这个变化。

运行 `python tests/calibration.py`，先看 `held-exit.json`。该用例在 1920×1080、DPR 2 下暂挂退出请求。`pendingExit` 记录入口获焦但浏览器仍全屏的状态。下一次读取全屏元素时返回当时的真实值，并放行原生退出。`events` 可核对 Esc、入口获焦与浏览器 `fullscreenchange` 的顺序。正式采图前既要看到入口获焦，也要等全屏元素变成 `null`。若退出未完成，等待会超时，不能把这一帧当成退出成功。`states.escape` 应显示 `focus` 为 `enter`、`fullscreen` 为 `null`、`stable` 为 `true`。四组宽屏的 `escape` 图使用同一检查，正常退出路径不注入延迟。

### 全屏会话与输入时序回归

2026-12-18 在 WSL2 Linux、Chromium 159.0.8154.58、Playwright 1.66.0、MoonBit RC2 和 Rabbita 0.18.0 上复测。下表对照 `7ea60db` 和修复后的本地构建。除快速键入和请求失败外，使用 428 CSS px、500 mm。每个 JSON 对应一个独立的无头上下文，截图名由用例名与状态名组成。

| 用例与输入 | 修复前 | 修复后 |
|---|---|---|
| 四组宽屏各测 `control`、`blank`、`card`。按键来自 Playwright，记录 `escapeKey` 的 `isTrusted` 和目标。空白坐标 (100,250)，卡片左上偏移 (24,32) | `baseline` 点击卡片后 700 ms 仍全屏。其余三组点击空白或卡片后 Esc 均落到 BODY，1100 ms 后 6/6 仍全屏，确认按钮聚焦对照 3/3 正常退出 | 12/12 退出并聚焦入口。`reentry` 显示 400 px、视距为空、无确认，滑块有橙色焦点框 |
| `pending`、`late-entry`、`late-exit` 注入延迟与拒绝 | 未决时连按 Enter 发出两次进入请求。第二次确认后释放旧拒绝或旧退出结果，绿色确认被错误提示替换 | 未决时进入和退出各只调用一次。首次进入通知未返回时即使根元素已全屏也保持预览。取消后重入并确认，再释放首次进入的拒绝或退出的完成通知，`released` 保留确认、500 和焦点 |
| `transient-width`、`transient-height` 同一脚本任务内写入并读回 1440→0→1440 或 900→0→900 | 650 ms 后仍显示确认 | `stable` 同值写回后仍确认。`restored` 缓冲恢复原尺寸，视距为空，橙色提示要求重新对齐，重新输入可确认 |
| `fast-0` 至 `fast-11`，默认 400 px，从滑块连续 Tab、键入 500、Tab、Enter，不等按钮启用 | 12 次中 9 次 Enter 激活了重新校准 | 12/12 点击目标和焦点均为确认按钮，保留 500 和绿色确认。非法视距仍无法确认 |

`native-denial` 通过 CDP 在没有用户激活的情况下点击入口。Chromium 原生拒绝请求并发出用户手势警告，随后用 Enter 重试成功。此例没有替换全屏接口。`narrow` 的 API 缺失与拒绝由脚本注入。上述 35 组校准用例和两组预览未记录控制台错误或页面异常。宽屏图中失焦后提示变为橙色，重新输入确认后恢复绿色。四组都按当次确认按钮中心复测连击，输入与确认保留。窄屏滚动后可见完整反馈与焦点框。

### 进入期间首次 Esc 与立即重试

2026-12-19，WSL2 Linux、Playwright 1.66.0、Chromium 159.0.8154.58，1440×900、DPR 1。使用上述 `python tests/preview.py`。在 `b4bff05` 的 12 个独立进程中，本地有 8 次首次 Esc 到达时全屏元素已是 HTML，焦点仍在入口，画布尚未挂载。810 ms 后仍停留在全屏滑块。另 3 次注入延迟调用，按 Esc 再按 Enter 仍只发出一个请求，释放后迟到进入。这些次数只描述本批合成操作。

| 证据前缀 | 复测方式与结果 |
|---|---|
| `native-escape-0` 至 `native-escape-11` | 每例新开无头 Chromium 进程和临时上下文，全屏 API、帧调度均未替换。`page.press("#enter", "Enter")` 紧接 `page.keyboard.press("Escape")`，中间不读状态、不等待。12/12 在 810 ms 后均回到预览，入口有橙色焦点框，重入后视距为空。查看 `events` 中按键目标、`trusted`、`fullscreen` 和 `rendered` 判断先后。 |
| `held-frame`、`held-frame-retry` | 注入延迟帧回调，让 Chromium 先进入全屏，校准页尚未渲染时按 Esc。恢复帧调度后核对退出。另在恢复帧调度前直接按 Enter 重试，检查新会话只安装一组监听。 |
| `cancel-idle-*`、`cancel-retry-*` | 注入首次调用延迟，取消后分别保持预览或立即按 Enter，调用次数分别为 1 和 2。释放旧成功或旧拒绝，预览保持非全屏，已确认的新会话保留 500 mm、绿色确认和焦点。迟到成功会实际调用 Chromium 的全屏接口，浏览器有可能短暂切换全屏。 |
| `overlap` | 注入两个未决调用，先让已取消的请求成功，再拒绝重试。旧变更事件未打开校准页，入口显示拒绝提示，随后原生重试成功。 |

`listeners` 用当前测试页面的 CDP 会话读取 `document` 上的 `keydown`、`fullscreenchange` 监听数量。回到预览时两者均为 0，稳定校准时各为 1。记录事件的测试监听挂在 `window`。同坐标连击还记录 `hits`，两次都应命中 `confirm`。`historicalHit` 单独检查旧坐标对应的元素。

### 旧事件排队与旧滑块焦点交接

2026-12-19 在相同环境下用复审附件 `minimal.py` 对比临时导出的 `61d6435` 和修订构建。连续按 Enter、Esc、Enter，首次进入和帧调度保持原生，仅注入首次退出立即拒绝、第二次进入 750 ms 后拒绝。旧版 12 轮中有 10 轮发出了第二次请求，其中 8 轮在拒绝后仍能看到绿色确认。另 2 轮退出失败后第三键落在滑块，只发出一次请求。故障确认图仅用于排障。修订后 12/12 发出两次请求；首次变化事件在第二次请求前到达 3 次、之后到达 9 次。未决时均为预览，拒绝后均退出全屏、入口获焦、监听归零。

在 `python tests/preview.py` 中分开复测以下路径。`events` 记录事件顺序，`listeners` 依次记录键盘和全屏变化监听数量。

| 用例 | 复测判据 |
|---|---|
| `queued-*`、`painted-*` | 分别在首帧前、首帧及原生变化事件之后冻结帧回调。交叉注入旧退出失败或未决、新请求拒绝或成功。新请求未决时重放无编号变化事件，预览提示正在请求，画布与输入不存在，监听为 `[1,0]`。重复 Enter 后请求总数仍为 2。新请求拒绝后退出、入口获焦、监听归零，允许再次进入。新成功并确认后重放变化及迟到的退出失败，500 mm、焦点和确认保留。 |
| `slider-handoff` | 仅冻结退出时的帧调度，确认第三键落在已退出的旧滑块。新会话视距为空，滑块获焦，监听各一个。另在正常全屏滑块和视距框按 Enter，输入保留。 |
| `native-retry-0` 至 `native-retry-11` | 使用独立临时上下文，原生 API 与帧调度，三键之间不等待、不读取状态。检查第三键目标、重入后的空输入和焦点，退出后监听归零。与两键 `native-escape-*` 分开统计。 |

本地修订构建 `20261219T050221.497735Z` 共 75 组校准和两组预览，控制台错误和页面异常为零。原生两键 12/12 返回预览，三键 12/12 重入，其中 `native-retry-7` 第三键落在已退出全屏的旧滑块，其余落在入口。8 组受控交叉场景均通过。目视检查两种预览宽度、四组宽屏校准和窄屏辅助图：等待与拒绝提示位于预览标题上方，入口有橙色焦点框；重入时滑块获焦，视距为空。宽屏失焦后橙色提示替换绿色确认，重新输入后恢复；窄屏滚动后提示与按钮完整可见。

宽屏、DPR、Fullscreen API 成功、焦点与按键仅反映受控的无头浏览器。未验证真实设备全屏、实体换屏、系统切换窗口、浏览器菜单缩放或原生 Esc 行为、实际卡片与视距、光度和时序。

### 重入后的监听与首帧焦点

以 Lab `dc345df` 为基线，WSL 无头 Chromium 159.0.8154.112 在 `interrupted-retry` 首跑读到 `[1,0]`。旧退出完成后，应用已移除第二次请求的显示监听并补发第三次请求。原断言只看请求数、全屏根、画布尺寸和表单；这些值允许读到尚未替换的旧 DOM。记录挂载与撤销顺序后，在第三次请求的校准就绪时，显示监听已挂载，退出后键盘和显示监听均清理。

现在先在第二次请求确认 500 mm。释放旧退出后，重入用例要求新的空视距、禁用确认键、已采样提示和滑块焦点，再以 CDP 断言监听恰为 `[1,1]`，并比较截图前后状态。接着用键盘确认 550 mm，由浏览器原生退出触发显示监听，断言返回入口且监听为 `[0,0]`。冻结第三次请求的首帧还可定向读到旧确认与 `[1,0]`，释放后再执行上述检查。临时删去、重复添加或延迟清理监听的反例分别被就绪或退出断言拒绝。

另一个首败出现在 `native-retry`。校准首帧已画出、滑块仍未获焦时，Esc 后紧接的 Enter 落在 `body`，未发出重入请求。`first-paint-handoff` 让首帧画出并冻结移交滑块的下一帧，复现该间隔并断言按键落在暂接焦点的校准标题。释放帧后核对新会话就绪和退出清理。原生三键回归保留无等待的输入序列。

### 快速调宽后立即确认

视觉复核 103 对照 [Lab 4707aca](https://github.com/pu-007/gaborsight-lab/tree/4707aca5ea42e5c2a2c1d06fe2e4d823acee29ea) 和 [Lab adf7f16](https://github.com/pu-007/gaborsight-lab/tree/adf7f1694ffd93e870ac473b14e2c2c23b27f4f3)。在两版的默认预览中，快速调宽后立即输入 500 mm 并确认，曾观察到滑块已为 428 CSS px，确认时读到的轮廓宽度仍为 425 或 422 CSS px，首次确认被拒。再次按 `Enter`，或等轮廓宽度更新到 428 CSS px 再确认，可以通过。观察分别来自模拟 1920×1080 DPR 2 和 1440×900 DPR 1，Chromium 160 无头。该记录用于复查，原因与发生频率尚未确定。

## 三图与清晰图像完整实验模式

完整实验模式与四题演示彻底分开。以下验证在合入后的开发树执行，使用合成数据：

- 单元与纯状态回归：`cd <Lab root> && moon fmt --check && moon check --deny-warn && moon test --target js --deny-warn`（当前 62 项）。新增覆盖三图完整协议配置合法性与独立存储键、会话推进到 2 次反转停止、阈值（中心对比度 0.34641016151377545、侧翼间距 2.7386127875258306λ、清晰图像 0.35777087639996635）与单位、JSON/CSV 字段、重启恢复与篡改拒绝、零有效作答返回 `no_valid_responses`。
- 无头浏览器（WSL Linux Chromium，独立临时上下文）：运行仓库脚本 `python3 -B tests/full_modes.py <Lab 根> <证据目录> [--stamp <science-stamp.json>]`，依次覆盖 1440×900 DPR 1 与 1920×1080 DPR 2 下的四个完整模式：`clear-full`、`center-contrast-full`、`spacing-full`、`control-full`。脚本核对未校准时阶段为「等待校准」且导出禁用、同源入口文本（12 次有效作答或 2 次反转，演示/完整范围不得混用）、全屏校准（合成卡宽 401 CSS px、视距 500 mm，对应 401/802 缓冲像素）、练习不写入检查点、按 7 次合成作答完成到 2 次反转停止、退出全屏、实际下载 JSON/CSV。`tests/full_mode_reference.py` 独立重放抽题、阶梯、阈值/`log10_sd`、缺失原因、校准、`reference_source`、首末对比度、参考对比度、相对增量、侧距与单位、`threshold_deg`、协议 ID、来源字段和每一列 CSV，并对 JSON 与 CSV 的每个可复算字段构造单字段负例，任一改动必须被拒绝；只依靠外部输入确认的来源声明边界见[应用状态](application.md#校准批次与运行门槛)。脚本同时保存两档四模式的 `00-entry.png` 与 `10-result.png`；仓内 `docs/images/full-*.webp` 由 1440×900 DPR 1 的 PNG 以 `magick ... -quality 82` 转换，保留原始截图参数与脚本入口。CI 已加入该步骤并上传 `<证据目录>/{clear-full,center-contrast-full,spacing-full,control-full}/{1440x900-dpr1,1920x1080-dpr2}/` 与 `_build/full-modes-visual/`。
- 既有四题演示回归（`tests/clear_demo.py`、`tests/triplet-browser.mbtx`）保持原协议 ID、原存储键与原说明文字，仍按原脚本执行。
- 完整模式故障与边界：`python3 -B tests/full_mode_edges.py <Lab 根> <证据目录> [--stamp <science-stamp.json>]` 在 1440×900 DPR 1 下对四个完整模式分别执行：退出全屏中断→重新打开显示「已中断」→550 mm 重校准重试同一计划（尝试号/epoch 前进）；再次中断后主动停止，得到 `user_stopped`/`no_valid_responses` 与空阈值导出；连续 12 次正确达到有效上限，得到 `ValidTrialLimit`/`insufficient_reversals` 与空阈值；第一题同一作答连按两次只提交一次。脚本保存中断/停止/反转不足截图与下载文件，独立重放校验抽题、阶梯、阈值缺失原因与 JSON/CSV。对应 CI 步骤「Full mode failure, recovery and valid-limit browser edges」，证据上传到 `_build/full-mode-edges-visual/`。

## 历史隔离组合

以下各节保留早期源码组合的固定证据与图片。旧命令需要对应归档和覆盖层。首次使用请从[公开 Git 重建入口](#重建隔离单图演示)开始。

### 单图预演确认键原位连击

在提供试次渲染器的隔离源码组合中进入全屏，分别用 1440×900 DPR1 和 1920×1080 DPR2。将卡宽调到 428 CSS px，输入 500 mm。记录确认按钮水平中心、距顶边 85% 高的位置。第一次点该坐标，等绿色确认出现，在同一坐标再点。两次都应命中确认键，保留卡宽、视距和开始按钮。随后点击「重新校准」，或从确认键按 Tab、Enter，应清空视距、恢复 400 CSS px 并聚焦滑块。

![左图再次点击后视距为空。右图仍显示 500、绿色确认和开始按钮。](images/confirm-repeat.webp)

图为 1920×1080 CSS px、DPR2 的第二击后画面。左侧为 Lab `c184f76`，右侧为预留启动按钮位置的修订。两版均使用固定 Science `1699c242e3352b6cfdbfc3a21ffe0d9c4e8771e9` 的源码组合，合成输入，WSL Linux 无头 Chromium 159.0.8154.112 / Playwright 1.66.1。修前两档各三例误触「重新校准」，修后两档各三例保留 428 CSS px 和 500 mm。

从 Lab 根目录运行以下命令。`combo` 指已构建的隔离源码组合，`python` 指安装 Playwright 的 Linux Python，`chromium` 指 Linux Chromium 二进制，三者均为绝对路径。脚本为各例创建独立临时上下文，在新目录保存实际点击坐标、命中元素、按钮边界、状态及原尺寸诊断 PNG。默认预览用 `python tests/preview.py` 复测。

```sh
moon -C "$combo/lab" build cmd/web --target js
capture=$(mktemp -d /var/tmp/lab-confirm.XXXXXXXX)
moonx tests/confirm-click.mbtx "$combo/lab/index.html" "$capture/results" \
  "$python" "$chromium" "$capture"
```

复现插图时，从两版 3840×2160 的第二击后截图分别裁切 `860x840+2640+970` 和 `860x840+2640+910`，各缩到 430×420 后从左到右拼接，编码为无损 WebP。坐标随浏览器与字体度量变化时，以原图中的视距、两个校准按钮和结果区为准。

### 单图源码预演走完一题

在固定 Science [`1c4b910`](https://github.com/pu-007/gaborsight-science/tree/1c4b9106546ef4316cc9ca7ea2a6aea0a3683f6d) 的隔离副本中打开单图入口。本文操作只用合成校准值。

1. 按[全屏校准图解](training.md#全屏校准图解)确认卡宽 428 CSS px 和视距 500 mm。1440×900 DPR1 应显示 428 缓冲像素，1920×1080 DPR2 应显示 856。确认键原位再点一次时保留校准。
2. 从确认键按两次 `Tab` 到「开始单图预演」，按 `Enter`。依次观察第一段、灰色间隔和第二段，等到出现按键提示。按 `1` 选择第一段，或按 `2` 选择第二段，确认页面显示一次选择及尝试号。再按另一键，记录仍只有一条有效选择。
3. 新开同一种子的独立上下文，第二段让窗口失焦。恢复焦点后重新校准，聚焦「重试同一计划」并按 `Enter`。同一题应保留原目标，完成提示显示第 2 次尝试。

![上方依次是带中心条纹的第一段、纯灰间隔和纯灰第二段。下方是应答提示与记录一次选择后的完成提示。](images/single-round.webp)

图用 1440×900 DPR1 的两次合成种子 1 采集。上方从三张设备截图中央各裁切 `250x150+595+375`，横排。下方裁切应答与完成截图的 `377x134+971+642`，横排。两行各裁片保留 2 像素白边，居中纵排并保存无损 WebP。采图组在两段和间隔分别暂停软件计时，完成提示来自原生计时组。

以 `minstd-rand-2ifc-v1`、种子 `1` 重跑，题 1 计划记录 `1 → 48271` 且目标在第一段。正常路径只有尝试 1 的有效记录。失焦先留尝试 1 的无效记录，游标保持 `1`。重试延用同一计划，尝试 2 有效作答后游标才提交为 `48271`。离线用这个后继状态生成下一计划，得到 `182605794`、第一段。故意在重试多抽一次，即使重试目标仍在第一段，下一计划也会变为 `1291394886`、第二段。逐项检查随机状态和尝试号。

固定组合的采集器 `evidence/round.mbtx` 可重跑原生、失焦、过期回调、迟帧、退出、超时、逐点帧对照和连击组。`cmd/sequence` 从同一公开 `State::plan` 独立生成正反例向量。构建和采集步骤随隔离复测报告交接。日常默认预览和校准仍运行 `python tests/preview.py`。

### 单图隔离阶梯序列

本阶段保留了 `8abc163` 阶段确认的原位点击点。每个种子用两个视口各自一个新无头上下文。确认 428 CSS px、500 mm 后等确认提示，再在原坐标重击。它仍应命中确认按钮并保留校准。键盘完成题组时按卡宽滑块右 28 次、输入 `500`、Tab 到确认、Tab 到重新校准、Tab 到开始/下一题。

四题合成组从 Science 状态 `1` 开始，对比度 `0.4`，固定三个 consecutive hits 才降低 `0.1`，错答提高 `0.1`，预置边界 `0.1..0.9`，题 4 后结束。这个种子下题 1、2 目标第一段，题 3、4 目标第二段。按 `1`、`1`、失焦题 3 后 `2`、`1` 完成，预期记录如下。

|记录|计划/尝试|事件|游标提交前后|命中计数前后|刺激对比度前后|阶梯动作|
|---:|---|---|---|---|---|---|
|1|1 / 1|有效，选第一段|1 → 48271|0 → 1|0.4 → 0.4|保持|
|2|2 / 2|有效，选第一段|48271 → 182605794|1 → 2|0.4 → 0.4|保持|
|3|3 / 3|失焦，无答案|182605794 → 182605794|2 → 2|0.4 → 0.4|无|
|4|3 / 4|重校准后有效，选第二段|182605794 → 1291394886|2 → 0|0.4 → 0.3|降低|
|5|4 / 5|有效错答，选第一段|1291394886 → 1914720637|0 → 0|0.3 → 0.4|提高，结束|

独立运行 Science `@two_interval.State::new(seed).plan()`、`@staircase.Streak::respond(correct~)`。实际每题的 frame `generate_stimulus` 来自同一 Science 归档并在真实校准窗口中呈现。无效尝试保留 pending 计划，过期回调、迟帧和超时不调用 Staircase adapter。重复响应和旧题响应只有首个当前有效编号可以推进。

![四题完成后的校准面板记录第 4 次尝试、选择时段 01、提高对比度并结束序列。](images/staircase-sequence.webp)

这张宽屏图是第四题的真实合成完成记录，显示第 4 次尝试。失焦重试场景的图显示第 5 次尝试，原图和两份试次 JSON 保存在独立证据目录。

按修订采图包 `GS012-staircase-revised.tar.gz` 的 README 在新目录解包，用 Lab `5e4321f05a03d817d2637670bf58a48766e16232` 与 Science `1c4b9106546ef4316cc9ca7ea2a6aea0a3683f6d` 的 `git archive` 建立 `combo/lab`、`combo/science`，再应用包内覆盖层。`moon tree` 应显示 Science 为本地 workspace member。使用 WSL Linux 的 Playwright Chromium 无头运行，每例使用独立临时上下文。

```sh
moon -C combo/lab tree
moon -C combo/lab build cmd/web --target js
mkdir -p tmp
moon -C combo/lab run cmd/reference --target js > tmp/refs
moon -C combo/lab run cmd/staircase_reference --target js > tmp/lower-refs
moonx evidence/review.mbtx "$PWD" run sequence-pixels sequence-blur
```

修订入口沿用视觉事项 79 的独立采图脚本。两档分别对照四题各阶段的 Canvas RGBA 和原尺寸 PNG，缺题、缺阶段或像素不匹配会使采图失败。试次 JSON 保存版本、随机游标、阶梯前后值和动作。失焦组另记重校准后的同题重试。旧 `staircase.mbtx` 和 `timers.mbtx` 留在历史证据中供复现采集失败。Bayer、其他步长、阈值估计和边界饱和未在本阶段开放。

### 单图双会话和跨重启恢复

在固定 Science 组合的同源 HTTP 页面从 `?session=a#staircase` 开始，完成一题并退出全屏。按 Tab 聚焦「会话 b」后按 Enter，或点击该链接。新页面显示目标 URL 和会话 b 的历史，需重新确认校准。完成会话 b 的一题后，用「会话 a」返回并核对先前记录。默认入口只提供无记录的预览和校准，页眉「Science ↗」使用浏览器原生导航。

在第一时段刷新时，实测旧页先收到 `pagehide`，再保存 `FocusLost` 和 `Retry`，新页读取同一份已结算记录。另用专属临时 profile 实际退出 Chromium，并以新 PID 在同源重启。若新页读到仍开放的 `Rendering` 检查点，则恢复为一条 `PageRestart`。两种情况下都需重新校准，原计划、已提交游标及阶梯保持，重试使用新尝试号。写入失败保留旧检查点并提供重试保存。损坏记录阻止开始并显示恢复提示。

按 `GS012-restart-overlay.tar.gz` 的 README 从 Lab 提交与 Science `1c4b9106546ef4316cc9ca7ea2a6aea0a3683f6d` 归档重建 `ROOT`，保留 `default/` 和 `combo/lab/` 两个入口。`PYTHON` 和 `CHROMIUM` 指向 WSL Linux 的 Playwright Python 与 Chromium 可执行文件。使用未创建的输出子目录。仅进程重启场景复用本次新建的专属临时 profile。

~~~sh
moon -C "$ROOT/combo/lab" build cmd/web --target js
moon -C "$ROOT/default" build --target js
moonx tests/session-navigation.mbtx "$ROOT" "$ROOT/navigation" "$PYTHON" "$CHROMIUM" fixed
moonx tests/session-restart.mbtx "$ROOT" "$ROOT/recovery" "$PYTHON" "$CHROMIUM" restart
~~~

导航脚本在 1440×900 DPR1 与 1920×1080 DPR2 验证双向键鼠操作、两个会话槽的隔离和两条恢复路径。`navigation.json` 保存点击与写读事件顺序，以及重启前后的 Chromium PID。`*-a-b-enter.png` 显示跳转后目标会话，`*-FocusLost-recalibrated.png` 和 `*-PageRestart-recalibrated.png` 显示重校准后的重试提示。将 Lab 固定为 `843a08f00388a8f2c154e8285fd925cc8a888c7c` 并把 `fixed` 改为 `baseline`，可复现旧链接被拦截及页面刷新时的 `FocusLost`。旧 `persistence-reload-fixed.log` 记录的是找不到 `#trial-start` 的入口失败。

### 单图历史与下载复算

从 `GS012-restart-overlay.tar.gz` 的 README 重建固定 Science 组合。使用同源 HTTP 的 `?session=a#staircase` 与 `?session=b#staircase`。完成或中断后退出全屏，在会话历史里展开「题 · 尝试」行查看校准、作答、阶梯前后值和计划来源。聚焦「导出 JSON」或「导出 CSV」，按 Enter 下载本槽记录。新版与历史字段的差异见[应用状态](application.md#单图恢复记录)。

![会话 a 说明合成尝试和当时的校准条件保存在本浏览器，退出全屏会清空本次表单。历史显示四次有效和一次无效，展开题 1 可见 500 mm 视距、前后游标及 Science 版本。](images/single-session-history.webp)

图源为 Lab `adf7f16` 和 Science `1c4b910` 组合的 `1x-history.png`，在 1440×900 DPR1 的无头 Chromium 展开第一条并用 Tab 聚焦「导出 CSV」后截图。会话 a 在 500 mm 校准下完成题 1，题 2 第一段关闭浏览器，重启并在 550 mm 下以尝试 3 重试。早期下载复算中的会话 b 在 600 mm 下不中断完成相同四题。两会话均按 1、1、2、1 作答，复算得到相同终态游标 `1914720637`、连中 0、对比度 0.4 与结束原因 `plan_exhausted`。早期导出仅保留 `insufficient_evidence`，阈值为 `null`。

~~~sh
moonx tests/session-restart.mbtx "$ROOT" "$ROOT/history" "$PYTHON" "$CHROMIUM" restart
moonx tests/recompute_history.mbtx "$ROOT/history"
~~~

复算入口只读页面实际下载的两对文件，逐次对照选择、无效原因、校准、来源、抽样和阶梯边界。脚本通过固定 URL 逐个打开会话，并保留进程退出记录、失败保存现场、损坏记录与新 profile 对照。

### 重试提示与键盘保存

恢复后，校准确认前提示重新校准，确认后提示可以重试原计划。保存失败时，按 Tab 聚焦「重试保存」，橙色外框标出当前位置。按 Enter 成功保存后，焦点移到「下一题」。退出全屏会清空当前校准表单，历史仍可展开查看各次尝试当时使用的校准条件。

~~~sh
moonx tests/session-restart.mbtx "$ROOT" "$ROOT/feedback" "$PYTHON" "$CHROMIUM" feedback
magick "$ROOT/feedback/1x-history.png" -define webp:lossless=true docs/images/single-session-history.webp
magick compare -metric AE "$ROOT/feedback/1x-history.png" docs/images/single-session-history.webp null:
~~~

复用同一固定 Science 组合，两档都模拟一次保存失败，并从浏览器当时的焦点用键盘继续。`recovery.json` 记录拒写载荷、成功写入和焦点，`*-recalibrated.png`、`*-save-focused.png` 和 `*-history.png` 保留实际画面。用 Lab `4707aca5ea42e5c2a2c1d06fe2e4d823acee29ea` 重建并改用 `feedback-baseline` 可核对修改前的两处文案及已有键盘路径。

## 跨模式故障与隔离测试矩阵

所有浏览器回归只使用 WSL/Linux 无头 Chromium、隔离临时配置和合成作答，不使用桌面或真实患者数据。

| 路径 / 风险 | 已覆盖 | 主要入口 | 未覆盖或边界 |
|---|---|---|---|
| 单图、三图演示（对比度/间距/无侧翼）、清晰演示的同源切换与交叉污染 | 同一来源顺序打开五种协议，两个历史槽独立；练习不落盘；失焦、退出全屏、重校准沿用原计划；刷新后 `PageRestart`；保存失败与键盘重试；应答超时；无效应答后主动停止；会话 a 记录在其它模式操作后保持字节一致 | `tests/clear_demo.py --combined`、`recompute_clear_demo.py --combined`、CI「Clear-image and five-mode recovery browser suite」 | 五模式指演示协议；完整模式另见下两行 |
| 移图、拥挤中心存在性、拥挤方向识别 | 三种模式各自校准、练习、7 次线性阶梯到反转停止、方向/开口序列、单时段无间隔、失败尝试与超时保留原计划、窗口失焦/重载恢复、独立键与 JSON/CSV 独立重放和 12 类篡改拒绝 | `tests/modes-browser.mbtx`、`tests/recompute_modes_demo.py`、`cmd/web/moving_crowding_wbtest.mbt` | 不覆盖实体失焦或跨标签并发 |
| 四个完整实验（清晰、中心对比度、侧翼间距、无侧翼对照）正常路径 | 两档视口；新会话须先全屏校准，空记录无导出入口；同源入口范围由配置生成；练习/正式隔离；7 次作答到 2 次反转；实际 JSON/CSV 下载；独立重放抽题、阶梯、阈值、`log10_sd`、参考/首末对比度、侧距与单位、`threshold_deg`、缺失语义、来源、全部 CSV 列；JSON/CSV 每个可复算字段单字段负例 | `tests/full_modes.py`、`tests/full_mode_reference.py`、CI「Full adaptive triplet and clear-image browser regression」 | 仅正常反转停止路径；缺失原因等失败路径由下一行覆盖 |
| 四个完整实验的中断、恢复、零有效、最大有效试次与重复按键 | 首次全屏退出产生无效尝试；重新打开显示「已中断」；550 mm 重校准后重试同一计划，尝试号/epoch 前进；再次退出后主动停止得到 `user_stopped`/`no_valid_responses` 和空阈值导出；连续 12 次正确得到 `ValidTrialLimit`/`insufficient_reversals`；同一应答连按两次只提交一次 | `tests/full_mode_edges.py`、`cmd/web/full_modes_wbtest.mbt`、`cmd/web/persistence_wbtest.mbt` | 仅 1440×900 DPR 1；不作为实体失焦或物理按键去抖测量 |
| 旧版兼容与只读 | 0.1.0 打开尝试升级、0.2.0/0.3.0/0.4.0 注册表只读入口、旧三图只读导出、原始检查点字节不变、`calibration_epoch` 历史值与 `required_calibration_epoch` 运行门槛分离 | `tests/legacy_registry.mbtx`、`tests/science-upgrade.mbtx`、`cmd/web/persistence_wbtest.mbt`、`science_history_wbtest.mbt` | 完整模式没有 0.5.0 之前的历史版本 |
| 存储损坏与矛盾检查点 | 计划、布局、校准、协议、源、阶梯转移、尝试序号/标签/选择/步长/会话配置任一矛盾会在恢复时被拒绝并暂停会话，原始 localStorage 不覆盖 | `cmd/web/full_modes_wbtest.mbt`、`persistence_wbtest.mbt`、`science_history_wbtest.mbt`、`triplet_checkpoint_wbtest.mbt`、全套独立 Python 单字段负例 | 恢复校验不证明来源未被伪造；包摘要由构建戳核对 |
| 键盘、焦点与历史 | Tab/Enter 校准、练习、作答、退出全屏历史焦点可见、下载按钮焦点框和滚动范围、历史展开、两槽切换；未校准/异常状态的可见阶段标签 | `tests/preview.py`、`tests/clear_demo.py`、`tests/modes-browser.mbtx`、`tests/full_modes.py` | 屏幕阅读器真实朗读未验证 |
| 跨标签并发 | 拒绝同槽旧快照覆盖、回滚和复活；异槽独立，重复保存幂等，归档索引合并 | `tests/quality_tabs.py --expect-fixed`、[故障样本与修复](quality-matrix.md#二跨标签并发已修复的存储协调) | 后台焦点与多窗口操作仍需实机复核 |

完整模式验证职责（应用恢复校验、导出独立复算、来源声明边界）见[应用状态](application.md#校准批次与运行门槛)；CLI 复跑步骤见[完整模式脚本](#三图与清晰图像完整实验模式)。每轮证据目录保留截图、下载 JSON/CSV 与脚本输出，CI 以 artifact 上传 `_build/full-modes-visual/`。

## P2 质量矩阵与独立回归入口

跨模式与故障恢复的覆盖范围见 [P2 质量矩阵](quality-matrix.md)。从本节直接复跑时，先按[命令入口](quality-matrix.md#六命令入口耗时和-ci-评估)准备环境，在 Lab 根目录执行到 `check-registry` 生成 `stamp`，再在同一终端选跑下列脚本。

```sh
python3 -B tests/quality_smoke.py "$PWD" _build/quality/smoke --stamp "$stamp"
python3 -B tests/quality_smoke.py "$PWD" _build/quality/focused --stamp "$stamp" --modes moving-a,crowding-a,direction-a
python3 -B tests/quality_cross_mode.py "$PWD" _build/quality/cross --stamp "$stamp"
python3 -B tests/quality_resilience.py "$PWD" _build/quality/resilience --stamp "$stamp"
python3 -B tests/quality_tabs.py "$PWD" _build/quality/tabs --stamp "$stamp" --expect-fixed
python3 -B tests/quality_a11y.py "$PWD" _build/quality/a11y
python3 -B tests/quality_visual.py "$PWD" _build/quality/visual --webp-out _build/quality/webp
```

`tests/quality_all.py --list` 列出分组与估算耗时，支持 `--groups quick`、`--parallel N` 和单个分目录日志/汇总；完整矩阵与 CI 并行建议见质量矩阵第六节。`tests/quality_reference.py` 是不导入 Lab/Science 的统一 JSON/CSV 独立重放参考。所有浏览器脚本继续只使用 WSL/Linux 无头 Chromium 与临时隔离上下文。

## P2 跨模块联合验收与 CI 门禁

- `tests/integration_acceptance.py` 新增场景 A–E：配置→实验→历史→导出→修改草稿后历史不变；同配置多会话趋势、缺失阈值不补零、演示/探索性记录隔离；默认/自定义/旧版/完整/演示/未完成记录的备份下载、全新上下文恢复、取消、幂等、篡改隔离与配额回滚；异槽并发与归档索引合并、同槽冲突重载、保存失败后重试；旧 0.2.0 五类 fixture 只读兼容。
- `tests/quality_tabs.py --expect-fixed` 是已修复的并发门禁：Web Locks（不可用时降级读比对+回读）核对原始快照、`storage` 事件冻结冲突并显示 `#trial-reload`、重复保存幂等；`tests/quality_all.py tabs` 自动附带 `--expect-fixed`。
- `tests/quality_all.py` 分组：`quick`（smoke+a11y）、`tabs`、`integration`、`config`/`history`/`backup`（模块矩阵）、以及手动 `full`（cross-mode、resilience、visual）。`.github/workflows/quality.yml` 在 push main、pull_request 和 workflow_dispatch 上运行自动门禁，各 job 独立上传证据；原 `.github/workflows/ci.yml` 保留五模式/恢复/旧版/完整导出既有测试。`backup_reference.py` 的独立参考检查保留在 `ci.yml`。
- 本次集成实际查看合并后的配置、历史详情/趋势、备份预览/导入、窄屏缓冲提示、冲突提示和焦点截图；无头 Chromium 结果不等同于真实屏幕阅读器或实体显示器发光/时序测量。

## 在线 Demo 静态站点与公网验证

公开 GitHub Pages 站点：<https://pu-007.github.io/gaborsight-lab/>。构建与部署流程、
输出白名单、子路径路由、隐私边界和回滚方法见[在线 Demo 与 GitHub Pages](pages.md)。

```sh
moon build
moonx scripts/build-site.mbtx --output _site --commit "$(git rev-parse HEAD)"
python -B tests/public_demo.py --site _site --prefix /gaborsight-lab/ \
  --screenshots /tmp/gs-public-shots
python -B tests/public_demo.py https://pu-007.github.io/gaborsight-lab/ --smoke
```

`scripts/build-site.mbtx` 的 `moon test` 覆盖 manifest/stamp 解析、入口重写和 source map
剥离；`tests/public_demo.py` 在 Linux 无头 Chromium 隔离上下文中同时验证本地子路径与
公网 HTTPS：首页首次使用说明和版本页脚、五种模式与方向识别入口、单图快速体验与三图
无侧翼对照完整实验、校准输入错误提示与键盘操作、刷新恢复、历史中心、真实 JSON/CSV
下载、备份导出/只读导入、配置页自定义与错误提示、深链接与前进/后退、同源多标签冲突、
独立上下文隔离、1920×1080 DPR 2 / 390×844 / 200% 缩放视口，以及全部请求方法/路径审计
（仅同源静态 `GET`，无上传）。`.github/workflows/pages.yml` 在部署前运行同一完整检查，
部署后对实际 Pages URL 运行 smoke；`.github/workflows/ci.yml` 也构建站点并运行子路径
smoke。`_site/` 是忽略目录，不提交编译后 JS。

## P6 视觉、首页、画廊与独立布局门禁

P6 新增的浏览器验证在 WSL/Linux 隔离无头 Chromium 中运行（需要已完成 `moon build`；画廊子路径验证还需要 `moonx scripts/build-site.mbtx --output _site --commit local`）：

```sh
export CHROMIUM_PATH=/path/to/chrome-headless-shell
python3 -B tests/preview.py
python3 -B tests/home_browser.py --output /tmp/gs-home-shots
python3 -B tests/ui_controls.py "$PWD" /tmp/gs-ui-controls
python3 -B tests/gallery_site.py --site _site --prefix /gaborsight-lab/ \
  --screenshots /tmp/gs-gallery-shots
python3 -B tests/visual_audit_gate.py "$PWD" /tmp/gs-visual-audit
```

- `tests/home_browser.py`：首页 1440×900 DPR1、1920×1080 DPR2、1280×720、1024×768、390×844、200% 缩放与深色模式；预览切换/交换、键盘焦点、三图协议展开、刷新/前进后退、窄屏菜单与无横向滚动。
- `tests/ui_controls.py`：设计 token、按钮层级、表单错误就近位置、焦点可见性、深浅色文本对比度、测量区域不随主题滤镜/变换的隔离检查。
- `tests/gallery_site.py`：`/gaborsight-lab/gallery/` 下 17 个 manifest 资产的字节/摘要校验、六种视口、灯箱焦点与返回 Lab 路由。
- `tests/visual_audit_gate.py`：独立布局、控件碰撞、同组对齐、文字裁切/对比度、焦点轮廓、图表最小字号、长文件名极端状态、导航焦点与画廊检查。基线 `48de18a` 的失败记录和 Git 原件入口见[审计报告](visual-audit.md)；P6 最终候选运行结果为零硬失败（剩余 advisory 保留给视觉审核讨论）。
- 证据边界：以上均为自动 DOM/像素审计，不是真实屏幕阅读器或实体显示器测量；详见 [视觉审计](visual-audit.md) 与 [在线 Demo](pages.md)。
