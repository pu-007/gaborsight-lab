///|
fn start_trial(target~ : Interval, epoch~ : Int32 = 1) -> Trial {
  trial_transition(
    trial_state(synthetic_plan(target~)),
    Begin(Some(epoch), true, 100),
  )
}

///|
fn finish_intervals(state : Trial, id : Int32) -> Trial {
  let first = trial_transition(state, FramePresented(id, First, 100, 110, true))
  let first_due = first.active.unwrap().first_due_at.unwrap()
  let gap = trial_transition(
    first,
    Boundary(id, FirstEnd, first_due, first_due),
  )
  let gap_due = gap.active.unwrap().gap_due_at.unwrap()
  let second = trial_transition(gap, Boundary(id, GapEnd, gap_due, gap_due))
  let requested = second.active.unwrap().second_requested_at.unwrap()
  let shown = trial_transition(
    second,
    FramePresented(id, Second, requested, requested + 5, true),
  )
  let second_due = shown.active.unwrap().second_due_at.unwrap()
  trial_transition(shown, Boundary(id, SecondEnd, second_due, second_due))
}

///|
test "calibration and renderer gate begin without recording attempts" {
  let initial = trial_state(synthetic_plan(target=Second))
  let uncalibrated = trial_transition(initial, Begin(None, true, 10))
  assert_eq(uncalibrated.attempts.length(), 0)
  assert_true(uncalibrated.active is None)
  let unavailable = trial_transition(initial, Begin(Some(0), false, 10))
  assert_eq(unavailable.attempts.length(), 0)
  assert_true(unavailable.active is None)
  let invalid_time = trial_transition(initial, Begin(Some(0), true, -1))
  assert_eq(invalid_time.attempts.length(), 0)
  assert_true(invalid_time.active is None)
}

///|
test "interval order blocks input until bounded response window" {
  let first = start_trial(target=Second)
  let id = first.active.unwrap().id
  assert_true(first.stage == Rendering(First))
  assert_true(trial_key(first, "2", false, false, 100) is None)
  let showing_first = trial_transition(
    first,
    FramePresented(id, First, 100, 110, true),
  )
  let first_due = showing_first.active.unwrap().first_due_at.unwrap()
  let gap = trial_transition(
    showing_first,
    Boundary(id, FirstEnd, first_due, first_due),
  )
  assert_true(gap.stage == Gap)
  assert_true(
    trial_transition(gap, Respond(id, Second, false, false, 500)) == gap,
  )
  assert_true(trial_key(gap, "2", false, false, 500) is None)
  let answer = finish_intervals(first, id)
  assert_true(answer.stage == Answer)
  let active = answer.active.unwrap()
  assert_true(active.target == Second)
  assert_eq(active.first_presented_at, Some(110.0))
  assert_eq(active.gap_started_at, Some(first_due))
  assert_true(active.second_presented_at is Some(_))
  assert_eq(active.response_started_at, Some(1315.0))
  let deadline = active.response_deadline_at.unwrap()
  assert_true(trial_key(answer, "x", false, false, 1200) is None)
  let ime = trial_key(answer, "2", false, true, 1320).unwrap()
  assert_true(trial_transition(answer, ime) == answer)
  let late = trial_transition(
    answer,
    Respond(id, Second, false, false, deadline),
  )
  assert_true(late.attempts[0].outcome == Invalid(ResponseTimeout))
  assert_eq(late.accepted_responses, 0)
  assert_true(
    trial_transition(late, Boundary(id, AnswerEnd, deadline, deadline)) == late,
  )
}

///|
test "first eligible key commits once and held or repeated input is ignored" {
  let active = start_trial(target=Second)
  let id = active.active.unwrap().id
  let answer = finish_intervals(active, id)
  let held = trial_key(answer, "2", true, false, 1319).unwrap()
  assert_true(trial_transition(answer, held) == answer)
  let answer_key = trial_key(answer, "2", false, false, 1320).unwrap()
  let complete = trial_transition(answer, answer_key)
  assert_true(complete.stage == Complete)
  assert_eq(complete.accepted_responses, 1)
  assert_eq(complete.attempts.length(), 1)
  assert_eq(complete.attempts[0].plan_id, 12)
  assert_true(complete.attempts[0].target == Second)
  assert_true(complete.attempts[0].outcome == Valid(Second))
  assert_true(complete.attempts[0].selected == Some(Second))
  assert_true(complete.attempts[0].responded_at is Some(_))
  assert_true(trial_transition(complete, answer_key) == complete)
  assert_true(trial_key(complete, "1", false, false, 1320) is None)
}

///|
test "the old attempt cannot end a newer response window or submit its choice" {
  let old = finish_intervals(start_trial(target=First), 1)
  let interrupted = trial_transition(old, Interrupt(FocusLost, 1320))
  let retry = trial_transition(interrupted, Begin(Some(2), true, 100))
  let ready = finish_intervals(retry, 2)
  let deadline = ready.active.unwrap().response_deadline_at.unwrap()
  assert_true(
    trial_transition(ready, Boundary(1, AnswerEnd, deadline, deadline)) == ready,
  )
  assert_true(
    trial_transition(ready, Respond(1, Second, false, false, 1320)) == ready,
  )
  let valid = trial_transition(
    ready,
    trial_key(ready, "1", false, false, deadline - 1).unwrap(),
  )
  assert_true(valid.stage == Complete)
  assert_eq(valid.attempts.length(), 2)
  assert_true(valid.attempts[0].outcome == Invalid(FocusLost))
  assert_true(valid.attempts[1].outcome == Valid(First))
  assert_eq(valid.accepted_responses, 1)
  let timeout = trial_transition(
    ready,
    Boundary(2, AnswerEnd, deadline, deadline),
  )
  assert_true(timeout.attempts[1].outcome == Invalid(ResponseTimeout))
  assert_eq(timeout.accepted_responses, 0)
}

///|
test "blur and fullscreen exit each leave exactly one invalid attempt" {
  for reason in [FocusLost, FullscreenExit] {
    let active = start_trial(target=Second)
    let id = active.active.unwrap().id
    let interrupted = trial_transition(active, Interrupt(reason, 250))
    assert_true(interrupted.stage == Retry)
    assert_eq(interrupted.attempts.length(), 1)
    assert_true(interrupted.attempts[0].outcome == Invalid(reason))
    assert_eq(interrupted.attempts[0].interrupted_at, Some(250.0))
    assert_eq(interrupted.accepted_responses, 0)
    assert_true(
      trial_transition(interrupted, Interrupt(FullscreenExit, 251)) ==
      interrupted,
    )
    let stale = trial_transition(
      trial_transition(interrupted, Begin(Some(2), true, 800)),
      FramePresented(id, First, 100, 110, true),
    )
    assert_true(stale.stage == Rendering(First))
    assert_eq(stale.attempts.length(), 1)
    assert_eq(stale.active.unwrap().id, id + 1)
    assert_eq(stale.active.unwrap().plan_id, active.active.unwrap().plan_id)
    assert_true(stale.active.unwrap().target == Second)
    assert_eq(stale.accepted_responses, 0)
  }
}

///|
test "retry requires a newer calibration epoch and keeps the same plan" {
  let active = start_trial(target=First, epoch=4)
  let interrupted = trial_transition(active, Interrupt(LateBoundary, 800))
  assert_eq(interrupted.attempts.length(), 1)
  assert_true(interrupted.attempts[0].outcome == Invalid(LateBoundary))
  assert_eq(interrupted.accepted_responses, 0)
  let blocked = trial_transition(interrupted, Begin(Some(4), true, 900))
  assert_true(blocked.active is None)
  assert_true(blocked.attempts == interrupted.attempts)
  let retry = trial_transition(interrupted, Begin(Some(5), true, 1000))
  assert_true(retry.stage == Rendering(First))
  assert_eq(retry.active.unwrap().id, 2)
  assert_eq(retry.active.unwrap().plan_id, active.active.unwrap().plan_id)
  assert_true(retry.active.unwrap().target == First)
  assert_eq(retry.attempts.length(), 1)
}

///|
test "a source plan survives interruption and one valid answer records its replay state" {
  let source : TrialPlanSource = {
    science_revision: Some("1c4b9106546ef4316cc9ca7ea2a6aea0a3683f6d"),
    algorithm_version: "minstd-rand-2ifc-v1",
    random_states: Some((1L, 48271L)),
  }
  let plan = { ..synthetic_plan(target=First), id: 1, source, }
  let ready = trial_state(plan)
  let active = trial_transition(ready, Begin(Some(1), true, 100))
  let interrupted = trial_transition(active, Interrupt(FocusLost, 200))
  assert_eq(interrupted.attempts.length(), 1)
  assert_true(interrupted.attempts[0].source == source)
  assert_true(interrupted.attempts[0].selected is None)
  assert_eq(interrupted.accepted_responses, 0)
  let retry = trial_transition(interrupted, Begin(Some(2), true, 100))
  let answer = finish_intervals(retry, 2)
  let stale = Respond(1, First, false, false, 1320)
  assert_true(trial_transition(answer, stale) == answer)
  let response = Respond(2, Second, false, false, 1320)
  let complete = trial_transition(answer, response)
  assert_true(complete.stage == Complete)
  assert_eq(complete.attempts.length(), 2)
  assert_eq(complete.attempts[1].id, 2)
  assert_eq(complete.attempts[1].plan_id, 1)
  assert_true(complete.attempts[1].source == source)
  assert_true(complete.attempts[1].target == First)
  assert_true(complete.attempts[1].outcome == Valid(Second))
  assert_eq(complete.accepted_responses, 1)
  assert_true(trial_transition(complete, response) == complete)
}

///|
test "late frames, render failure, and late timer callbacks do not consume a response" {
  let active = start_trial(target=Second)
  let id = active.active.unwrap().id
  let late_frame = trial_transition(
    active,
    FramePresented(id, First, 100, 181, true),
  )
  assert_eq(late_frame.attempts.length(), 1)
  assert_true(late_frame.attempts[0].outcome == Invalid(LateFrame))
  assert_eq(late_frame.accepted_responses, 0)

  let failed_render = trial_transition(
    trial_transition(
      trial_state(synthetic_plan(target=First)),
      Begin(Some(1), true, 100),
    ),
    FramePresented(1, First, 100, 105, false),
  )
  assert_eq(failed_render.attempts.length(), 1)
  assert_true(failed_render.attempts[0].outcome == Invalid(RendererUnavailable))

  let presenting = trial_transition(
    start_trial(target=First),
    FramePresented(1, First, 100, 105, true),
  )
  let due = presenting.active.unwrap().first_due_at.unwrap()
  let late_timer = trial_transition(
    presenting,
    Boundary(1, FirstEnd, due, due + 81),
  )
  assert_eq(late_timer.attempts.length(), 1)
  assert_true(late_timer.attempts[0].outcome == Invalid(LateBoundary))
  assert_eq(late_timer.accepted_responses, 0)
  assert_true(
    trial_transition(late_timer, Boundary(1, FirstEnd, due, due + 82)) ==
    late_timer,
  )
}
