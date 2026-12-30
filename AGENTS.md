# GaborSight Lab 维护约定

读 README 和 docs/application.md。仓库可单独构建。用 MoonBit + Rabbita 编写页面、消息和应用状态。JS、GLSL 和浏览器绑定限制在必要的平台能力，说明接口和回退路径。

- 预览保持无计时、无采集。正式任务未完成校准不得启动。不要把 CSS 示意图当作实验刺激，也不要把帧回调当作屏幕发光测量。
- 科学算法只通过 Mooncakes 发布依赖接入，不复制或在前端重算。发现接口缺口时提交最小复现，记录库版本、环境和影响。
- 保留无效尝试与有效性原因，区分中断、重试和新试次。禁止上传个人数据。素材和测试记录要有来源或生成方法。
- 使用 `moon fmt --check`、`moon check --deny-warn`、`moon build`、`moon test --deny-warn` 和 `python tests/preview.py`。变更交互后检查键盘操作、窄屏、失焦与恢复。发布时只打包静态入口、样式、所需构建产物及第三方许可。

## 开发阶段的主线交付

每仓同时只由一位作者写入。从最新的 `origin/main` 建独立工作树，不沿用旧分支。先核对仓库根、远端、分支、工作树和基线 SHA，记录改动范围与最小失败样本。验证命令见上文，文档配图另按[复现步骤](docs/README.md#复现预览截图)检查，核对链接和 `moon package` 实包。

提交后再运行 `git fetch origin main`，核对 `git ls-remote origin refs/heads/main` 和 `git merge-base --is-ancestor origin/main HEAD`。若主线前进，先检查双方差异，安全接续后重测。只用 `git push origin HEAD:main` 普通快进推送，不建 PR，不等合并。遇到分歧或保护拒绝先停下报告，不强推、不绕过保护、不改权限、不合并 PR、不删分支或历史、不发布。

推后核对实际远端和本地完整 SHA，检查该 SHA 的 `main` 推送 CI。网络异常先查远端结果再退避重试。修复用追加提交并重测。将固定 SHA、证据、局限和恢复点交给 `gs-lead` 安排独立工程与视觉复核。

## Mooncakes 源码包

Mooncakes 源码包走[发布手册](docs/release.md)。在仓根用 `moonx scripts/release.mbtx check` 检查本地门禁和实际 ZIP，以 `verify VERSION` 回查已发布版并在临时目录下载安装和构建。`dry-run VERSION SHA` 会把候选包送到 Mooncakes 预检，`publish VERSION SHA --confirm-publish` 仅在维护者确认固定版本和提交后使用。预检 202 只代表受理，正式 200 后复查发布版。响应不明时停止并用 `verify` 查证。

## MoonBit 与 Rabbita 的开发路径

WSL 默认基线 `moon 0.1.20261207` / `moonc v1.0.0-rc2`；Windows 原生交付验证与公开复现使用 `moon 0.1.20261218` / `moonc v1.0.0-rc3`（两者并存时在证据中如实记录工具链）。先看 `moon.mod`、`cmd/web/moon.pkg`、`cmd/web/pkg.generated.mbti` 和 `moon tree`。Rabbita 升级前用 `moon view moonbit-community/rabbita --versions` 查版本，在本地用 `moon ide doc` 查当前 API。目标固定为 JS。

```sh
moon ide outline cmd/web --target js
moon ide doc '@rabbita.create_pure_state' --target js
moon ide find-references 'Preview::label' --target js --json
moon test cmd/web --filter '*swapping*' --deny-warn
moon check --explain --target js
moon info
```

- 同包文件共享声明，`///|` 分隔顶层。用 `enum Msg` 表达互斥事件，状态通过纯函数 `update` 变换。`create_pure_state` 要求模型实现 `Eq`。把副作用移到命令、订阅或适配层，避免把帧绘制放进普通视图重渲染。
- `moon ide hover --loc 文件:行:列` 和 `moon ide peek-def` 核对回调签名及目标限制。`moon ide rename` 先看预览再应用。错误优先用 `moon explain --diagnostic 编号` 查明，避免忽略警告。模块依赖写 `moon.mod`，包导入写 `moon.pkg`，启动包使用 `pkgtype(kind: "executable")`。
- 私有状态转移放在 `*_wbtest.mbt`，跨包契约在 `*_test.mbt` 从调用方验证。文档中的可执行示例用 `mbt check`。禁止手改 `.mbti`、`.mooncakes/`、`_build/`。新增自动化优先 `moonx` 运行 `.mbtx`，浏览器行为继续用 Playwright 独立验证。
- 跑过 MoonBit 单测仍要实际打开页面。输出报告区分状态测试、浏览器自动化和物理测量。参考 [Rabbita 源码](https://github.com/moonbit-community/rabbita) 和 [MoonBit 官方技能](https://github.com/moonbitlang/skills)。

## 长期训练与证据

[文档导航](docs/README.md) → [五模式和数据要求](docs/training.md) → [应用状态](docs/application.md) → [视觉回归](docs/testing.md)。Lab 是跨会话的实验性弱视训练应用。预览只是早期入口。每次设计检验对历史数据和恢复的影响。优先实现 E 视标的拥挤任务。不同协议的阈值和训练评分分开存储。

- 按[官方技能](https://github.com/moonbitlang/skills/tree/964304f806ba0892f2df26bfa41259e1e8116ce4/skills)选择 `moonbit-orientation`、`moonbit-agent-guide` 和 `moonbit-refactoring`，状态契约用 `moonbit-spec-test-development`，从历史测试还原行为用 `moonbit-extract-spec-test`。遇到可证明的数据不变量参考 `moonbit-proof`，纯浏览器事件仍需运行验证。`moonbit-c-binding` 仅适用于 C 绑定，不用于 DOM。
- 页面变更须打开真实截图。查看两种宽度、切换前后、焦点与控制台。以该提交的 CI 附件或本地运行目录为据，标注软件版本和未验证项。禁止用 DOM 断言代替目视结论，禁止提交真实用户截图。
- 修改存储前先记录旧格式、迁移和恢复方案。验证失败保留可复现的合成输入。跨仓问题给出库版本、最小调用和实际结果。清理旧数据、基线或分支须由维护者确认。
