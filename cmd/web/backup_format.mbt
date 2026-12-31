///|
/// Stable identifier for versioned multi-record GaborSight Lab backups.
pub let backup_format_name = "gabor-sight-backup"

///|
pub let backup_format_version = 1

///|
/// Import limits keep one file from blocking the browser event loop.
pub let backup_max_chars = 1_000_000

///|
pub let backup_max_records = 200

///|
pub let backup_max_attempts_per_record = 500

///|
/// Namespace for validated, read-only imported history records.
pub let backup_history_prefix = "gabor-sight:backup-history:v1:"

///|
/// Namespace for preserved raw records that could not be verified.
pub let backup_opaque_prefix = "gabor-sight:backup-opaque:v1:"

///|
pub let backup_app_version : String = compiled_lab_version

///|
fn backup_triplet_protocol_names() -> Array[String] {
  [
    "CenterContrast", "FlankerSpacing", "UnflankedControl", "CenterContrastFull",
    "FlankerSpacingFull", "UnflankedControlFull",
  ]
}

///|
fn backup_protocol_id_known(protocol : String) -> Bool {
  match protocol {
    "single_target_2ifc"
    | "clear_image_2ifc_linear_demo_v1"
    | "clear_image_2ifc_full_v1"
    | "moving_gabor_direction_1afc_v1"
    | "crowding_letter_array_2ifc_v1"
    | "crowding_opening_direction_4afc_v1" => true
    _ =>
      [
        CenterContrast,
        FlankerSpacing,
        UnflankedControl,
        CenterContrastFull,
        FlankerSpacingFull,
        UnflankedControlFull,
      ]
      .map(fn(protocol) { protocol.id() })
      .contains(protocol)
  }
}

///|
fn TrainingMode::backup_name(self : TrainingMode) -> String {
  match self {
    SingleTarget => "single"
    Triplet(_) => "triplet"
    ClearImage => "clear_demo"
    ClearFullImage => "clear_full"
    MovingGabor => "moving"
    Crowding => "crowding"
    CrowdingDirection => "crowding_direction"
  }
}

///|
fn TrainingMode::backup_protocol(self : TrainingMode) -> String {
  match self {
    SingleTarget => "single_target_2ifc"
    Triplet(protocol) => protocol.id()
    ClearImage => clear_protocol_id
    ClearFullImage => clear_full_protocol_id
    MovingGabor => moving_protocol_id
    Crowding => crowding_protocol_id
    CrowdingDirection => crowding_direction_protocol_id
  }
}

///|
fn backup_mode_of_trial(trial : Trial) -> TrainingMode {
  match trial.plan.triplet {
    Some(condition) => Triplet(condition.protocol)
    None =>
      if trial.plan.clear_stimulus is Some(_) {
        if trial.staircase
          .map(state => state.session is Some(_))
          .unwrap_or(false) {
          ClearFullImage
        } else {
          ClearImage
        }
      } else if trial.plan.moving is Some(_) {
        MovingGabor
      } else if trial.plan.crowding is Some(_) {
        if trial.plan.crowding_direction == Some(true) {
          CrowdingDirection
        } else {
          Crowding
        }
      } else {
        SingleTarget
      }
  }
}

///|
fn backup_build_known(build : ScienceBuild) -> Bool {
  build == single_legacy_build ||
  build == triplet_legacy_build ||
  build == training_source_build ||
  build == science_020_build ||
  uses_science_session(build)
}

///|
fn backup_build_supported(mode : TrainingMode, build : ScienceBuild) -> Bool {
  match mode {
    SingleTarget => backup_build_known(build)
    Triplet(protocol) =>
      if protocol.is_full() {
        supports_adaptive_sessions(build)
      } else {
        build != single_legacy_build && backup_build_known(build)
      }
    ClearImage => clear_build_supported(build)
    ClearFullImage => supports_adaptive_sessions(build)
    MovingGabor | Crowding =>
      build == science_040_build || supports_adaptive_sessions(build)
    CrowdingDirection => supports_adaptive_sessions(build)
  }
}

///|
fn backup_build_label(build : ScienceBuild) -> String {
  match build.artifact {
    Some(artifact) => "\{artifact.version}/\{artifact.kind}/\{artifact.sha256}"
    None =>
      match build.revision {
        Some(revision) => "source:\{revision}"
        None => "unknown"
      }
  }
}

///|
fn backup_storage_for(
  mode : TrainingMode,
  slot : SessionSlot,
  build : ScienceBuild,
) -> TrialStorage {
  match mode {
    SingleTarget => single_storage(slot, build)
    Triplet(protocol) => triplet_storage(protocol, slot, build~)
    ClearImage => { ..single_storage(slot, build), mode: ClearImage, }
    ClearFullImage =>
      {
        ..storage_for_config(
          ClearFull,
          slot,
          build,
          default_config_for(ClearFull, slot),
        ),
        mode: ClearFullImage,
      }
    MovingGabor => moving_storage(slot, build)
    Crowding => crowding_storage(slot, build)
    CrowdingDirection => crowding_direction_storage(slot, build)
  }
}

///|
/// Storage identity for a validated checkpoint, including a custom
/// configuration snapshot. Default records keep the historical key and
/// interpretation; customized records carry their fingerprint in the key.
fn backup_storage_for_trial(
  mode : TrainingMode,
  slot : SessionSlot,
  build : ScienceBuild,
  trial : Trial,
) -> TrialStorage {
  let config = trial.config_snapshot
  match mode {
    SingleTarget =>
      match config {
        Some(config) => storage_for_config(Single, slot, build, config)
        None => single_storage(slot, build)
      }
    Triplet(protocol) =>
      match config {
        Some(config) => triplet_storage(protocol, slot, build~, config~)
        None => triplet_storage(protocol, slot, build~)
      }
    ClearImage => backup_storage_for(mode, slot, build)
    ClearFullImage =>
      match config {
        Some(config) =>
          {
            ..storage_for_config(ClearFull, slot, build, config),
            mode: ClearFullImage,
          }
        None =>
          {
            ..storage_for_config(
              ClearFull,
              slot,
              build,
              default_config_for(ClearFull, slot),
            ),
            mode: ClearFullImage,
          }
      }
    MovingGabor =>
      match config {
        Some(config) => storage_for_config(Moving, slot, build, config)
        None => moving_storage(slot, build)
      }
    Crowding =>
      match config {
        Some(config) => storage_for_config(Crowding, slot, build, config)
        None => crowding_storage(slot, build)
      }
    CrowdingDirection =>
      match config {
        Some(config) =>
          storage_for_config(CrowdingDirection, slot, build, config)
        None => crowding_direction_storage(slot, build)
      }
  }
}

///|
fn backup_json_object(value : Json) -> Map[String, Json]? {
  match value {
    Json::Object(map) => Some(map)
    _ => None
  }
}

///|
fn backup_json_array(value : Json) -> Array[Json]? {
  match value {
    Json::Array(items) => Some(items)
    _ => None
  }
}

///|
fn backup_json_number(value : Json) -> Double? {
  match value {
    Json::Number(number, ..) => Some(number)
    _ => None
  }
}

///|
fn backup_json_int(value : Json) -> Int32? {
  match value {
    Json::Number(number, ..) =>
      if number.is_finite() &&
        number == number.floor() &&
        number >= -2147483648.0 &&
        number <= 2147483647.0 {
        Some(number.to_int())
      } else {
        None
      }
    _ => None
  }
}

///|
fn backup_json_close(left : Json, right : Json) -> Bool {
  match (left, right) {
    (Json::Null, Json::Null) => true
    (Json::True, Json::True) => true
    (Json::False, Json::False) => true
    (Json::String(a), Json::String(b)) => a == b
    (Json::Number(a, ..), Json::Number(b, ..)) =>
      a.is_finite() &&
      b.is_finite() &&
      (a == b || (a - b).abs() <= 1.0e-9 * a.abs().max(1.0).max(b.abs()))
    (Json::Array(xs), Json::Array(ys)) => {
      guard xs.length() == ys.length() else { return false }
      let mut equal = true
      for index in 0..<xs.length() {
        if !backup_json_close(xs[index], ys[index]) {
          equal = false
          break
        }
      }
      equal
    }
    (Json::Object(xs), Json::Object(ys)) => {
      guard xs.length() == ys.length() else { return false }
      let mut equal = true
      for (key, value) in xs {
        match ys.get(key) {
          Some(other) if backup_json_close(value, other) => ()
          _ => {
            equal = false
            break
          }
        }
      }
      equal
    }
    _ => false
  }
}

///|
/// Stable content fingerprint for deduplication (FNV-1a over UTF-16 units).
/// This identifies bytes for idempotent imports; it is not an authenticity
/// signature or provenance proof.
fn backup_record_id(text : String) -> String {
  let prime : UInt64 = 1099511628211UL
  let mut hash : UInt64 = 14695981039346656037UL
  for index in 0..<text.length() {
    let unit = text[index].to_int().to_uint64()
    hash = (hash ^ unit) * prime
  }
  let hex = hash.to_string(radix=16)
  if hex.length() < 16 {
    "0000000000000000"[:16 - hex.length()].to_owned() + hex
  } else {
    hex
  }
}

///|
/// Export/recompute the current JSON result object for a validated trial.
fn backup_expected_result_json(slot : SessionSlot, trial : Trial) -> Json {
  let text = session_json(slot, trial)
  let parsed = @json.parse(text) catch { _ => Json::null() }
  match parsed {
    Json::Object(map) =>
      match map.get("result") {
        Some(result) => result
        None => Json::null()
      }
    _ => Json::null()
  }
}

///|
/// Compare a claimed export result with independently recomputed values.
/// Returns `None` when every present field agrees and required fields exist.
fn backup_check_result_against(
  expected : Json,
  actual : Json,
  build : ScienceBuild,
) -> String? {
  guard backup_json_object(expected) is Some(expected_map) else {
    return Some("expected result is not an object")
  }
  guard backup_json_object(actual) is Some(actual_map) else {
    return Some("result is not an object")
  }
  for key in ["stop_reason", "threshold", "threshold_reason"] {
    if !actual_map.contains(key) {
      return Some("missing result field: \{key}")
    }
  }
  let contrast_keys = [
    "contrast_sensitivity", "contrast_sensitivity_unit", "contrast_sensitivity_source",
    "contrast_sensitivity_reason",
  ]
  let has_any_contrast = contrast_keys
    .iter()
    .any(key => actual_map.contains(key))
  // 0.6.0 also re-exported earlier checkpoints. Only the conversion
  // attribution may differ. All values still have to match the replay.
  let require_contrast = build == science_060_build ||
    build == science_061_build
  for (key, value) in actual_map {
    if key == "contrast_sensitivity_source" &&
      build != science_061_build &&
      value
      is Json::String(
        "pu-007/gaborsight-science@0.6.0/photometry.contrast_sensitivity",
      ) {
      continue
    }
    match expected_map.get(key) {
      Some(want) =>
        if !backup_json_close(want, value) {
          return Some("result field disagrees with checkpoint: \{key}")
        }
      None => return Some("unexpected result field: \{key}")
    }
  }
  for (key, _) in expected_map {
    if !actual_map.contains(key) {
      let optional_legacy_contrast = !require_contrast &&
        !has_any_contrast &&
        contrast_keys.contains(key)
      if !optional_legacy_contrast {
        return Some("missing result field: \{key}")
      }
    }
  }
  None
}

///|
fn backup_source_summary(source : TrialPlanSource) -> Json {
  @json.to_json(source)
}
