# GaborSight Lab

GaborSight Lab 是面向成人弱视视觉感知训练的实验性 Web 应用，使用 MoonBit 和 [Rabbita](https://mooncakes.io/docs/moonbit-community/rabbita) 开发。

[GaborSight Workspace](https://github.com/pu-007/gaborsight-workspace) 记录跨仓架构、验证办法与进度。
[GaborSight Science](https://github.com/pu-007/gaborsight-science) 提供视觉刺激、显示几何、阶梯规则与可复现的两时段计划。

[文档目录](docs/README.md) · [五种模式与训练数据](docs/training.md#计划中的五种训练模式) · [应用状态](docs/application.md) · [复现视觉检查](docs/testing.md)

**默认入口提供协议预览和全屏校准。** 两个时段并排显示，条纹圆点标出刺激位置。默认页面不计时、不采集作答。

点击右上角的「全屏校准」，把宽 85.60 mm 的标准卡横放在屏幕前。拖动滑块或按左右方向键，让轮廓的左右外缘对齐卡片两边。按 `Tab` 输入眼睛到屏幕的距离（毫米），再按 `Tab`、`Enter`。在绿色的「输入已确认」提示里核对卡宽和视距。[查看宽屏校准图解](docs/training.md#全屏校准图解)

换屏、调整缩放或移动座位后，请重新校准。点击「退出全屏」或按 `Esc` 会清空校准输入并回到原来的预览。默认预览的输入只保留在本次全屏会话内。

## 哪一段出现了中心目标？

初始目标在时段 01。下图是选择「侧向掩蔽」后，用 `Tab` 聚焦「交换时段顺序」并按 `Enter` 的结果。橙框标出键盘焦点。

[![侧向掩蔽预览中，时段 01 仅有侧翼，时段 02 的两个侧翼之间多了中心目标。交换按钮带有橙色焦点框。](docs/images/preview/swapped-controls.webp)](docs/images/preview/swapped.webp)

交换后，中心目标出现在时段 02，四个侧翼仍在原位。[查看操作前后对照](docs/training.md#预览操作对照) · [查看完整截图](docs/images/preview/swapped.webp)

## 本地运行

使用 [MoonBit](https://www.moonbitlang.com/download)（已验证 `moon 0.1.20261207`、`moonc v1.0.0-rc2`）、Node.js 和 Python 3。

~~~sh
git clone https://github.com/pu-007/gaborsight-lab.git
cd gaborsight-lab
moon update
moon check --deny-warn
moon test --deny-warn
moon build
python3 -m http.server 4178 --bind 127.0.0.1
~~~

打开 <http://127.0.0.1:4178/>。修改 `.mbt` 后重新运行 `moon build` 并刷新。这个地址加载默认预览的 debug 构建，仅供本地开发。

浏览器回归在 WSL Linux 或 Linux CI 中进行。使用 Python 虚拟环境安装 `playwright==1.66.0` 和 Chromium，运行 `python tests/preview.py`。也可用 `CHROMIUM_PATH` 指定 Linux Chromium 二进制文件。测试使用无头浏览器和隔离的临时配置。[复跑与视觉检查](docs/testing.md)

Lab 也有 [Mooncakes 0.1.0 源码包](https://mooncakes.io/docs/pu-007/gaborsight-lab@0.1.0)。[安装与构建记录](docs/release.md#首发与安装范围)说明如何验证固定版本并单独构建 Web 入口。

## 隔离单图演示

从两个公开 Git 仓的固定提交在新目录构建演示。用键盘完成校准、练习和正式演示题，查看反馈、按空间频率显示的结果和本地历史。可关闭浏览器后恢复同一题，下载 JSON 和 CSV，再从逐次记录复算。练习只保留在当前页面，正式记录另存。[重建与复跑命令](docs/testing.md#重建隔离单图演示) · [键盘操作](docs/training.md#隔离单图键盘操作)

演示调用固定的 Science 源码接口。合成结果中，2 cpd 有效 4 次、无效 1 次，四题用尽。4 cpd 有效 0 次、无效 1 次，由用户结束。固定版本缺少公开阈值估计与科学停止接口，两档都保留阈值缺失原因。[下载复算与证据范围](docs/testing.md#复跑与下载复算)

## 从预览到长期训练

| 阶段 | 用户能做什么 | 范围 |
|---|---|---|
| 默认预览 | 切换位置示意图、交换两个时段、确认全屏校准输入 | 确认仅在本次全屏内有效 |
| 源码隔离演示 | 单图校准、练习、两时段作答、恢复和导出 | 合成数据，按会话保存，待接入 Science 发布包 |
| 长期训练 | 单图、三图、清晰图像、移图、拥挤五种模式，练习、训练、历史和成长报告 | 其余模式的呈现与记录、跨会话档案和科学测量待实现 |

[实现边界](docs/application.md) · [MIT](LICENSE)。本项目供研究、教学和训练辅助，不提供诊断或疗效保证。设计参考同一作者的 [TypeScript 和 Vue 旧作](https://github.com/pu-007/gaborsight-archive)，其原创代码采用 MIT 许可。Rabbita 采用 Apache-2.0，分发构建包时应随附相应许可与适用的版权声明。
