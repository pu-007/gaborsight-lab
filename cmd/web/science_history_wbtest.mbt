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
test "history rejects a uniformly inconsistent card measurement without an external fixture" {
  let training = single_training(SessionA, single_legacy_build)
  let open = history_open(training)
  let attempt = open.active.unwrap()
  let corrupt = {
    ..attempt,
    calibration: Some({
      ..history_cal,
      width_css_px: history_cal.width_css_px + 1,
    }),
  }
  let corrupt_open = { ..open, active: Some(corrupt), }
  assert_true(
    restore_trial(
      training.storage,
      history_record(training.storage, corrupt_open),
    )
    is None,
  )
  let answered = trial_transition(
    finish_intervals(corrupt_open, 1),
    Respond(1, First, false, false, 1320),
    advance=single_advance,
  )
  assert_true(
    restore_trial(training.storage, history_record(training.storage, answered))
    is None,
  )
}

///|
test "history accepts fractional buffer card widths and a new calibration epoch" {
  let training = single_training(SessionA, single_legacy_build)
  let open = history_open(training)
  let first = trial_transition(
    finish_intervals(open, 1),
    Respond(1, First, false, false, 1320),
    advance=single_advance,
  )
  let second = trial_transition(first, Begin(Some(1), true, 2000))
  let attempt = second.active.unwrap()
  let same = {
    ..second,
    active: Some({ ..attempt, calibration: Some(history_cal), }),
  }
  assert_true(
    restore_trial(training.storage, history_record(training.storage, same))
    is Some(_),
  )

  // Keep the CSS card width on the calibration slider's integer grid while
  // allowing fractional CSS viewport and card-buffer measurements.
  let width_css_px = history_cal.width_css_px - 0.25
  let card_buffer_px = card_buffer_width(
    413.0,
    width_css_px,
    history_cal.width_buffer_px,
  )
  let changed = {
    ..history_cal,
    width_css_px,
    card_buffer_px,
    distance_mm: 555,
  }
  assert_true(card_buffer_px != card_buffer_px.round())
  let same_epoch = {
    ..second,
    active: Some({ ..attempt, calibration: Some(changed), }),
  }
  assert_true(
    restore_trial(
      training.storage,
      history_record(training.storage, same_epoch),
    )
    is None,
  )
  let later = {
    ..second,
    active: Some({
      ..attempt,
      calibration: Some(changed),
      calibration_epoch: 2,
    }),
  }
  let raw = history_record(training.storage, later)
  let restored = restore_trial(training.storage, raw).unwrap()
  assert_true(
    restored.plan == second.plan && restored.staircase == second.staircase,
  )
  // The page requirement advances for the next attempt, while the recorded
  // calibration facts of completed and interrupted attempts stay unchanged.
  assert_eq(restored.required_calibration_epoch, 3)
  assert_true(restored.attempts[1].outcome == Invalid(PageRestart))
  assert_eq(restored.attempts[0].calibration_epoch, 1)
  assert_eq(restored.attempts[1].calibration_epoch, 2)
  assert_true(restored.attempts[0].calibration == Some(history_cal))
  assert_true(restored.attempts[1].calibration == Some(changed))
  let restored_again = restore_trial(training.storage, raw).unwrap()
  assert_eq(restored_again.required_calibration_epoch, 3)
  assert_true(restored_again.attempts == restored.attempts)
  assert_true(
    session_json(training.storage.slot, restored).contains(
      "\"calibration_epoch\": 2",
    ),
  )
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

///|
test "0.2.0 single checkpoint stays readable while 0.3.0 uses a new session" {
  let old = single_training(SessionA, science_020_build)
  let active = history_open(old)
  let raw = history_record(old.storage, active)
  assert_true(restore_trial(old.storage, raw) is Some(_))
  assert_true(old.storage.key().contains(":registry:303d302d"))
  let current = single_training(SessionA, science_030_build)
  assert_true(current.storage.key().contains(":registry:b2720daf"))
  assert_true(old.storage.key() != current.storage.key())
  assert_true(restore_trial(current.storage, raw) is None)
  let current_active = history_open(current)
  assert_true(current_active.staircase.unwrap().session is Some(_))
  let current_raw = history_record(current.storage, current_active)
  assert_true(restore_trial(current.storage, current_raw) is Some(_))
  assert_true(restore_trial(old.storage, current_raw) is None)
}
