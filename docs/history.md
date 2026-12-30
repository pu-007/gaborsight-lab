# 历史中心：长期记录、阶梯曲线与可比性规则

[文档目录](README.md) · [训练与记录要求](training.md) · [应用状态](application.md) · [验证方法](testing.md)

历史中心是 Lab 的独立只读入口，地址为 `?view=history`（首页页眉有「历史中心」链接）。它汇总本浏览器中**当前检查点**、**长期归档快照**以及备份模块中**经过校验的导入只读记录**，提供按模式、协议、类型、状态和日期筛选，单次实验详情、逐题记录、阶梯变化 SVG 曲线、多次实验趋势图和条件并列对照。入口不导入、不删除、不修改训练配置；训练配置、JSON 导入与备份恢复由其他职责模块负责。隔离的未验证原件（`backup-opaque`）和损坏记录不会进入有效阈值、趋势或自动训练恢复。

## 现有数据是否足够长期保存

审查结论：**现有双槽检查点不足以作为长期多次会话数据库**，历史中心新增兼容归档契约，但不破坏旧检查点。

| 现状 | 限制 | 处理 |
| --- | --- | --- |
| 每种模式/协议按会话槽 `a`/`b` 保存一份 `localStorage` 检查点 | 同一槽开始新会话会覆盖；长期只能留下最后一份 | 新归档键保存不可变快照；旧槽键保持原样 |
| 检查点只含页面内 `performance.now()` 相对时间 | 没有绝对实验时间，无法按日期排序/筛选旧记录 | 旧记录显示「归档时间（未含绝对实验时间）」；新保存通过 hook 记录 `started_at_ms` / `ended_at_ms`；导入记录显示导入时间而不伪造实验时间 |
| 记录含 `required_calibration_epoch` | 它是当前页面启动门槛，不是历史试次校准事实 | 详情只读取每题的 `calibration` 与 `calibration_epoch` |
| 旧 0.1.0/0.2.0/固定源码/0.3.0/0.4.0/0.5.0 键与当前 0.6.0 键并存，并新增自定义配置 `:cfg:<fingerprint>` 键 | 需要按各自来源、协议与配置校验，不能只枚举固定旧键 | 历史中心枚举已知来源键，并扫描本地存储发现带 `:cfg:` 后缀的检查点键；从检查点内的 `config_snapshot` 重建配置身份，不读取当前草稿；用现有重放校验器校验，旧记录标为「旧版只读」 |
| 损坏或未知版本记录 | 不能静默丢弃或覆盖 | 明确列入「记录提示」，原值保持原状 |

## 持久化契约（schema_version 1）

归档由两个键组成，均为普通 JSON 文本，**不修改任何旧检查点键**：

- 索引：`gabor-sight:history:index:v1`
- 每条记录：`gabor-sight:history:record:v1:<id>`

索引文件：

```json
{
  "schema_version": 1,
  "entries": [
    {
      "id": "h1798557643967",
      "source_key": "gabor-sight:triplet_center_contrast_2ifc_full_v1:v1:a:registry:<0.6.0 ZIP SHA-256>",
      "mode": "triplet",
      "protocol": "triplet_center_contrast_2ifc_full_v1",
      "protocol_version": 1,
      "kind": "full",
      "slot": "a",
      "started_at_ms": 1797757200000,
      "ended_at_ms": 1797757500000,
      "archived_at_ms": 1797757500000,
      "updated_at_ms": 1797757500000,
      "status": "completed",
      "valid_count": 7,
      "invalid_count": 0,
      "has_threshold": true,
      "threshold_unit": "michelson_ratio"
    }
  ]
}
```

记录文件：

```json
{
  "schema_version": 1,
  "id": "h1798557643967",
  "source_key": "gabor-sight:triplet_center_contrast_2ifc_full_v1:v1:a:registry:<SHA>",
  "mode": "triplet",
  "protocol": "triplet_center_contrast_2ifc_full_v1",
  "protocol_version": 1,
  "build_version": "0.6.0",
  "build_kind": "registry",
  "build_sha256": "<0.6.0 ZIP SHA-256>",
  "slot": "a",
  "kind": "full",
  "started_at_ms": 1797757200000,
  "ended_at_ms": 1797757500000,
  "archived_at_ms": 1797757500000,
  "updated_at_ms": 1797757500000,
  "raw": "<原始 SavedTrial 检查点 JSON 字符串>"
}
```

约定：

1. `raw` 保存原始检查点 JSON 字符串，仍用现有 `decode_trial` / 重放校验；归档不重新编码或改写原记录。
2. 可选字段为 `null` 时**省略该键**（MoonBit `ToJson` 默认行为）；读取器接受这些字段缺席，不接受 `null`。当前必需键为 `schema_version`、`id`、`source_key`、`mode`、`protocol`、`slot`、`kind`、`archived_at_ms`、`updated_at_ms`、`raw`；可选键为 `protocol_version`、`build_revision`、`build_version`、`build_kind`、`build_sha256`、`started_at_ms`、`ended_at_ms`。
3. `mode` 取值：`single`、`triplet`、`clear`、`clear_full`、`moving`、`crowding`、`crowding_direction`。`kind` 取值 `demo` / `full`。`build_*` 记录 Science 来源（注册表 ZIP 摘要或旧 Git 提交）。
4. 时间单位为 Unix 毫秒（UTC）。旧检查点首次被读取时只写 `archived_at_ms`，不伪造 `started_at_ms` / `ended_at_ms`；实机训练页面在保存成功时由 hook 写入开始/结束时间。
5. 写入顺序为先记录、后索引；记录写入失败不会更新索引，孤立记录不影响读取。索引损坏时**不覆盖原索引**，历史中心提示索引损坏，并直接只读显示现有有效检查点。
6. 同一训练槽继续保存同一会话时更新原 `id` 与 `raw`，保留首次 `started_at_ms` 与 `archived_at_ms`；检测到会话结束状态被重置或尝试数减少时创建新 `id`。导入/备份任务需要为外部记录分配新的唯一 `id`，不得覆盖已有记录键。
7. 备份任务需要同时保存旧检查点键、`gabor-sight:history:index:v1` 与所有 `gabor-sight:history:record:v1:*`。索引是可从记录重建的派生表；恢复时若索引缺失可扫描记录重建，若索引损坏保持原样并报告。不要只复制索引而漏掉记录。
8. 不包含任何身份、联系方式或上传逻辑；所有数据只在当前浏览器配置内。
9. 自定义配置记录以 `:cfg:<fingerprint>` 后缀进入独立键；历史详情从记录内不可变 `config_snapshot` 与阶梯会话配置显示空间频率、单位、初始值、步长和停止规则，并把配置指纹纳入可比性键，不同配置不会被错误合并为同一趋势。
10. 归档索引写入采用 merge-before-write，并在检查点保存的同一把独占 Web Locks 串行锁内执行（页面卸载的同步路径除外，靠原文比较避免覆盖），因此不同槽位并发归档不会读到同一旧索引而丢失条目；不支持 Web Locks 时退化为同步比较/回读与 `storage` 事件提示。归档 id 含来源键哈希以降低同毫秒碰撞；旧检查点、归档记录、索引和导入命名空间均不被历史页修改。
11. 备份导入的有效记录以只读会话显示（`import:<record_id>`，标记「导入只读」与原存储键），重复导入不会产生重复会话；隔离原件和损坏导入只在问题区提示，不计入阈值、趋势或恢复。

对应实现：`cmd/web/history_store.mbt`（读写、来源枚举、同步与引导）、`cmd/web/history_analysis.mbt`（投影、图表与可比性）、`cmd/web/history_view.mbt`（页面）、`cmd/web/history_page.mbt`（状态更新与入口）。

公开接口（包 `cmd/web`）：

- `pub fn history_page() -> @rabbita.Val[@rabbita.Html]`：历史中心独立入口，供 `?view=history` 路由调用；
- `pub fn history_archive_live(key : String, raw : String, now_ms : Double) -> Bool`：训练保存成功后按已知 Lab 存储键归档当前检查点；未知键、校验失败或索引损坏时返回 `false` 且不写入。

包内历史模块（均为 `priv`，由测试与入口调用）：`history_bootstrap`、`history_session_from_trial`、`history_staircase_data`、`history_comparability_key`、`history_comparison_differences`、`history_trend_report`、`history_comparison_report`、`history_filter_sessions`、`history_update_filters`。

## 历史中心界面

![历史中心总览：记录提示、旧版只读提示、统计卡、筛选器和记录列表；右侧为选中记录详情。](images/history/history-overview-1440.webp)

总览页使用汇总卡而非把所有字段堆成长表：总记录、有效阈值、缺失阈值、已完成、主动停止、中断、完整/演示、旧版只读、当前筛选/问题和损坏提示。记录列表以卡片展示时间、模式、条件、有效/错误/无效、阈值或缺失原因；筛选包括训练模式、实验协议、记录类型（完整实验/演示协议/旧版只读）、状态（已完成/主动停止/已中断/进行中）、UTC 日期范围和最新/最早排序。空记录、筛选为空、损坏记录、损坏索引与旧记录都有独立提示。

![损坏索引提示：原索引保持未覆盖，页面仍只读显示有效检查点。](images/history/history-corrupt-index-1440.webp)

![空记录状态：没有历史记录时明确提示，不显示空表或假图表。](images/history/history-empty-1440.webp)

### 单次实验详情

选择一条记录后，详情区显示：

- 实验时间（UTC，旧记录明确标注归档时间）、协议与版本、记录类型、状态与停止原因；
- 空间频率、刺激条件、阶梯配置（起始值、上下界、步长、反转/有效试次停止条件、丢弃初始反转等）、Science 来源、来源键；
- 有效、错误、无效、未结算数量；实际反转次数、估计使用反转数、边界命中数；
- 阈值与单位，或缺失原因；`log10_sd`；不存在的值显示缺失原因而不是 0；
- 适用协议（单图检测、三图无侧翼对照）的对比敏感度（1/C）派生显示，附「不表示视力或临床结果」说明；非适用协议不显示。旧 0.5.0 只读记录保留原阈值、来源键与只读标识；
- 逐题呈现参数（目标时段/方向/开口、对比度/间距/相对增量/偏移、固定参考与两段对比度等）、回答、有效/无效原因、阶梯前后状态、阶梯变化、应答用时和校准批次；
- 每题只显示该尝试实际记录的 `calibration_epoch` 与校准几何；页面运行时的 `required_calibration_epoch` 不作为历史试次事实使用。

## 可视化与可访问文本

![阶梯变化曲线：正确圆点、错误方块、无效空心菱形不推进阶梯、反转环及 R 标记、有效阈值虚线，下方有可展开数据表。](images/history/history-detail-1440.webp)

1. **阶梯变化曲线**：横轴为尝试序号（含无效尝试），纵轴为该次尝试呈现的阶梯水平（三图间距用 λ，其余按协议对比度/相对增量/角度）。正确为圆点、错误为方块、无效为空心菱形且无阶梯后值、未结算为三角形；反转位置画环、R 标记和竖向虚线。只有有效作答后的 `staircase_after` 才绘制台阶；无效尝试保持原水平不推进。有有效阈值时绘制虚线和数值标签；无有效阈值时**不画阈值线、不显示虚假数值**，并明确列出缺失原因。坐标支持线性/对数切换；存在非正值时禁用对数并说明。SVG 带 `<title>`，图表下方有完整数据表（含阶梯变化列）。
2. **多次实验趋势图**：见下图。仅将同可比性组的有效阈值按 UTC 时间连线；点带阈值标签，坐标轴明确单位、时间依据；支持线性/对数切换；表格列出记录、时间、阈值、状态、`log10_sd` 与时间依据。缺失阈值的记录不补零，只进入「未纳入趋势」清单并显示原因。

![多次实验趋势图：同一比较组内两个中心对比度实验阈值随时间变化，X 轴为 UTC 日期时间，Y 轴为阈值。](images/history/history-trend-1440.webp)

3. **不同实验条件并列对照**：仅当共享同记录类型、同阈值单位、同任务类型（猜测率）与同校准条件时，将不同协议/空间频率的最新阈值画成并列柱状图；轴从 0 起（线性）或对数，明确标注「并列对照，不合并为趋势线」，带可展开数据表。不同单位或不同猜测率任务拒绝合入同一组。

![条件并列对照：同为完整实验、Michelson 对比度、两时段 2IFC、401 px/500 mm 校准的单图、三图匹配对照和三图中心对比度三个条件并列显示阈值。](images/history/history-compare-1440.webp)

4. **深浅背景与键盘**：颜色与形状/文字双编码；使用 `prefers-color-scheme: dark` 时提供深色变量，见下图。所有筛选器、按钮、详情按钮和可展开表格均为原生控件，键盘可操作，`:focus-visible` 有 3px 高对比轮廓。

![历史中心深色背景总览，文字、卡片、提示框和对比色保持可读。](images/history/history-dark-1440.webp)

![1920×1080 DPR 2 下的详情与阶梯曲线截图。](images/history/history-detail-1920.webp)

## 长期趋势可比性规则

这是本模块的科学约束，实现于 `history_comparability_key`、`history_comparison_differences`、`history_trend_report` 与 `history_comparison_report`。

**趋势分组键**由以下字段共同组成，任一不同即分到不同趋势组：

1. 记录类型 `kind`：演示协议与完整实验协议不混合；
2. 模式 `mode_id`、协议 `protocol_id` 与协议版本；
3. 阈值单位：`michelson_ratio`、`contrast_sensitivity`（1/C，由单图检测与三图无侧翼对照的当前导出提供；派生字段不替代原始 Michelson 阈值）、`relative_increment`、`lambda`、`deg` 分开，不做互相换算；
4. 空间频率 `frequency_cpd`（单图 2/4 cpd、三图/移图 6 cpd、清晰图像 2/4 cpd 等分别成组）；
5. 阶梯配置签名：起始值、范围、步长域与步长、反转目标、有效试次上限、丢弃/最小反转数等；
6. 刺激条件签名：三图固定间距/间距阈值/无侧翼、侧翼对比度与 σ、清晰图像参考值与相对增量定义、移图几何与朝向、拥挤视标大小/间隙比/中心距/阵列尺寸及对比度定义、单图频率与几何；
7. 校准条件集合：会话中所有尝试记录的校准几何（卡宽 mm/缓冲像素、视距、CSS 与缓冲尺寸）去重排序后的完整集合。会话内多次校准变化的记录按完整集合单独成组并提示；
8. 阶梯算法版本；
9. 任务类型/猜测率：两时段 2IFC、移图方向 1AFC、拥挤开口 4AFC 不混合。

明确拒绝的例子：

- Michelson 对比度阈值与对比敏感度 `1/C`、`relative_increment`、λ 侧翼中心距、视角度数之间不换算、不合并；
- 单图 2 cpd 与 4 cpd 进入不同趋势组；不同校准距离/卡宽不合并（例如同协议 control 的 500 mm 与 550 mm 分成两组，见测试）；
- 演示协议（四题固定计划，无 Science 会话估计）与完整实验协议不合并；缺失阈值的记录只列在未纳入清单；
- 三图自适应侧翼间距 `triplet_flanker_spacing_2ifc_full_v1` 明确标记「探索性估计」并显示侧向掩蔽实测说明（2–4λ 支持重叠与 0.5λ 步长载波相位变化混淆难度），不包装为已验证的标准临床指标；历史趋势不自动解释为疾病改善或治疗效果。

并列对照额外要求同任务类型、同单位、同校准与同记录类型，但允许协议或空间频率不同，并明确说明不是同一条趋势线；同条件多条记录取最新时间的一条。

## 测试与独立复核

单元测试（`cmd/web/history_wbtest.mbt`，`moon test --deny-warn` 当前全包 110 项通过，其中历史中心测试 10 项）覆盖：

- 单条完整记录：阈值、`log10_sd`、有效/错误数、反转位置与标记、阈值线；
- 无效尝试不推进阶梯；会话内校准变化与 `calibration_epoch` 历史事实；
- 无有效作答/主动停止缺失阈值不生成假数值，`log10_sd` 缺失；
- 旧版 0.2.0 演示记录区分演示/旧版；归档记录 JSON 往返与来源配置重建；
- 可比性拒绝混合模式、协议、频率、单位、校准；演示与完整分离；任务族分离；
- 趋势分组只纳入有效阈值并按时间排序，缺失记录进入未纳入清单；
- 条件对照仅共享单位/任务/校准，最新条件点；过滤、日期、排序与状态更新；日期格式；损坏检查点显式拒绝；轴刻度与对数退化。

浏览器回归（`tests/history_browser.py`，WSL Linux 无头 Chromium，`tests/browser.py` 启动器）：

1. 先用真实 UI 跑完 7 个真实会话（单图、三图中心对比度 a/b、无侧翼对照 a/b、三图侧翼间距、清晰图像实验；其中控制 b 用 550 mm 校准、间距用 550 mm、中心对比度 b 用不同作答序列得到不同阈值），再生成一个中断快照和一个零有效停止会话，读取**真实下载的 JSON/CSV 与浏览器检查点**；另载入 `tests/fixtures/science-020` 的三个旧版记录和合成的损坏检查点/损坏归档记录、12 条 11 月批量记录（共 24 条可显示记录）；
2. 在 **1440×900 DPR 1** 与 **1920×1080 DPR 2** 分别打开 `?view=history`，核对汇总计数、筛选（模式/协议/旧版/状态/日期/排序/无效日期）、损坏提示与原始值不被改写、旧版提示；另在 390×844 与 720×450 等价 200% 下跑趋势单点/多点/缺失/键盘到两端专项（见下文第 8 条）；
3. 对每条真实记录逐个打开详情，读取 `#staircase-table` 与 SVG `data-*` 属性，用 `tests/history_reference.py` 从真实导出的 JSON/CSV 独立重算标记、阶梯水平、无效不推进、反转、校准批次、阈值线与阈值缺失，并交叉重放 Science 估计；
4. 枚举所有趋势组选项，验证组内每条记录在独立元数据中具有相同类型/协议/版本/单位/频率/校准集合/任务族；验证中心对比度 500 mm 组恰好为 a/b 两点且阈值匹配导出；验证控制 a/b 因校准不同分成两组；验证缺失阈值全部进入未纳入清单；验证线性/对数切换；
5. 验证并列对照柱恰好为中心对比度 b、单图 a、无侧翼对照 a（同 Michelson/2IFC/500 mm 校准），阈值匹配导出，排除 λ 间距、relative_increment 清晰图像和演示记录；
6. 键盘 Tab 聚焦详情按钮、`:focus-visible` 轮廓可见、Enter 切换详情；SVG `<title>` 与数据表存在；深色 `emulate_media` 截图；空记录与损坏索引场景单独验证；
7. 截图由 `tests/history_browser.py` 写入目标目录（本次本地为 `_build/history-visual/`），人工查看了 1440 与 1920 总览、详情阶梯图、趋势、并列对照、深色、空记录和损坏索引截图；仓库图在 `docs/images/history/`。
8. 窄屏趋势专项（`validate_narrow_trend`，390×844 DPR1 与 720×450 DPR2）：单点趋势图按容器适宽（无横向滚动，360 宽 viewBox）并在图外摘要显示精确阈值与数据表入口；多点趋势保持图内横向滚动，提供可见边缘提示、`tabindex=0` 与 Home/End/左右方向键滚动，图外摘要列出首末点与数据表入口；缺失阈值只进入未纳入清单、不补零不连点；数值表格单元不拆数字。测试同时验证无整页横向溢出与表格 `nowrap`。

本回归未加入公共 CI（按协作边界避免改动公共 CI）；主对话可按需将 `python3 -B tests/history_browser.py "$PWD" "$PWD/_build/history-visual"` 加入测试步骤。测试只使用合成记录，不涉及真实用户截图。

## 复现

在 WSL Linux 构建后运行（生成阶段较慢，约 1 分钟；再次运行会复用 `_build/history-visual/generated` 下已生成的真实记录）：

```sh
moon build --deny-warn
python3 -B tests/history_browser.py "$PWD" "$PWD/_build/history-visual"
```

桌面手动查看：`python3 -m http.server 4178 --bind 127.0.0.1` 后打开 `http://127.0.0.1:4178/?view=history`；若无记录则先完成一次训练，再进入历史中心。

## 主对话集成步骤

功能提交包含新历史模块、`history.css`、`docs/history.md`、截图与测试；集成改动单独提交，涉及：

1. `cmd/web/main.mbt`：`main()` 入口开头 `if query_value("view") == "history" { return history_page() }`，页眉增加「历史中心」链接；
2. `index.html`：加载 `history.css`；
3. `cmd/web/trial_browser.mbt`：`session_trial_update` 在成功保存后读取当前键原文并调用 `history_archive_live(key, raw, history_now_ms())`（模块公开接口，未知键/无效记录/损坏索引返回 `false` 且不写入）；即使暂不接入该 hook，历史中心加载时也会把现有有效检查点快照进归档，但缺少实时开始/结束时间；
4. `cmd/web/moon.pkg`：导入 `moonbit-community/rabbita/svg` 与 `moonbitlang/core/math`（功能模块自身需要）。

备份/导入任务接入规范见上文持久化契约；训练配置与 JSON 导入不需要修改历史模块。

## 边界与未覆盖

- 旧检查点没有绝对时间；其日期筛选与趋势时间使用归档时间并明确标注。
- 真实实体屏幕、亮度、视距或发光时序未测量；历史只显示已保存记录。
- 未覆盖屏幕阅读器实测、跨标签并发写入竞争、多设备同步或加密存储；本模块不负责导入、清除、备份上传或训练配置。
- 三图侧翼间距为探索性估计；历史趋势不能作为临床疗效或疾病改善结论。
- 浏览器测试生成的真实记录缓存在 `_build`（不提交），历史截图是 Windows/WSL 本机日期 2026-12-29 的合成回归截图；固定记录时间使用 2026 年 11–12 月合成日期。
