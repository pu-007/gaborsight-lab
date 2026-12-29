///|
let test_storage : TrialStorage = {
  slot: SessionA,
  build: { revision: Some("test-revision"), artifact: None, },
  algorithm: "fixed",
  frequency_cpd: None,
  mode: SingleTarget,
  config_fingerprint: None,
}

///|
fn test_storage_start() -> Trial {
  let plan = synthetic_plan(target=Second)
  let plan = {
    ..plan,
    source: { ..plan.source, science_revision: Some("test-revision"), },
  }
  trial_state(plan)
}

///|
test "restoring an open attempt keeps the plan and reserves a new attempt number" {
  let ready = test_storage_start()
  let active = trial_transition(ready, Begin(Some(7), true, 100))
  let mut raw = ""
  assert_true(
    save_trial_before_adopting(ready, active, Some(test_storage), (_, value) => {
      raw = value
      true
    }),
  )
  let restored = restore_trial(test_storage, raw).unwrap()
  assert_true(restored.pending_plan() == Some(ready.plan))
  assert_true(restored.attempts[0].outcome == Invalid(PageRestart))
  assert_true(restored.attempts[0].interrupted_at is None)
  assert_eq(restored.accepted_responses, 0)
  assert_true(trial_transition(restored, Begin(None, true, 1)).active is None)
  let retry = trial_transition(restored, Begin(Some(1), true, 1))
  assert_eq(retry.active.unwrap().id, 2)
  assert_true(
    trial_transition(retry, Respond(1, Second, false, false, 100)) == retry,
  )
  assert_true(restore_trial({ ..test_storage, slot: SessionB, }, raw) is None)
  assert_true(restore_trial(test_storage, "{") is None)
}

///|
test "restoring a settled focus loss preserves its reason and attempt number" {
  let ready = test_storage_start()
  let active = trial_transition(ready, Begin(Some(7), true, 100))
  let interrupted = trial_transition(active, Interrupt(FocusLost, 200))
  let mut raw = ""
  assert_true(
    save_trial_before_adopting(active, interrupted, Some(test_storage), (
      _,
      value,
    ) => {
      raw = value
      true
    }),
  )
  let restored = restore_trial(test_storage, raw).unwrap()
  assert_true(restored.attempts == interrupted.attempts)
  assert_true(restored.attempts[0].outcome == Invalid(FocusLost))
  assert_true(restored.pending_plan() == Some(ready.plan))
  assert_true(restored.staircase == ready.staircase)
  assert_true(trial_transition(restored, Begin(None, true, 1)).active is None)
  let retry = trial_transition(restored, Begin(Some(1), true, 1))
  assert_eq(retry.active.unwrap().id, 2)
  assert_eq(retry.accepted_responses, 0)
}

///|
test "only durable boundaries write and a restored completion cannot submit again" {
  let ready = test_storage_start()
  let active = trial_transition(ready, Begin(Some(1), true, 100))
  let answer = finish_intervals(active, 1)
  let response = Respond(1, Second, false, false, 1320)
  let finished = trial_transition(answer, response)
  assert_true(
    save_trial_before_adopting(active, answer, Some(test_storage), (_, _) => {
      abort("intermediate event wrote to storage")
    }),
  )
  assert_false(
    save_trial_before_adopting(answer, finished, Some(test_storage), (_, _) => {
      false
    }),
  )
  let mut raw = ""
  assert_true(
    save_trial_before_adopting(answer, finished, Some(test_storage), (_, value) => {
      raw = value
      true
    }),
  )
  let restored = restore_trial(test_storage, raw).unwrap()
  assert_true(restored == { ..finished, required_calibration_epoch: 1, })
  assert_true(trial_transition(restored, response) == restored)
  assert_true(
    trial_transition(restored, Begin(Some(1), true, 1400)) == restored,
  )
}

///|
test "old checkpoint fields stay missing in history and exports" {
  let first = trial_transition(test_storage_start(), Begin(Some(1), true, 100))
  let open = first.active.unwrap()
  let legacy = { ..first, active: Some({ ..open, plan_snapshot: None, }), }
  let record : SavedTrial = {
    version: 1,
    slot: SessionA,
    protocol_version: None,
    trial: legacy,
  }
  let raw = @json.to_json(record).stringify()
  assert_false(raw.contains("plan_snapshot"))
  assert_false(raw.contains("calibration\""))
  let restored = restore_trial(test_storage, raw).unwrap()
  let attempt = restored.attempts[0]
  assert_true(attempt.calibration is None && attempt.plan_snapshot is None)
  assert_true(attempt.outcome == Invalid(PageRestart))
  let exported = session_json(SessionA, restored)
  assert_true(exported.contains("insufficient_evidence"))
  assert_false(exported.contains("plan_exhausted"))
  let csv = session_csv(SessionA, restored)
  assert_true(
    csv.contains("a,12,1,invalid,PageRestart,2,,test-revision,fixed,"),
  )
}

///|
test "corrupt checkpoints cannot submit the same plan twice in history" {
  let first = start_trial(target=Second)
  let plan = {
    ..first.plan,
    source: { ..first.plan.source, science_revision: Some("test-revision"), },
  }
  let started = trial_transition(trial_state(plan), Begin(Some(1), true, 100))
  let answer = finish_intervals(started, 1)
  let completed = trial_transition(
    answer,
    Respond(1, Second, false, false, 1320),
  )
  let attempt = completed.attempts[0]
  let duplicate = {
    ..completed,
    attempts: [attempt, { ..attempt, id: 2, }],
    next_attempt_id: 2,
    accepted_responses: 2,
  }
  let record : SavedTrial = {
    version: 1,
    slot: SessionA,
    protocol_version: None,
    trial: duplicate,
  }
  assert_true(
    restore_trial(test_storage, @json.to_json(record).stringify()) is None,
  )
}

///|
test "CSV quotes commas quotes and either line ending" {
  assert_eq(csv_field("ordinary"), "ordinary")
  assert_eq(
    csv_field("field,\"quoted\"\r\nnext"),
    "\"field,\"\"quoted\"\"\r\nnext\"",
  )
  assert_eq(csv_field("a\rb"), "\"a\rb\"")
  assert_eq(csv_field("a\nb"), "\"a\nb\"")
}

///|
test "stopping an all-invalid frequency cell is durable and preserves its pending plan" {
  let storage = { ..test_storage, frequency_cpd: Some(4.0), }
  let ready = { ..test_storage_start(), frequency_cpd: Some(4.0), }
  let first = trial_transition(ready, Begin(Some(1), true, 100))
  let calibration : AttemptCalibration = {
    card_mm: 85.6,
    card_buffer_px: 428,
    distance_mm: 500,
    width_css_px: 1440,
    height_css_px: 900,
    width_buffer_px: 1440,
    height_buffer_px: 900,
  }
  let open = {
    ..first,
    active: Some({ ..first.active.unwrap(), calibration: Some(calibration), }),
  }
  assert_true(open.stop() == open)
  let interrupted = trial_transition(open, Interrupt(FocusLost, 200))
  let stopped = interrupted.stop()
  assert_true(stopped.stop() == stopped)
  assert_true(stopped.pending_plan() is None)
  assert_true(
    stopped.plan == interrupted.plan && stopped.attempts == interrupted.attempts,
  )
  assert_eq(stopped.accepted_responses, 0)
  assert_eq(stopped.threshold_reason(), "no_valid_attempts")
  assert_eq(stopped.stop_reason(), "user_stopped")
  assert_false(
    save_trial_before_adopting(interrupted, stopped, Some(storage), (_, _) => {
      false
    }),
  )
  let mut raw = ""
  assert_true(
    save_trial_before_adopting(interrupted, stopped, Some(storage), (_, value) => {
      raw = value
      true
    }),
  )
  assert_true(
    restore_trial(storage, raw).unwrap().stop_reason() == "user_stopped",
  )
  assert_true(restore_trial(test_storage, raw) is None)
  let valid_restore = restore_trial(storage, raw).unwrap()
  assert_eq(valid_restore.required_calibration_epoch, 2)
  let invalid_record : SavedTrial = {
    version: 1,
    slot: SessionA,
    protocol_version: None,
    trial: {
      ..stopped,
      attempts: [{ ..stopped.attempts[0], calibration_epoch: 0, }],
    },
  }
  assert_true(
    restore_trial(storage, @json.to_json(invalid_record).stringify()) is None,
  )
}
