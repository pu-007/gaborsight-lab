# GaborSight Lab

GaborSight Lab 是面向成人弱视视觉感知训练的实验性 Web 应用，使用 MoonBit 和 [Rabbita](https://mooncakes.io/docs/moonbit-community/rabbita) 开发。预览可以帮助读者看懂两时段任务的布局。长期目标是让用户在多次训练中使用五种模式，中断后继续练习，并能查清每条记录对应的刺激与作答。

[文档目录](docs/README.md) · [五种模式与训练数据](docs/training.md#计划中的五种训练模式) · [应用状态](docs/application.md) · [复现视觉检查](docs/testing.md)

**当前可以预览协议，也可以在电脑上准备全屏校准输入。** 选择单目标检测或侧向掩蔽，再交换两个时段。掩蔽条件下两边都有侧翼，只有一个时段含中心目标。页面同时展示两张示意图，条纹圆点只是位置标记。尚未接入 Science，正式训练和计时均未开放。

在桌面浏览器中点击「全屏校准」，把一张宽 85.60 mm 的标准卡横放在屏幕前。拖动滑块或按左右方向键，让轮廓的两个外缘与卡片等宽。按 Tab 输入眼睛到屏幕的距离（毫米），再按 Tab、Enter 确认。换屏、改变缩放、移动座位后请重新校准。点击「退出全屏」返回原来的预览。输入仅在本次全屏期间使用，不保存、不上传。

## 哪一段出现了中心目标？

初始目标在时段 01。下图是选择「侧向掩蔽」后，用 `Tab` 聚焦「交换时段顺序」并按 `Enter` 的结果。橙框标出键盘焦点。

[![侧向掩蔽预览中，时段 01 仅有侧翼，时段 02 的两个侧翼之间多了中心目标。交换按钮带有橙色焦点框。](docs/images/preview/swapped-controls.webp)](docs/images/preview/swapped.webp)

交换后，中心目标出现在时段 02，四个侧翼仍在原位。[查看操作前后对照](docs/training.md#预览操作对照) · [查看完整截图](docs/images/preview/swapped.webp)

## 本地运行

使用 [MoonBit](https://www.moonbitlang.com/download)（已验证 `moon 0.1.20261207`、`moonc v1.0.0-rc2`）、Node.js 和 Python 3。

```sh
git clone https://github.com/pu-007/gaborsight-lab.git
cd gaborsight-lab
moon update
moon check --deny-warn
moon test --deny-warn
moon build
python3 -m http.server 4178 --bind 127.0.0.1
```

打开 <http://127.0.0.1:4178/>。修改 `.mbt` 后重新运行 `moon build` 并刷新。HTML 直接加载默认 debug 构建产物，仅供本地开发。不要将仓库根目录作为线上静态目录。

浏览器回归在 WSL 内的 Linux 或 Linux CI 中进行。在 Python 虚拟环境运行 `python -m pip install playwright==1.66.0`、`python -m playwright install chromium`、`python tests/preview.py`。可用 `CHROMIUM_PATH` 指定 Linux Chromium 二进制文件。测试只用无头浏览器和隔离的临时上下文，覆盖时段交换、全屏校准与失效恢复。另见[宽屏模拟和验证边界](docs/testing.md)。

[实现边界](docs/application.md) · [MIT](LICENSE)。本项目供研究、教学和训练辅助，不是医疗器械，不提供诊断或疗效保证。灵感来自同一作者的 [Vue 旧作](https://github.com/pu-007/gaborsight-archive)（原创代码 MIT）。未复用旧应用的第三方素材。Rabbita 采用 Apache-2.0，分发构建包时应随附相应许可与适用的版权声明。

## 从预览到长期训练

Lab 计划接入 [GaborSight Science](https://github.com/pu-007/gaborsight-science)，验证从首次校准、训练到中断后继续练习的完整流程。当前示意图不能用作实验刺激，预览也不产生测量结果。

| 阶段 | 用户能做什么 | 范围 |
|---|---|---|
| 当前 | 切换位置示意图、交换两个时段、准备全屏校准输入 | 不计时，不写训练记录 |
| 首个可用版本 | 校准后进行单图和侧翼检测，保存、恢复和导出实际作答 | 计划中，先验证从开始到下一次回来能否接上 |
| 完整应用 | 单图、三图、清晰图像、移图、拥挤五种模式，适应与正式训练、单模式练习、个人历史和成长报告 | 长期目标，以旧版功能范围为参照，独立核对科学方法 |

使用者应能从一次结果回查输入条件和无效原因，跨次比较时识别设备、协议和版本的变化。训练编排、休息提示、冷却和反馈属于应用策略。刺激、计量和试次状态将通过正式发布的科学库接入。产品用于训练辅助和研究，未经临床有效性验证。
