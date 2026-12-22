///|
let test_storage : TrialStorage = {
  slot: SessionA,
  revision: "test-revision",
  algorithm: "fixed",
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
