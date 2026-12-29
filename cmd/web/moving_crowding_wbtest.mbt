///|
fn moving_finish_first(state : Trial, id : Int32) -> Trial {
  let requested = state.active.unwrap().first_requested_at
  let presented = trial_transition(
    state,
    FramePresented(id, First, requested, requested + 10.0, true),
  )
  let due = presented.active.unwrap().first_due_at.unwrap()
  trial_transition(presented, Boundary(id, FirstEnd, due, due))
}

///|
fn moving_answer(trial : Trial, correct : Bool) -> Trial raise {
  let begun = trial_transition(trial, Begin(Some(1), true, 100))
  let started = {
    ..begun,
    active: Some({ ..begun.active.unwrap(), calibration: Some(modes_cal()), }),
  }
  let id = started.active.unwrap().id
  let answering = moving_finish_first(started, id)
  assert_true(answering.stage == Answer)
  assert_true(answering.active.unwrap().gap_started_at is None)
  assert_true(answering.active.unwrap().second_requested_at is None)
  let at = answering.active.unwrap().response_started_at.unwrap() + 5.0
  let target = answering.plan.target
  let choice = if correct { target } else { opposite_interval(target) }
  trial_transition(
    answering,
    Respond(id, choice, false, false, at),
    advance=moving_advance,
  )
}

///|
test "moving Gabor uses one interval, four directions and replays transitions" {
  let training = moving_training(SessionA, science_040_build)
  assert_true(training.storage.mode == MovingGabor)
  assert_true(training.storage.key().contains("moving_gabor"))
  let mut trial = training.fresh
  let responses = [true, false, true, false]
  for correct in responses {
    trial = moving_answer(trial, correct)
  }
  assert_eq(trial.accepted_responses, 4)
  assert_true(trial.next_plan is None)
  assert_eq(trial.stop_reason(), "plan_exhausted")
  assert_eq(trial.attempts.length(), 4)
  let directions = trial.attempts.map(attempt => {
    attempt.plan_snapshot.unwrap().moving.unwrap().direction
  })
  assert_true(directions == [Left, Right, Up, Down])
  for attempt in trial.attempts {
    let condition = attempt.plan_snapshot.unwrap().moving.unwrap()
    assert_true(attempt.staircase_before.unwrap().contrast >= moving_min_deg)
    assert_true(attempt.staircase_before.unwrap().contrast <= moving_max_deg)
    assert_true(attempt.target == moving_correct_interval(condition.direction))
    assert_eq(
      condition.key_mapping,
      "left_down_to_left_key;right_up_to_right_key",
    )
    assert_true(attempt.first_requested_at <= attempt.responded_at.unwrap())
  }
  assert_true(training_checkpoint(training.storage, trial))
  let json = session_json(SessionA, trial)
  assert_true(json.contains("\"protocol\": \"moving_gabor_direction_1afc_v1\""))
  assert_true(json.contains("\"moving_condition\""))
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("moving_direction"))
  assert_true(csv.contains("key_mapping"))
  assert_eq(csv.split("\r\n").count(), 6)
  let raw = modes_record(training.storage, trial)
  assert_true(restore_trial(training.storage, raw) is Some(_))
  let first = trial.attempts[0]
  let forged = {
    ..trial,
    attempts: [{ ..first, step: Some(0.5), }, ..trial.attempts[1:]],
  }
  assert_true(
    restore_trial(training.storage, modes_record(training.storage, forged))
    is None,
  )
  let bad_plan = {
    ..trial,
    plan: {
      ..trial.plan,
      moving: Some({ ..trial.plan.moving.unwrap(), direction: Up, }),
    },
  }
  assert_true(
    restore_trial(training.storage, modes_record(training.storage, bad_plan))
    is None,
  )
}

///|
test "moving Gabor supports arrow keys and retry without advancing" {
  let training = moving_training(SessionB, science_040_build)
  let started = trial_transition(training.fresh, Begin(Some(1), true, 100))
  let id = started.active.unwrap().id
  let answering = moving_finish_first(started, id)
  let left = trial_key(answering, "ArrowLeft", false, false, 2000)
  assert_true(left is Some(Respond(1, First, false, false, 2000)))
  let right = trial_key(answering, "ArrowRight", false, false, 2000)
  assert_true(right is Some(Respond(1, Second, false, false, 2000)))
  let interrupted = trial_transition(
    started,
    Interrupt(FocusLost, 150),
    advance=moving_advance,
  )
  assert_true(interrupted.stage == Retry)
  let has_moving = interrupted.plan.moving is Some(_)
  assert_true(has_moving)
  let retried = trial_transition(interrupted, Begin(Some(2), true, 300))
  assert_eq(retried.active.unwrap().plan_id, 1)
  assert_true(retried.staircase == interrupted.staircase)
}

///|
test "crowding array plans, transitions, replay and pixel masks" {
  let training = crowding_training(SessionA, science_040_build)
  assert_true(training.storage.mode == Crowding)
  assert_true(training.storage.key().contains("crowding"))
  let mut trial = training.fresh
  for correct in [true, true, false, true] {
    let begun = trial_transition(trial, Begin(Some(1), true, 100))
    let started = {
      ..begun,
      active: Some({ ..begun.active.unwrap(), calibration: Some(modes_cal()), }),
    }
    let id = started.active.unwrap().id
    let target = started.plan.target
    let answering = finish_intervals(started, id)
    let at = answering.active.unwrap().response_started_at.unwrap() + 5.0
    let choice = if correct { target } else { opposite_interval(target) }
    trial = trial_transition(
      answering,
      Respond(id, choice, false, false, at),
      advance=crowding_advance,
    )
  }
  assert_eq(trial.accepted_responses, 4)
  assert_true(trial.next_plan is None)
  assert_eq(trial.stop_reason(), "plan_exhausted")
  let openings = trial.attempts.map(attempt => {
    attempt.plan_snapshot.unwrap().crowding.unwrap().opening
  })
  assert_true(openings == [Right, Down, Left, Up])
  assert_true(training_checkpoint(training.storage, trial))
  let json = session_json(SessionA, trial)
  assert_true(json.contains("\"protocol\": \"crowding_letter_array_2ifc_v1\""))
  assert_true(json.contains("\"crowding_condition\""))
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("crowding_opening"))
  assert_true(csv.contains("center_spacing_deg"))
  assert_eq(csv.split("\r\n").count(), 6)
  assert_true(
    restore_trial(training.storage, modes_record(training.storage, trial))
    is Some(_),
  )
  let bad_plan = {
    ..trial,
    plan: {
      ..trial.plan,
      crowding: Some({ ..trial.plan.crowding.unwrap(), opening: Left, }),
    },
  }
  assert_true(
    restore_trial(training.storage, modes_record(training.storage, bad_plan))
    is None,
  )
  let cal = modes_cal()
  let plan = crowding_plan(
    1,
    try! @two_interval.State::new(1L),
    0.5,
    build=science_040_build,
  )
  let frames = crowding_frames(cal, plan)
  assert_true(frames.window.width_px > 0 && frames.window.height_px > 0)
  assert_true(frames.window.left_px >= 0 && frames.window.top_px >= 0)
  assert_true(frames.window.left_px + frames.window.width_px <= 1440)
  assert_true(frames.window.top_px + frames.window.height_px <= 900)
  assert_eq(frames.background_gray8.to_int(), 188)
  assert_eq(frames.foreground_gray8.to_int(), 113)
  assert_true(frames.absent != frames.present)
  assert_eq(frames.absent.length(), frames.present.length())
  let mut differences = 0
  for index in 0..<frames.present.length() {
    let absent = frames.absent[index].to_int()
    let present = frames.present[index].to_int()
    assert_true(absent == 188 || absent == 113)
    assert_true(present == 188 || present == 113)
    if absent != present {
      differences += 1
      assert_eq(absent, 188)
      assert_eq(present, 113)
    }
  }
  assert_true(differences > 300)
  // The four canvas-center pixels fall in the center letter and change.
  let width = frames.window.width_px
  for (row, column) in [(119, 119), (119, 120), (120, 119), (120, 120)] {
    let index = row * width + column
    assert_eq(frames.absent[index].to_int(), 188)
    assert_eq(frames.present[index].to_int(), 113)
  }
  let small = { ..cal, width_buffer_px: 120, height_buffer_px: 120, }
  try ignore(crowding_frames(small, plan)) catch {
    @crowding.Clipped => ()
    _ => fail("wrong crowding clipping error")
  } noraise {
    _ => fail("accepted a clipped crowding window")
  }
}

///|
test "moving and crowding restore open attempts and keep plans on timeout" {
  let modes : Array[(Training, StaircaseAdvance)] = [
    (moving_training(SessionA, science_040_build), moving_advance),
    (crowding_training(SessionA, science_040_build), crowding_advance),
  ]
  for (training, advance) in modes {
    let begun = trial_transition(training.fresh, Begin(Some(1), true, 100))
    let started = {
      ..begun,
      active: Some({ ..begun.active.unwrap(), calibration: Some(modes_cal()), }),
    }
    match
      restore_trial(training.storage, modes_record(training.storage, started)) {
      Some(restored) => {
        assert_true(restored.stage == Retry)
        assert_eq(restored.attempts.length(), 1)
        assert_true(restored.attempts[0].outcome == Invalid(PageRestart))
        assert_true(restored.plan == started.plan)
        assert_true(restored.staircase == started.staircase)
        assert_true(restored.active is None)
      }
      None => fail("open attempt was not restored as PageRestart")
    }
    let id = started.active.unwrap().id
    let answering = if training.storage.mode == MovingGabor {
      moving_finish_first(started, id)
    } else {
      finish_intervals(started, id)
    }
    let timed = trial_transition(
      answering,
      Interrupt(ResponseTimeout, 5000),
      advance~,
    )
    assert_eq(timed.attempts.length(), 1)
    assert_true(timed.attempts[0].outcome == Invalid(ResponseTimeout))
    assert_true(timed.attempts[0].staircase_after is None)
    assert_true(timed.plan == started.plan)
    assert_true(timed.staircase == started.staircase)
    assert_eq(timed.accepted_responses, 0)
  }
}

///|
fn modes_cal() -> AttemptCalibration {
  {
    card_mm: 85.6,
    card_buffer_px: 401,
    distance_mm: 500,
    width_css_px: 1440,
    height_css_px: 900,
    width_buffer_px: 1440,
    height_buffer_px: 900,
  }
}

///|
fn modes_record(storage : TrialStorage, trial : Trial) -> String {
  let record : SavedTrial = {
    version: 1,
    slot: storage.slot,
    protocol_version: storage.mode.triplet().map(_ => triplet_protocol_version),
    trial,
  }
  @json.to_json(record).stringify()
}

///|
fn moving_answer_with(
  trial : Trial,
  correct : Bool,
  advance : StaircaseAdvance,
) -> Trial {
  let begun = trial_transition(trial, Begin(Some(1), true, 100))
  let started = {
    ..begun,
    active: Some({ ..begun.active.unwrap(), calibration: Some(modes_cal()), }),
  }
  let id = started.active.unwrap().id
  let answering = moving_finish_first(started, id)
  let at = answering.active.unwrap().response_started_at.unwrap() + 5.0
  let target = answering.plan.target
  let choice = if correct { target } else { opposite_interval(target) }
  trial_transition(answering, Respond(id, choice, false, false, at), advance~)
}

///|
fn crowding_answer_with(
  trial : Trial,
  correct : Bool,
  advance : StaircaseAdvance,
) -> Trial {
  let begun = trial_transition(trial, Begin(Some(1), true, 100))
  let started = {
    ..begun,
    active: Some({ ..begun.active.unwrap(), calibration: Some(modes_cal()), }),
  }
  let id = started.active.unwrap().id
  let target = started.plan.target
  let answering = finish_intervals(started, id)
  let at = answering.active.unwrap().response_started_at.unwrap() + 5.0
  let choice = if correct { target } else { opposite_interval(target) }
  trial_transition(answering, Respond(id, choice, false, false, at), advance~)
}

///|
fn next_opening(opening : CrowdingOpening) -> CrowdingOpening {
  match opening {
    CrowdingOpening::Right => CrowdingOpening::Down
    CrowdingOpening::Down => CrowdingOpening::Left
    CrowdingOpening::Left => CrowdingOpening::Up
    CrowdingOpening::Up => CrowdingOpening::Right
  }
}

///|
fn direction_answer_with(
  trial : Trial,
  correct : Bool,
  advance : StaircaseAdvance,
) -> Trial raise {
  let begun = trial_transition(trial, Begin(Some(1), true, 100))
  let started = {
    ..begun,
    active: Some({ ..begun.active.unwrap(), calibration: Some(modes_cal()), }),
  }
  let id = started.active.unwrap().id
  let answering = moving_finish_first(started, id)
  assert_true(answering.stage == Answer)
  assert_true(answering.active.unwrap().gap_started_at is None)
  let condition = answering.plan.crowding.unwrap()
  let opening = if correct {
    condition.opening
  } else {
    next_opening(condition.opening)
  }
  let at = answering.active.unwrap().response_started_at.unwrap() + 5.0
  trial_transition(
    answering,
    RespondOpening(id, opening, false, false, at),
    advance~,
  )
}

///|
test "moving session with Science 0.5.0 estimates threshold and replays" {
  let training = moving_training(SessionA, science_050_build)
  assert_true(training.storage.mode == MovingGabor)
  assert_true(training.storage.key().contains("moving_gabor"))
  let mut trial = training.fresh
  assert_true(trial.staircase.unwrap().session is Some(_))
  for correct in [true, true, true, false, true, true, true] {
    trial = moving_answer_with(trial, correct, moving_session_advance)
  }
  assert_eq(trial.accepted_responses, 7)
  assert_true(trial.next_plan is None)
  assert_eq(trial.stop_reason(), "reversal_target")
  let estimate = session_estimate(trial).unwrap()
  assert_eq(estimate.reason, @staircase.Estimated)
  match estimate.threshold {
    Some(value) => assert_true((value - 0.9486832980505138).abs() <= 1.0e-12)
    None => fail("expected moving threshold")
  }
  assert_true(training_checkpoint(training.storage, trial))
  let json = session_json(SessionA, trial)
  assert_true(json.contains("\"protocol\": \"moving_gabor_direction_1afc_v1\""))
  assert_true(json.contains("\"threshold_unit\": \"deg\""))
  assert_true(json.contains("\"step_domain\": \"linear\""))
  assert_true(
    json.contains("\"staircase_algorithm_version\": \"staircase-session-v1\""),
  )
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("applied_level_step"))
  assert_true(csv.contains("\"decrease_step\""))
  assert_eq(csv.split("\r\n").count(), 9)
  let raw = modes_record(training.storage, trial)
  assert_true(restore_trial(training.storage, raw) is Some(_))
  let first = trial.attempts[0]
  let forged = {
    ..trial,
    attempts: [{ ..first, step: Some(0.5), }, ..trial.attempts[1:]],
  }
  assert_true(
    restore_trial(training.storage, modes_record(training.storage, forged))
    is None,
  )
}

///|
test "crowding session with Science 0.5.0 estimates threshold and replays" {
  let training = crowding_training(SessionA, science_050_build)
  assert_true(training.storage.mode == Crowding)
  assert_true(training.fresh.staircase.unwrap().session is Some(_))
  let mut trial = training.fresh
  for correct in [true, true, true, false, true, true, true] {
    trial = crowding_answer_with(trial, correct, crowding_session_advance)
  }
  assert_eq(trial.accepted_responses, 7)
  assert_true(trial.next_plan is None)
  assert_eq(trial.stop_reason(), "reversal_target")
  let estimate = session_estimate(trial).unwrap()
  assert_eq(estimate.reason, @staircase.Estimated)
  match estimate.threshold {
    Some(value) => assert_true((value - 0.4472135954999579).abs() <= 1.0e-12)
    None => fail("expected crowding threshold")
  }
  assert_true(training_checkpoint(training.storage, trial))
  let json = session_json(SessionA, trial)
  assert_true(json.contains("\"protocol\": \"crowding_letter_array_2ifc_v1\""))
  assert_true(json.contains("\"threshold_unit\": \"michelson_ratio\""))
  assert_true(json.contains("\"step_domain\": \"linear\""))
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("applied_level_step"))
  assert_true(csv.contains("\"decrease_step\""))
  assert_true(
    restore_trial(training.storage, modes_record(training.storage, trial))
    is Some(_),
  )
}

///|
test "crowding opening direction protocol records four-way answers and exports" {
  let training = crowding_direction_training(SessionA, science_050_build)
  assert_true(training.storage.mode == CrowdingDirection)
  assert_true(training.storage.key().contains("crowding-direction"))
  assert_true(
    training.storage.key() !=
    crowding_storage(SessionA, science_050_build).key(),
  )
  assert_true(training.fresh.plan.crowding_direction == Some(true))
  assert_true(training.fresh.plan.gap_ms == 0.0)
  assert_true(training.fresh.staircase.unwrap().session is Some(_))
  let mut trial = training.fresh
  for correct in [true, true, true, false, true, true, true] {
    trial = direction_answer_with(trial, correct, crowding_direction_advance)
  }
  assert_eq(trial.accepted_responses, 7)
  assert_true(trial.next_plan is None)
  assert_eq(trial.stop_reason(), "reversal_target")
  assert_true(trial.attempts[0].outcome is ValidOpening(CrowdingOpening::Right))
  let estimate = session_estimate(trial).unwrap()
  assert_eq(estimate.reason, @staircase.Estimated)
  match estimate.threshold {
    Some(value) => assert_true((value - 0.4472135954999579).abs() <= 1.0e-12)
    None => fail("expected direction threshold")
  }
  assert_true(training_checkpoint(training.storage, trial))
  let json = session_json(SessionA, trial)
  assert_true(
    json.contains("\"protocol\": \"crowding_opening_direction_4afc_v1\""),
  )
  assert_true(json.contains("\"opening_key_mapping\""))
  assert_true(json.contains("\"selected_opening\""))
  assert_true(json.contains("\"threshold_unit\": \"michelson_ratio\""))
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("response_opening"))
  assert_true(csv.contains("opening_key_mapping"))
  assert_eq(csv.split("\r\n").count(), 9)
  let raw = modes_record(training.storage, trial)
  assert_true(restore_trial(training.storage, raw) is Some(_))
  let first = trial.attempts[0]
  let forged = {
    ..trial,
    attempts: [
      { ..first, selected_opening: Some(CrowdingOpening::Left), },
      ..trial.attempts[1:],
    ],
  }
  assert_true(
    restore_trial(training.storage, modes_record(training.storage, forged))
    is None,
  )
  let begun = trial_transition(training.fresh, Begin(Some(1), true, 100))
  let started = {
    ..begun,
    active: Some({ ..begun.active.unwrap(), calibration: Some(modes_cal()), }),
  }
  let id = started.active.unwrap().id
  let answering = moving_finish_first(started, id)
  assert_true(
    trial_key(answering, "ArrowRight", false, false, 2000)
    is Some(RespondOpening(1, CrowdingOpening::Right, false, false, 2000)),
  )
  assert_true(
    trial_key(answering, "ArrowDown", false, false, 2000)
    is Some(RespondOpening(1, CrowdingOpening::Down, false, false, 2000)),
  )
  assert_true(
    trial_key(answering, "ArrowLeft", false, false, 2000)
    is Some(RespondOpening(1, CrowdingOpening::Left, false, false, 2000)),
  )
  assert_true(
    trial_key(answering, "ArrowUp", false, false, 2000)
    is Some(RespondOpening(1, CrowdingOpening::Up, false, false, 2000)),
  )
  assert_true(
    trial_key(answering, "2", false, false, 2000)
    is Some(RespondOpening(1, CrowdingOpening::Down, false, false, 2000)),
  )
  assert_true(trial_key(answering, "w", false, false, 2000) is None)
  let at = answering.active.unwrap().response_started_at.unwrap() + 5.0
  let ignored = trial_transition(
    answering,
    Respond(id, First, false, false, at),
    advance=crowding_direction_advance,
  )
  assert_true(ignored.stage == Answer)
}
