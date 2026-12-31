# Lab 的 Mooncakes 发布

在 Linux 或 WSL 的 Lab 仓根运行。使用 MoonBit `0.1.20261218` / `moonc v1.0.0-rc3`、Node.js、Python 和 Playwright。需要 Git、`gh`、`tar`、`unzip` 及 GNU `sha256sum`。先按[本地运行](../README.md#本地运行)准备依赖和 Chromium。

| 命令 | 行为 |
|---|---|
| `moonx scripts/release.mbtx` 或 `moonx scripts/release.mbtx check` | 本地格式、JS 检查、构建、单测、离线发布回归及浏览器门禁。运行 `moon package`，检查实际 ZIP、必要文件与许可。 |
| `moonx scripts/release.mbtx verify VERSION` | 只读回查公开版本和归档校验值，在全新临时模块固定安装，再复制下载源码并单独构建。 |
| `moonx scripts/release.mbtx dry-run VERSION SHA` | 检查实包，核对发布条件，把候选发给 Mooncakes 预检。 |
| `moonx scripts/release.mbtx publish VERSION SHA --confirm-publish` | 维护者确认版本和完整提交后执行。先走同一预检，再正式提交并回查。 |

候选版本必须与 `moon.mod` 一致。脚本检查 `pu-007/gaborsight-lab`、干净工作树、40 字符的预期 SHA、实时 `origin/main`、该 SHA 的 Lab 工作流 `main` push 成功记录以及 `moon whoami` 显示的 `pu-007`。用该提交的 Git 归档准备候选源码。已发布的版本包括已弃用版本，均会阻断发布。`check` 只用已准备好的本地依赖。

预检只接受 HTTP 202。正式请求前重新读取主线和版本列表，正式响应必须是 HTTP 200，随后执行只读安装检查。子命令失败或响应不明时停止，先执行 `verify VERSION` 查看结果。成功读取版本列表且目标版本缺席，才报告版本缺失。连接、权限或响应错误会单独报错。脚本不重发请求，也不打印登录或远端命令的原始诊断。

用以下命令单独执行离线回归。测试只注入内存响应，不启动真实命令。

```sh
moon test scripts/release.mbtx --target wasm --deny-warn
```

## 首发与安装范围

2026-12-23 首发 [Lab `0.1.0`](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.1.0) 对应完整 Git SHA `3c6e4a7c5fba1712310aa4761df337398a4d0837`。[首发提交](https://github.com/pu-007/gaborsight-lab/commit/3c6e4a7c5fba1712310aa4761df337398a4d0837) · [首发 CI](https://github.com/pu-007/gaborsight-lab/actions/runs/51251711306)

`moonx scripts/release.mbtx verify 0.1.0` 用空缓存执行 `moon add pu-007/gaborsight-lab@0.1.0`，核对临时模块的版本固定项与下载归档 SHA-256 `2b563b44f5d19da242e32a7ec3fde4c87b947cccbfe1c83940e84f72b0736914`。从实际安装的源码另建目录，执行 `moon build --target js`，生成 `cmd/web/web.js`（1,297,008 字节）。

Lab 的 `cmd/web` 是 JS 可执行包。安装回查验证源码交付及独立构建。Lab 首发包 0.1.0 支持预览和校准。Lab 主线直接依赖 Mooncakes Science 0.6.1，并通过 `cmd/web/science_stamp.mbt` 与 `scripts/science-stamp.mbtx` 核对实际下载的来源，见[运行步骤](../README.md#本地运行)。

## 源码包与站点清单

[.moonignore](../.moonignore) 默认排除文件，按路径选取应用源码、入口和四份样式、许可、文档插图、画廊、脚本、独立复算和合成夹具。维护约定只收录 `AGENTS.md` 正文。Git 保存历史审计截图与报告，构建目录、临时数据和本地记录留在工作区。新增文件先核对来源与用途，再暂存并运行 `moonx scripts/release.mbtx check`。

脚本用 Git 索引按同一规则计算预期文件，检查实际 ZIP 的缺件、多件、重复路径和每个文件的内容。解包后运行 `python -B tests/gallery_site.py --static-only`，核对 17 项资产的固定来源、大小、摘要、页面引用及 FIG.04 复现链接与刻度。README 的 Lab 安装链接须匹配 `moon.mod` 版本。

[静态站点](pages.md#静态站点内容)由 `scripts/build-site.mbtx` 另行生成。默认构建和源码包构建包含 12 个基础文件和 21 个画廊文件，共 33 项。Pages 从主线 Git 检出另加 8 项复现资产，共 41 项。解包目录运行 `moon build` 后可用 `moonx scripts/build-site.mbtx --output _site --commit local` 和 `moonx scripts/build-site.mbtx --verify _site` 验证默认站点。固定图源重建和历史版本复验另需对应的 Git 对象。

## 0.6.1 依赖核验

Science 0.6.1 发布源为 [248ecf9](https://github.com/pu-007/gaborsight-science/commit/248ecf95255b91c4d6a0b6ed0cbfb8f075c48acf)。注册表于 2026-12-31T03:53:55.634741Z 发布，ZIP 共 364 项、1,012,115 字节，SHA-256 为 `d6a63f908ab72ed85bbd9bf7fa32321c81e66c66c8a26d11174b011db6d270ed`。用独立 `MOON_HOME`、`MOON_WORK=off` 运行 [来源戳与回归检查](testing.md#注册表构建与五模式验收)。Lab 的源码包须另行核验。

## 0.6.0 发布记录

[归档 README 第 64 行](https://github.com/pu-007/gaborsight-lab/blob/12fa03529962718606214f534bcd47a3a263fad4/README.md#L64)误指向 `0.5.0`。复现该版请取 [Lab 0.6.0](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.6.0)，校验下列注册表摘要后独立构建。

- 2026-12-30 发布 `pu-007/gaborsight-lab@0.6.0`，发布源提交
  `12fa03529962718606214f534bcd47a3a263fad4`（同提交 CI
  [52678934533](https://github.com/pu-007/gaborsight-lab/actions/runs/52678934533) 与 quality
  [52678934499](https://github.com/pu-007/gaborsight-lab/actions/runs/52678934499) 成功；
  `moonx scripts/release.mbtx check` 通过后先 `dry-run`（HTTP 202），再 `publish ... --confirm-publish`
  （预检 202、正式 200、回查一致）。注册表 `created_at` 为
  `2026-12-30T05:08:54.771532+00:00`，`latest_version=0.6.0`，MIT、未弃用；依赖
  `moonbit-community/rabbita@0.18.0` 与 `pu-007/gaborsight-science@0.6.0`。
- 注册表 ZIP：206 个文件、压缩 4,371,898 字节、SHA-256
  `4dcd82a0fc56d485e179f6ef66ff1c866a8366172495c83e24473d2d5dc97ef5`；本地 Windows
  工作树候选 ZIP（4,368,601 字节、SHA-256 `76d2a757…`）与发布包仅在 `AGENT.md`：前者
  是 9 字节符号链接占位文件，Linux `git archive` 取到其指向 `AGENTS.md` 的 5,692 字节内容；
  其余 205 个文件逐字节一致。
- 独立只读 `moonx scripts/release.mbtx verify 0.6.0` 在全新 Moon home（`MOON_WORK=off`、无登录）
  通过：确认归档摘要并在新模块固定安装，下载源码单独构建 `web.js`（3,411,260 字节）。
  另从注册表下载源码重新构建，`science-stamp.mbtx check-registry`、`tests/preview.py`、
  两档 `tests/single-demo.mbtx` 与 `recompute_single_session.py --mutations` 全部通过
  （阈值 0.282843、对比敏感度 3.535534、CSV 末尾四列复算与 39 session / 192 calibration
  篡改拒绝）。
- 发布后主线追加了 GitHub Pages 在线 Demo 与首页说明（`ede27eb`），不属于 Mooncakes
  `0.6.0` 源码包；在线站点版本以 [`pages.md`](pages.md) 和站点 `version.json` 为准。
