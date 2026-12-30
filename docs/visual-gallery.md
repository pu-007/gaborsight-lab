# Visual Gallery 视觉科学画廊

[文档目录](README.md) · [在线 Demo 与 GitHub Pages](pages.md) · [首页](../README.md) · [训练模式](training.md) · [历史中心](history.md)

在线地址：<https://pu-007.github.io/gaborsight-lab/gallery/>

`gallery/` 是一个独立的静态展示页面，位于 GitHub Pages 项目子路径 `/gaborsight-lab/gallery/` 下。它既是三仓统一品牌的展示页，也向不阅读源码的访问者解释 Gabor 刺激、Lab 视觉心理物理实验形态与已有科学图版。

P6 初版在独立 Lab 分支 `p6-lab-gallery` 上完成，基线为 `48de18a3a90efa7e776783b99bcbd5843ff641f4`；P6.1 修订在独立 Lab 分支 `p61-lab-gallery-c` 上完成，基线为 `dc51642a6f02f0f83c5c0793de14243a4c234667`。两轮均未修改 `index.html` 根入口、`cmd/web/main.mbt`、`lab.css`、`home.css`、`ui-tokens.css`、`scripts/build-site.mbtx`、Pages workflow、发布脚本、Workspace 品牌工作树或原始品牌素材。

P6.2 修订在独立 Lab 分支 `p62-gallery` 上从本地 `73aa49b2cb973a1695546d815756cfe5d8279db2` 开树，写入范围仅为 `gallery/`、本说明与 `tests/gallery_site.py`；未改动 Science、构建器或 CI。FIG.04 采用 Science 修订提交 `17e22c55bc4c6c2b14a7e6e4c665f49654579ce3`（P6.2 本地候选，未推送）的校正图版。

## 页面内容

| 章节 | 内容 | 素材与交互 |
| --- | --- | --- |
| Hero | 中文主标题、定位与章节导航；主按钮「看 Gabor 如何生成」直达 `#gabor` | Hero 使用内联 SVG，下方图片由浏览器按需预取；无重复中英文大标题，科学章节先于三仓品牌封面 |
| 01 Anatomy of a Gabor | 正弦载波、方向、空间频率、对比度、高斯包络、相位 | 三张真实 `@stimulus.Gabor` 输出的 481×481 图版；原生单选组（键盘方向键/点击）切换 0°·2 cpd、90°·4 cpd、30°·2.5 cpd，叠加约 2.5σ 包络示意；θ 是从 +x 逆时针计的空间频率向量方向、条纹与它垂直，30° 包络绕原中心旋转 −30° 并明确“展示图，不是已校准刺激” |
| 02 Visual Experiments | 单图、三图侧向掩蔽、清晰对比、位移、拥挤与方向辨别 | Lab 合成校准渲染帧的定坐标裁切、Lab 协议预览裁切与 Science `contrast_pair` 现有示例；移图写清单时段、二选一与两种参考轴，清晰对比写明两段各显示一枚 Gabor、先后呈现；每项链接回 Lab 原有训练路由 |
| 03 Visual Identity | 保留 Science / Lab / Workspace 三仓 2:1 完整封面、定位、设计概念、GitHub 与原图下载 | 1280×640 原始 PNG，不裁切；品牌封面并列放在实验之后，按钮打开灯箱 |
| 04 From Data to Insight | 6 张已有科学图版：Weibull 曲线、合成 CSF、阶梯轨迹、模拟观察者稳健性、Lab 历史趋势、渲染性能缩放 | 4 张 Science 0.6.0 原始 SVG + 1 张 Science P6.2 修订 SVG（FIG.04）+ 1 张 Lab 历史截图裁切；逐图给出参数、单位、数据边界、原始文档与复现入口；FIG.04 用 79%→95.5%→99.5% 与 RMSE 0.0667→0.0623→0.0420，横轴刻度与数据点统一按 1–60 映射，右图汇总“进入该有效试次的会话，含本次结束者”并注明短线性第 10/11 次 n=108/76；FIG.05 旁注补三图固定间距/6 cpd/同组两次合成会话，FIG.06 说明横轴按测试条件等距、仅耗时纵轴对数 |
| 05 Explore More | 返回 Lab、Science、Workspace 故事、Mooncakes、GitHub、品牌与来源说明 | 相对路径返回 `../`，外链仅 https，无外部 CDN/字体/追踪 |
| Lightbox / 页脚 | 大图查看、原文件/下载链接、数据边界与固定提交说明 | 原生 `<dialog>`，`showModal`；工具栏独立于画布，提供适宽/原尺寸、顶对齐、上一张/下一张、关闭按钮与说明链接；图像横向溢出且画布持焦时 ←/→ 保留原生横滚并显示“换图请用工具栏”提示，工具栏及其他焦点位置仍可换图；切图、重开与顶对齐同时重置图像和图注滚动，焦点从图注链接移至新图标题；窄屏适宽时弹窗随内容收紧，减少无效黑边 |

### 设计与交互约束

- **品牌延续**：暖纸 `#F3F0E7`、深墨 `#101826`、深绿 `#155D52`、青色 `#2FB5B2`、琥珀 `#E7A33C`、奶白 `#F5F1E6`；深浅色模式通过 `prefers-color-scheme` 自动切换，浅色为暖纸/深墨章节交替，深色为深底/更深观测场。
- **按需加载**：Hero 使用内联 SVG（品牌孔径），首屏不含位图；下方图片使用 `loading="lazy" decoding="async"` 与显式 `width`/`height`，浏览器可提前按需预取。`gallery/assets/` 共 17 个资产 + 清单，资产合计 638,833 字节（manifest 另计 15,945 字节，合计 654,778 字节）。
- **无外部依赖**：不加载 CDN、外部字体或统计脚本；CSS 使用系统字体栈；页面仅一个本地 `gallery.css` 和一个本地 `gallery.js`。
- **少量原生 JS 的理由**：Lab 的训练应用是 MoonBit + Rabbita，但画廊是独立的静态展览页，不需要训练状态机、存储或构建产物；用无依赖 JS 实现 `<dialog>` 灯箱、适宽/原尺寸切换、图像与图注滚动重置、横向溢出时保留原生方向键、焦点恢复/陷阱与动效开关，避免为静态页面加载或再维护第二套 Rabbita 应用。实验入口全部指向 Lab 原有路由，不复制任何训练实现。
- **可访问性**：语义化章节标题、跳转到主要内容链接、图片 ALT、显式表单分组（`fieldset`/`legend`/原生单选框）、键盘可达、`aria-pressed` 动效开关、清晰 `:focus-visible` 焦点样式、灯箱焦点陷阱与关闭后焦点恢复、独立工具栏按钮、移动端 ≥44 px 触控目标（内容按钮/导航）。
- **动效与刺激**：无自动播放动画、无闪烁刺激、无高频装饰；仅在用户偏好允许时保留轻量悬停过渡。`prefers-reduced-motion: reduce` 会默认关闭过渡/平滑滚动，并提供“减少动态”按钮在本地 `localStorage` 持久化，也可再次关闭。灯箱在打开时不会自动启动任何实验。
- **科学边界**：页面明确声明 Gabor 图版为网页展示图而非已校准刺激；实验截图与科学图版来自合成校准、合成观察者、合成教学数据或开发机基准，不代表人类临床测试结果，不构成医疗建议。

## 文件结构

```text
gallery/
  index.html              静态页面（相对路径，全部章节与灯箱、<dialog>）
  gallery.css             品牌 token、深浅色、响应式与减少动效样式
  gallery.js              仅灯箱与动效开关；无框架、无网络请求
  assets/
    manifest.json         17 个资产的固定提交、来源、裁剪框、尺寸、字节数与 SHA-256
    branding/             3 张 1280×640 品牌封面原图（来自 Workspace 最终品牌提交 fe5ce38）
    gabor/                3 张 481×481 真实 Science Gabor 图版
    experiments/          5 个实验形态图（Lab 合成校准裁切 + 协议预览 + Science contrast_pair）
    figures/              6 张科学图版（5 个 Science SVG + Lab 历史趋势裁切）
scripts/gallery-assets.py 从固定 Git 提交提取/派生全部资产并写 manifest；支持 --check
tests/gallery_site.py     WSL Linux 无头 Chromium 子路径验证（含截图与 JSON 报告）
docs/visual-gallery.md    本说明与品牌更新/Pages 接线步骤
```

`gallery/index.html` 内所有资源均为相对路径（`assets/...`），返回 Lab 使用 `../`，章节锚点为 `#identity` 等；不存在根绝对路径、`_build/` 或本机路径引用。

## 素材来源、授权、固定提交与摘要

完整逐文件摘要（每个资产的 SHA-256、源文件 SHA-256、裁剪框、格式、尺寸、字节数、角色与说明）以仓库内 [`gallery/assets/manifest.json`](../gallery/assets/manifest.json) 为准，并由 `scripts/gallery-assets.py --check --science-repo ../gaborsight-science --science-commit 17e22c55bc4c6c2b14a7e6e4c665f49654579ce3` 与 `tests/gallery_site.py` 双重校验。固定提交如下：

| 仓库 | 固定提交 | 许可 | 提供的素材 |
| --- | --- | --- | --- |
| `pu-007/gaborsight-workspace` | `fe5ce38ae3fc571dcd7c3940836025141f62fc70`（采用 wt-17 未提交返工后的最终品牌提交） | MIT；封面字体 Noto Sans/Serif/Mono 为 SIL OFL 1.1 | 3 张 2:1 品牌封面 PNG（1280×640）、3 张真实 Science 0.6.0 Gabor 图版 PNG（481×481） |
| `pu-007/gaborsight-science` | `17e22c55bc4c6c2b14a7e6e4c665f49654579ce3`（P6.2 本地候选，未推送；基于 0.6.0 发布源 `9687f4c82bc9e3dfa822293c0aaa899fa19de201`） | MIT | `contrast-pair.webp`（实验形态示例）、`weibull-curves.svg`、`csf-synthetic.svg`、`staircase-trajectory.svg`、`staircase-robustness.svg`（校正为 1–60 同映射，7,665 字节，SHA-256 `cee32f5931781e4c5874bd4ccfd6f236ad3c9a0a997f5c14af4306b5356404aa`）、`benchmark-scaling.svg`；除 FIG.04 外五项与 0.6.0 逐字节一致 |
| `pu-007/gaborsight-lab` | `48de18a3a90efa7e776783b99bcbd5843ff641f4`（本次基线） | MIT | 5 个合成数据截图的定坐标裁切（单图帧、三图预览卡片、移图帧、拥挤帧、历史趋势） |

说明：

- 品牌素材以**固定 Git 对象**读取，不读取 `wt-17` 或其他工作树的未提交改动。P6 集成已将 wt-17 的四项视觉返工（`compose_svgs.py`、`workspace.svg`、`gaborsight-workspace.png`、`comparison.webp`）复制到 Workspace 主线的最终品牌提交 `fe5ce38ae3fc571dcd7c3940836025141f62fc70`，并用该提交重建 `gallery/assets` 与 `manifest.json`；`wt-17` 工作树未被修改。
- 派生裁切只做像素裁剪与 WebP/PNG 编码（记录精确 `[left, top, right, bottom]` 框与质量），不做重采样、调色或内容修改。裁切框全部记录在 `manifest.json`。
- Lab 截图来自仓库内已有的隔离无头 Chromium 合成数据截图，不含个人信息；`contrast-pair.webp` 是 Science `examples/contrast_pair` 的实际输出，页面上已明确标注它不是 Lab 界面截图。
- Gabor 图版由 Science `@stimulus.Gabor` 在 481×481 网格（x、y ∈ [−1.6°, +1.6°]）采样：分别为 2 cpd / 0° / 相位 0° / σu 0.50° / σv 0.25°、4 cpd / 90° / 相位 0° / σu 0.34° / σv 0.22°、2.5 cpd / 30° / 相位 60° / σu 0.42° / σv 0.24°；背景线性光 0.5、载波名义对比度 0.40，经项目记录在案的青—板岩—琥珀色图映射与 4×4 Bayer 抖动显示。按 Science 约定，θ 是从 +x 逆时针计的空间频率向量方向，条纹与它垂直；0° 为竖纹、90° 为横纹，30° 图版中虚线包络绕原中心旋转 −30°，长轴朝右上且中心圆点不动。它们是展示图，不是已校准刺激。
- Science 图版当前固定到本地候选提交 `17e22c55bc4c6c2b14a7e6e4c665f49654579ce3`；该提交目前未推送，不得称为公开可达。0.6.0 已发布源 `9687f4c82bc9e3dfa822293c0aaa899fa19de201`、已发布包与标签均未改写；页面中的 GitHub 原始文档/复现链接仍指向 0.6.0 公开提交。FIG.04 修正只改了横轴刻度位置为与数据点同一 1–60 映射（1 在 x=560.0，10 在 x=618.0，60 在 x=940.0；短线性第 10/11 次 n=108/76），左侧柱值和数值口径未变。
- 科学图版的数据边界各见页面图注：Weibull 与阶梯稳健性为合成观察者，CSF 为合成教学数据，阶梯轨迹为合成示意而非库运行重放，Lab 历史趋势为合成会话截图，性能缩放为 Windows 11 开发机基准（非受控跨机对比）。
- 字体：品牌封面由 Noto 字体渲染并已嵌入 PNG；本画廊不分发字体文件，页面正文使用系统字体栈。

## 品牌资产更新方式

以后更新品牌提交时，在 Lab 仓库根（Linux/WSL 或带有 Python 3 + Pillow 的环境）执行：

```sh
# 用最终品牌提交重新提取 3 张封面与 3 张 Gabor 图版，并重建 manifest
# --workspace-repo 指向 Workspace 仓库（普通检出或主工作树），脚本只读 Git 对象
python3 -B scripts/gallery-assets.py \
  --workspace-repo ../gaborsight-workspace \
  --workspace-commit <新的40位SHA>

# 校验当前 gallery/assets 与固定提交完全一致（不会写入文件）
python3 -B scripts/gallery-assets.py --check \
  --science-repo ../gaborsight-science \
  --science-commit 17e22c55bc4c6c2b14a7e6e4c665f49654579ce3
```

当前 Science 图源提交为 P6.2 本地候选 `17e22c55bc4c6c2b14a7e6e4c665f49654579ce3`；校验或重建时需显式传入 `--science-commit`（脚本默认常量仍为 0.6.0 发布源 `9687f4c82bc9e3dfa822293c0aaa899fa19de201`；脚本本身不在 P6.2 画廊写入范围，默认常量应由后续脚本维护更新）。更新后同步修改页面与文档中展示的短提交标签（搜索 `gallery/index.html` 与 `docs/visual-gallery.md` 中的 `fe5ce38`、`9687f4c` 与 `17e22c5`），并重新运行验证脚本。脚本仍会重建并校验全部资产，确保 `manifest.json` 的摘要与文件一致，可用 `--science-repo`、`--lab-repo` 显式指定。

## GitHub Pages 打包接线（P6 集成已落实）

P6 主对话集成已经完成最小接线，下列内容保留为维护说明：

1. **`scripts/build-site.mbtx`**：已把 `ui-tokens.css` 与 `gallery/` 递归复制到 `{output}/gallery/`，`expected` 白名单改为 12 个基础文件加 21 个画廊文件（共 33 个），并对 `gallery/` 下文本/JSON 资产运行 `check_public_text`。
2. **`tests/public_demo.py`**：`ALLOWED_FILES` 已加入 `ui-tokens.css`、`gallery/index.html`、`gallery/gallery.css`、`gallery/gallery.js`、`gallery/assets/manifest.json` 及 17 个 `gallery/assets/**` 路径；`assert_site_files` 同时检查关键画廊文件可获取。
3. **`.github/workflows/pages.yml`**：`build` job 在 `Build public static site` 之后运行 `python -B tests/gallery_site.py --site _site --prefix /gaborsight-lab/ --screenshots "$RUNNER_TEMP/gallery-shots"`，并在 static inventory 检查 `_site/gallery/index.html` 与 `_site/gallery/assets/manifest.json`。
4. **导航入口**：首页 `cmd/web/home_catalog.mbt` 的 `home_gallery_ready` 已设为 `true`，顶部导航与项目探索中的「视觉画廊」链接到 `./gallery/`；在 `/gaborsight-lab/` 子路径下解析为 `/gaborsight-lab/gallery/`。
5. **本地联验**：
   ```sh
   moon build
   moonx scripts/build-site.mbtx --output _site --commit local
   CHROMIUM_PATH="$HOME/.cache/ms-playwright/chromium_headless_shell-1260/chrome-headless-shell-linux64/chrome-headless-shell" \
     python3 -B tests/gallery_site.py --site _site \
       --prefix /gaborsight-lab/ --screenshots /tmp/gs-gallery-shots
   ```
   也可不传 `--site`，脚本会在已有 `_site` 或 `moon build` 产物时自动在临时目录构建静态站点。

## 本地验证与验收

验证脚本 `tests/gallery_site.py` 在 Linux/WSL 使用隔离无头 Chromium（与 `tests/browser.py` 相同，只从测试进程移除显示/会话变量，不连接桌面浏览器），在临时副本上以 `/gaborsight-lab/` 前缀服务，覆盖：

- 静态素材校验：17 个 manifest 资产的字节数/SHA-256、引用完整性、无未列文件、无本机绝对路径、无外部脚本/样式/图片、全部图片有 ALT/尺寸/懒加载、`target="_blank"` 有 `noopener`；校验科学内容排在品牌封面之前、Hero 中文标题与「看 Gabor 如何生成」入口、θ 定义/−30° 包络、FIG.04/FIG.05/FIG.06 与移图/清晰对比措辞。
- 1440×900 DPR1（浅色/深色）、1920×1080 DPR2、390×844 DPR1（浅色/深色触摸）、200% 缩放等效视口 720×450 DPR2：无横向溢出、无裁切文字、触控目标 ≥40 px、全部可见图片加载成功且宽高比与声明一致。
- 控制台错误、页面异常、请求失败、HTTP ≥400、MIME（HTML/CSS/JS/SVG/WebP/PNG/JSON）均为零；所有请求为同源 GET 且限制在 Pages 子路径内，无外部网络请求。
- 灯箱：Enter 打开、工具栏及图注链接处 ←/→ 切换、Tab 焦点循环、Escape 关闭并恢复焦点、关闭按钮恢复焦点、打开 SVG 图版与原始/下载链接；逐一核对 17 项 manifest 来源、3 张 Gabor 图版与 14 个灯箱图注/ALT/data 属性同步；灯箱工具栏独立于画布，提供适宽/原尺寸/顶对齐；390×844 与 720×450 DPR2 原尺寸 FIG.04 会用不断按键的 ArrowRight 走到右端，断言图号与 src 不变、右缘可见、提示含“上一张/下一张”，再从工具栏换图并验图像与图注滚动归零；切图、Esc 重开、顶对齐均重置图像与图注，焦点落在可见标题/按钮，图注链接聚焦后仍在可视区内，Esc 还焦触发器；适宽小屏不保留大块空黑边。
- Gabor 单选组：方向键切换图版并懒加载隐藏图版，核对 0° 竖纹、90° 横纹、30° 长轴朝右上且中心不动；`prefers-reduced-motion` 与“减少动态”开关持久化。
- 链接：所有实验入口链接集合精确匹配、逐路由解析为 `/gaborsight-lab/?...`、HTTP 200 且返回 Lab 入口；实际浏览器点击返回 Lab、打开所有实验路由与历史中心（10 个去向），确认 `#app` 渲染且无控制台/请求错误。
- 截图：桌面浅色/深色、1920 DPR2、移动端浅色/深色、200% 缩放等效视口、各章节、Gabor 30°、灯箱适宽/原尺寸/底部滚动状态；报告写入截图目录的 `report.json`。

已在本机 WSL2 Linux（`6.18.58.1-microsoft-standard-WSL2`、Arch Linux）、Playwright 1.66.1、Chromium Headless Shell `161.0.8219.4`（Linux ELF）实际运行：

```sh
python3 -B scripts/gallery-assets.py --check \
  --science-repo ../gaborsight-science \
  --science-commit 17e22c55bc4c6c2b14a7e6e4c665f49654579ce3
# -> gallery assets ok: 17 assets, 638833 bytes
CHROMIUM_PATH="$HOME/.cache/ms-playwright/chromium_headless_shell-1260/chrome-headless-shell-linux64/chrome-headless-shell" \
  python3 -B tests/gallery_site.py --site _site \
    --prefix /gaborsight-lab/ --screenshots /tmp/gs-gallery-shots
# -> static tree: ok (17 manifest assets)
# -> staircase figure: ok (1/10/60 ticks aligned with points)
# -> 6 viewport configurations: ok (15 visible images, 19 same-origin requests each)
# -> hero direct entry: ok (390px -> #gabor before covers)
# -> lightbox toolbar/zoom/scroll: ok (3 viewports)
# -> interactions/links: ok；lab routes: ok (8 experiment routes + history + return)
# -> gallery verification: ok
```

- 截图位于测试运行目录，包含六个视口的 `-{full,hero,gabor,gabor-30deg,experiments,identity,figures}.png`、`mobile-hero-to-gabor.png`、`lightbox-open-1440x900-dpr1.png`、`lightbox-fig4-{desktop,mobile,zoom200}-{fit,actual,actual-top,actual-right,actual-bottom,switch,caption-switch,reopen,align,links}.png` 与 `report.json`。所有 1440/1920/390/720 视口的 `overflow=0`、裁切元素=0、触摸目标不足=0。
- P6 初版已实际查看截图并修正反向行网格列宽、移动端导航、44 px 按钮、第三张图版相位说明与 ALT。P6.1 再次实际查看桌面、390 窄屏与 720×450 的 Hero、Gabor 30°、实验、品牌与图版截图，核对科学章节先于封面、主标题仅中文、30° 虚线椭圆长轴朝右上且中心不动、卡片查看提示移出图像、灯箱工具栏独立及原尺寸滚动到四角与脚注链接。修订后重新运行上述全部验证通过。
- P6.2 在 WSL2 Linux（`6.18.58.1-microsoft-standard-WSL2`）、`moon 0.1.20261207` / `moonc v1.0.0-rc2+ca74ebe6d`、Python 3.14.10、Playwright 1.66.1、Chromium Headless Shell `161.0.8219.4` 上重跑 `moon fmt --check`、`moon check --deny-warn`、`moon build`、`moon test --deny-warn`（105/105）、`scripts/build-site.mbtx`（33 文件）、带显式 `--science-commit 17e22c55bc4c6c2b14a7e6e4c665f49654579ce3` 的资产校验、以及 `tests/gallery_site.py`（含 390/720×450 DPR2 原尺寸 FIG.04 键盘横滚、底部右下角、切图/重开/顶对齐重置、焦点与链接可见性、小屏适宽高度、FIG.04 刻度坐标断言）。另以私有审计脚本在三档各实跑 6 图灯箱与 10 个入口，共 30/30 HTTP 200、参数与页面文案匹配、可后退返回画廊；并实际查看 17 项素材（3 Gabor、5 实验、3 品牌、6 图版）及三档灯箱/入口截图。
- **未验证范围**：真实屏幕亮度、时序、视距或临床/人类被试测量（页面明确不做此类声明）；GitHub Pages 公网部署与验证结果以主对话最终交付记录为准。
