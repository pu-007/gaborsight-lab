///|
let history_cal : AttemptCalibration = {
  card_mm: 85.6,
  card_buffer_px: 802,
  distance_mm: 500,
  width_css_px: 1920,
  height_css_px: 1080,
  width_buffer_px: 3840,
  height_buffer_px: 2160,
}

///|
fn history_open(training : Training) -> Trial {
  let trial = trial_transition(training.fresh, Begin(Some(1), true, 100))
  let attempt = trial.active.unwrap()
  { ..trial, active: Some({ ..attempt, calibration: Some(history_cal), }), }
}

///|
fn history_record(storage : TrialStorage, trial : Trial) -> String {
  let record : SavedTrial = {
    version: 1,
    slot: storage.slot,
    protocol_version: storage.mode.triplet().map(_ => 1),
    trial,
  }
  @json.to_json(record).stringify()
}

///|
test "known single checkpoint is readable with its source, with distinct build and slot keys" {
  let old = single_training(SessionA, single_legacy_build)
  let active = history_open(old)
  let raw = history_record(old.storage, active)
  let restored = restore_trial(old.storage, raw).unwrap()
  assert_true(restored.attempts[0].outcome == Invalid(PageRestart))
  assert_true(
    restored.plan == active.plan && restored.staircase == active.staircase,
  )
  assert_true(decode_trial(old.storage, raw).unwrap().trial == active)
  let build : ScienceBuild = {
    revision: None,
    artifact: Some({ version: "test", kind: "test_zip", sha256: "fixture", }),
  }
  let upgraded = single_training(SessionA, build)
  assert_true(upgraded.storage.key() != old.storage.key())
  assert_true(restore_trial(upgraded.storage, raw) is None)
  assert_true(
    restore_trial(single_storage(SessionB, single_legacy_build), raw) is None,
  )
  let new_open = history_open(upgraded)
  let new_raw = history_record(upgraded.storage, new_open)
  assert_true(restore_trial(upgraded.storage, new_raw) is Some(_))
  assert_true(restore_trial(old.storage, new_raw) is None)
  let mixed = { ..new_open, active: active.active, }
  assert_true(
    restore_trial(upgraded.storage, history_record(upgraded.storage, mixed))
    is None,
  )
  let changed_draw = {
    ..active.plan.source,
    random_states: Some((1L, 48272L)),
  }
  let changed = { ..active, plan: { ..active.plan, source: changed_draw, }, }
  assert_true(
    restore_trial(old.storage, history_record(old.storage, changed)) is None,
  )
}

///|
test "single history replay rejects forged response step and accepted count" {
  let old = single_training(SessionA, single_legacy_build)
  let answered = trial_transition(
    finish_intervals(history_open(old), 1),
    Respond(1, First, false, false, 1320),
    advance=single_advance,
  )
  assert_true(
    restore_trial(old.storage, history_record(old.storage, answered)) is Some(_),
  )
  let attempt = answered.attempts[0]
  let mixed = { ..answered, attempts: [{ ..attempt, step: Some(0.1), }], }
  assert_true(
    restore_trial(old.storage, history_record(old.storage, mixed)) is None,
  )
  let corrupt = { ..answered, accepted_responses: 0, }
  assert_true(
    restore_trial(old.storage, history_record(old.storage, corrupt)) is None,
  )
}
