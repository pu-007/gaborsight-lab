# GaborSight Lab 维护约定

读 README 和 docs/application.md。仓库可单独构建。用 MoonBit + Rabbita 编写页面、消息和应用状态。JS、GLSL 和浏览器绑定限制在必要的平台能力，说明接口和回退路径。

- 预览保持无计时、无采集。正式任务未完成校准不得启动。不要把 CSS 示意图当作实验刺激，也不要把帧回调当作屏幕发光测量。
- 科学算法只通过 Mooncakes 发布依赖接入，不复制或在前端重算。发现接口缺口时提交最小复现，记录库版本、环境和影响。
- 保留无效尝试与有效性原因，区分中断、重试和新试次。禁止上传个人数据。素材和测试记录要有来源或生成方法。
- 使用 `moon fmt --check`、`moon check --deny-warn`、`moon build`、`moon test --deny-warn` 和 `python tests/preview.py`。变更交互后检查键盘操作、窄屏、失焦与恢复。发布时只打包静态入口、样式、所需构建产物及第三方许可。

## MoonBit 与 Rabbita 的开发路径

基线 `moon 0.1.20261207` / `moonc v1.0.0-rc2`。先看 `moon.mod`、`cmd/web/moon.pkg`、`cmd/web/pkg.generated.mbti` 和 `moon tree`。Rabbita 升级前用 `moon view moonbit-community/rabbita --versions` 查版本，在本地用 `moon ide doc` 查当前 API。目标固定为 JS。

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
