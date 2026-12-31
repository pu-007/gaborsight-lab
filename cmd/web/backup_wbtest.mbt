///|
let backup_test_cal : AttemptCalibration = {
  card_mm: 85.6,
  card_buffer_px: 802,
  distance_mm: 500,
  width_css_px: 1920,
  height_css_px: 1080,
  width_buffer_px: 3840,
  height_buffer_px: 2160,
}

///|
let backup_test_dummy_renderer : TrialRenderer = (
  (_, _, _) => Ok(None),
  _ => true,
  () => (),
  _ => (),
)

///|
fn backup_test_clear_training(
  slot : SessionSlot,
  build : ScienceBuild,
) -> Training {
  let science = clear_science_for(build)
  let storage = { ..single_storage(slot, build), mode: ClearImage, }
  let initial = clear_initial(slot)
  let plan = clear_plan(
    science,
    1,
    try! @two_interval.State::new(initial.cursor),
    clear_reference,
    initial.contrast,
  ).unwrap()
  {
    storage,
    fresh: trial_state(
      plan,
      staircase=initial,
      frequency_cpd=storage.frequency_cpd.unwrap(),
    ),
    practice: plan,
    renderer: backup_test_dummy_renderer,
    advance: (plan, before, correct) => {
      clear_advance(science, plan, before, correct)
    },
    practice_at: _index => plan,
    practice_count: 1,
    config: None,
  }
}

///|
fn backup_test_open_state(state : Trial) -> Trial {
  let started = trial_transition(state, Begin(Some(1), true, 100))
  guard started.active is Some(_) else { return started }
  let attempt = started.active.unwrap()
  let layout = match started.plan.triplet {
    Some(condition) => Some(try! triplet_layout(backup_test_cal, condition))
    None => None
  }
  {
    ..started,
    active: Some({ ..attempt, calibration: Some(backup_test_cal), layout, }),
  }
}

///|
fn backup_test_finish(state : Trial) -> Trial {
  let attempt = state.active.unwrap()
  let id = attempt.id
  let requested = attempt.first_requested_at
  let first = trial_transition(
    state,
    FramePresented(id, First, requested, requested + 10.0, true),
  )
  let first_due = first.active.unwrap().first_due_at.unwrap()
  let after_first = trial_transition(
    first,
    Boundary(id, FirstEnd, first_due, first_due),
  )
  if state.plan.moving is Some(_) || state.plan.crowding_direction == Some(true) {
    return after_first
  }
  let gap_due = after_first.active.unwrap().gap_due_at.unwrap()
  let second = trial_transition(
    after_first,
    Boundary(id, GapEnd, gap_due, gap_due),
  )
  let second_requested = second.active.unwrap().second_requested_at.unwrap()
  let shown = trial_transition(
    second,
    FramePresented(id, Second, second_requested, second_requested + 5.0, true),
  )
  let second_due = shown.active.unwrap().second_due_at.unwrap()
  trial_transition(shown, Boundary(id, SecondEnd, second_due, second_due))
}

///|
fn backup_test_next_opening(opening : CrowdingOpening) -> CrowdingOpening {
  match opening {
    Right => Down
    Down => Left
    Left => Up
    Up => Right
  }
}

///|
fn backup_test_answer(
  training : Training,
  state : Trial,
  correct : Bool,
) -> Trial {
  let open = backup_test_open_state(state)
  let id = open.active.unwrap().id
  let answered = backup_test_finish(open)
  let at = answered.active.unwrap().response_started_at.unwrap() + 5.0
  let plan = answered.plan
  if plan.crowding_direction == Some(true) {
    let condition = plan.crowding.unwrap()
    let opening = if correct {
      condition.opening
    } else {
      backup_test_next_opening(condition.opening)
    }
    trial_transition(
      answered,
      RespondOpening(id, opening, false, false, at),
      advance=training.advance,
    )
  } else {
    let target = plan.target
    let choice = if correct {
      target
    } else if target == First {
      Second
    } else {
      First
    }
    trial_transition(
      answered,
      Respond(id, choice, false, false, at),
      advance=training.advance,
    )
  }
}

///|
fn backup_test_play(training : Training, responses : Array[Bool]) -> Trial {
  let mut state = training.fresh
  for correct in responses {
    state = backup_test_answer(training, state, correct)
  }
  state
}

///|
fn backup_test_checkpoint_record(
  training : Training,
  slot : SessionSlot,
  trial : Trial,
) -> String {
  let record : SavedTrial = {
    version: 1,
    slot,
    protocol_version: training.storage.mode
    .triplet()
    .map(fn(_) { triplet_protocol_version }),
    trial,
  }
  @json.to_json(record).stringify()
}

///|
fn backup_test_export_record(
  training : Training,
  slot : SessionSlot,
  trial : Trial,
) -> String {
  let _ = training
  session_json(slot, trial)
}

///|
fn backup_test_parse(text : String) -> Json {
  @json.parse(text) catch {
    _ => panic()
  }
}

///|
fn backup_test_parse_object(text : String) -> Map[String, Json] {
  match backup_test_parse(text) {
    Json::Object(map) => map
    _ => panic()
  }
}

///|
fn backup_test_child_object(
  parent : Map[String, Json],
  key : String,
) -> Map[String, Json] {
  match parent.get(key) {
    Some(Json::Object(map)) => map
    _ => panic()
  }
}

///|
fn backup_test_child_array(
  parent : Map[String, Json],
  key : String,
) -> Array[Json] {
  match parent.get(key) {
    Some(Json::Array(items)) => items
    _ => panic()
  }
}

///|
fn backup_test_object_value(value : Json) -> Map[String, Json] {
  match value {
    Json::Object(map) => map
    _ => panic()
  }
}

///|
fn backup_test_tamper_result_threshold(export_text : String) -> String {
  let root = backup_test_parse_object(export_text)
  let result = backup_test_child_object(root, "result")
  result["threshold"] = @json.to_json(0.5)
  Json::object(root).stringify()
}

///|
fn backup_test_tamper_calibration(checkpoint_text : String) -> String {
  let root = backup_test_parse_object(checkpoint_text)
  let trial = backup_test_child_object(root, "trial")
  let attempts = backup_test_child_array(trial, "attempts")
  let attempt = backup_test_object_value(attempts[0])
  let calibration = backup_test_child_object(attempt, "calibration")
  calibration["card_buffer_px"] = @json.to_json(803.0)
  Json::object(root).stringify()
}

///|
fn backup_test_tamper_science_version(export_text : String) -> String {
  let root = backup_test_parse_object(export_text)
  let checkpoint = backup_test_child_object(root, "checkpoint")
  let trial = backup_test_child_object(checkpoint, "trial")
  let plan = backup_test_child_object(trial, "plan")
  let source = backup_test_child_object(plan, "source")
  let artifact = backup_test_child_object(source, "science_package")
  artifact["version"] = @json.to_json("0.7.0")
  Json::object(root).stringify()
}

///|
fn backup_test_tamper_triplet_protocol(export_text : String) -> String {
  let root = backup_test_parse_object(export_text)
  let checkpoint = backup_test_child_object(root, "checkpoint")
  let trial = backup_test_child_object(checkpoint, "trial")
  let plan = backup_test_child_object(trial, "plan")
  let triplet = backup_test_child_object(plan, "triplet")
  triplet["protocol"] = @json.to_json("CenterContrastV9")
  Json::object(root).stringify()
}

///|
fn backup_test_tamper_runtime_fields(checkpoint_text : String) -> String {
  let root = backup_test_parse_object(checkpoint_text)
  let trial = backup_test_child_object(root, "trial")
  trial["required_calibration_epoch"] = @json.to_json(999)
  trial["notice"] = @json.to_json("untrusted runtime notice")
  Json::object(root).stringify()
}

///|
fn backup_test_history_document(records : Array[Json]) -> String {
  backup_build_history_document(records, [], "2026-12-29T00:00:00Z")
}

///|
fn backup_test_store_keys(store : BackupStore) -> Array[String] {
  let keys = backup_store_keys(store)
  keys.sort()
  keys
}

///|
test "current version backup, single export and checkpoint import idempotently" {
  let training = single_training(SessionA, science_050_build)
  let trial = backup_test_play(training, [
    true, true, true, false, true, true, true,
  ])
  let export_text = backup_test_export_record(training, SessionA, trial)
  let raw_checkpoint = backup_test_checkpoint_record(training, SessionA, trial)
  let store = backup_memory_store([("existing", "keep")])
  for input in [export_text, raw_checkpoint] {
    let preview = backup_preview(input, store)
    assert_true(preview.ok)
    assert_eq(preview.records.length(), 1)
    assert_eq(preview.records[0].state, BackupImportable)
    assert_eq(preview.records[0].protocol, "single_target_2ifc")
    assert_eq(preview.records[0].threshold_reason, "estimated")
    assert_true(preview.records[0].threshold is Some(_))
  }
  let preview = backup_preview(export_text, store)
  let result = backup_commit(preview, store, imported_at="2026-12-29T01:00:00Z")
  assert_true(result.ok)
  assert_eq(result.imported, 1)
  assert_eq(result.existing, 0)
  assert_eq(result.failed, 0)
  assert_eq(backup_store_read(store, "existing"), Some("keep"))
  let keys = backup_test_store_keys(store)
  assert_eq(keys.length(), 2)
  assert_true(keys[1].has_prefix(backup_history_prefix))
  let snapshot_keys = keys
  let snapshot_value = backup_store_read(store, keys[1]).unwrap()
  // Re-importing the same record (or the raw checkpoint form) is a no-op.
  for input in [export_text, raw_checkpoint] {
    let again = backup_preview(input, store)
    assert_eq(again.importable, 0)
    assert_eq(again.existing, 1)
    let repeat = backup_commit(again, store, imported_at="2026-12-29T02:00:00Z")
    assert_true(repeat.ok)
    assert_eq(repeat.imported, 0)
    assert_eq(repeat.existing, 1)
  }
  assert_true(backup_test_store_keys(store) == snapshot_keys)
  assert_eq(backup_store_read(store, keys[1]).unwrap(), snapshot_value)
  let imported = backup_imported_records(store)
  assert_eq(imported.length(), 1)
  assert_true(imported[0].valid)
  assert_eq(imported[0].protocol, "single_target_2ifc")
  assert_eq(imported[0].imported_at, "2026-12-29T01:00:00Z")
  // Re-export keeps the checkpoint and recomputes the same result.
  let reexport = backup_reexport_stored_key(store, imported[0].key).unwrap()
  let original_root = backup_test_parse_object(export_text)
  let reexport_root = backup_test_parse_object(reexport)
  assert_true(
    backup_json_close(
      original_root.get("checkpoint").unwrap(),
      reexport_root.get("checkpoint").unwrap(),
    ),
  )
  assert_true(
    backup_json_close(
      original_root.get("result").unwrap(),
      reexport_root.get("result").unwrap(),
    ),
  )
}

///|
test "all supported current and legacy builds import as read-only history" {
  let single_builds = [
    single_legacy_build, triplet_legacy_build, training_source_build, science_020_build,
    science_030_build, science_040_build, science_050_build, science_060_build, science_061_build,
  ]
  for build in single_builds {
    let training = single_training(SessionA, build)
    let stopped = backup_test_play(training, [true]).stop()
    let inputs = [
      backup_test_export_record(training, SessionA, stopped),
      backup_test_checkpoint_record(training, SessionA, stopped),
    ]
    for input in inputs {
      let preview = backup_preview(input, backup_memory_store([]))
      assert_eq(preview.records.length(), 1)
      assert_eq(preview.records[0].state, BackupImportable)
      assert_true(preview.records[0].completed)
      assert_false(preview.records[0].requires_recalibration)
    }
  }
  let triplet_builds = [
    triplet_legacy_build, training_source_build, science_020_build, science_030_build,
    science_040_build, science_050_build, science_060_build, science_061_build,
  ]
  for build in triplet_builds {
    let training = triplet_training(
      CenterContrast,
      SessionB,
      backup_test_dummy_renderer,
      build,
    )
    let stopped = backup_test_play(training, [true]).stop()
    let preview = backup_preview(
      backup_test_export_record(training, SessionB, stopped),
      backup_memory_store([]),
    )
    assert_eq(preview.records[0].state, BackupImportable)
    assert_eq(preview.records[0].protocol, "triplet_center_contrast_2ifc")
    assert_true(preview.records[0].completed)
  }
  let clear_builds = [
    training_source_build, science_020_build, science_030_build, science_040_build,
    science_050_build, science_060_build, science_061_build,
  ]
  for build in clear_builds {
    let training = backup_test_clear_training(SessionA, build)
    let stopped = backup_test_play(training, [true]).stop()
    let preview = backup_preview(
      backup_test_export_record(training, SessionA, stopped),
      backup_memory_store([]),
    )
    assert_eq(preview.records[0].state, BackupImportable)
    assert_eq(preview.records[0].protocol, "clear_image_2ifc_linear_demo_v1")
  }
  for
    build in [
      science_040_build, science_050_build, science_060_build, science_061_build,
    ] {
    let moving = moving_training(SessionA, build)
    let stopped = backup_test_play(moving, [true]).stop()
    let preview = backup_preview(
      backup_test_export_record(moving, SessionA, stopped),
      backup_memory_store([]),
    )
    assert_eq(preview.records[0].state, BackupImportable)
    assert_eq(preview.records[0].protocol, "moving_gabor_direction_1afc_v1")
    let crowding = crowding_training(SessionA, build)
    let stopped = backup_test_play(crowding, [true]).stop()
    let preview = backup_preview(
      backup_test_export_record(crowding, SessionA, stopped),
      backup_memory_store([]),
    )
    assert_eq(preview.records[0].state, BackupImportable)
    assert_eq(preview.records[0].protocol, "crowding_letter_array_2ifc_v1")
  }
  for build in [science_050_build, science_060_build, science_061_build] {
    let direction = crowding_direction_training(SessionA, build)
    let stopped = backup_test_play(direction, [true]).stop()
    let preview = backup_preview(
      backup_test_export_record(direction, SessionA, stopped),
      backup_memory_store([]),
    )
    assert_eq(preview.records[0].state, BackupImportable)
    assert_eq(preview.records[0].protocol, "crowding_opening_direction_4afc_v1")
  }
}

///|
test "backup source must support the recorded protocol and match the registry digest" {
  assert_false(
    backup_build_supported(Triplet(CenterContrast), single_legacy_build),
  )
  assert_false(backup_build_supported(ClearImage, triplet_legacy_build))
  assert_false(backup_build_supported(MovingGabor, science_030_build))
  assert_false(backup_build_supported(Crowding, science_030_build))
  for
    mode in [
      TrainingMode::CrowdingDirection,
      ClearFullImage,
      Triplet(CenterContrastFull),
    ] {
    assert_false(backup_build_supported(mode, science_040_build))
    assert_true(backup_build_supported(mode, science_050_build))
  }
  let old = science_060_build.artifact.unwrap()
  let forged = {
    ..science_061_build,
    artifact: Some({ ..old, version: "0.6.1", }),
  }
  assert_false(backup_build_supported(SingleTarget, forged))
}

///|
test "full adaptive protocols import with thresholds and recomputed results" {
  let responses = [true, true, true, false, true, true, true]
  let triplet = triplet_training(
    CenterContrastFull,
    SessionA,
    backup_test_dummy_renderer,
    science_050_build,
  )
  let triplet_trial = backup_test_play(triplet, responses)
  assert_eq(triplet_trial.stop_reason(), "reversal_target")
  let triplet_export = backup_test_export_record(
    triplet,
    SessionA,
    triplet_trial,
  )
  let preview = backup_preview(triplet_export, backup_memory_store([]))
  assert_eq(preview.records[0].state, BackupImportable)
  assert_eq(preview.records[0].threshold_reason, "estimated")
  assert_eq(preview.records[0].threshold_unit, "michelson_ratio")
  match preview.records[0].threshold {
    Some(value) => assert_true((value - 0.34641016151377545).abs() <= 1.0e-12)
    None => fail("missing triplet threshold")
  }
  let clear = clear_full_training(SessionA).unwrap()
  let clear_trial = backup_test_play(clear, responses)
  let clear_export = backup_test_export_record(clear, SessionA, clear_trial)
  let clear_preview = backup_preview(clear_export, backup_memory_store([]))
  assert_eq(clear_preview.records[0].state, BackupImportable)
  assert_eq(clear_preview.records[0].protocol, "clear_image_2ifc_full_v1")
  assert_eq(clear_preview.records[0].threshold_unit, "relative_increment")
  let moving = moving_training(SessionA, science_050_build)
  let moving_trial = backup_test_play(moving, responses)
  let moving_preview = backup_preview(
    backup_test_export_record(moving, SessionA, moving_trial),
    backup_memory_store([]),
  )
  assert_eq(moving_preview.records[0].state, BackupImportable)
  assert_eq(moving_preview.records[0].threshold_unit, "deg")
  let crowding = crowding_training(SessionA, science_050_build)
  let crowding_trial = backup_test_play(crowding, responses)
  let crowding_preview = backup_preview(
    backup_test_export_record(crowding, SessionA, crowding_trial),
    backup_memory_store([]),
  )
  assert_eq(crowding_preview.records[0].state, BackupImportable)
  let direction = crowding_direction_training(SessionA, science_050_build)
  let direction_trial = backup_test_play(direction, responses)
  let direction_preview = backup_preview(
    backup_test_export_record(direction, SessionA, direction_trial),
    backup_memory_store([]),
  )
  assert_eq(direction_preview.records[0].state, BackupImportable)
}

///|
test "multi-record backup preview, partial corruption and quarantine" {
  let first = single_training(SessionA, science_050_build)
  let first_trial = backup_test_play(first, [true]).stop()
  let first_record = backup_build_record_from_checkpoint(
    backup_test_parse(
      backup_test_checkpoint_record(first, SessionA, first_trial),
    ),
  ).unwrap()
  let second = single_training(SessionB, science_050_build)
  let second_trial = backup_test_play(second, [true]).stop()
  let second_record = backup_build_record_from_checkpoint(
    backup_test_parse(
      backup_test_checkpoint_record(second, SessionB, second_trial),
    ),
  ).unwrap()
  let tampered_second = {
    let map = backup_test_parse_object(second_record.stringify())
    let result = backup_test_child_object(map, "result")
    result["threshold"] = @json.to_json(0.5)
    Json::object(map)
  }
  let entries : Array[Json] = [
    first_record,
    tampered_second,
    Json::object(Map([])),
  ]
  let document = backup_test_history_document(entries)
  let store = backup_memory_store([("existing", "keep")])
  let preview = backup_preview(document, store)
  assert_true(preview.ok)
  assert_eq(preview.total, 3)
  assert_eq(preview.importable, 1)
  assert_eq(preview.corrupt, 2)
  assert_eq(preview.records[0].state, BackupImportable)
  assert_eq(preview.records[1].state, BackupCorrupt)
  assert_eq(preview.records[1].code, "result_mismatch")
  assert_eq(preview.records[2].code, "corrupt_record_shape")
  // Preview never mutates storage.
  assert_true(backup_test_store_keys(store) == ["existing"])
  let result = backup_commit(preview, store, imported_at="2026-12-29T03:00:00Z")
  assert_true(result.ok)
  assert_eq(result.imported, 1)
  assert_eq(result.quarantined, 2)
  assert_eq(result.failed, 0)
  assert_eq(backup_store_read(store, "existing"), Some("keep"))
  let keys = backup_test_store_keys(store)
  assert_eq(keys.length(), 4)
  let opaque_keys = keys.filter(key => key.has_prefix(backup_opaque_prefix))
  assert_eq(opaque_keys.length(), 2)
  let preserved = backup_test_parse(
    backup_store_read(store, opaque_keys[0]).unwrap(),
  )
  let preserved_map = backup_test_parse_object(preserved.stringify())
  assert_true(
    match preserved_map.get("raw") {
      Some(Json::String(raw)) =>
        raw == tampered_second.stringify() ||
        raw == Json::object(Map([])).stringify()
      _ => false
    },
  )
  let snapshot_keys = backup_test_store_keys(store)
  let repeat = backup_commit(
    backup_preview(document, store),
    store,
    imported_at="2026-12-29T04:00:00Z",
  )
  assert_true(repeat.ok)
  assert_eq(repeat.imported, 0)
  assert_eq(repeat.existing, 1)
  assert_eq(repeat.quarantined, 0)
  assert_true(backup_test_store_keys(store) == snapshot_keys)
}

///|
test "malformed JSON, unknown shapes and runtime state are rejected without writes" {
  let store = backup_memory_store([("existing", "keep")])
  let cases = [
    ("{", "corrupt_json"),
    ("[]", "corrupt_shape"),
    (
      "{\"kind\":\"runtime_state\",\"required_calibration_epoch\":5}", "unsupported_runtime_state",
    ),
    ("{\"format\":\"other-backup\",\"backup_version\":1}", "unsupported_format"),
  ]
  for (input, expected_code) in cases {
    let preview = backup_preview(input, store)
    assert_false(preview.ok)
    assert_eq(preview.error_code, expected_code)
    assert_false(preview.can_commit)
    let result = backup_commit(preview, store, imported_at="now")
    assert_false(result.ok)
    assert_true(backup_test_store_keys(store) == ["existing"])
  }
  let runtime_doc = {
    let map = Map([])
    map["format"] = @json.to_json(backup_format_name)
    map["backup_version"] = @json.to_json(1)
    map["kind"] = @json.to_json("runtime_state")
    map["records"] = Json::array([])
    Json::object(map).stringify()
  }
  assert_eq(
    backup_preview(runtime_doc, store).error_code,
    "unsupported_runtime_state",
  )
  let runtime_record = {
    let map = Map([])
    map["record_kind"] = @json.to_json("runtime_state")
    map["required_calibration_epoch"] = @json.to_json(3)
    Json::object(map)
  }
  let doc = backup_test_history_document([runtime_record])
  let preview = backup_preview(doc, store)
  assert_eq(preview.records[0].state, BackupUnsupported)
  assert_eq(preview.records[0].code, "unsupported_runtime_state")
}

///|
test "future backup, export, checkpoint and protocol versions are unsupported" {
  let store = backup_memory_store([])
  let future_backup = {
    let map = Map([])
    map["format"] = @json.to_json(backup_format_name)
    map["backup_version"] = @json.to_json(2)
    map["records"] = Json::array([])
    Json::object(map).stringify()
  }
  let preview = backup_preview(future_backup, store)
  assert_false(preview.ok)
  assert_eq(preview.error_code, "unsupported_backup_version")
  let training = single_training(SessionA, science_050_build)
  let stopped = backup_test_play(training, [true]).stop()
  let export_text = backup_test_export_record(training, SessionA, stopped)
  let future_export = {
    let root = backup_test_parse_object(export_text)
    root["export_version"] = @json.to_json(2)
    Json::object(root).stringify()
  }
  assert_eq(
    backup_preview(future_export, store).error_code,
    "unsupported_export_version",
  )
  let future_checkpoint = {
    let root = backup_test_parse_object(
      backup_test_checkpoint_record(training, SessionA, stopped),
    )
    root["version"] = @json.to_json(2)
    Json::object(root).stringify()
  }
  let record = backup_preview(future_checkpoint, store).records[0]
  assert_eq(record.state, BackupUnsupported)
  assert_eq(record.code, "unsupported_checkpoint_version")
  let future_science = backup_test_tamper_science_version(export_text)
  let record = backup_preview(future_science, store).records[0]
  assert_eq(record.state, BackupUnsupported)
  assert_eq(record.code, "unsupported_science_version")
  let triplet = triplet_training(
    CenterContrast,
    SessionA,
    backup_test_dummy_renderer,
    science_050_build,
  )
  let triplet_stopped = backup_test_play(triplet, [true]).stop()
  let triplet_export = backup_test_export_record(
    triplet,
    SessionA,
    triplet_stopped,
  )
  let unknown_protocol = backup_test_tamper_triplet_protocol(triplet_export)
  let record = backup_preview(unknown_protocol, store).records[0]
  assert_eq(record.state, BackupUnsupported)
  assert_eq(record.code, "unsupported_protocol")
  let future_protocol_version = {
    let root = backup_test_parse_object(
      backup_test_checkpoint_record(triplet, SessionA, triplet_stopped),
    )
    root["protocol_version"] = @json.to_json(2)
    Json::object(root).stringify()
  }
  let record = backup_preview(future_protocol_version, store).records[0]
  assert_eq(record.state, BackupUnsupported)
  assert_eq(record.code, "unsupported_protocol_version")
}

///|
test "invalid threshold, calibration contradiction and incomplete records" {
  let working = single_training(SessionA, science_050_build)
  let trial = backup_test_play(working, [
    true, true, true, false, true, true, true,
  ])
  let export_text = backup_test_export_record(working, SessionA, trial)
  let store = backup_memory_store([])
  let threshold_preview = backup_preview(
    backup_test_tamper_result_threshold(export_text),
    store,
  )
  assert_eq(threshold_preview.records[0].state, BackupCorrupt)
  assert_eq(threshold_preview.records[0].code, "result_mismatch")
  assert_true(threshold_preview.records[0].detail.contains("threshold"))
  let raw = backup_test_checkpoint_record(working, SessionA, trial)
  let calibration_preview = backup_preview(
    backup_test_tamper_calibration(raw),
    store,
  )
  assert_eq(calibration_preview.records[0].state, BackupCorrupt)
  assert_eq(calibration_preview.records[0].code, "checkpoint_invalid")
  // An open attempt is valid history but requires fresh calibration and is
  // never resumed as a live checkpoint.
  let open = backup_test_open_state(working.fresh)
  let open_raw = backup_test_checkpoint_record(working, SessionA, open)
  let open_tampered = backup_test_tamper_runtime_fields(open_raw)
  let incomplete = backup_preview(open_tampered, store)
  assert_true(incomplete.ok)
  assert_eq(incomplete.records[0].state, BackupImportable)
  assert_false(incomplete.records[0].completed)
  assert_true(incomplete.records[0].requires_recalibration)
  let result = backup_commit(incomplete, store, imported_at="now")
  assert_true(result.ok)
  assert_eq(result.imported, 1)
  let keys = backup_test_store_keys(store)
  assert_eq(keys.length(), 1)
  assert_true(keys[0].has_prefix(backup_history_prefix))
  let imported = backup_imported_records(store)
  assert_true(imported[0].requires_recalibration)
  assert_false(imported[0].completed)
}

///|
test "limits reject oversized files, too many records and too many attempts" {
  let store = backup_memory_store([])
  let huge = " ".repeat(backup_max_chars + 1)
  let preview = backup_preview(huge, store)
  assert_false(preview.ok)
  assert_eq(preview.error_code, "limit_file_size")
  let entries : Array[Json] = []
  let too_many_records = backup_max_records + 1
  for _ in 0..<too_many_records {
    entries.push(Json::object(Map([])))
  }
  let doc = backup_test_history_document(entries)
  let preview = backup_preview(doc, store)
  assert_false(preview.ok)
  assert_eq(preview.error_code, "limit_records")
  let attempts : Array[Json] = []
  let too_many_attempts = backup_max_attempts_per_record + 1
  for _ in 0..<too_many_attempts {
    attempts.push(@json.to_json(0))
  }
  let map = Map([])
  map["version"] = @json.to_json(1)
  map["slot"] = @json.to_json("SessionA")
  let trial = Map([])
  trial["attempts"] = Json::array(attempts)
  map["trial"] = Json::object(trial)
  let preview = backup_preview(Json::object(map).stringify(), store)
  assert_eq(preview.records[0].state, BackupCorrupt)
  assert_eq(preview.records[0].code, "limit_attempts")
}

///|
test "mid-import failure rolls back every write and keeps original records" {
  let first = single_training(SessionA, science_050_build)
  let first_trial = backup_test_play(first, [true]).stop()
  let second = single_training(SessionB, science_050_build)
  let second_trial = backup_test_play(second, [true]).stop()
  let record_a = backup_build_record_from_checkpoint(
    backup_test_parse(
      backup_test_checkpoint_record(first, SessionA, first_trial),
    ),
  ).unwrap()
  let record_b = backup_build_record_from_checkpoint(
    backup_test_parse(
      backup_test_checkpoint_record(second, SessionB, second_trial),
    ),
  ).unwrap()
  let document = backup_test_history_document([record_a, record_b])
  let inner = backup_memory_store([("existing", "keep")])
  let preview = backup_preview(document, inner)
  assert_eq(preview.importable, 2)
  for fail_at in [1, 2] {
    let failing = backup_store_failing_at(inner, fail_at)
    let result = backup_commit(preview, failing, imported_at="now")
    assert_false(result.ok)
    assert_true(result.error.contains("回滚"))
    for outcome in result.outcomes {
      assert_true(outcome.action != "imported")
    }
    if fail_at == 2 {
      assert_true(result.outcomes.any(o => o.action == "rolled_back"))
    }
    assert_true(backup_test_store_keys(inner) == ["existing"])
    assert_eq(backup_store_read(inner, "existing"), Some("keep"))
  }
  let success = backup_commit(
    backup_preview(document, inner),
    inner,
    imported_at="now",
  )
  assert_true(success.ok)
  assert_eq(success.imported, 2)
  assert_eq(backup_store_read(inner, "existing"), Some("keep"))
}

///|
test "conflicting existing record is not overwritten" {
  let training = single_training(SessionA, science_050_build)
  let trial = backup_test_play(training, [true]).stop()
  let export_text = backup_test_export_record(training, SessionA, trial)
  let store = backup_memory_store([])
  let preview = backup_preview(export_text, store)
  let record_id = preview.records[0].record_id
  let key = backup_history_prefix + record_id
  let placeholder = "{\"import_version\":1,\"checkpoint\":{}}"
  let prepared = backup_memory_store([(key, placeholder)])
  let conflict = backup_preview(export_text, prepared)
  assert_eq(conflict.records[0].state, BackupConflict)
  let result = backup_commit(conflict, prepared, imported_at="now")
  assert_true(result.ok)
  assert_eq(result.imported, 0)
  assert_eq(result.skipped, 1)
  assert_eq(backup_store_read(prepared, key), Some(placeholder))
}

///|
test "backup builder preserves live records, imported records and quarantine" {
  let training = single_training(SessionA, science_050_build)
  let trial = backup_test_play(training, [
    true, true, true, false, true, true, true,
  ])
  let raw = backup_test_checkpoint_record(training, SessionA, trial)
  let live_key = training.storage.key()
  let broken_key = "gabor-sight:test:broken"
  let broken = "{\"version\":1,\"slot\":\"SessionA\",\"trial\":{}}"
  let store = backup_memory_store([
    (live_key, raw),
    (broken_key, broken),
    ("unrelated", "value"),
  ])
  let document = backup_build_from_store(store, "2026-12-29T05:00:00Z")
  let parsed = backup_test_parse(document)
  let root = backup_test_parse_object(parsed.stringify())
  assert_eq(
    match root.get("format") {
      Some(Json::String(text)) => text
      _ => ""
    },
    backup_format_name,
  )
  let records = backup_test_child_array(root, "records")
  assert_eq(records.length(), 1)
  let quarantine = backup_test_child_array(root, "quarantine")
  assert_eq(quarantine.length(), 1)
  let fresh = backup_memory_store([])
  let preview = backup_preview(document, fresh)
  assert_eq(preview.importable, 1)
  assert_eq(preview.unsupported, 1)
  let result = backup_commit(preview, fresh, imported_at="2026-12-29T06:00:00Z")
  assert_true(result.ok)
  assert_eq(result.imported, 1)
  assert_eq(result.quarantined, 1)
  let imported = backup_imported_records(fresh)
  assert_eq(imported.length(), 1)
  assert_true(imported[0].valid)
  // Backing up the imported namespace round-trips the same record id.
  let second = backup_build_from_store(fresh, "2026-12-29T07:00:00Z")
  let second_preview = backup_preview(second, backup_memory_store([]))
  assert_eq(second_preview.importable, 1)
  assert_eq(second_preview.records[0].record_id, preview.records[0].record_id)
  assert_eq(second_preview.unsupported, 1)
}

///|
test "legacy 0.5 result fields import but 0.6 contrast fields are mandatory" {
  let store = backup_memory_store([])
  let contrast_keys = [
    "contrast_sensitivity", "contrast_sensitivity_unit", "contrast_sensitivity_source",
    "contrast_sensitivity_reason",
  ]
  let responses = [true, true, true, false, true, true, true]
  let old_training = single_training(SessionA, science_050_build)
  let old_trial = backup_test_play(old_training, responses)
  let old_export = backup_test_export_record(old_training, SessionA, old_trial)
  let old_root = backup_test_parse_object(old_export)
  let old_result = backup_test_child_object(old_root, "result")
  let stripped : Map[String, Json] = Map([])
  for (key, value) in old_result {
    if !contrast_keys.contains(key) {
      stripped[key] = value
    }
  }
  old_root["result"] = Json::object(stripped)
  let legacy_preview = backup_preview(Json::object(old_root).stringify(), store)
  assert_eq(legacy_preview.records[0].state, BackupImportable)
  assert_eq(legacy_preview.records[0].code, "importable")

  let current_training = single_training(SessionA, science_060_build)
  let current_trial = backup_test_play(current_training, responses)
  let current_export = backup_test_export_record(
    current_training,
    SessionA,
    current_trial,
  )
  let current_preview = backup_preview(current_export, store)
  assert_eq(current_preview.records[0].state, BackupImportable)

  let partial_root = backup_test_parse_object(current_export)
  let partial_result = backup_test_child_object(partial_root, "result")
  let partial : Map[String, Json] = Map([])
  for (key, value) in partial_result {
    if key != "contrast_sensitivity_reason" {
      partial[key] = value
    }
  }
  partial_root["result"] = Json::object(partial)
  let partial_preview = backup_preview(
    Json::object(partial_root).stringify(),
    store,
  )
  assert_eq(partial_preview.records[0].state, BackupCorrupt)
  assert_eq(partial_preview.records[0].code, "result_mismatch")

  let tampered_root = backup_test_parse_object(current_export)
  let tampered_result = backup_test_child_object(tampered_root, "result")
  tampered_result["contrast_sensitivity"] = @json.to_json(999.0)
  let tampered_preview = backup_preview(
    Json::object(tampered_root).stringify(),
    store,
  )
  assert_eq(tampered_preview.records[0].state, BackupCorrupt)
  assert_eq(tampered_preview.records[0].code, "result_mismatch")
}

///|
test "0.6.0 derived fields round-trip across upgrades without changing plan identity" {
  let old = "pu-007/gaborsight-science@0.6.0/photometry.contrast_sensitivity"
  let current = "pu-007/gaborsight-science@0.6.1/photometry.contrast_sensitivity"
  for
    build in [
      single_legacy_build, science_020_build, science_030_build, science_040_build,
      science_050_build, science_060_build,
    ] {
    let training = single_training(SessionA, build)
    let trial = backup_test_play(training, [true]).stop()
    let root = backup_test_parse_object(session_json(SessionA, trial))
    let result = backup_test_child_object(root, "result")
    result["contrast_sensitivity_source"] = @json.to_json(old)
    let raw = Json::object(root).stringify()
    let store = backup_memory_store([])
    let preview = backup_preview(raw, store)
    assert_eq(preview.importable, 1)
    assert_eq(backup_commit(preview, store).imported, 1)
    let key = backup_history_prefix + preview.records[0].record_id
    let reexport = backup_reexport_stored_key(store, key).unwrap()
    let updated = backup_test_parse_object(reexport)
    assert_true(updated.get("checkpoint") == root.get("checkpoint"))
    assert_true(
      backup_test_child_object(updated, "result").get(
        "contrast_sensitivity_source",
      ) ==
      Some(@json.to_json(current)),
    )
    assert_eq(backup_preview(reexport, store).existing, 1)
    let actual = result.get("contrast_sensitivity").unwrap()
    result["contrast_sensitivity"] = @json.to_json(999.0)
    assert_eq(
      backup_preview(Json::object(root).stringify(), store).records[0].code,
      "result_mismatch",
    )
    result["contrast_sensitivity"] = actual
    result["contrast_sensitivity_source"] = @json.to_json(old + "/unknown")
    assert_eq(
      backup_preview(Json::object(root).stringify(), store).records[0].code,
      "result_mismatch",
    )
  }
}

///|
test "only the original 0.3 and 0.4 single sessions can omit the geometric domain" {
  for
    build in [
      science_030_build, science_040_build, science_050_build, science_060_build,
      science_061_build,
    ] {
    let training = single_training(SessionA, build)
    let trial = backup_test_play(training, [true]).stop()
    let root = backup_test_parse_object(session_json(SessionA, trial))
    let result = backup_test_child_object(root, "result")
    backup_test_child_object(result, "staircase_config").remove("step_domain")
    let checkpoint = backup_test_child_object(root, "checkpoint")
    let state = backup_test_child_object(checkpoint, "trial")
    let attempt = backup_test_object_value(
      backup_test_child_array(state, "attempts")[0],
    )
    // Match the configuration serialized by the original packages at each step.
    for
      (owner, field) in [
        (state, "staircase"),
        (attempt, "staircase_before"),
        (attempt, "staircase_after"),
      ] {
      let session = backup_test_child_object(
        backup_test_child_object(owner, field),
        "session",
      )
      backup_test_child_object(session, "config").remove("step_domain")
    }
    let store = backup_memory_store([])
    let preview = backup_preview(Json::object(root).stringify(), store)
    if build == science_030_build || build == science_040_build {
      assert_eq(preview.importable, 1)
      let before = backup_test_child_object(attempt, "staircase_before")
      let session = backup_test_child_object(before, "session")
      backup_test_child_object(session, "config")["decrease_ratio"] = @json.to_json(
        0.6,
      )
      assert_eq(
        backup_preview(Json::object(root).stringify(), store).records[0].code,
        "checkpoint_invalid",
      )
    } else {
      assert_eq(preview.records[0].code, "checkpoint_invalid")
    }
  }
}

///|
test "0.6.1 rejects older conversion sources and missing session configuration" {
  for
    build in [
      science_030_build, science_040_build, science_050_build, science_060_build,
      science_061_build,
    ] {
    let training = single_training(SessionA, build)
    let trial = backup_test_play(training, [true]).stop()
    let root = backup_test_parse_object(session_json(SessionA, trial))
    let result = backup_test_child_object(root, "result")
    let store = backup_memory_store([])
    if build == science_061_build {
      result["contrast_sensitivity_source"] = @json.to_json(
        "pu-007/gaborsight-science@0.6.0/photometry.contrast_sensitivity",
      )
      assert_eq(
        backup_preview(Json::object(root).stringify(), store).records[0].code,
        "result_mismatch",
      )
      result["contrast_sensitivity_source"] = @json.to_json(
        contrast_sensitivity_source(),
      )
    }
    result.remove("staircase_config")
    assert_eq(
      backup_preview(Json::object(root).stringify(), store).records[0].code,
      "result_mismatch",
    )
  }
}
