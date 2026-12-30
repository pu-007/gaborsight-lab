///|
/// Versioned long-term history archive contract.
///
/// Existing per-slot checkpoints stay untouched. The archive stores immutable
/// copies of validated checkpoint JSON under `gabor-sight:history:record:v1:<id>`
/// and a small index under `gabor-sight:history:index:v1`. Both records and the
/// index carry `schema_version: 1`.
let history_index_key : String = "gabor-sight:history:index:v1"

///|
fn history_record_key(id : String) -> String {
  "gabor-sight:history:record:v1:" + id
}

///|
#derive(ToJson, FromJson)
priv struct HistoryArchiveRecord {
  schema_version : Int32
  id : String
  source_key : String
  mode : String
  protocol : String
  protocol_version : Int32?
  build_revision : String?
  build_version : String?
  build_kind : String?
  build_sha256 : String?
  slot : String
  kind : String
  started_at_ms : Double?
  ended_at_ms : Double?
  archived_at_ms : Double
  updated_at_ms : Double
  raw : String
}

///|
#derive(ToJson, FromJson)
priv struct HistoryIndexEntry {
  id : String
  source_key : String
  mode : String
  protocol : String
  protocol_version : Int32?
  kind : String
  slot : String
  started_at_ms : Double?
  ended_at_ms : Double?
  archived_at_ms : Double
  updated_at_ms : Double
  status : String
  valid_count : Int32
  invalid_count : Int32
  has_threshold : Bool
  threshold_unit : String
}

///|
#derive(ToJson, FromJson)
priv struct HistoryIndexFile {
  schema_version : Int32
  entries : Array[HistoryIndexEntry]
}

///|
extern "js" fn history_now_ms() -> Double = "() => Date.now()"

///|
fn history_current_build() -> ScienceBuild {
  match compiled_science {
    Some(build) => build
    None => science_060_build
  }
}

///|
fn history_build_short(build : ScienceBuild) -> String {
  match build.artifact {
    Some(artifact) => {
      let sha = artifact.sha256
      "Science " +
      artifact.version +
      " · " +
      artifact.kind +
      " · " +
      sha[:12].to_owned()
    }
    None =>
      match build.revision {
        Some(revision) => "Science 源码 " + revision[:12].to_owned()
        None => "Science 来源未记录"
      }
  }
}

///|
fn history_build_full(build : ScienceBuild) -> String {
  match build.artifact {
    Some(artifact) =>
      "Science " +
      artifact.version +
      "（" +
      artifact.kind +
      "，ZIP SHA-256 " +
      artifact.sha256 +
      "）"
    None =>
      match build.revision {
        Some(revision) => "Science 源码提交 " + revision
        None => "Science 来源未记录"
      }
  }
}

///|
fn history_source_for_storage(storage : TrialStorage) -> HistorySource {
  let (mode_id, mode_label, protocol_id, protocol_label, kind, protocol_version) = match
    storage.mode {
    SingleTarget =>
      (
        "single",
        "单图训练",
        "single_target_2ifc",
        "单图训练",
        if uses_science_session(storage.build) {
          FullKind
        } else {
          DemoKind
        },
        None,
      )
    Triplet(protocol) =>
      (
        "triplet",
        "三图",
        protocol.id(),
        protocol.label(),
        if protocol.is_full() {
          FullKind
        } else {
          DemoKind
        },
        Some(triplet_protocol_version),
      )
    ClearImage =>
      (
        "clear",
        "清晰图像演示",
        clear_protocol_id,
        "清晰图像演示",
        DemoKind,
        None,
      )
    ClearFullImage =>
      (
        "clear_full",
        "清晰图像实验",
        clear_full_protocol_id,
        "清晰图像实验",
        FullKind,
        None,
      )
    MovingGabor =>
      (
        "moving",
        "移图训练",
        moving_protocol_id,
        "移图训练",
        if supports_adaptive_sessions(storage.build) {
          FullKind
        } else {
          DemoKind
        },
        None,
      )
    Crowding =>
      (
        "crowding",
        "拥挤训练",
        crowding_protocol_id,
        "拥挤训练",
        if supports_adaptive_sessions(storage.build) {
          FullKind
        } else {
          DemoKind
        },
        None,
      )
    CrowdingDirection =>
      (
        "crowding_direction",
        "拥挤方向识别",
        crowding_direction_protocol_id,
        "拥挤方向识别",
        FullKind,
        None,
      )
  }
  {
    storage,
    key: storage.key(),
    mode_id,
    mode_label,
    protocol_id,
    protocol_label,
    protocol_version,
    kind,
    legacy: storage.build != history_current_build(),
    slot: storage.slot.name(),
    build_label: history_build_short(storage.build),
    build_source: history_build_full(storage.build),
  }
}

///|
fn history_push_source(
  out : Array[HistorySource],
  seen : Map[String, Bool],
  storage : TrialStorage,
) -> Unit {
  let source = history_source_for_storage(storage)
  if seen.get(source.key) is None {
    seen[source.key] = true
    out.push(source)
  }
}

///|
fn history_known_sources() -> Array[HistorySource] {
  let out : Array[HistorySource] = []
  let seen : Map[String, Bool] = Map([])
  let single_builds = [
    single_legacy_build, triplet_legacy_build, training_source_build, science_020_build,
    science_030_build, science_040_build, science_050_build, science_060_build,
  ]
  let triplet_builds = [
    triplet_legacy_build, science_020_build, science_030_build, science_040_build,
    science_050_build, science_060_build,
  ]
  let clear_builds = [
    training_source_build, science_020_build, science_030_build, science_040_build,
    science_050_build, science_060_build,
  ]
  let adaptive_builds = [
    science_040_build, science_050_build, science_060_build,
  ]
  for slot in [SessionA, SessionB] {
    for build in single_builds {
      history_push_source(out, seen, single_storage(slot, build))
    }
    for protocol in [CenterContrast, FlankerSpacing, UnflankedControl] {
      for build in triplet_builds {
        history_push_source(out, seen, triplet_storage(protocol, slot, build~))
      }
    }
    for
      protocol in [CenterContrastFull, FlankerSpacingFull, UnflankedControlFull] {
      for build in [science_050_build, science_060_build] {
        history_push_source(out, seen, triplet_storage(protocol, slot, build~))
      }
    }
    for build in clear_builds {
      history_push_source(out, seen, {
        ..single_storage(slot, build),
        mode: ClearImage,
      })
    }
    for build in [science_050_build, science_060_build] {
      history_push_source(out, seen, {
        ..single_storage(slot, build),
        mode: ClearFullImage,
      })
    }
    for build in adaptive_builds {
      history_push_source(out, seen, moving_storage(slot, build))
      history_push_source(out, seen, crowding_storage(slot, build))
    }
    for build in [science_050_build, science_060_build] {
      history_push_source(out, seen, crowding_direction_storage(slot, build))
    }
  }
  out
}

///|

///|
fn history_cfg_key_parts(key : String) -> (String, String)? {
  match key.split_once(":cfg:") {
    Some((base, fingerprint)) => {
      let base_key = base.to_owned()
      let fp = fingerprint.to_owned()
      if base_key.is_empty() || fp.is_empty() || fp.contains(":") {
        None
      } else {
        Some((base_key, fp))
      }
    }
    None => None
  }
}

///|
fn history_snapshot_config_from_raw(raw : String) -> ExperimentConfig? {
  let parsed = @json.parse(raw) catch { _ => return None }
  match parsed {
    Json::Object(root) =>
      match root.get("trial") {
        Some(Json::Object(trial_map)) =>
          match trial_map.get("config_snapshot") {
            Some(Json::Null) | None => None
            Some(value) => {
              let config : ExperimentConfig = @json.from_json(value) catch {
                _ => return None
              }
              Some(config)
            }
          }
        _ => None
      }
    _ => None
  }
}

///|
/// Reconstruct a customized (`:cfg:<fingerprint>`) checkpoint source by
/// locating its default base key and reading the immutable configuration
/// snapshot inside the checkpoint itself. The current config draft is never
/// consulted.
fn history_custom_source(
  base_key : String,
  fingerprint : String,
  raw : String,
) -> HistorySource? {
  let known = history_known_sources()
  let mut base : HistorySource? = None
  for source in known {
    if source.key == base_key {
      base = Some(source)
      break
    }
  }
  guard base is Some(base_source) else { return None }
  let base_storage = base_source.storage
  let storage = match history_snapshot_config_from_raw(raw) {
    Some(config) => {
      let kind = match experiment_kind_for_mode(base_storage.mode) {
        Some(kind) => kind
        None => return None
      }
      guard config.kind == kind && config.fingerprint() == fingerprint else {
        return None
      }
      let frequency = if kind.uses_frequency() {
        Some(config.stimulus.frequency_cpd)
      } else {
        None
      }
      {
        ..base_storage,
        config_fingerprint: Some(fingerprint),
        frequency_cpd: frequency,
      }
    }
    None => { ..base_storage, config_fingerprint: Some(fingerprint), }
  }
  Some(history_source_for_storage(storage))
}

///|
fn history_source_by_key_with_raw(key : String, raw : String) -> HistorySource? {
  for source in history_known_sources() {
    if source.key == key {
      return Some(source)
    }
  }
  match history_cfg_key_parts(key) {
    Some((base_key, fingerprint)) =>
      history_custom_source(base_key, fingerprint, raw)
    None => None
  }
}

///|
/// Current live checkpoint entries: all known historical keys plus any
/// discovered `:cfg:<fingerprint>` checkpoint keys present in local storage.
fn history_live_entries() -> Array[(HistorySource, String)] {
  let out : Array[(HistorySource, String)] = []
  let seen : Map[String, Bool] = Map([])
  for source in history_known_sources() {
    seen[source.key] = true
    let raw = read_trial_checkpoint(source.key)
    if !raw.is_empty() && raw != "null" {
      out.push((source, raw))
    }
  }
  for key in backup_local_keys() {
    if seen.get(key) is Some(_) {
      continue
    }
    if !key.has_prefix("gabor-sight:") || !key.contains(":cfg:") {
      continue
    }
    match history_cfg_key_parts(key) {
      Some((base_key, fingerprint)) => {
        let raw = read_trial_checkpoint(key)
        if raw.is_empty() || raw == "null" {
          continue
        }
        match history_custom_source(base_key, fingerprint, raw) {
          Some(source) => {
            seen[key] = true
            out.push((source, raw))
          }
          None => ()
        }
      }
      None => ()
    }
  }
  out
}

///|
fn history_protocol_from_id(id : String) -> TripletProtocol? {
  match id {
    "triplet_center_contrast_2ifc" => Some(CenterContrast)
    "triplet_flanker_spacing_2ifc" => Some(FlankerSpacing)
    "triplet_unflanked_control_2ifc" => Some(UnflankedControl)
    "triplet_center_contrast_2ifc_full_v1" => Some(CenterContrastFull)
    "triplet_flanker_spacing_2ifc_full_v1" => Some(FlankerSpacingFull)
    "triplet_unflanked_control_2ifc_full_v1" => Some(UnflankedControlFull)
    _ => None
  }
}

///|
fn history_storage_from_record(rec : HistoryArchiveRecord) -> TrialStorage? {
  match history_source_by_key_with_raw(rec.source_key, rec.raw) {
    Some(source) => return Some(source.storage)
    None => ()
  }
  let slot = if rec.slot == "b" { SessionB } else { SessionA }
  let build : ScienceBuild = match rec.build_revision {
    Some(revision) => { revision: Some(revision), artifact: None, }
    None =>
      match (rec.build_version, rec.build_kind, rec.build_sha256) {
        (Some(version), Some(kind), Some(sha256)) =>
          { revision: None, artifact: Some({ version, kind, sha256, }), }
        _ => return None
      }
  }
  let mode : TrainingMode? = match rec.mode {
    "single" => Some(SingleTarget)
    "triplet" =>
      match history_protocol_from_id(rec.protocol) {
        Some(protocol) => Some(Triplet(protocol))
        None => None
      }
    "clear" => Some(ClearImage)
    "clear_full" => Some(ClearFullImage)
    "moving" => Some(MovingGabor)
    "crowding" => Some(Crowding)
    "crowding_direction" => Some(CrowdingDirection)
    _ => None
  }
  match mode {
    Some(SingleTarget) => Some(single_storage(slot, build))
    Some(Triplet(protocol)) => Some(triplet_storage(protocol, slot, build~))
    Some(ClearImage) =>
      Some({ ..single_storage(slot, build), mode: ClearImage, })
    Some(ClearFullImage) =>
      Some({ ..single_storage(slot, build), mode: ClearFullImage, })
    Some(MovingGabor) => Some(moving_storage(slot, build))
    Some(Crowding) => Some(crowding_storage(slot, build))
    Some(CrowdingDirection) => Some(crowding_direction_storage(slot, build))
    _ => None
  }
}

///|
priv struct HistoryIndexRead {
  index : HistoryIndexFile?
  problem : String
}

///|
fn history_read_index() -> HistoryIndexRead {
  let raw = read_trial_checkpoint(history_index_key)
  if raw.is_empty() || raw == "null" {
    return { index: Some({ schema_version: 1, entries: [], }), problem: "", }
  }
  let parsed = @json.parse(raw) catch {
    _ =>
      return {
        index: None,
        problem: "历史索引 JSON 无法解析；原索引保持原状，未覆盖。",
      }
  }
  let index : HistoryIndexFile = @json.from_json(parsed) catch {
    _ =>
      return {
        index: None,
        problem: "历史索引缺少必需字段或字段类型不符；原索引保持原状。",
      }
  }
  if index.schema_version != 1 {
    return {
      index: None,
      problem: "历史索引 schema_version=" +
      index.schema_version.to_string() +
      "，当前读取器只支持 1。",
    }
  }
  { index: Some(index), problem: "", }
}

///|
fn history_merge_index(
  current : HistoryIndexFile,
  incoming : HistoryIndexFile,
) -> HistoryIndexFile {
  let entries = current.entries.copy()
  for entry in incoming.entries {
    let mut replaced = false
    for index, existing in entries {
      if existing.id == entry.id {
        if entry.updated_at_ms >= existing.updated_at_ms {
          entries[index] = entry
        }
        replaced = true
        break
      }
    }
    if !replaced {
      entries.push(entry)
    }
  }
  { schema_version: 1, entries, }
}

///|
/// Merge-before-write keeps entries committed by another tab between the
/// caller's read and this write. Deletion is not part of the archive
/// contract, so the union by id is lossless.
fn history_write_index(index : HistoryIndexFile) -> Bool {
  let current = history_read_index()
  let merged = match current.index {
    Some(existing) if current.problem.is_empty() =>
      history_merge_index(existing, index)
    _ => index
  }
  write_trial_checkpoint(history_index_key, @json.to_json(merged).stringify())
}

///|
fn history_read_record(id : String) -> (HistoryArchiveRecord?, String) {
  let raw = read_trial_checkpoint(history_record_key(id))
  if raw.is_empty() || raw == "null" {
    return (None, "归档记录 " + id + " 缺失。")
  }
  let parsed = @json.parse(raw) catch {
    _ => return (None, "归档记录 " + id + " 的 JSON 无法解析。")
  }
  let record : HistoryArchiveRecord = @json.from_json(parsed) catch {
    _ =>
      return (
        None,
        "归档记录 " + id + " 缺少必需字段或字段类型不符。",
      )
  }
  if record.schema_version != 1 || record.id != id {
    return (
      None,
      "归档记录 " + id + " 的 schema_version 或 id 不一致。",
    )
  }
  (Some(record), "")
}

///|
fn history_write_record(record : HistoryArchiveRecord) -> Bool {
  write_trial_checkpoint(
    history_record_key(record.id),
    @json.to_json(record).stringify(),
  )
}

///|
fn history_decode_source(
  source : HistorySource,
  raw : String,
) -> (Trial?, String) {
  if raw.is_empty() || raw == "null" {
    return (None, "记录为空")
  }
  match decode_trial(source.storage, raw) {
    Some(record) => (Some(record.trial), "")
    None => {
      let parsed = @json.parse(raw) catch {
        _ => return (None, "JSON 解析失败")
      }
      let saved : SavedTrial = @json.from_json(parsed) catch {
        _ => return (None, "检查点字段缺失或类型不兼容")
      }
      if saved.version != 1 {
        return (
          None,
          "不支持的检查点版本 " + saved.version.to_string(),
        )
      }
      (
        None,
        "未通过当前协议配置与重放校验（记录可能损坏、被篡改或来源不兼容）",
      )
    }
  }
}

///|
fn history_source_token(source_key : String) -> String {
  let mut hash : Int64 = 5381L
  for index in 0..<source_key.length() {
    hash = (hash * 33L + source_key[index].to_int().to_int64()) % 2147483647L
  }
  hash.to_string()
}

///|
fn history_next_archive_id(
  index : HistoryIndexFile,
  now_ms : Double,
  source_key : String,
) -> String {
  let base = "h" +
    @double.floor(now_ms).to_int64().to_string() +
    "-" +
    history_source_token(source_key)
  let mut id = base
  let mut suffix = 2
  while index.entries.any(entry => entry.id == id) {
    id = base + "-" + suffix.to_string()
    suffix += 1
  }
  id
}

///|
fn history_same_session(old_trial : Trial, next_trial : Trial) -> Bool {
  let old_stop = old_trial.stop_reason()
  let new_stop = next_trial.stop_reason()
  if old_stop != "" && new_stop == "" {
    return false
  }
  if next_trial.attempts.length() < old_trial.attempts.length() {
    return false
  }
  true
}

///|
fn history_record_meta(
  source : HistorySource,
  id : String,
  raw : String,
  started_at_ms : Double?,
  ended_at_ms : Double?,
  archived_at_ms : Double,
  updated_at_ms : Double,
) -> HistoryArchiveRecord {
  {
    schema_version: 1,
    id,
    source_key: source.key,
    mode: source.mode_id,
    protocol: source.protocol_id,
    protocol_version: source.protocol_version,
    build_revision: source.storage.build.revision,
    build_version: source.storage.build.artifact.map(artifact => {
      artifact.version
    }),
    build_kind: source.storage.build.artifact.map(artifact => artifact.kind),
    build_sha256: source.storage.build.artifact.map(artifact => artifact.sha256),
    slot: source.slot,
    kind: source.kind.key(),
    started_at_ms,
    ended_at_ms,
    archived_at_ms,
    updated_at_ms,
    raw,
  }
}

///|
fn history_index_entry_for(
  source : HistorySource,
  id : String,
  raw : String,
  trial : Trial,
  started_at_ms : Double?,
  ended_at_ms : Double?,
  archived_at_ms : Double,
  updated_at_ms : Double,
) -> HistoryIndexEntry {
  let session = history_session_from_trial(
    source,
    id,
    "archive",
    raw,
    trial,
    started_at_ms,
    ended_at_ms,
    Some(archived_at_ms),
  )
  {
    id,
    source_key: source.key,
    mode: source.mode_id,
    protocol: source.protocol_id,
    protocol_version: source.protocol_version,
    kind: source.kind.key(),
    slot: source.slot,
    started_at_ms,
    ended_at_ms,
    archived_at_ms,
    updated_at_ms,
    status: session.status.key(),
    valid_count: session.valid_count,
    invalid_count: session.invalid_count,
    has_threshold: session.threshold is Some(_),
    threshold_unit: session.threshold_unit,
  }
}

///|
fn history_replace_entry(
  entries : Array[HistoryIndexEntry],
  entry : HistoryIndexEntry,
) -> Array[HistoryIndexEntry] {
  let out : Array[HistoryIndexEntry] = []
  let mut replaced = false
  for item in entries {
    if item.id == entry.id {
      out.push(entry)
      replaced = true
    } else {
      out.push(item)
    }
  }
  if !replaced {
    out.push(entry)
  }
  out
}

///|
fn history_archive_plan(
  index : HistoryIndexFile,
  source : HistorySource,
  raw : String,
  trial : Trial,
  now_ms : Double,
  live : Bool,
  existing : HistoryIndexEntry?,
  existing_trial : Trial?,
) -> (HistoryIndexFile, HistoryArchiveRecord) {
  let mut reuse = false
  match (existing, existing_trial) {
    (Some(_), Some(old_trial)) if history_same_session(old_trial, trial) =>
      reuse = true
    _ => ()
  }
  let (id, started_at_ms, ended_at_ms, archived_at_ms) = match existing {
    Some(entry) if reuse => {
      let started = entry.started_at_ms
      let ended = match entry.ended_at_ms {
        Some(value) => Some(value)
        None =>
          if live && trial.stop_reason() != "" {
            Some(now_ms)
          } else {
            None
          }
      }
      (entry.id, started, ended, entry.archived_at_ms)
    }
    _ => {
      let id = history_next_archive_id(index, now_ms, source.key)
      let started = if live { Some(now_ms) } else { None }
      let ended = if live && trial.stop_reason() != "" {
        Some(now_ms)
      } else {
        None
      }
      (id, started, ended, now_ms)
    }
  }
  let record = history_record_meta(
    source, id, raw, started_at_ms, ended_at_ms, archived_at_ms, now_ms,
  )
  let entry = history_index_entry_for(
    source, id, raw, trial, started_at_ms, ended_at_ms, archived_at_ms, now_ms,
  )
  let next_index : HistoryIndexFile = {
    schema_version: 1,
    entries: history_replace_entry(index.entries, entry),
  }
  (next_index, record)
}

///|
fn history_last_entry_for_source(
  index : HistoryIndexFile,
  source_key : String,
) -> HistoryIndexEntry? {
  let mut found : HistoryIndexEntry? = None
  for entry in index.entries {
    if entry.source_key == source_key {
      found = Some(entry)
    }
  }
  found
}

///|
fn history_archive_live_source(
  source : HistorySource,
  raw : String,
  now_ms : Double,
) -> Bool {
  if raw.is_empty() || raw == "null" {
    return false
  }
  match history_decode_source(source, raw) {
    (None, _) => return false
    (Some(trial), _) => {
      let index_read = history_read_index()
      let index = match index_read.index {
        Some(value) if index_read.problem.is_empty() => value
        _ => return false
      }
      let existing = history_last_entry_for_source(index, source.key)
      let existing_trial = match existing {
        Some(entry) =>
          match history_read_record(entry.id) {
            (Some(record), _) =>
              match history_decode_source(source, record.raw) {
                (Some(old), _) => Some(old)
                _ => None
              }
            _ => None
          }
        None => None
      }
      let (next_index, record) = history_archive_plan(
        index, source, raw, trial, now_ms, true, existing, existing_trial,
      )
      if !history_write_record(record) {
        return false
      }
      history_write_index(next_index)
    }
  }
}

///|
/// Archive one live checkpoint save keyed by its existing Lab storage key.
/// Returns false without writing when the key is unknown, the raw checkpoint
/// fails validation, or the index is unreadable (never overwrites corrupt data).
pub fn history_archive_live(
  key : String,
  raw : String,
  now_ms : Double,
) -> Bool {
  match history_source_by_key_with_raw(key, raw) {
    Some(source) => history_archive_live_source(source, raw, now_ms)
    None => false
  }
}

///|
/// Sync all known live checkpoints into the archive without inventing wall
/// times for old checkpoints. Returns index read status for diagnostics.
fn history_sync_live_checkpoints(now_ms : Double) -> HistoryIndexRead {
  let index_read = history_read_index()
  let mut current = match index_read.index {
    Some(index) if index_read.problem.is_empty() => index
    _ => return index_read
  }
  let mut failed_write = false
  for (source, raw) in history_live_entries() {
    let trial = match history_decode_source(source, raw) {
      (Some(trial), _) => trial
      _ => continue
    }
    let existing = history_last_entry_for_source(current, source.key)
    let existing_record = match existing {
      Some(entry) =>
        match history_read_record(entry.id) {
          (Some(record), _) => Some(record)
          _ => None
        }
      None => None
    }
    let same_raw = match existing_record {
      Some(record) => record.raw == raw
      None => false
    }
    if same_raw {
      continue
    }
    let existing_trial = match existing_record {
      Some(record) =>
        match history_decode_source(source, record.raw) {
          (Some(old), _) => Some(old)
          _ => None
        }
      None => None
    }
    let (next_index, record) = history_archive_plan(
      current, source, raw, trial, now_ms, false, existing, existing_trial,
    )
    if !history_write_record(record) {
      failed_write = true
      continue
    }
    current = next_index
    if !history_write_index(current) {
      failed_write = true
      break
    }
  }
  if failed_write {
    {
      index: Some(current),
      problem: "部分历史记录未能写入浏览器本地存储（容量或权限限制）。",
    }
  } else {
    { index: Some(current), problem: "", }
  }
}

///|
fn history_problem(
  problems : Array[HistoryProblem],
  key : String,
  title : String,
  detail : String,
) -> Unit {
  if problems.any(problem => problem.key == key) {
    return
  }
  problems.push({ key, title, detail, })
}

///|
/// Load the merged archive + live checkpoints for display. Valid live
/// checkpoints are first snapshotted into the archive; corrupt entries are
/// reported as explicit problems and never overwritten or deleted.
extern "js" fn history_parse_iso_ms(text : String) -> Double =
  #| text => {
  #|   const value = Date.parse(text);
  #|   return Number.isFinite(value) ? value : Number.NaN;
  #| }

///|
/// Project a validated imported history record from the backup namespace as a
/// read-only session. Quarantined originals and invalid stored imports are
/// never returned here.
fn history_imported_session(
  summary : BackupImportedSummary,
) -> (HistorySession?, String) {
  if !summary.valid {
    return (None, summary.detail)
  }
  let stored_raw = read_trial_checkpoint(summary.key)
  if stored_raw.is_empty() || stored_raw == "null" {
    return (None, "导入记录缺失")
  }
  let parsed = @json.parse(stored_raw) catch {
    _ => return (None, "导入记录不是有效 JSON")
  }
  guard backup_json_object(parsed) is Some(map) else {
    return (None, "导入记录顶层不是对象")
  }
  guard map.get("checkpoint") is Some(checkpoint) else {
    return (None, "导入记录缺少 checkpoint")
  }
  let checkpoint_raw = checkpoint.stringify()
  let saved : SavedTrial = @json.from_json(checkpoint) catch {
    _ => return (None, "导入检查点结构无法读取")
  }
  let trial = saved.trial
  let mode = backup_mode_of_trial(trial)
  let build = trial.plan.source.build()
  guard backup_build_known(build) else {
    return (None, "导入记录来源 Science 构建不在当前支持范围")
  }
  guard backup_build_supported(mode, build) else {
    return (None, "导入记录模式与 Science 构建不兼容")
  }
  let storage = backup_storage_for_trial(mode, saved.slot, build, trial)
  guard decode_trial(storage, checkpoint_raw) is Some(_) else {
    return (None, "导入检查点未通过当前校验")
  }
  let source = history_source_for_storage(storage)
  let stored_source_key = match map.get("storage_key") {
    Some(Json::String(text)) if !text.is_empty() => text
    _ => source.key
  }
  let source = { ..source, key: stored_source_key, }
  let imported_at = match map.get("imported_at") {
    Some(Json::String(text)) => text
    _ => ""
  }
  let parsed_ms = history_parse_iso_ms(imported_at)
  let archived_at_ms = if parsed_ms.is_finite() {
    Some(parsed_ms)
  } else {
    None
  }
  (
    Some(
      history_session_from_trial(
        source,
        "import:" + summary.record_id,
        "imported",
        checkpoint_raw,
        trial,
        None,
        None,
        archived_at_ms,
      ),
    ),
    "",
  )
}

///|
fn history_bootstrap(now_ms : Double) -> HistorySnapshot {
  let problems : Array[HistoryProblem] = []
  let sync_read = history_sync_live_checkpoints(now_ms)
  let index_corrupt = sync_read.index is None
  let sessions : Array[HistorySession] = []
  if sync_read.index is Some(index) && sync_read.problem == "" {
    for entry in index.entries {
      match history_read_record(entry.id) {
        (Some(record), _) =>
          match history_storage_from_record(record) {
            Some(storage) => {
              let source = history_source_for_storage(storage)
              match history_decode_source(source, record.raw) {
                (Some(trial), _) =>
                  sessions.push(
                    history_session_from_trial(
                      source,
                      record.id,
                      "archive",
                      record.raw,
                      trial,
                      record.started_at_ms,
                      record.ended_at_ms,
                      Some(record.archived_at_ms),
                    ),
                  )
                (None, reason) =>
                  history_problem(
                    problems,
                    "record:" + record.id,
                    "损坏的归档记录",
                    "归档记录 " +
                    record.id +
                    "（来源键 " +
                    record.source_key +
                    "）：" +
                    reason,
                  )
              }
            }
            None =>
              history_problem(
                problems,
                "record:" + record.id,
                "无法识别的归档记录",
                "归档记录 " +
                record.id +
                " 的来源信息无法重建校验配置。",
              )
          }
        (None, reason) =>
          history_problem(
            problems,
            "record:" + entry.id,
            "缺失或损坏的归档记录",
            "索引项 " +
            entry.id +
            "（来源键 " +
            entry.source_key +
            "）：" +
            reason,
          )
      }
    }
  } else {
    history_problem(
      problems,
      "index",
      "历史索引损坏",
      if sync_read.problem.is_empty() {
        "历史索引损坏，原索引未覆盖。当前直接读取现有检查点。"
      } else {
        sync_read.problem
      },
    )
  }
  // Include validated read-only imported records from the backup namespace.
  // Duplicate keys cannot exist, and invalid/quarantined records never enter
  // the session list, threshold statistics or trend groups.
  for summary in backup_imported_records(backup_local_store()) {
    match history_imported_session(summary) {
      (Some(session), _) =>
        if !sessions.any(item => item.id == session.id) {
          sessions.push(session)
        }
      (None, reason) =>
        history_problem(
          problems,
          summary.key,
          "无法读取的导入记录",
          summary.key + "：" + reason,
        )
    }
  }
  // Check every known live key for corruption and, when the index could not be
  // read, still display valid live checkpoints read-only.
  for (source, raw) in history_live_entries() {
    match history_decode_source(source, raw) {
      (Some(trial), _) =>
        if index_corrupt {
          sessions.push(
            history_session_from_trial(
              source,
              "live:" + source.key,
              "checkpoint",
              raw,
              trial,
              None,
              None,
              None,
            ),
          )
        }
      (None, reason) =>
        history_problem(
          problems,
          "live:" + source.key,
          "损坏的本地记录",
          "本地键 " +
          source.key +
          "：" +
          reason +
          "。原值保留，未被修改。",
        )
    }
  }
  { sessions, problems, index_corrupt, }
}
