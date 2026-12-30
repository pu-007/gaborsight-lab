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
  核验注册表 Science `0.6.0` 来源戳（`scripts/science-stamp.mbtx check-registry`）；
  运行 `moon fmt --check`、发布脚本与站点脚本测试、`moon check --deny-warn`、
  `moon build`、JS 单元测试、`tests/preview.py`、`tests/quality_all.py --groups quick`
  （smoke + a11y）、`moonx scripts/build-site.mbtx --output _site --commit "$GITHUB_SHA"`，
  再在本地用 `/gaborsight-lab/` 前缀子路径运行完整 `tests/public_demo.py`；最后上传
  Pages artifact。构建失败不会上传或部署，也不会覆盖现有站点。
- **权限与部署（`deploy` job）**：`build` job 只有 `contents: read`；`deploy` job
  只持有 `pages: write` 与 `id-token: write`，使用 `actions/configure-pages` 与
  `actions/deploy-pages`。部署前再次查询 GitHub 上 `refs/heads/main`，只有仍等于本次
  `github.sha` 才部署；PR 不触发工作流，`workflow_dispatch` 也只在 `main` 上运行。
- **并发**：工作流使用 `github-pages` 并发组（`cancel-in-progress: false`），按排队
  顺序串行部署；旧提交在构建/部署前会因主线 SHA 检查或排队顺序被拒绝，不会覆盖新站点。
- **部署后验证（`verify-public` job）**：对实际 Pages 输出的 HTTPS 地址运行
  `tests/public_demo.py --smoke --expect-commit "$GITHUB_SHA"`，检查首页、版本与
  静态资源、五个模式入口、无控制台/资源错误以及只读 GET 请求。
- **回滚**：在 `main` 上 `git revert` 引起问题的提交并普通快进推送，工作流会重新构建
  并部署回退后的站点；不要强推或重跑旧提交的部署任务（主线 SHA 检查会拒绝）。
  也可以修正后对 `main` 执行 `workflow_dispatch` 重新部署当前主线。

首次 P5 部署提交为 `ede27ebe1f4402471bf6168a051d51da2b0534a9`（工作流
[Lab Pages 52686374327](https://github.com/pu-007/gaborsight-lab/actions/runs/52686374327)），
`version.json` 与页脚显示实际部署提交；每次部署以该文件为准。

## 静态站点内容

打包脚本：`scripts/build-site.mbtx`，默认输出 `_site/`（`.gitignore` 已忽略，不提交
编译后的 JS）。输出白名单固定为 12 个基础文件加 `gallery/` 下 21 个静态文件（共 33 个）：

| 文件 | 用途 |
|---|---|
| `index.html` | 页面入口；脚本改为相对路径 `build-info.js`、`web.js` |
| `web.js` | `moon build` 生成的 Lab JS 入口；剥离 `sourceMappingURL` 注释，不附带 source map |
| `ui-tokens.css`、`lab.css`、`history.css`、`home.css` | 页面样式（设计 token、全局界面、历史中心、首页与品牌导航） |
| `version.json`、`build-info.js` | Lab 版本、Science 注册表版本与 ZIP 摘要、部署提交、源码与文档入口 |
| `LICENSE`、`THIRD-PARTY.md` | MIT 许可与静态站点第三方声明 |
| `third-party/rabbita-LICENSE.txt`、`third-party/science-LICENSE.txt` | Rabbita Apache-2.0 与 Science MIT 许可副本 |
| `gallery/index.html`、`gallery/gallery.css`、`gallery/gallery.js`、`gallery/assets/**` | 视觉科学画廊页面、样式、脚本与带来源清单的 17 个固定提交资产（`gallery/assets/manifest.json`） |

脚本会清空并重建输出目录，校验文件列表只含上述文件，并扫描输出文本拒绝 `_build/`、
`sourceMappingURL=`、本机用户路径（`C:\Users\`、`/mnt/c/Users/`、`/var/tmp/`、`file:///`）
等引用。站点不上传 `.git`、`.github`、源码工作树、测试夹具、用户数据、`_build`、凭据、
环境配置或临时文件。

页面只使用相对资源路径，所有路由均为同一 `index.html` 加查询参数（`?mode=…`、`?view=history`、
`?mode=backup`、`?mode=single&configure=1` 等）；在 `/gaborsight-lab/` 子路径下，`index.html`、
JS/CSS、刷新、浏览器前进/后退、直接打开深链接、JSON/CSV 下载和本地备份导入均按
`tests/public_demo.py` 验证。

## 版本来源与边界

- 应用显示 Lab `0.6.0` 与 Science `0.6.0`（Mooncakes 注册表 ZIP SHA-256
  `3d93a390fec88943ae62afce25046cdbdcfb6a5d40a143d06a079dd14ca64ffc`）；构建时
  `scripts/science-stamp.mbtx check-registry` 失败即停止，不能以本地未发布源码替换注册表依赖。
- Mooncakes `pu-007/gaborsight-lab@0.6.0` 的发布源是
  `12fa03529962718606214f534bcd47a3a263fad4`（注册表 ZIP SHA-256
  `4dcd82a0fc56d485e179f6ef66ff1c866a8366172495c83e24473d2d5dc97ef5`）。在线 Demo 由发布后的
  `main` 构建，包含首页首次使用引导、版本页脚和静态站点打包脚本，因此**不与 Mooncakes
  0.6.0 源码包逐字节相同**；实际部署版本以 `version.json` 的 `commit` 与页脚显示的提交为准。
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

在 Linux/WSL（已安装 MoonBit RC3、Node.js、Playwright `1.66.0` 与 Linux Chromium）的
Lab 仓库根执行：

```sh
moon update
moon check --deny-warn
moon build
moonx scripts/build-site.mbtx --output _site --commit "$(git rev-parse HEAD)"
python -B tests/gallery_site.py --site _site --prefix /gaborsight-lab/ \
  --screenshots /tmp/gs-gallery-shots
python -B tests/public_demo.py --site _site --prefix /gaborsight-lab/ \
  --screenshots /tmp/gs-public-shots
python -B tests/home_browser.py --output /tmp/gs-home-shots
python -B tests/ui_controls.py "$PWD" /tmp/gs-ui-controls
python -B tests/public_demo.py https://pu-007.github.io/gaborsight-lab/ --smoke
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
