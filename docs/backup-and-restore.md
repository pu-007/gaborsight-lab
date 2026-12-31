# 本地备份、导入与恢复

[文档目录](README.md) · [应用状态](application.md) · [完整模式测试](testing.md)

Lab 的备份与恢复完全在本机浏览器完成，不依赖云端账户或服务器。入口为 `?mode=backup`（首页导航「备份与恢复」）。所有导入先在浏览器内**只读解析和校验**，用户确认前不写入任何已有存储；写入只进入独立的导入历史命名空间，不覆盖训练会话键。

> 本页描述 0.6.1 构建（依赖 Science 0.6.1）中的备份格式 v1 与导入实现。测试只使用合成记录；导入校验能核对结构和内部数学一致性，但不能证明来源真实或记录来自真实使用者。

## 四种数据与边界

| 数据 | 产生方式 | 是否备份格式 | 导入行为 |
|---|---|---|---|
| 单次训练导出 | 会话结果页「导出 JSON」；`export_version: 1`、`protocol`、`checkpoint`、`result` | 复用既有格式 | 校验检查点与 `result` 一致性后以只读历史导入 |
| 多次历史备份 | 备份页「备份本地记录」；`format: "gabor-sight-backup"`、`backup_version: 1`、`records` | 新增版本化信封 | 逐条预览与校验，可导入其中有效记录；无效记录单独展示 |
| 当前运行中的检查点 | 同源 `localStorage` 中的 `SavedTrial` 检查点（`version: 1`、`slot`、`protocol_version?`、`trial`） | 复用既有格式 | 作为只读历史导入；未完成/开放尝试不会恢复为当前可续跑会话 |
| 当前页面运行时状态 | 页面内存（校准表单、`epoch`、`pending_save`、`notice` 等） | 不是备份 | 明确拒绝。检查点中的 `required_calibration_epoch`、`notice` 字段不作为继续训练或校准授权 |

旧版 0.2.0 的导出文件可能没有顶层 `export_version`/`protocol`，只有 `checkpoint` 与 `result`；导入器将其识别为旧版单次导出并校验。旧版 0.1.0 的导出已有 `export_version: 1` 与 `protocol`，同样支持。

## 历史备份格式 v1

```json
{
  "format": "gabor-sight-backup",
  "backup_version": 1,
  "created_at": "2026-12-31T06:00:00Z",
  "app_version": "0.6.1",
  "kind": "history",
  "records": [
    {
      "record_kind": "checkpoint",
      "record_id": "<检查点的 16 位十六进制指纹>",
      "protocol": "triplet_center_contrast_2ifc_full_v1",
      "mode": "triplet",
      "protocol_version": 1,
      "slot": "a",
      "source": {
        "science_package": {
          "version": "0.6.1",
          "kind": "registry",
          "sha256": "d6a63f90..."
        },
        "algorithm_version": "minstd-rand-2ifc-v1",
        "random_states": ["2147483646", "2147435376"]
      },
      "storage_key": "gabor-sight:triplet_center_contrast_2ifc_full_v1:v1:a:registry:d6a63f90...",
      "completed": true,
      "requires_recalibration": false,
      "attempts": 7,
      "valid_count": 7,
      "invalid_count": 0,
      "stop_reason": "reversal_target",
      "threshold": 0.34641016151377546,
      "threshold_reason": "estimated",
      "threshold_unit": "michelson_ratio",
      "config": { "...": "SessionConfigRecord 快照" },
      "result": { "...": "与当前检查点重算一致的导出结果摘要" },
      "checkpoint": { "...": "完整 SavedTrial v1 检查点（计划、配置、来源、原始试次、校准、阶梯状态）" }
    }
  ],
  "quarantine": ["无法验证的原始记录 JSON 字符串"]
}
```

要点：

- **版本化与可扩展**：顶层 `backup_version` 为 1。高于 1 的备份版本整份拒绝（`unsupported_backup_version`），不猜测字段含义。`kind`、`created_at`、`app_version` 为元数据；未知附加顶层字段不影响 v1 读取，但未知结构不会当作有效记录。
- **必要内容**：协议 ID 与协议版本、模式、槽位、科学来源（Science 版本/解析方式/摘要或旧固定源码提交、算法版本）、会话配置快照、完整原始检查点（计划、原始试次、校准确认与 `calibration_epoch`、阶梯状态与有效应答序列、停止/中断原因、相对/单调时间）、阈值与缺失原因、重算后的 `result` 摘要。
- **`quarantine`**：备份构建时把可解析但无法通过验证的原始记录原文放入该列表，避免静默丢弃；重新导入时只作为未验证原件保留，不解释为有效历史。
- **`record_id`**：检查点规范化 JSON 的 FNV-1a 64 位内容指纹，仅用于幂等去重和键名。它不是数字签名，不能证明来源或防篡改；导入时始终重新校验内容。
- **单记录备份**：`records` 可以只有一条；单次训练导出仍可直接使用原有导出格式，无需先包成历史备份。

## 兼容范围

导入校验复用 Lab 既有 `decode_trial` / `valid_checkpoint`（计划与随机游标重放、校准快照与批次、三图布局、阶梯会话配置与应答重放、尝试顺序与后继计划），再由导入器重算 `result` 并逐字段比对。支持范围：

| Lab / Science 来源 | 模式样本 | 导入结果 |
|---|---|---|
| 0.1.0 固定源码 `1c5ae77...` | 单图（无 Session 的固定四题） | 已完成的只读历史可导入 |
| 0.2.0 registry `303d302d...` | 单图、清晰图像演示、三图演示 | 只读历史可导入；含旧版 `checkpoint`+`result` 无包装导出 |
| 0.3.0 registry `b2720daf...` | 单图（几何阶梯会话）、清晰图像、三图演示 | 只读历史可导入；几何阶梯配置可缺内部字段 `step_domain` |
| 0.4.0 registry `f4b89570...` | 单图、清晰图像、三图、移图与拥挤（四题演示，无会话） | 只读历史可导入 |
| 0.5.0 registry `44739b47...` | 单图、清晰图像、三图演示及当时主线的三图与清晰图像完整实验；移图、拥挤与方向识别（线性会话） | 只读历史可导入；旧导出缺少的四个 `contrast_sensitivity*` 字段允许缺省，由「查看 0.5.0 旧会话」只读打开 |
| 0.6.0 registry `3d93a390...` | 上述协议，包括三图与清晰图像完整实验 | 原键只读，支持发布版与后续主线的默认和自定义配置 |
| 0.6.1 registry `d6a63f90...` | 同上 | 新会话使用独立键，导入记录只读 |

不支持的未来或未知来源会明确标为「不支持」并保留原始信息，不会伪造当前记录：

- `backup_version > 1`（整份拒绝）、`export_version > 1`、`checkpoint.version > 1`；
- 未知协议 ID 或未知三图协议名、`protocol_version` 高于当前值；
- 无法确认的 Science 版本/来源摘要（例如 `0.7.0` 或未知固定提交），或该模式不支持的来源构建组合；
- `record_kind` / 顶层 `kind` 为 `runtime_state` 的页面运行时状态。

## 校验分层与失败分类

1. **文件结构与类型**：合法 JSON、顶层结构、大小上限 1,000,000 字节（页面文件选择）/1,000,000 字符（解析器）、记录数上限 200（含 `quarantine`）、单记录尝试数上限 500。超限整份拒绝或单条拒绝，均不写入。
2. **检查点内部一致性**：字段/枚举反序列化；检查点版本、槽位、协议版本；计划、随机游标、校准卡宽/视距/批次、三图布局、阶梯会话与转移重放；停止状态和尝试顺序。任何矛盾记为 `checkpoint_invalid`。
3. **结果摘要一致性**：从检查点重算当前导出 `result`，逐字段比较 `stop_reason`、`threshold`、`threshold_reason`、`estimate_reason`、`log10_sd`、反转/有效/无效计数、`threshold_unit`、`staircase_config`、`contrast_sensitivity`、`contrast_sensitivity_unit`、`contrast_sensitivity_source`、`contrast_sensitivity_reason` 等。额外或篡改字段、非法阈值、阈值与阶梯重放不符记为 `result_mismatch`。有阶梯会话的结果必须包含与检查点相符的 `staircase_config`。0.3.0 和 0.4.0 单图的几何配置可沿用原对象中省略 `step_domain` 的写法。0.6.0 以前的计划可接受四个 `contrast_sensitivity*` 字段全部缺省的旧导出。只要提供派生字段，就必须四项齐全并与复算相符。0.6.0 和 0.6.1 计划必须提供全部四项。
4. **来源可信度**：`science_package` 摘要、`protocol`、`reference_source` 是构建写入的声明。导入器能核对它们与检查点/结果一致并处于已知来源集合内，但**不能证明**某个 Science 包确实生成了图像，也不能证明记录来自真实使用者。原生 localStorage 中的记录同样可被本机用户改写。

预览条目状态：`可导入`、`已存在`、`重复记录`、`冲突`、`不支持`、`损坏`。状态码用于测试与排障（如 `corrupt_json`、`unsupported_backup_version`、`unsupported_protocol`、`result_mismatch`、`checkpoint_invalid`、`limit_attempts`、`unsupported_runtime_state`）。

### 未完成检查点与校准

- 已完成（`stopped == true` 或 `stage == Complete` 且无后继计划）的记录以只读历史导入。
- 开放尝试或仍有后继计划的记录也通过检查点校验保存为只读历史，并标记 `completed: false`、`requires_recalibration: true`；预览和导入列表都提示「续跑必须在当前构建重新校准」。
- 导入永远不会写入实时训练槽位键，也不恢复 `active` 尝试或使用检查点中的 `required_calibration_epoch` 作为授权；即使历史记录中该运行时字段被改写，也只按只读历史保存，不能绕过当前应用的校准门槛。

## 导入流程与存储

1. 用户点击「选择备份文件」，读取本地文件（页面限制 1 MB）。
2. 只读解析生成预览：文件类型、格式版本、创建时间、应用版本、统计（总数、可导入、已存在、重复、冲突、不支持、损坏）以及每条记录的模式/协议/槽位/来源/有效与无效次数/停止原因/阈值或缺失原因/状态码/说明。
3. 用户可取消，取消不修改存储；确认后仅写入有效记录和（默认）未验证原件：
   - 有效历史键：`gabor-sight:backup-history:v1:<record_id>`，内容为重新序列化的导入记录（`import_version: 1`、`record_id`、协议/模式/槽位、来源、原存储键参考、完成与重校准标记、计数、停止/阈值/原因/单位、`result`、`config?`、`imported_at`、`checkpoint`）。
   - 保留原件键：`gabor-sight:backup-opaque:v1:<record_id>`，只保存 `raw` 原文和原因，不参与任何训练或有效历史统计。
4. 默认不覆盖已有历史：
   - 相同 `record_id` 且检查点内容一致 → `已存在`，跳过，幂等；
   - 相同 `record_id` 但内容不同 → `冲突`，不覆盖；
   - 同一文件中重复记录 → 第一条处理，后续 `重复记录`。
5. 失败与回滚：若任一写入返回失败（例如存储配额不足或 `localStorage.setItem` 抛出），本次调用已写入的所有键按逆序删除并返回错误；结果中此前成功的动作改写为 `rolled_back`，计数归零。原文保留在本地文件，不写入任何部分有效数据。
6. 写入中断与并发：localStorage 不支持跨键原子事务；若标签在逐条写入之间被关闭，可能留下本次导入的部分**新**键，但不会覆盖已有键或实时训练键，重新导入是幂等的（已写条目显示「已存在」并补写其余条目）。两个标签同时首次导入同一备份会写入相同内容或由后到者发现已存在；不同备份使用不同键。未引入跨标签锁或索引数据库重构。

### 存储适配接口与历史中心契约

导入核心不直接依赖 localStorage，而是通过可注入的 `BackupStore`：

```moonbit
pub struct BackupStore {
  keys : () -> Array[String]
  read : (String) -> String?
  write : (String, String) -> Bool
  remove : (String) -> Bool
}
```

- `backup_local_store()` 提供当前浏览器 localStorage 实现；`backup_memory_store(initial)` 与 `backup_store_failing_at(inner, n)` 提供测试用合成存储和可注入写入失败。
- 历史中心已接入：`history_bootstrap` 读取 `backup-history:v1:` 有效导入记录并投影为只读会话（`import:<record_id>`，标记「导入只读」、原存储键、配置/阈值/单位/详情），重复导入不会产生重复会话；`backup-opaque:v1:` 隔离原件与损坏导入不进入历史、趋势或自动训练恢复。
- 导入列表 `backup_imported_records(store)` 每次重新校验存储中的检查点，不信任存储摘要字段；`backup_reexport_stored_key(store, key)` 用当前 `session_json` 重导出。

主要公开函数（`cmd/web/backup_*.mbt`，详见 `pkg.generated.mbti`）：

| 接口 | 作用 |
|---|---|
| `backup_preview(input, store) -> BackupPreview` | 只读解析、校验、统计与逐条预览；不写存储 |
| `backup_commit(preview, store, imported_at~, retain_unverified~) -> BackupCommitResult` | 确认写入、幂等跳过、隔离原件、失败回滚 |
| `backup_build_from_store(store, created_at, kind~) -> String` | 从适配器收集可验证记录（含当前槽位、长期归档 `gabor-sight:history:record:v1:*`、自定义 `:cfg:` 键和已导入记录），按 `record_id` 去重并生成 v1 历史备份；无效/隔离原件进入 `quarantine` |
| `backup_build_history_document(records, quarantined, created_at, kind~) -> String` | 构造历史备份信封 |
| `backup_build_record_from_checkpoint(Json) -> Json?` / `backup_build_record_from_export(Json) -> Json?` | 校验并构造单条备份记录 |
| `backup_reexport_json(input) -> String?` / `backup_reexport_stored_key(store, key) -> String?` | 重新导出当前格式 JSON |
| `backup_imported_records(store) -> Array[BackupImportedSummary]` | 重新校验并列出来源/状态/阈值摘要 |
| `backup_memory_store` / `backup_store_failing_at` / `backup_local_store` | 存储适配器与合成测试存储 |

## 往返一致性、允许变化的运行时元数据

- 重新导出的 `checkpoint` 与原始检查点语义一致：计划、来源、配置、所有尝试（含校准、阶梯前后状态、转移字段、时间与原因）保持不变；`record_id` 基于规范化检查点不变。自定义配置校验/导入/重导出从检查点内 `config_snapshot` 重建 `:cfg:<fingerprint>` 存储身份，不依赖当前配置草稿。
- 原计划的 Science 版本、摘要、配置快照和存储键确定会话身份。旧 0.1～0.6.0 计划经 0.6.0 导出时，派生来源为 `pu-007/gaborsight-science@0.6.0/photometry.contrast_sensitivity`。用本版重导出时，`session_json` 从原检查点重算，来源标注 0.6.1。0.6.1 计划仅接受 0.6.1 转换来源。导入时同时核对备份中声明的 `storage_key` 和 `config`。旧键和原始下载保留原内容。
- 旧 0.2.0 导出缺少的顶层 `export_version: 1` 与 `protocol` 在重导出时补齐。
- 导入记录的包装字段（`import_version`、`imported_at`、只读标记）只属于本地导入历史，不写回原始检查点。
- 检查点中的 `required_calibration_epoch`、`notice` 可能因页面来源或重导出而变化，属于运行时页面状态；导入校验不把它们当作历史事实或继续训练依据，历史校准事实以每次尝试的 `calibration_epoch`/`calibration` 为准。
- 单条记录导入后再次导出，可用 `tests/full_mode_reference.py` 独立重放抽题、阶梯、反转、阈值和 `log10_sd`；浏览器回归用 `tests/backup_reference.py` 对真实下载的重导出文件执行该复算。

## 验证与限制

- MoonBit 单元测试：`cmd/web/backup_wbtest.mbt` 覆盖当前与旧版（0.1 源码、0.2～0.6.0 registry）单图/三图/清晰图像/移图/拥挤/方向识别、完整模式阈值、重复导入、部分损坏、不可解析 JSON、未来版本/协议/来源、非法阈值、校准矛盾、不完整记录、运行时字段、数量与大小限制、写入中途失败回滚、冲突不覆盖、原件不变、备份构建与往返；旧 0.5.0 来源导出缺省四个对比敏感度字段仍可导入，而 0.6.0 和 0.6.1 计划的导出缺任一项或篡改对比敏感度值被拒绝。
- 合成 fixture：`tests/fixtures/backup/`（另有既有 `tests/fixtures/science-020/`）。`tests/backup_reference.py` 独立检查当前与部分损坏 fixture，并对浏览器的重导出执行独立复算。
- 浏览器回归：`tests/backup_browser.py` 在 WSL Linux 无头 Chromium 运行，覆盖文件选择、预览、取消、确认、重复/幂等、旧版 0.2.0 导入、未完成检查点提示、迁移到新浏览器上下文、写入失败回滚、下载备份与重导出独立复算。
- 未验证：真实用户数据、实体屏幕光照/时序、浏览器隐私模式配额差异、超大历史（超过 200 条或 1 MB）的拆分导出。localStorage 通常约 5 MB 配额；配额不足时导入会失败并回滚本次写入。备份导入键使用内容指纹 `record_id` 并在写入后回读校验，同内容并发导入幂等、同 id 不同内容冲突不覆盖；localStorage 仍不支持跨多个键的原子事务，中断后重新导入是幂等的。跨模块联合验证（`tests/integration_acceptance.py` 场景 C）已在全新浏览器上下文验证导入、取消、幂等、篡改隔离、配额失败回滚与历史可见性。
