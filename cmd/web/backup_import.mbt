///|
#derive(Eq, Debug)
pub enum BackupRecordState {
  BackupImportable
  BackupExisting
  BackupDuplicate
  BackupConflict
  BackupUnsupported
  BackupCorrupt
}

///|
pub fn BackupRecordState::label(self : BackupRecordState) -> String {
  match self {
    BackupImportable => "可导入"
    BackupExisting => "已存在"
    BackupDuplicate => "重复记录"
    BackupConflict => "冲突"
    BackupUnsupported => "不支持"
    BackupCorrupt => "损坏"
  }
}

///|
fn BackupRecordState::code_name(self : BackupRecordState) -> String {
  match self {
    BackupImportable => "importable"
    BackupExisting => "existing"
    BackupDuplicate => "duplicate"
    BackupConflict => "conflict"
    BackupUnsupported => "unsupported"
    BackupCorrupt => "corrupt"
  }
}

///|
priv struct BackupValidated {
  record_id : String
  checkpoint_json : String
  checkpoint_value : Json
  result : Json
  protocol : String
  mode : String
  protocol_version : Int32?
  slot_name : String
  source_json : Json
  source_label : String
  storage_key : String
  attempts : Int32
  valid_count : Int32
  invalid_count : Int32
  stop_reason : String
  threshold : Double?
  threshold_reason : String
  threshold_unit : String
  completed : Bool
  requires_recalibration : Bool
  config_json : Json?
}

///|
priv enum BackupCheck {
  BackupAccepted(BackupValidated)
  BackupRejected(Bool, String, String)
}

///|
fn backup_source_matches(expected : Json, claimed : Json) -> Bool {
  match (backup_json_object(expected), backup_json_object(claimed)) {
    (Some(exp), Some(act)) => {
      for (key, value) in exp {
        let actual = match act.get(key) {
          Some(found) => found
          None => Json::null()
        }
        if !backup_json_close(value, actual) {
          return false
        }
      }
      for (key, value) in act {
        if !exp.contains(key) {
          match value {
            Json::Null => ()
            _ => return false
          }
        }
      }
      true
    }
    _ => false
  }
}

///|
fn backup_optional_entry_string(
  map : Map[String, Json],
  key : String,
) -> Result[String?, String] {
  match map.get(key) {
    None => Ok(None)
    Some(Json::String(text)) => Ok(Some(text))
    Some(_) => Err("field \{key} must be a string")
  }
}

///|
fn backup_optional_entry_int(
  map : Map[String, Json],
  key : String,
) -> Result[Int32?, String] {
  match map.get(key) {
    None => Ok(None)
    Some(value) =>
      match backup_json_int(value) {
        Some(number) => Ok(Some(number))
        None => Err("field \{key} must be an integer")
      }
  }
}

///|
fn backup_reject_metadata(error : String) -> BackupCheck {
  BackupRejected(false, "corrupt_metadata", error)
}

///|
fn backup_validate_entry(
  checkpoint_value : Json,
  entry : Map[String, Json]?,
  require_result : Bool,
) -> BackupCheck {
  let mut export_version : Int32? = None
  let mut wrapper_protocol : String? = None
  let mut wrapper_result : Json? = None
  let mut wrapper_slot : String? = None
  let mut wrapper_mode : String? = None
  let mut wrapper_protocol_version : Int32? = None
  let mut wrapper_source : Json? = None
  let mut wrapper_unit : String? = None
  if entry is Some(map) {
    match backup_optional_entry_string(map, "protocol") {
      Ok(value) => wrapper_protocol = value
      Err(message) => return backup_reject_metadata(message)
    }
    match backup_optional_entry_int(map, "export_version") {
      Ok(value) => export_version = value
      Err(message) => return backup_reject_metadata(message)
    }
    match backup_optional_entry_int(map, "protocol_version") {
      Ok(value) => wrapper_protocol_version = value
      Err(message) => return backup_reject_metadata(message)
    }
    match backup_optional_entry_string(map, "slot") {
      Ok(value) => wrapper_slot = value
      Err(message) => return backup_reject_metadata(message)
    }
    match backup_optional_entry_string(map, "mode") {
      Ok(value) => wrapper_mode = value
      Err(message) => return backup_reject_metadata(message)
    }
    match backup_optional_entry_string(map, "threshold_unit") {
      Ok(value) => wrapper_unit = value
      Err(message) => return backup_reject_metadata(message)
    }
    match map.get("result") {
      Some(value) => wrapper_result = Some(value)
      None => ()
    }
    match map.get("source") {
      Some(value) => wrapper_source = Some(value)
      None => ()
    }
  }
  match export_version {
    Some(version) =>
      if version > 1 {
        return BackupRejected(
          true,
          "unsupported_export_version",
          "导出格式版本 \{version} 高于当前支持的版本 1。",
        )
      } else if version != 1 {
        return BackupRejected(
          false, "corrupt_export_version", "导出格式版本必须为正整数。",
        )
      }
    None => ()
  }
  if require_result && wrapper_result is None {
    return BackupRejected(
      false, "corrupt_missing_result", "导出文档缺少 result 对象，记录不完整。",
    )
  }
  guard backup_json_object(checkpoint_value) is Some(checkpoint_map) else {
    return BackupRejected(
      false, "corrupt_record_shape", "checkpoint 必须是对象。",
    )
  }
  match checkpoint_map.get("version") {
    Some(value) =>
      match backup_json_int(value) {
        Some(1) => ()
        Some(number) if number > 1 =>
          return BackupRejected(
            true,
            "unsupported_checkpoint_version",
            "检查点版本 \{number} 高于当前支持的版本 1。",
          )
        _ =>
          return BackupRejected(
            false, "corrupt_checkpoint_version", "检查点版本必须为 1。",
          )
      }
    None =>
      return BackupRejected(
        false, "corrupt_record_shape", "checkpoint 缺少 version 字段。",
      )
  }
  match checkpoint_map.get("slot") {
    Some(Json::String("SessionA")) | Some(Json::String("SessionB")) => ()
    _ =>
      return BackupRejected(
        false, "corrupt_record_shape", "checkpoint.slot 必须为 SessionA 或 SessionB。",
      )
  }
  guard checkpoint_map.get("trial") is Some(trial_value) &&
    backup_json_object(trial_value) is Some(trial_map) else {
    return BackupRejected(
      false, "corrupt_record_shape", "checkpoint 缺少 trial 对象。",
    )
  }
  match trial_map.get("attempts") {
    Some(value) =>
      match backup_json_array(value) {
        Some(items) =>
          if items.length() > backup_max_attempts_per_record {
            return BackupRejected(
              false,
              "limit_attempts",
              "单条记录包含 \{items.length()} 次尝试，超过上限 \{backup_max_attempts_per_record}。",
            )
          }
        None =>
          return BackupRejected(
            false, "corrupt_record_shape", "trial.attempts 必须是数组。",
          )
      }
    None =>
      return BackupRejected(
        false, "corrupt_record_shape", "trial 缺少 attempts 字段。",
      )
  }
  // Classify an unknown future triplet protocol before strict decoding.
  match trial_map.get("plan") {
    Some(plan_value) =>
      match backup_json_object(plan_value) {
        Some(plan_map) =>
          match plan_map.get("triplet") {
            Some(Json::Object(triplet_map)) =>
              match triplet_map.get("protocol") {
                Some(Json::String(name)) =>
                  if !backup_triplet_protocol_names().contains(name) {
                    return BackupRejected(
                      true,
                      "unsupported_protocol",
                      "未知的三图协议：\{name}。",
                    )
                  }
                Some(_) =>
                  return BackupRejected(
                    false, "corrupt_record_shape", "triplet.protocol 必须是字符串。",
                  )
                None => ()
              }
            Some(Json::Null) | None => ()
            Some(_) =>
              return BackupRejected(
                false, "corrupt_record_shape", "plan.triplet 必须是对象或 null。",
              )
          }
        None => ()
      }
    None => ()
  }
  let record : SavedTrial = @json.from_json(checkpoint_value) catch {
    _ =>
      return BackupRejected(
        false, "corrupt_record_shape", "检查点字段或类型不符合版本 1 记录结构。",
      )
  }
  guard record.version == 1 else {
    return BackupRejected(
      false, "corrupt_checkpoint_version", "检查点版本必须为 1。",
    )
  }
  let mode = backup_mode_of_trial(record.trial)
  let protocol = mode.backup_protocol()
  let mode_name = mode.backup_name()
  match wrapper_protocol {
    Some(value) =>
      if !backup_protocol_id_known(value) {
        return BackupRejected(
          true,
          "unsupported_protocol",
          "未知协议标识：\{value}。",
        )
      } else if value != protocol {
        return BackupRejected(
          false,
          "corrupt_protocol_mismatch",
          "导出协议 \{value} 与检查点协议 \{protocol} 不一致。",
        )
      }
    None => ()
  }
  match wrapper_mode {
    Some(value) =>
      if value != mode_name {
        return BackupRejected(
          false,
          "corrupt_mode_mismatch",
          "导出模式 \{value} 与检查点模式 \{mode_name} 不一致。",
        )
      }
    None => ()
  }
  match wrapper_slot {
    Some(value) =>
      if value != record.slot.name() {
        return BackupRejected(
          false,
          "corrupt_slot_mismatch",
          "导出槽位 \{value} 与检查点槽位 \{record.slot.name()} 不一致。",
        )
      }
    None => ()
  }
  let expected_protocol_version : Int32? = match mode {
    Triplet(_) => Some(triplet_protocol_version)
    _ => None
  }
  if record.protocol_version != expected_protocol_version {
    match (record.protocol_version, expected_protocol_version) {
      (Some(got), Some(want)) if got > want =>
        return BackupRejected(
          true,
          "unsupported_protocol_version",
          "协议版本 \{got} 高于当前支持的版本 \{want}。",
        )
      _ =>
        return BackupRejected(
          false, "corrupt_protocol_version_mismatch", "检查点 protocol_version 与协议要求不一致。",
        )
    }
  }
  match wrapper_protocol_version {
    Some(value) =>
      match expected_protocol_version {
        Some(want) if value == want => ()
        Some(want) if value > want =>
          return BackupRejected(
            true,
            "unsupported_protocol_version",
            "导出的协议版本 \{value} 高于当前支持的版本 \{want}。",
          )
        _ =>
          return BackupRejected(
            false, "corrupt_protocol_version_mismatch", "导出 protocol_version 与协议要求不一致。",
          )
      }
    None => ()
  }
  let build = record.trial.plan.source.build()
  if !backup_build_known(build) {
    let future_version = match build.artifact {
      Some(artifact) =>
        artifact.version != "0.2.0" &&
        artifact.version != "0.3.0" &&
        artifact.version != "0.4.0" &&
        artifact.version != "0.5.0" &&
        artifact.version != "0.6.0" &&
        artifact.version != "0.6.1"
      None => false
    }
    if future_version {
      return BackupRejected(
        true,
        "unsupported_science_version",
        "来源 Science 版本 \{backup_build_label(build)} 不在支持范围内。",
      )
    }
    return BackupRejected(
      true,
      "unsupported_science_source",
      "无法确认来源 Science 构建 \{backup_build_label(build)}。",
    )
  }
  if !backup_build_supported(mode, build) {
    return BackupRejected(
      true,
      "unsupported_science_source",
      "该模式不支持来源构建 \{backup_build_label(build)}。",
    )
  }
  let storage = backup_storage_for_trial(mode, record.slot, build, record.trial)
  let canonical_value : Json = @json.to_json(record)
  let canonical_json = canonical_value.stringify()
  guard decode_trial(storage, canonical_json) is Some(decoded) else {
    return BackupRejected(
      false, "checkpoint_invalid", "检查点未通过计划、阶梯重放、校准或尝试记录一致性校验。",
    )
  }
  let trial = decoded.trial
  if entry is Some(map) &&
    map.get("storage_key") is Some(claimed) &&
    claimed != @json.to_json(storage.key()) {
    return BackupRejected(
      false, "corrupt_storage_key", "原存储键与检查点来源、槽位或配置不一致。",
    )
  }
  let expected_result = backup_expected_result_json(decoded.slot, trial)
  match wrapper_result {
    Some(actual) =>
      match backup_check_result_against(expected_result, actual, build) {
        Some(detail) => return BackupRejected(false, "result_mismatch", detail)
        None => ()
      }
    None => ()
  }
  match wrapper_source {
    Some(claimed) =>
      if !backup_source_matches(
          backup_source_summary(trial.plan.source),
          claimed,
        ) {
        return BackupRejected(
          false, "corrupt_source_mismatch", "来源摘要与检查点中的来源字段不一致。",
        )
      }
    None => ()
  }
  let unit = trial_threshold_unit(trial)
  match wrapper_unit {
    Some(value) =>
      if value != unit {
        return BackupRejected(
          false,
          "corrupt_unit_mismatch",
          "阈值单位 \{value} 与协议单位 \{unit} 不一致。",
        )
      }
    None => ()
  }
  let result_map = backup_json_object(expected_result).unwrap_or(Map([]))
  let threshold : Double? = match result_map.get("threshold") {
    Some(value) => backup_json_number(value)
    None => None
  }
  let threshold_reason = match result_map.get("threshold_reason") {
    Some(Json::String(text)) => text
    _ => trial.threshold_reason()
  }
  let completed = trial.stopped == Some(true) ||
    (trial.stage == Complete && trial.next_plan is None)
  let config_json : Json? = match trial_session_config(trial) {
    Some(config) => Some(@json.to_json(config))
    None => None
  }
  if entry is Some(map) &&
    map.get("config") is Some(claimed) &&
    !backup_json_close(config_json.unwrap_or(Json::null()), claimed) {
    return BackupRejected(
      false, "corrupt_config", "阶梯配置与检查点不一致。",
    )
  }
  BackupAccepted({
    record_id: backup_record_id(canonical_json),
    checkpoint_json: canonical_json,
    checkpoint_value: canonical_value,
    result: expected_result,
    protocol,
    mode: mode_name,
    protocol_version: record.protocol_version,
    slot_name: same_slot_name(decoded.slot),
    source_json: backup_source_summary(trial.plan.source),
    source_label: backup_build_label(build),
    storage_key: storage.key(),
    attempts: trial.attempts.length(),
    valid_count: trial.accepted_responses,
    invalid_count: trial.attempts.length() - trial.accepted_responses,
    stop_reason: trial.stop_reason(),
    threshold,
    threshold_reason,
    threshold_unit: unit,
    completed,
    requires_recalibration: !completed,
    config_json,
  })
}

///|
fn same_slot_name(slot : SessionSlot) -> String {
  slot.name()
}

///|
#derive(Eq)
pub struct BackupRecordPreview {
  index : Int32
  record_id : String
  document_kind : String
  state : BackupRecordState
  code : String
  detail : String
  protocol : String
  mode : String
  protocol_version : Int32?
  slot : String
  source : String
  attempts : Int32
  valid_count : Int32
  invalid_count : Int32
  stop_reason : String
  threshold : Double?
  threshold_reason : String
  threshold_unit : String
  completed : Bool
  requires_recalibration : Bool
  checkpoint_json : String?
  stored_template : String?
  record_json : String
}

///|
/// Human-readable amount for previews and result summaries.
fn backup_record_state_count(
  records : Array[BackupRecordPreview],
  state : BackupRecordState,
) -> Int32 {
  let mut count = 0
  for record in records {
    if record.state == state {
      count += 1
    }
  }
  count
}

///|
#derive(Eq)
pub struct BackupPreview {
  ok : Bool
  error_code : String
  error : String
  document_kind : String
  backup_version : String
  created_at : String
  app_version : String
  total : Int32
  importable : Int32
  existing : Int32
  duplicate : Int32
  conflict : Int32
  unsupported : Int32
  corrupt : Int32
  can_commit : Bool
  records : Array[BackupRecordPreview]
}

///|
fn backup_empty_preview() -> BackupPreview {
  {
    ok: false,
    error_code: "",
    error: "",
    document_kind: "",
    backup_version: "",
    created_at: "",
    app_version: "",
    total: 0,
    importable: 0,
    existing: 0,
    duplicate: 0,
    conflict: 0,
    unsupported: 0,
    corrupt: 0,
    can_commit: false,
    records: [],
  }
}

///|
fn backup_preview_file_error(
  code : String,
  detail : String,
  document_kind~ : String = "",
) -> BackupPreview {
  {
    ..backup_empty_preview(),
    ok: false,
    error_code: code,
    error: detail,
    document_kind,
  }
}

///|
fn backup_finish_preview(preview : BackupPreview) -> BackupPreview {
  let records = preview.records
  let importable = backup_record_state_count(records, BackupImportable)
  let existing = backup_record_state_count(records, BackupExisting)
  let duplicate = backup_record_state_count(records, BackupDuplicate)
  let conflict = backup_record_state_count(records, BackupConflict)
  let unsupported = backup_record_state_count(records, BackupUnsupported)
  let corrupt = backup_record_state_count(records, BackupCorrupt)
  {
    ..preview,
    total: records.length(),
    importable,
    existing,
    duplicate,
    conflict,
    unsupported,
    corrupt,
    can_commit: preview.ok && (importable > 0 || existing > 0),
  }
}

///|
fn backup_stored_record_template(validated : BackupValidated) -> String {
  let map : Map[String, Json] = Map([])
  map["import_version"] = @json.to_json(1)
  map["record_id"] = @json.to_json(validated.record_id)
  map["protocol"] = @json.to_json(validated.protocol)
  map["mode"] = @json.to_json(validated.mode)
  match validated.protocol_version {
    Some(version) => map["protocol_version"] = @json.to_json(version)
    None => ()
  }
  map["slot"] = @json.to_json(validated.slot_name)
  map["source"] = validated.source_json
  map["storage_key"] = @json.to_json(validated.storage_key)
  map["completed"] = @json.to_json(validated.completed)
  map["requires_recalibration"] = @json.to_json(
    validated.requires_recalibration,
  )
  map["attempts"] = @json.to_json(validated.attempts)
  map["valid_count"] = @json.to_json(validated.valid_count)
  map["invalid_count"] = @json.to_json(validated.invalid_count)
  map["stop_reason"] = @json.to_json(validated.stop_reason)
  match validated.threshold {
    Some(value) => map["threshold"] = @json.to_json(value)
    None => map["threshold"] = Json::null()
  }
  map["threshold_reason"] = @json.to_json(validated.threshold_reason)
  map["threshold_unit"] = @json.to_json(validated.threshold_unit)
  map["result"] = validated.result
  match validated.config_json {
    Some(config) => map["config"] = config
    None => ()
  }
  map["imported_at"] = @json.to_json("")
  map["checkpoint"] = validated.checkpoint_value
  Json::object(map).stringify()
}

///|
fn backup_stored_checkpoint_matches(
  raw : String,
  validated : BackupValidated,
) -> Bool {
  let parsed = @json.parse(raw) catch { _ => return false }
  match backup_json_object(parsed) {
    Some(map) =>
      match map.get("checkpoint") {
        Some(checkpoint) =>
          backup_json_close(checkpoint, validated.checkpoint_value)
        None => false
      }
    None => false
  }
}

///|
fn backup_guess_record_metadata(
  map : Map[String, Json],
) -> (String, String, String) {
  let protocol = match map.get("protocol") {
    Some(Json::String(text)) => text
    _ => ""
  }
  let slot = match map.get("slot") {
    Some(Json::String(text)) => text
    _ =>
      match map.get("checkpoint") {
        Some(Json::Object(checkpoint)) =>
          match checkpoint.get("slot") {
            Some(Json::String(text)) => text
            _ => ""
          }
        _ => ""
      }
  }
  let mode = match map.get("mode") {
    Some(Json::String(text)) => text
    _ => ""
  }
  (protocol, mode, slot)
}

///|
fn backup_preview_record_from_checkpoint(
  index : Int32,
  checkpoint_value : Json,
  entry : Map[String, Json]?,
  require_result : Bool,
  record_json : String,
  document_kind : String,
  store : BackupStore,
  seen_ids : Map[String, Int32],
) -> BackupRecordPreview {
  let fallback_map = match entry {
    Some(map) => map
    None =>
      match backup_json_object(checkpoint_value) {
        Some(map) => map
        None => Map([])
      }
  }
  let (guess_protocol, guess_mode, guess_slot) = backup_guess_record_metadata(
    fallback_map,
  )
  match backup_validate_entry(checkpoint_value, entry, require_result) {
    BackupAccepted(validated) => {
      let state = match seen_ids.get(validated.record_id) {
        Some(_) => BackupDuplicate
        None => {
          seen_ids[validated.record_id] = index
          match
            backup_store_read(
              store,
              backup_history_prefix + validated.record_id,
            ) {
            Some(raw) =>
              if backup_stored_checkpoint_matches(raw, validated) {
                BackupExisting
              } else {
                BackupConflict
              }
            None => BackupImportable
          }
        }
      }
      let detail = match state {
        BackupImportable =>
          if validated.completed {
            "已通过结构、协议与阶梯重放校验；将以只读历史导入。"
          } else {
            "检查点未完成；将以只读历史保留，续跑必须在当前构建重新校准，不会绕过校准要求。"
          }
        BackupExisting => "相同记录已在本地历史中，不会覆盖。"
        BackupDuplicate => "同一备份中较早位置已包含相同记录。"
        BackupConflict =>
          "相同标识的本地记录内容不同，默认不覆盖。"
        _ => ""
      }
      {
        index,
        record_id: validated.record_id,
        document_kind,
        state,
        code: state.code_name(),
        detail,
        protocol: validated.protocol,
        mode: validated.mode,
        protocol_version: validated.protocol_version,
        slot: validated.slot_name,
        source: validated.source_label,
        attempts: validated.attempts,
        valid_count: validated.valid_count,
        invalid_count: validated.invalid_count,
        stop_reason: validated.stop_reason,
        threshold: validated.threshold,
        threshold_reason: validated.threshold_reason,
        threshold_unit: validated.threshold_unit,
        completed: validated.completed,
        requires_recalibration: validated.requires_recalibration,
        checkpoint_json: Some(validated.checkpoint_json),
        stored_template: Some(backup_stored_record_template(validated)),
        record_json,
      }
    }
    BackupRejected(unsupported, code, detail) => {
      let record_id = backup_record_id(record_json)
      {
        index,
        record_id,
        document_kind,
        state: if unsupported {
          BackupUnsupported
        } else {
          BackupCorrupt
        },
        code,
        detail,
        protocol: guess_protocol,
        mode: guess_mode,
        protocol_version: None,
        slot: guess_slot,
        source: "",
        attempts: 0,
        valid_count: 0,
        invalid_count: 0,
        stop_reason: "",
        threshold: None,
        threshold_reason: "",
        threshold_unit: "",
        completed: false,
        requires_recalibration: true,
        checkpoint_json: None,
        stored_template: None,
        record_json,
      }
    }
  }
}

///|
fn backup_preview_record_entry(
  index : Int32,
  entry_value : Json,
  store : BackupStore,
  seen_ids : Map[String, Int32],
) -> BackupRecordPreview {
  let record_json = entry_value.stringify()
  match backup_json_object(entry_value) {
    Some(map) => {
      let kind = match map.get("record_kind") {
        Some(Json::String(text)) => text
        _ =>
          match map.get("kind") {
            Some(Json::String(text)) => text
            _ => ""
          }
      }
      if kind == "runtime_state" || map.contains("runtime_state") {
        let record_id = backup_record_id(record_json)
        return {
          index,
          record_id,
          document_kind: "runtime_state",
          state: BackupUnsupported,
          code: "unsupported_runtime_state",
          detail: "当前页面运行时状态不是训练记录或备份，不能作为可恢复记录导入。",
          protocol: "",
          mode: "",
          protocol_version: None,
          slot: "",
          source: "",
          attempts: 0,
          valid_count: 0,
          invalid_count: 0,
          stop_reason: "",
          threshold: None,
          threshold_reason: "",
          threshold_unit: "",
          completed: false,
          requires_recalibration: true,
          checkpoint_json: None,
          stored_template: None,
          record_json,
        }
      }
      match map.get("checkpoint") {
        Some(checkpoint) =>
          backup_preview_record_from_checkpoint(
            index,
            checkpoint,
            Some(map),
            false,
            record_json,
            "backup_record",
            store,
            seen_ids,
          )
        None =>
          if map.contains("version") &&
            map.contains("slot") &&
            map.contains("trial") {
            backup_preview_record_from_checkpoint(
              index,
              entry_value,
              None,
              false,
              record_json,
              "checkpoint",
              store,
              seen_ids,
            )
          } else if map.get("raw") is Some(Json::String(raw)) {
            let record_id = backup_record_id(raw)
            {
              index,
              record_id,
              document_kind: "opaque_raw",
              state: BackupUnsupported,
              code: "opaque_raw",
              detail: "此前未验证的原始记录；导入时只保留原件，不作为有效历史。",
              protocol: "",
              mode: "",
              protocol_version: None,
              slot: "",
              source: "",
              attempts: 0,
              valid_count: 0,
              invalid_count: 0,
              stop_reason: "",
              threshold: None,
              threshold_reason: "",
              threshold_unit: "",
              completed: false,
              requires_recalibration: true,
              checkpoint_json: None,
              stored_template: None,
              record_json: raw,
            }
          } else {
            let record_id = backup_record_id(record_json)
            {
              index,
              record_id,
              document_kind: "unknown",
              state: BackupCorrupt,
              code: "corrupt_record_shape",
              detail: "记录既不是检查点，也不是导出或备份条目。",
              protocol: "",
              mode: "",
              protocol_version: None,
              slot: "",
              source: "",
              attempts: 0,
              valid_count: 0,
              invalid_count: 0,
              stop_reason: "",
              threshold: None,
              threshold_reason: "",
              threshold_unit: "",
              completed: false,
              requires_recalibration: true,
              checkpoint_json: None,
              stored_template: None,
              record_json,
            }
          }
      }
    }
    None => {
      let record_id = backup_record_id(record_json)
      {
        index,
        record_id,
        document_kind: "unknown",
        state: BackupCorrupt,
        code: "corrupt_record_shape",
        detail: "记录必须是 JSON 对象。",
        protocol: "",
        mode: "",
        protocol_version: None,
        slot: "",
        source: "",
        attempts: 0,
        valid_count: 0,
        invalid_count: 0,
        stop_reason: "",
        threshold: None,
        threshold_reason: "",
        threshold_unit: "",
        completed: false,
        requires_recalibration: true,
        checkpoint_json: None,
        stored_template: None,
        record_json,
      }
    }
  }
}

///|
fn backup_preview_quarantine_entry(
  index : Int32,
  raw : String,
  store : BackupStore,
  seen_ids : Map[String, Int32],
) -> BackupRecordPreview {
  let record_id = backup_record_id(raw)
  let state = match seen_ids.get(record_id) {
    Some(_) => BackupDuplicate
    None => {
      seen_ids[record_id] = index
      match backup_store_read(store, backup_opaque_prefix + record_id) {
        Some(_) => BackupExisting
        None => BackupUnsupported
      }
    }
  }
  {
    index,
    record_id,
    document_kind: "opaque_raw",
    state,
    code: "opaque_raw",
    detail: "备份中保留的未验证原始记录；导入时只保留原件，不作为有效历史。",
    protocol: "",
    mode: "",
    protocol_version: None,
    slot: "",
    source: "",
    attempts: 0,
    valid_count: 0,
    invalid_count: 0,
    stop_reason: "",
    threshold: None,
    threshold_reason: "",
    threshold_unit: "",
    completed: false,
    requires_recalibration: true,
    checkpoint_json: None,
    stored_template: None,
    record_json: raw,
  }
}

///|
/// Read-only parse and validation preview. Never writes to `store`.
pub fn backup_preview(input : String, store : BackupStore) -> BackupPreview {
  if input.length() > backup_max_chars {
    return backup_preview_file_error(
      "limit_file_size",
      "文件内容长度 \{input.length()} 超过上限 \{backup_max_chars} 字符，请拆分或导出更小的备份。",
    )
  }
  if input.trim().is_empty() {
    return backup_preview_file_error(
      "corrupt_json", "文件为空，无法解析 JSON。",
    )
  }
  let parsed = @json.parse(input) catch {
    _ =>
      return backup_preview_file_error(
        "corrupt_json", "无法解析 JSON。文件可能损坏或不是 GaborSight 备份。",
      )
  }
  guard backup_json_object(parsed) is Some(map) else {
    return backup_preview_file_error(
      "corrupt_shape", "备份顶层必须是 JSON 对象。",
    )
  }
  match map.get("format") {
    Some(Json::String(format)) => {
      if format != backup_format_name {
        if format == "gabor-sight-runtime-state" {
          return backup_preview_file_error(
            "unsupported_runtime_state",
            "当前页面运行时状态不是备份，不能作为可恢复记录导入。",
            document_kind="runtime_state",
          )
        }
        return backup_preview_file_error(
          "unsupported_format",
          "未知的备份格式标识：\{format}。",
        )
      }
      let backup_version = match map.get("backup_version") {
        Some(value) =>
          match backup_json_int(value) {
            Some(1) => 1
            Some(number) if number > 1 =>
              return backup_preview_file_error(
                "unsupported_backup_version",
                "备份格式版本 \{number} 高于当前支持的版本 1，未读取任何记录。",
                document_kind="history_backup",
              )
            _ =>
              return backup_preview_file_error(
                "corrupt_backup_version",
                "backup_version 必须为 1。",
                document_kind="history_backup",
              )
          }
        None =>
          return backup_preview_file_error(
            "corrupt_shape",
            "备份缺少 backup_version 字段。",
            document_kind="history_backup",
          )
      }
      let _ = backup_version
      let created_at = match map.get("created_at") {
        Some(Json::String(text)) => text
        _ => ""
      }
      let app_version = match map.get("app_version") {
        Some(Json::String(text)) => text
        _ => ""
      }
      match map.get("kind") {
        Some(Json::String("runtime_state")) =>
          return backup_preview_file_error(
            "unsupported_runtime_state",
            "当前页面运行时状态不是备份，不能作为可恢复记录导入。",
            document_kind="runtime_state",
          )
        Some(Json::String(_)) | None => ()
        Some(_) =>
          return backup_preview_file_error(
            "corrupt_shape",
            "备份 kind 必须是字符串。",
            document_kind="history_backup",
          )
      }
      let entries = match map.get("records") {
        Some(value) =>
          match backup_json_array(value) {
            Some(items) => items
            None =>
              return backup_preview_file_error(
                "corrupt_shape",
                "备份缺少 records 数组。",
                document_kind="history_backup",
              )
          }
        None =>
          return backup_preview_file_error(
            "corrupt_shape",
            "备份缺少 records 数组。",
            document_kind="history_backup",
          )
      }
      let quarantine_entries : Array[Json] = []
      match map.get("quarantine") {
        Some(value) =>
          match backup_json_array(value) {
            Some(items) =>
              for item in items {
                quarantine_entries.push(item)
              }
            None =>
              return backup_preview_file_error(
                "corrupt_shape",
                "备份 quarantine 必须是数组。",
                document_kind="history_backup",
              )
          }
        None => ()
      }
      if entries.length() + quarantine_entries.length() > backup_max_records {
        return backup_preview_file_error(
          "limit_records",
          "备份包含 \{entries.length() + quarantine_entries.length()} 条记录，超过上限 \{backup_max_records}。",
          document_kind="history_backup",
        )
      }
      let records : Array[BackupRecordPreview] = []
      let seen_ids : Map[String, Int32] = Map([])
      let mut index = 0
      for entry in entries {
        records.push(backup_preview_record_entry(index, entry, store, seen_ids))
        index += 1
      }
      for item in quarantine_entries {
        match item {
          Json::String(raw) => {
            records.push(
              backup_preview_quarantine_entry(index, raw, store, seen_ids),
            )
            index += 1
          }
          _ => {
            let raw = item.stringify()
            records.push(
              backup_preview_quarantine_entry(index, raw, store, seen_ids),
            )
            index += 1
          }
        }
      }
      backup_finish_preview({
        ..backup_empty_preview(),
        ok: true,
        document_kind: "history_backup",
        backup_version: "1",
        created_at,
        app_version,
        records,
      })
    }
    Some(_) =>
      return backup_preview_file_error(
        "corrupt_shape", "format 必须是字符串。",
      )
    None => {
      if map.contains("runtime_state") ||
        map.get("kind") is Some(Json::String("runtime_state")) ||
        (map.contains("epoch") && map.contains("calibration")) {
        return backup_preview_file_error(
          "unsupported_runtime_state",
          "当前页面运行时状态不是备份，不能作为可恢复记录导入。请使用会话导出 JSON、检查点或历史备份。",
          document_kind="runtime_state",
        )
      }
      if map.contains("checkpoint") {
        match map.get("export_version") {
          Some(value) =>
            match backup_json_int(value) {
              Some(1) => ()
              Some(number) if number > 1 =>
                return backup_preview_file_error(
                  "unsupported_export_version",
                  "导出格式版本 \{number} 高于当前支持的版本 1。",
                  document_kind="session_export",
                )
              _ =>
                return backup_preview_file_error(
                  "corrupt_export_version",
                  "export_version 必须为 1。",
                  document_kind="session_export",
                )
            }
          None => ()
        }
        let kind = if map.contains("export_version") {
          "session_export"
        } else {
          "legacy_export"
        }
        let seen_ids : Map[String, Int32] = Map([])
        let record = backup_preview_record_from_checkpoint(
          0,
          map.get("checkpoint").unwrap(),
          Some(map),
          true,
          parsed.stringify(),
          kind,
          store,
          seen_ids,
        )
        return backup_finish_preview({
          ..backup_empty_preview(),
          ok: true,
          document_kind: kind,
          backup_version: "1",
          records: [record],
        })
      }
      if map.contains("version") &&
        map.contains("slot") &&
        map.contains("trial") {
        let seen_ids : Map[String, Int32] = Map([])
        let record = backup_preview_record_from_checkpoint(
          0,
          parsed,
          None,
          false,
          parsed.stringify(),
          "checkpoint",
          store,
          seen_ids,
        )
        return backup_finish_preview({
          ..backup_empty_preview(),
          ok: true,
          document_kind: "checkpoint",
          backup_version: "1",
          records: [record],
        })
      }
      backup_preview_file_error(
        "corrupt_shape", "未识别的文件结构：既不是历史备份，也不是单次会话导出或检查点。",
      )
    }
  }
}

///|
#derive(Eq)
pub struct BackupCommitOutcome {
  record_id : String
  action : String
  detail : String
}

///|
#derive(Eq)
pub struct BackupCommitResult {
  ok : Bool
  imported : Int32
  existing : Int32
  quarantined : Int32
  skipped : Int32
  failed : Int32
  error : String
  outcomes : Array[BackupCommitOutcome]
  written_keys : Array[String]
}

///|
fn backup_commit_empty_result(ok : Bool, error : String) -> BackupCommitResult {
  {
    ok,
    imported: 0,
    existing: 0,
    quarantined: 0,
    skipped: 0,
    failed: 0,
    error,
    outcomes: [],
    written_keys: [],
  }
}

///|
fn backup_rollback(store : BackupStore, keys : Array[String]) -> Array[String] {
  let leftovers : Array[String] = []
  for index in 0..<keys.length() {
    let key = keys[keys.length() - 1 - index]
    if !backup_store_remove(store, key) {
      leftovers.push(key)
    }
  }
  leftovers
}

///|
fn backup_stamp_imported_at(template : String, imported_at : String) -> String? {
  let parsed = @json.parse(template) catch { _ => return None }
  match backup_json_object(parsed) {
    Some(map) => {
      map["imported_at"] = @json.to_json(imported_at)
      Some(Json::object(map).stringify())
    }
    None => None
  }
}

///|
fn backup_opaque_stored_json(
  record_id : String,
  raw : String,
  reason : String,
  retained_at : String,
) -> String {
  let map : Map[String, Json] = Map([])
  map["import_version"] = @json.to_json(1)
  map["record_id"] = @json.to_json(record_id)
  map["retained_at"] = @json.to_json(retained_at)
  map["reason"] = @json.to_json(reason)
  map["raw"] = @json.to_json(raw)
  Json::object(map).stringify()
}

///|
/// Commit an accepted preview. Writes only into the imported-history and
/// opaque namespaces, never overwrites existing entries, and rolls back all
/// writes from this call if any write fails.
pub fn backup_commit(
  preview : BackupPreview,
  store : BackupStore,
  imported_at~ : String = "",
  retain_unverified~ : Bool = true,
) -> BackupCommitResult {
  if !preview.ok {
    return backup_commit_empty_result(false, preview.error)
  }
  let written_keys : Array[String] = []
  let outcomes : Array[BackupCommitOutcome] = []
  let mut imported = 0
  let mut existing = 0
  let mut quarantined = 0
  let mut skipped = 0
  let rollback_with = (message : String) => {
    let leftovers = backup_rollback(store, written_keys)
    let rolled : Array[BackupCommitOutcome] = []
    for outcome in outcomes {
      if outcome.action == "imported" || outcome.action == "quarantined" {
        rolled.push({
          record_id: outcome.record_id,
          action: "rolled_back",
          detail: if outcome.action == "imported" {
            "本次导入失败后已回滚，未保留该历史记录。"
          } else {
            "本次导入失败后已回滚，未保留该原件。"
          },
        })
      } else {
        rolled.push(outcome)
      }
    }
    {
      ok: false,
      imported: 0,
      existing: 0,
      quarantined: 0,
      skipped: 0,
      failed: 1,
      error: if leftovers.is_empty() {
        message
      } else {
        "\{message}；回滚未完成，残留键：\{leftovers.join(", ")}"
      },
      outcomes: rolled,
      written_keys: [],
    }
  }
  for record in preview.records {
    match record.state {
      BackupImportable =>
        match record.stored_template {
          Some(template) =>
            match backup_stamp_imported_at(template, imported_at) {
              Some(stored) => {
                let key = backup_history_prefix + record.record_id
                match backup_store_read(store, key) {
                  Some(stored_existing) => {
                    let parsed_existing = @json.parse(stored_existing) catch {
                      _ => Json::null()
                    }
                    let matches = match backup_json_object(parsed_existing) {
                      Some(map) =>
                        match (map.get("checkpoint"), record.checkpoint_json) {
                          (Some(checkpoint), Some(_)) => {
                            let expected = @json.parse(
                              record.checkpoint_json.unwrap(),
                            ) catch {
                              _ => Json::null()
                            }
                            backup_json_close(checkpoint, expected)
                          }
                          _ => false
                        }
                      None => false
                    }
                    if matches {
                      existing += 1
                      outcomes.push({
                        record_id: record.record_id,
                        action: "existing",
                        detail: "已存在相同记录，跳过写入。",
                      })
                    } else {
                      skipped += 1
                      outcomes.push({
                        record_id: record.record_id,
                        action: "conflict",
                        detail: "写入前检测到内容不同的同标识记录，未覆盖。",
                      })
                    }
                  }
                  None => {
                    if !backup_store_write(store, key, stored) {
                      return rollback_with(
                        "写入本地存储失败（可能配额不足或存储不可用），本次导入已回滚。",
                      )
                    }
                    written_keys.push(key)
                    if backup_store_read(store, key) != Some(stored) {
                      return rollback_with(
                        "写入本地存储后回读不一致，本次导入已回滚。",
                      )
                    }
                    imported += 1
                    outcomes.push({
                      record_id: record.record_id,
                      action: "imported",
                      detail: "已保存为只读历史记录。",
                    })
                  }
                }
              }
              None =>
                return rollback_with(
                  "无法序列化导入记录，本次导入未写入任何数据。",
                )
            }
          None =>
            return rollback_with(
              "缺少已验证检查点数据，本次导入未写入任何数据。",
            )
        }
      BackupExisting => {
        existing += 1
        outcomes.push({
          record_id: record.record_id,
          action: "existing",
          detail: "相同记录已存在，未修改存储。",
        })
      }
      BackupDuplicate => {
        skipped += 1
        outcomes.push({
          record_id: record.record_id,
          action: "duplicate",
          detail: "同一文件中的重复记录，已跳过。",
        })
      }
      BackupConflict => {
        skipped += 1
        outcomes.push({
          record_id: record.record_id,
          action: "conflict",
          detail: "同标识本地记录内容不同，默认不覆盖。",
        })
      }
      BackupUnsupported | BackupCorrupt =>
        if retain_unverified && !record.record_json.is_empty() {
          let key = backup_opaque_prefix + record.record_id
          match backup_store_read(store, key) {
            Some(_) => {
              skipped += 1
              outcomes.push({
                record_id: record.record_id,
                action: "opaque_existing",
                detail: "未验证原件此前已保留，未修改存储。",
              })
            }
            None => {
              let stored = backup_opaque_stored_json(
                record.record_id,
                record.record_json,
                record.code,
                imported_at,
              )
              if !backup_store_write(store, key, stored) {
                return rollback_with(
                  "保留原件时写入本地存储失败，本次导入已回滚。",
                )
              }
              written_keys.push(key)
              quarantined += 1
              outcomes.push({
                record_id: record.record_id,
                action: "quarantined",
                detail: "\{record.code}：无法验证为有效历史，已仅保留原始记录（不作为训练记录）。",
              })
            }
          }
        } else {
          skipped += 1
          outcomes.push({
            record_id: record.record_id,
            action: "skipped",
            detail: "无法验证或不受支持，未写入。",
          })
        }
    }
  }
  {
    ok: true,
    imported,
    existing,
    quarantined,
    skipped,
    failed: 0,
    error: if imported == 0 && existing > 0 && quarantined == 0 {
      "全部记录已存在，存储未修改。"
    } else {
      ""
    },
    outcomes,
    written_keys,
  }
}
