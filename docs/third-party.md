# 第三方来源与许可

[文档目录](README.md) · [首页](../README.md) · [发布手册](release.md)

- **Lab 原创代码与文档**：MIT，见仓库根 [LICENSE](../LICENSE)。
- **Rabbita `0.18.0`**：MoonBit Web 框架，Apache License 2.0；项目地址
  <https://github.com/moonbit-community/rabbita>，包页面
  <https://mooncakes.io/docs/moonbit-community/rabbita>。通过 Mooncakes 依赖
  解析并在构建时使用；Mooncakes 源码包分发应用源码、[画廊与固定来源素材](visual-gallery.md#素材来源授权固定提交与摘要)、文档和验证脚本。
  公开 GitHub Pages 静态站点分发编译后的 JS，因此站点输出附带
  `third-party/rabbita-LICENSE.txt`（Apache-2.0 全文，源文件 `docs/licenses/Apache-2.0.txt`）
  和 `THIRD-PARTY.md` 声明。
- **Science `0.6.0`**：同一作者的 MIT MoonBit 库，由 Mooncakes 注册表解析；
  `scripts/science-stamp.mbtx` 核对版本与 ZIP SHA-256。Lab 不复制 Science 公式
  或阶梯实现，只调用公开接口（包括 `photometry.contrast_sensitivity`）。公开静态
  站点输出附带 `third-party/science-LICENSE.txt`（MIT 文本副本）。
- **MoonBit 工具链与标准库**：由开发者从官方安装，不在仓库内重新分发。生成
  `.mbti` 时使用 `moon 0.1.20261218` / `moonc v1.0.0-rc3`。
- **原作与历史资产**：TypeScript + Vue 初版归作者所有，归档采用 MIT；Lab 不复制
  旧应用的第三方教程、视频、字幕、图片或未授权素材。
- **截图与测试数据**：`docs/images/` 下的界面截图来自 `tests/` 的隔离无头
  Chromium 合成流程（合成校准、合成作答、合成历史/备份数据），图中不含真实
  用户记录。生成脚本和固定参数在 [testing.md](testing.md) 与对应测试文件中。

新增依赖或图片前，请记录来源、固定版本、许可证、生成方法和可分发依据；不要
把本地路径、个人数据或未授权文件写入仓库或发布包。
