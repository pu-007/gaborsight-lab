# 交互与视觉验收

[文档目录](README.md) · [运行环境](../README.md) · [自动化脚本](../tests/preview.py)

在仓库根运行 `moon build`、`moon test --deny-warn`、`python tests/preview.py`。Playwright 读取本地 `index.html`，无需启动 Web 服务。`_build/visual` 写入按视口标记的 JSON 和 PNG。CI 将其作为 `preview-<SHA>` 附件保留 14 天。检查前确认本次命令成功并核对本次产物，不采用历史截图。

本地仅在 WSL 内使用 Linux Playwright Chromium，CI 同样使用 Linux。两个测试入口共用[无头启动器](../tests/browser.py)，显式 `headless=True`，每种视口新建并关闭独立的临时上下文。启动前只从测试进程移除显示、会话和调试变量。不连接 WSLg、Windows 浏览器或用户会话，不使用 Xvfb 或有界面回退。默认使用 Playwright 安装的 Chromium，另可用以下命令指定 Linux ELF 二进制并验证无显示运行。

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u WAYLAND_SOCKET -u XAUTHORITY \
  -u XDG_RUNTIME_DIR -u DBUS_SESSION_BUS_ADDRESS -u MIR_SOCKET -u PWDEBUG -u BROWSER \
  CHROMIUM_PATH=/usr/sbin/chromium python tests/preview.py
```

| 操作顺序 | 时段一 / 二的图标数量 | 看图时检查 |
|---|---|---|
| 初始单图 | 1 / 0 | 中心目标、空白背景，选中项与标题一致 |
| 点击侧向掩蔽 | 3 / 2 | 两侧位置共享，空位保持居中 |
| 聚焦交换按钮并按 Enter | 2 / 3 | 键盘焦点可见，图形与文字一同交换 |
| 切回单图 | 0 / 1 | 顺序保留，无残留侧翼或遮挡 |

2026-12-18 在 Chromium 159.0.8154.58、DPR 1、360×820 与 1200×820 的本地检查中，八张图均已由多模态模型查看。窄屏两列标签完整，交换后橙色焦点框可见，宽屏两种侧翼条件位置一致。控制台错误和页面异常均为零。该证据只覆盖预览，未测试校准、计时、保存或训练效果。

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

后续真实呈现需要基于测试种子捕获指定帧，对照原始缓冲和位置，不在正式计时路径中截图。另测存储失败和导出。审查者应写出观察位置、预期与实际差异，不能查看图片时标记未验证。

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
