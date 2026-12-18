# GaborSight Lab

GaborSight Lab 是用 MoonBit 和 [Rabbita](https://mooncakes.io/docs/moonbit-community/rabbita) 开发的视觉实验 Web 应用。它将用 [GaborSight Science](https://github.com/pu-007/gaborsight-science) 搭建一次从显示校准、刺激呈现到逐试次导出的实验。

**当前能体验的是协议预览。** 选择单目标检测或侧向掩蔽，再交换两个时段。掩蔽条件下两边都有侧翼，只有一个时段含中心目标。页面同时展示两张示意图，条纹圆点只是位置标记。尚未接入 Science、校准或计时，没有可用于研究的测量结果。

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

浏览器回归可在 Python 虚拟环境运行 `python -m pip install playwright==1.66.0`、`python -m playwright install chromium`、`python tests/preview.py`。已有 Chromium 可用 `CHROMIUM_PATH` 指定浏览器可执行文件。测试直接打开构建后的页面，覆盖两种屏幕宽度和时段交换。

[实现边界](docs/application.md) · [MIT](LICENSE)。本项目供研究、教学和训练辅助，不是医疗器械，不提供诊断或疗效保证。灵感来自同一作者的 [Vue 旧作](https://github.com/pu-007/gaborsight-archive)（原创代码 MIT）。未复用旧应用的第三方素材。Rabbita 采用 Apache-2.0，分发构建包时应随附相应许可与适用的版权声明。
