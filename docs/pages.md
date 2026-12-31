# 在线 Demo 与 GitHub Pages

[文档目录](README.md) · [首页](../README.md) · [发布手册](release.md) · [测试与视觉验收](testing.md) · [第三方来源与许可](third-party.md)

公开静态站点：<https://pu-007.github.io/gaborsight-lab/>（GitHub Pages，仓库
`pu-007/gaborsight-lab`，项目站点子路径 `/gaborsight-lab/`）。

在线 Demo 直接运行当前 Lab 的 MoonBit + Rabbita 构建，不维护第二套前端或独立演示仓库。
它只把需要的静态文件放到站点目录；所有训练、校准、配置、历史与备份记录仍只保存在
访问者当前浏览器的 `localStorage` 中（应用命名空间 `gabor-sight:`）。

## 构建与自动部署

- **工作流**：`.github/workflows/pages.yml`，在 `push` 到 `main` 或手动
  `workflow_dispatch`（仅 `refs/heads/main`）时运行。
- **构建门禁（`build` job）**：签出并确认 `HEAD` 等于触发工作流的完整 `GITHUB_SHA`；
  核验注册表 Science 来源戳（`scripts/science-stamp.mbtx check-registry`）；
  运行 `moon fmt --check`、发布脚本与站点脚本测试、`moon check --deny-warn`、
  `moon build`、JS 单元测试、`tests/preview.py`、`tests/quality_all.py --groups quick`
  （smoke + a11y）。运行 `moonx repro/engine/build.mbtx` 生成参考图和三端产物，
  运行 `moonx repro/ui/build.mbtx` 编译 MoonBit + Rabbita 页面，
  用 `moonx scripts/build-site.mbtx --with-repro --output _site --commit "$GITHUB_SHA"` 组装站点。
  本地验证复现页、画廊、完整 `tests/public_demo.py`、视觉审计和静态白名单后再上传
  Pages artifact。构建失败不会上传或部署，也不会覆盖现有站点。
- **权限与部署（`deploy` job）**：`build` job 只有 `contents: read`；`deploy` job
  只持有 `pages: write` 与 `id-token: write`，使用 `actions/configure-pages` 与
  `actions/deploy-pages`。部署前再次查询 GitHub 上 `refs/heads/main`，只有仍等于本次
  `github.sha` 才部署；PR 不触发工作流，`workflow_dispatch` 也只在 `main` 上运行。
- **并发**：工作流使用 `github-pages` 并发组（`cancel-in-progress: false`），按排队
  顺序串行部署；旧提交在构建/部署前会因主线 SHA 检查或排队顺序被拒绝，不会覆盖新站点。
- **部署后验证（`verify-public` job）**：对实际 Pages 输出的 HTTPS 地址运行
  `tests/public_demo.py --smoke --with-repro --expect-commit "$GITHUB_SHA"`，检查首页、版本与
  静态资源、五个模式入口、无控制台/资源错误以及只读 GET 请求。
- **回滚**：在 `main` 上 `git revert` 引起问题的提交并普通快进推送，工作流会重新构建
  并部署回退后的站点；不要强推或重跑旧提交的部署任务（主线 SHA 检查会拒绝）。
  也可以修正后对 `main` 执行 `workflow_dispatch` 重新部署当前主线。

首次 P5 部署提交为 `ede27ebe1f4402471bf6168a051d51da2b0534a9`（工作流
[Lab Pages 52686374327](https://github.com/pu-007/gaborsight-lab/actions/runs/52686374327)），
`version.json` 与页脚显示实际部署提交；每次部署以该文件为准。

## 静态站点内容

打包脚本：`scripts/build-site.mbtx`，默认输出 `_site/`（`.gitignore` 已忽略，不提交
编译后的 JS）。默认构建使用 12 个基础文件加 `gallery/` 下 21 个静态文件，共 33 个。
Pages 通过 `--with-repro` 再加入以下 8 个复现文件，共 41 个。验包使用同一开关。

| 文件 | 用途 |
|---|---|
| `index.html` | 页面入口；脚本改为相对路径 `build-info.js`、`web.js` |
| `web.js` | `moon build` 生成的 Lab JS 入口；剥离 `sourceMappingURL` 注释，不附带 source map |
| `ui-tokens.css`、`lab.css`、`history.css`、`home.css` | 页面样式（设计 token、全局界面、历史中心、首页与品牌导航） |
| `version.json`、`build-info.js` | Lab 版本、Science 注册表版本与 ZIP 摘要、部署提交、源码与文档入口 |
| `LICENSE`、`THIRD-PARTY.md` | MIT 许可与静态站点第三方声明 |
| `third-party/rabbita-LICENSE.txt`、`third-party/science-LICENSE.txt` | Rabbita Apache-2.0 与 Science MIT 许可副本 |
| `gallery/index.html`、`gallery/gallery.css`、`gallery/gallery.js`、`gallery/assets/manifest.json` 和 17 项清单资产 | 视觉科学画廊页面、样式、脚本、来源清单和固定图版 |
| `repro/` 下的 `index.html`、`repro.css`、`app.js`、`engine.js` | 复现页、参数选择、下载和后端适配 |
| `repro/` 下的 `native.json`、`gabor.js`、`gabor.wasm`、`gabor-gc.wasm` | Native 参考和三个浏览器后端。完整站点的 `version.json` 用 `repro_sha256` 记录这八个文件的摘要 |

脚本先核对独立的画廊路径白名单，再重建输出目录，核对文件集合、17 项画廊资产的大小与 SHA-256、引用和可达性，并扫描输出文本拒绝 `_build/`、
`sourceMappingURL=`、本机用户路径（`C:\Users\`、`/mnt/c/Users/`、`/var/tmp/`、`file:///`）
等引用。站点不上传 `.git`、`.github`、源码工作树、测试夹具、用户数据、`_build`、凭据、
环境配置或临时文件。

画廊和复现页各有独立入口。Lab 应用使用相对资源路径，通过同一 `index.html` 加查询参数切换路由（`?mode=…`、`?view=history`、
`?mode=backup`、`?mode=single&configure=1` 等）；在 `/gaborsight-lab/` 子路径下，`index.html`、
JS/CSS、刷新、浏览器前进/后退、直接打开深链接、JSON/CSV 下载和本地备份导入均按
`tests/public_demo.py` 验证。

## 版本来源与边界

- 站点以 `moon.mod` 和 `cmd/web/science_stamp.mbt` 生成 `version.json` 和 `build-info.js`。核对部署时对照页脚、`commit` 和 Science 注册表 ZIP 摘要。构建前运行 `scripts/science-stamp.mbtx check-registry` 核对实际安装的依赖。
- 组装时将提交和其余七项复现资产的摘要写进 `repro/index.html`，再把这份入口的摘要加入 `version.json`。复现页启动时强制重验证清单与入口，核对当前页面的提交、八项摘要和 Science 来源。版本缺失或错配时会禁用下载，请点「刷新重试」。站点刚更新时，可稍后再试。公开站点使用完整 Git SHA，本机回环预览可使用本地标签。
- 复现页的样式、页面脚本、引擎、三个浏览器后端及 Native 参考都用 `?v=<提交>` 区分各次部署的浏览器缓存。启动时还会重验证 `native.json`，在解析前用 Web Crypto 对响应字节计算 SHA-256。校验失败时页面提示刷新并禁用下载。参考文件通过校验后，后端算出的差异会照常显示并写入下载文件。
- 历史源码包固定在各自发布提交。主线在 `12fa035` 后加入站点构建、首页和画廊，详见[发布记录](release.md#060-发布记录)与[变更记录](changelog.md)。
- 页面明确说明这是实验性视觉心理物理应用，不构成医学诊断、视力检查或治疗建议，不声明
  训练有效性；建议使用桌面电脑、全屏和稳定显示环境，不适时立即停止。侧翼间距完整实验
  仍为探索性估计，短阶梯用于流程与教学。

## 数据与隐私说明

- `tests/public_demo.py` 在完整浏览器流程中监控所有请求：请求均为同源 `GET`，路径只在
  静态白名单和查询参数路由内，没有 `POST` 请求体或外部服务调用；训练记录、校准参数、
  配置快照、历史索引、备份导出和导入内容都不会主动上传。
- 记录只保存在当前浏览器本地；页面提供「备份与恢复」导出/只读导入。[备份说明](backup-and-restore.md)
- 不把托管方日志描述为不存在：GitHub Pages 作为静态托管方可能保留服务器访问日志，本应用
  无法控制；同一 `github.io` 账号下的不同项目共享源（origin），`localStorage` 不能作为
  敏感数据的安全隔离边界。应用保持 `gabor-sight:` 命名空间，不收集真实身份信息，页面提示
  不要保存敏感个人数据。
- 未新增统计分析、第三方追踪或上传服务。

## 本地构建与复验

### 构建跨平台复现页

[Gabor 跨平台复现](https://pu-007.github.io/gaborsight-lab/repro/)随 `main` 站点提供。复跑下载样本时，按 JSON 顶层的 `labCommit` 从 Git 检出 Lab 的完整提交。复跑当前站点时，取 [version.json](https://pu-007.github.io/gaborsight-lab/version.json) 的 `commit`。已发布的 Mooncakes Lab 0.6.1 源码包只支持原有 Lab 流程。Lab 和独立引擎都使用 Mooncakes Science 0.6.1，构建时核对注册表来源、ZIP 摘要与解包内容。

在 Linux 或 WSL 的干净检出根目录运行。使用 `moon 0.1.20261218`、`moonc v1.0.0-rc3`、C 编译器、Node.js、GNU coreutils（含 `sha256sum`）、`unzip`、`diff`，以及装有 Playwright 1.66.0 和配套 Linux Chromium Headless Shell 的 Python 3.10+ 环境。浏览器测试使用隔离的无头进程和回环 HTTP。

只重建 Native 参考和三个后端时，在对应提交的仓库根目录逐行执行下载文件的 `command`。它会设置 `MOON_WORK=off`，先联网运行 `moon update` 更新空缓存的索引，再调用 `moonx repro/engine/build.mbtx`。完整构建还会按[注册表构建步骤](testing.md#注册表构建与五模式验收)联网核验来源戳，并将 `_build/repro-ui/app.js` 组装为站点的 `repro/app.js`。

```sh
export MOON_WORK=off
export TMPDIR=$(mktemp -d /var/tmp/gs-repro.XXXXXXXX)
moon update
moon check --deny-warn
moonx scripts/science-stamp.mbtx check-registry "$PWD" "$TMPDIR/science-stamp.json"
moon build
moonx repro/engine/build.mbtx
moon -C repro/engine test --target all --deny-warn --frozen
moonx repro/engine/browser.mbtx
moonx repro/ui/build.mbtx
moon -C repro/ui test --target js --deny-warn --frozen
moonx scripts/build-site.mbtx --with-repro --output _site
moonx scripts/build-site.mbtx --with-repro --verify _site
python -B tests/build_site_allowlist.py --site _site --with-repro
moonx tests/repro-site.mbtx _site _build/repro-visual
python -B tests/gallery_site.py --site _site --prefix /gaborsight-lab/
python -B tests/public_demo.py --site _site --prefix /gaborsight-lab/ --with-repro \
  --expect-commit "$(git rev-parse HEAD)"
python -m http.server 4178 --bind 127.0.0.1 --directory _site
```

打开 <http://127.0.0.1:4178/repro/>。上面的浏览器测试另用项目子路径 `/gaborsight-lab/repro/` 检查跳转、资源和 `application/wasm`。普通预览和下方默认构建可独立使用，只有完整站点在首页「项目探索」和画廊首屏显示复现链接。

Native 在构建时把 12 组 96×96 灰度图写入 `_build/repro/native.json`。浏览器在本机运行 JS、Wasm 和 Wasm GC。选择「下载 JSON」，按 `input.id` 对照同一参考样本。每个成功后端的 `results` 像素与 `reference.pixels` 按行一一相减，统计非零项、最大绝对值和全部 9,216 个差值的均方根。仅画面中的差异图放大 32 倍。后端不支持或计算失败时，下载保留状态与原因。

`tests/repro-site.mbtx` 在 `_build/repro-visual/` 保存截图和合成下载，核对站点提交，独立复算三个指标，并测试参数错配、非零误差、入口模块 404、快速切换、重算期间禁用下载和故障重试。复现页不启动训练。像素比较不测量屏幕亮度或发光时序。

### 默认 Lab 与画廊构建

在 Linux/WSL（已安装 MoonBit RC3、Node.js、Playwright `1.66.0` 与 Linux Chromium）的
Lab 仓库根执行：

```sh
export MOON_WORK=off
moon update
moon check --deny-warn
moon build
moonx scripts/build-site.mbtx --output _site
moonx scripts/build-site.mbtx --verify _site
python -B tests/build_site_allowlist.py --site _site
python -B tests/gallery_site.py --site _site --prefix /gaborsight-lab/ \
  --screenshots /tmp/gs-gallery-shots
python -B tests/public_demo.py --site _site --prefix /gaborsight-lab/ \
  --screenshots /tmp/gs-public-shots
python -B tests/home_browser.py --output /tmp/gs-home-shots
python -B tests/ui_controls.py "$PWD" /tmp/gs-ui-controls
```

`tests/gallery_site.py` 在 `/gaborsight-lab/gallery/` 子路径验证 17 个带 SHA-256 清单的固定提交资产、深浅色/窄屏/200% 视口、灯箱焦点与返回 Lab；`tests/home_browser.py` 验证首页七种视口/深色、预览切换/交换、键盘焦点与导航；`tests/ui_controls.py` 验证设计 token、按钮/表单/焦点、对比度与测量区域隔离。

完整 `tests/public_demo.py` 覆盖：首页首次使用说明与版本页脚；五种模式及方向识别入口；
单图快速体验（含校准输入校验、练习、7 次作答、结果与对比敏感度显示、退出全屏焦点、
真实 JSON/CSV 下载与独立复算）；三图无侧翼对照完整实验；刷新恢复与历史中心；本地备份
导出与全新浏览器上下文只读导入；配置页预设、自定义编辑、非法输入错误提示与保存；
查询参数深链接、刷新和前进/后退；同源两个标签页的保存冲突提示与重新加载；独立浏览器
上下文存储隔离；1920×1080 DPR 2、390×844 与 200% 缩放等效视口；全部请求与方法审计。
历史入口点击记录分阶段诊断（加载、应用就绪、点击与渲染耗时），写入 `--screenshots` 目录的
`history-navigation.jsonl`，并在超时时随错误一并输出；内容断言保持 5 秒预算，不靠提高固定等待掩盖慢资源。
截图只用于视觉核对，可保存到临时目录；合成数据不含真实用户记录。

`docs/quality-matrix.md` 记录现有质量组入口；CI 的 `pages.yml` 在部署前运行同一本地
子路径完整检查，并在部署后运行公网 smoke。

## 部署后核验

等待 Pages 部署完成，在对应部署提交的 Git 检出根目录执行。命令以当前检出的完整 SHA 为预期值，核对公网版本、复现入口、八项文件摘要和 Wasm 响应类型。

```sh
python -B tests/public_demo.py https://pu-007.github.io/gaborsight-lab/ \
  --smoke --with-repro --expect-commit "$(git rev-parse HEAD)"
```
