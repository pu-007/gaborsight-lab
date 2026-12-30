# 贡献与开发入口

[首页](../README.md) · [文档目录](README.md) · [测试与视觉验收](testing.md) ·
[发布手册](release.md) · [第三方来源与许可](third-party.md)

Lab 是 MoonBit + Rabbita 的浏览器应用。修改训练流程、校准、配置、历史、备份或
可访问性时，请同时考虑旧的本地记录和迁移路径；不要在前端重算 Science 的公式、
阶梯或拟合。发现问题请先提供最小合成复现（提交、工具链、路由、预期与实际），
不要附带真实训练记录、个人数据或凭据。仓库以维护者快进推送 `main` 的方式维护，
外部建议先开 issue 与维护者确认范围，不要未经沟通提交大范围改动。

## 本地验证

需要 MoonBit `0.1.20261218` / `moonc v1.0.0-rc3`、Node.js 和 Python 3。浏览器
回归需要 Linux/WSL 下的无头 Chromium 与 Playwright `1.66.0`（见
[README 的本地运行](../README.md#本地运行)）。

```sh
moon update
moon tree
moon fmt --check
moon check --deny-warn
moon build
moon test --deny-warn
python tests/preview.py
```

浏览器与质量组从仓库根运行（使用隔离的临时配置和合成数据）：

```sh
export CHROMIUM_PATH=/absolute/path/to/linux/chrome-headless-shell
python -B tests/quality_all.py "$PWD" "$PWD/_build/quality-all" \
  --stamp /path/to/science-stamp.json --groups all
```

来源戳由 `MOON_WORK=off moonx scripts/science-stamp.mbtx check-registry "$PWD" stamp.json`
生成。跨标签、故障恢复、历史、备份和质量矩阵的覆盖范围见
[quality-matrix.md](quality-matrix.md)；新反例优先加到对应脚本，而不是只改说明。

改到首页、版本页脚或公开静态站点时，另运行站点构建与子路径回归：

```sh
moon test scripts/build-site.mbtx --target wasm --deny-warn
moonx scripts/build-site.mbtx --output _site --commit "$(git rev-parse HEAD)"
python -B tests/public_demo.py --site _site --prefix /gaborsight-lab/
```

在线 Demo 的构建、部署、权限、回滚与隐私边界见[pages.md](pages.md)。

## 数据与文档规则

- 保留旧版本只读入口、原检查点字节和无效尝试原因；修改存储前记录旧格式、迁移
  和回滚方案。失败时保留可复现的合成输入。
- 训练界面只用合成校准与合成作答截图；查看截图时核对两种宽度、焦点、控制台和
  实际读图结论。文档中的命令、阈值和限制必须与当前提交一致。
- 中英文或专题文档需要从[文档目录](README.md)可达；运行文档链接检查并检查
  `moon package --list` 的实际内容。
- 外部依赖和素材保留来源、版本与许可，遵守[第三方来源与许可](third-party.md)。
  不编造第三方采用、临床有效性或屏幕实测结果。

## 版本与发布

助手 `scripts/release.mbtx check` 只做本地格式、JS 检查、构建、测试、浏览器预览
和候选 ZIP 校验；`dry-run`、`publish` 会上传或发布，必须由维护者明确授权。版本
变更记录在[changelog.md](changelog.md)，数据兼容说明与发布步骤在
[release.md](release.md)。
