# GaborSight Lab 维护约定

读 README 和 docs/application.md。仓库可单独构建。用 MoonBit + Rabbita 编写页面、消息和应用状态。JS、GLSL 和浏览器绑定限制在必要的平台能力，说明接口和回退路径。

- 预览保持无计时、无采集。正式任务未完成校准不得启动。不要把 CSS 示意图当作实验刺激，也不要把帧回调当作屏幕发光测量。
- 科学算法只通过 Mooncakes 发布依赖接入，不复制或在前端重算。发现接口缺口时提交最小复现，记录库版本、环境和影响。
- 保留无效尝试与有效性原因，区分中断、重试和新试次。禁止上传个人数据。素材和测试记录要有来源或生成方法。
- 使用 `moon fmt --check`、`moon check --deny-warn`、`moon build`、`moon test --deny-warn` 和 `python tests/preview.py`。变更交互后检查键盘操作、窄屏、失焦与恢复。发布时只打包静态入口、样式、所需构建产物及第三方许可。
