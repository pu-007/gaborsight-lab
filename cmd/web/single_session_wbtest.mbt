///|
fn opposite_interval(value : Interval) -> Interval {
  if value == First {
    Second
  } else {
    First
  }
}

///|
fn session_play(
  slot : SessionSlot,
  responses : Array[Bool],
) -> (Training, Trial) {
  let training = single_training(slot, science_030_build)
  let mut trial = training.fresh
  for correct in responses {
    let started = trial_transition(trial, Begin(Some(1), true, 100))
    let id = started.active.unwrap().id
    let answer = finish_intervals(started, id)
    let target = answer.plan.target
    let choice = if correct { target } else { opposite_interval(target) }
    let at = answer.active.unwrap().response_started_at.unwrap() + 5.0
    trial = trial_transition(
      answer,
      Respond(id, choice, false, false, at),
      advance=single_session_advance,
    )
  }
  (training, trial)
}

///|
test "science session estimates after two reversals and keeps transitions" {
  let responses = [true, true, true, false, true, true, true]
  let (training, trial) = session_play(SessionA, responses)
  assert_eq(trial.accepted_responses, 7)
  assert_eq(trial.attempts.length(), 7)
  assert_true(trial.next_plan is None)
  assert_eq(trial.stop_reason(), "reversal_target")
  assert_true(training_checkpoint(training.storage, trial))
  let estimate = session_estimate(trial).unwrap()
  assert_eq(estimate.reason, @staircase.Estimated)
  assert_eq(estimate.used_reversal_count, 2)
  assert_eq(estimate.reversal_count, 2)
  assert_eq(estimate.bound_hit_count, 0)
  match estimate.threshold {
    Some(value) => assert_true((value - 0.282842712474619).abs() <= 1.0e-12)
    None => fail("expected threshold")
  }
  match estimate.log10_sd {
    Some(value) => assert_true((value - 0.2128603512745581).abs() <= 1.0e-12)
    None => fail("expected spread")
  }
  let first = trial.attempts[0]
  assert_eq(first.session_step, Some("Hold"))
  assert_eq(first.session_moved, Some(false))
  assert_eq(first.session_reversal, Some(false))
  let third = trial.attempts[2]
  assert_eq(third.session_step, Some("Decrease"))
  assert_eq(third.session_moved, Some(true))
  assert_eq(trial.attempts[3].session_step, Some("Increase"))
  assert_eq(trial.attempts[3].session_reversal, Some(true))
  assert_eq(trial.threshold_reason(), "estimated")
  let json = session_json(SessionA, trial)
  assert_true(json.contains("\"threshold\""))
  assert_true(json.contains("\"estimate_reason\": \"Estimated\""))
  assert_true(
    json.contains("\"staircase_algorithm_version\": \"staircase-session-v1\""),
  )
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("transition_reversal"))
  assert_true(csv.contains("staircase-session-v1"))
}

///|
test "science session reports no valid responses and user stop distinctly" {
  let training = single_training(SessionB, science_030_build)
  let started = trial_transition(training.fresh, Begin(Some(1), true, 100))
  let interrupted = trial_transition(started, Interrupt(FullscreenExit, 200))
  let stopped = interrupted.stop()
  assert_eq(stopped.stop_reason(), "user_stopped")
  let none_valid = session_estimate(stopped).unwrap()
  assert_eq(none_valid.reason, @staircase.NoValidResponses)
  assert_eq(stopped.threshold_reason(), "no_valid_responses")

  let (_, one_valid) = session_play(SessionA, [true])
  let user_stopped = one_valid.stop()
  assert_eq(user_stopped.stop_reason(), "user_stopped")
  let estimate = session_estimate(user_stopped).unwrap()
  assert_eq(estimate.reason, @staircase.NotStopped)
  assert_eq(user_stopped.threshold_reason(), "not_stopped")
}
