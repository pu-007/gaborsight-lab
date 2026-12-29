///|
fn backup_record_value(validated : BackupValidated) -> Json {
  let map : Map[String, Json] = Map([])
  map["record_kind"] = @json.to_json("checkpoint")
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
  map["checkpoint"] = validated.checkpoint_value
  Json::object(map)
}

///|
/// Validate a raw `SavedTrial` checkpoint value and build a backup record.
pub fn backup_build_record_from_checkpoint(checkpoint_value : Json) -> Json? {
  match backup_validate_entry(checkpoint_value, None, false) {
    BackupAccepted(validated) => Some(backup_record_value(validated))
    BackupRejected(_, _, _) => None
  }
}

///|
/// Validate an existing single-session export (current or legacy) and build a
/// backup record that preserves its checkpoint and recomputed result.
pub fn backup_build_record_from_export(export_value : Json) -> Json? {
  match backup_json_object(export_value) {
    Some(map) =>
      match map.get("checkpoint") {
        Some(checkpoint) =>
          match backup_validate_entry(checkpoint, Some(map), true) {
            BackupAccepted(validated) => Some(backup_record_value(validated))
            BackupRejected(_, _, _) => None
          }
        None => None
      }
    None => None
  }
}

///|
pub fn backup_build_history_document(
  records : Array[Json],
  quarantined : Array[String],
  created_at : String,
  kind~ : String = "history",
) -> String {
  let map : Map[String, Json] = Map([])
  map["format"] = @json.to_json(backup_format_name)
  map["backup_version"] = @json.to_json(backup_format_version)
  map["created_at"] = @json.to_json(created_at)
  map["app_version"] = @json.to_json(backup_app_version)
  map["kind"] = @json.to_json(kind)
  map["records"] = Json::array(records)
  if !quarantined.is_empty() {
    let items : Array[Json] = []
    for raw in quarantined {
      items.push(@json.to_json(raw))
    }
    map["quarantine"] = Json::array(items)
  }
  Json::object(map).stringify(indent=2)
}

///|
fn backup_looks_like_training_record(map : Map[String, Json]) -> Bool {
  map.contains("checkpoint") ||
  (map.contains("version") && map.contains("slot") && map.contains("trial"))
}

///|
fn backup_push_unique_record(
  records : Array[Json],
  seen : Map[String, Bool],
  validated : BackupValidated,
) -> Unit {
  if seen.get(validated.record_id) is None {
    seen[validated.record_id] = true
    records.push(backup_record_value(validated))
  }
}

///|
/// Build a versioned multi-record backup from the configured storage adapter.
/// Valid training checkpoints become backup records; parseable but invalid
/// records are kept in the `quarantine` list instead of being dropped.
/// Long-term history archive records are included in addition to live
/// checkpoints and already-imported read-only records, deduplicated by
/// checkpoint content identity.
pub fn backup_build_from_store(
  store : BackupStore,
  created_at : String,
  kind~ : String = "history",
) -> String {
  let records : Array[Json] = []
  let quarantined : Array[String] = []
  let seen : Map[String, Bool] = Map([])
  let keys = backup_store_keys(store)
  keys.sort()
  for key in keys {
    let raw = match backup_store_read(store, key) {
      Some(value) => value
      None => continue
    }
    if key.has_prefix(backup_opaque_prefix) {
      let parsed = @json.parse(raw) catch { _ => continue }
      match backup_json_object(parsed) {
        Some(map) =>
          match map.get("raw") {
            Some(Json::String(original)) => quarantined.push(original)
            _ => quarantined.push(raw)
          }
        None => quarantined.push(raw)
      }
      continue
    }
    if key.has_prefix(backup_history_prefix) {
      let parsed = @json.parse(raw) catch {
        _ => {
          quarantined.push(raw)
          continue
        }
      }
      match backup_json_object(parsed) {
        Some(map) =>
          match map.get("checkpoint") {
            Some(checkpoint) =>
              match backup_validate_entry(checkpoint, Some(map), false) {
                BackupAccepted(validated) =>
                  backup_push_unique_record(records, seen, validated)
                BackupRejected(_, _, _) => quarantined.push(raw)
              }
            None => quarantined.push(raw)
          }
        None => quarantined.push(raw)
      }
      continue
    }
    if key.has_prefix("gabor-sight:history:record:v1:") {
      let parsed = @json.parse(raw) catch {
        _ => {
          quarantined.push(raw)
          continue
        }
      }
      match backup_json_object(parsed) {
        Some(map) =>
          match map.get("raw") {
            Some(Json::String(checkpoint_raw)) =>
              match (@json.parse(checkpoint_raw) catch { _ => Json::null() }) {
                Json::Object(_) as checkpoint =>
                  match backup_validate_entry(checkpoint, None, false) {
                    BackupAccepted(validated) =>
                      backup_push_unique_record(records, seen, validated)
                    BackupRejected(_, _, _) => quarantined.push(checkpoint_raw)
                  }
                _ => quarantined.push(checkpoint_raw)
              }
            _ => quarantined.push(raw)
          }
        None => quarantined.push(raw)
      }
      continue
    }
    if !key.has_prefix("gabor-sight:") {
      continue
    }
    let parsed = @json.parse(raw) catch { _ => continue }
    match backup_json_object(parsed) {
      Some(map) =>
        if !backup_looks_like_training_record(map) {
          continue
        } else if map.contains("checkpoint") {
          match
            backup_validate_entry(
              map.get("checkpoint").unwrap(),
              Some(map),
              true,
            ) {
            BackupAccepted(validated) =>
              backup_push_unique_record(records, seen, validated)
            BackupRejected(_, _, _) => quarantined.push(raw)
          }
        } else {
          match backup_validate_entry(parsed, None, false) {
            BackupAccepted(validated) =>
              backup_push_unique_record(records, seen, validated)
            BackupRejected(_, _, _) => quarantined.push(raw)
          }
        }
      None => ()
    }
  }
  backup_build_history_document(records, quarantined, created_at, kind~)
}

///|
/// Re-export any accepted backup record, stored imported record, export
/// document or raw checkpoint using the current session JSON serializer.
/// Runtime metadata (export wrapper, recomputed result) may be added or
/// normalized; the checkpoint and recorded attempts remain unchanged.
pub fn backup_reexport_json(input : String) -> String? {
  let parsed = @json.parse(input) catch { _ => return None }
  let entry = match backup_json_object(parsed) {
    Some(map) => Some(map)
    None => return None
  }
  let validated = match entry {
    Some(map) =>
      if map.contains("checkpoint") {
        match
          backup_validate_entry(
            map.get("checkpoint").unwrap(),
            Some(map),
            false,
          ) {
          BackupAccepted(value) => value
          BackupRejected(_, _, _) => return None
        }
      } else if map.contains("version") &&
        map.contains("slot") &&
        map.contains("trial") {
        match backup_validate_entry(parsed, None, false) {
          BackupAccepted(value) => value
          BackupRejected(_, _, _) => return None
        }
      } else {
        return None
      }
    None => return None
  }
  let checkpoint_parsed = @json.parse(validated.checkpoint_json) catch {
    _ => return None
  }
  let saved : SavedTrial = @json.from_json(checkpoint_parsed) catch {
    _ => return None
  }
  Some(session_json(saved.slot, saved.trial))
}

///|
pub fn backup_reexport_stored_key(store : BackupStore, key : String) -> String? {
  match backup_store_read(store, key) {
    Some(raw) => backup_reexport_json(raw)
    None => None
  }
}

///|
#derive(Eq)
pub struct BackupImportedSummary {
  key : String
  record_id : String
  protocol : String
  mode : String
  slot : String
  completed : Bool
  requires_recalibration : Bool
  attempts : Int32
  valid_count : Int32
  invalid_count : Int32
  stop_reason : String
  threshold : Double?
  threshold_reason : String
  threshold_unit : String
  imported_at : String
  valid : Bool
  detail : String
}

///|
fn backup_imported_summary_invalid(
  key : String,
  record_id : String,
  detail : String,
) -> BackupImportedSummary {
  {
    key,
    record_id,
    protocol: "",
    mode: "",
    slot: "",
    completed: false,
    requires_recalibration: true,
    attempts: 0,
    valid_count: 0,
    invalid_count: 0,
    stop_reason: "",
    threshold: None,
    threshold_reason: "",
    threshold_unit: "",
    imported_at: "",
    valid: false,
    detail,
  }
}

///|
/// List validated imported history records from the storage adapter. Each
/// record is revalidated instead of trusting its stored summary fields.
pub fn backup_imported_records(
  store : BackupStore,
) -> Array[BackupImportedSummary] {
  let summaries : Array[BackupImportedSummary] = []
  let keys = backup_store_keys(store)
  keys.sort()
  for key in keys {
    if !key.has_prefix(backup_history_prefix) {
      continue
    }
    let raw = match backup_store_read(store, key) {
      Some(value) => value
      None => continue
    }
    let parsed = @json.parse(raw) catch {
      _ => {
        summaries.push(
          backup_imported_summary_invalid(
            key,
            key[backup_history_prefix.length():].to_owned(),
            "存储中的导入记录不是有效 JSON。",
          ),
        )
        continue
      }
    }
    match backup_json_object(parsed) {
      Some(map) => {
        let record_id = match map.get("record_id") {
          Some(Json::String(text)) => text
          _ => key[backup_history_prefix.length():].to_owned()
        }
        let imported_at = match map.get("imported_at") {
          Some(Json::String(text)) => text
          _ => ""
        }
        match map.get("checkpoint") {
          Some(checkpoint) =>
            match backup_validate_entry(checkpoint, Some(map), false) {
              BackupAccepted(validated) =>
                summaries.push({
                  key,
                  record_id,
                  protocol: validated.protocol,
                  mode: validated.mode,
                  slot: validated.slot_name,
                  completed: validated.completed,
                  requires_recalibration: validated.requires_recalibration,
                  attempts: validated.attempts,
                  valid_count: validated.valid_count,
                  invalid_count: validated.invalid_count,
                  stop_reason: validated.stop_reason,
                  threshold: validated.threshold,
                  threshold_reason: validated.threshold_reason,
                  threshold_unit: validated.threshold_unit,
                  imported_at,
                  valid: true,
                  detail: "只读历史记录；不能在当前构建续跑。",
                })
              BackupRejected(_, code, detail) =>
                summaries.push({
                  ..backup_imported_summary_invalid(
                    key,
                    record_id,
                    "\{code}: \{detail}",
                  ),
                  imported_at,
                })
            }
          None =>
            summaries.push({
              ..backup_imported_summary_invalid(
                key, record_id, "导入记录缺少 checkpoint。",
              ),
              imported_at,
            })
        }
      }
      None =>
        summaries.push(
          backup_imported_summary_invalid(
            key,
            key[backup_history_prefix.length():].to_owned(),
            "导入记录顶层不是对象。",
          ),
        )
    }
  }
  summaries
}
