///|
test "clear plan admits only demonstration increment bounds and uses both science inputs" {
  let cursor = try! @two_interval.State::new(1L)
  let science : ClearScience = (
    { revision: Some("fixture"), artifact: None, },
    (reference, increment) => {
      guard reference == 0.4 else { panic() }
      guard increment == 0.6 else { panic() }
      Some((0.25, 0.64))
    },
  )
  assert_true(clear_plan(science, 1, cursor, 0.4, 0.03) is None)
  assert_true(clear_plan(science, 1, cursor, 0.4, 1.01) is None)
  let plan = clear_plan(science, 1, cursor, 0.4, 0.6).unwrap()
  assert_true(plan.target == First)
  assert_true(
    plan.clear_stimulus ==
    Some({
      reference_contrast: 0.4,
      first_contrast: 0.64,
      second_contrast: 0.25,
    }),
  )
  assert_eq(plan.source.science_revision.unwrap(), "fixture")
  assert_true({ ..test_storage, mode: ClearImage, }.key() != test_storage.key())
}

///|
test "installed clear adapter produces both orders and rejects an out-of-range reference before begin" {
  guard clear_science() is Some(science) else {
    assert_true(clear_training(SessionA) is None)
    return
  }
  let first = try! @two_interval.State::new(1L)
  let second = try! @two_interval.State::new(30000L)
  assert_true(clear_plan(science, 1, first, 0.75, 0.6) is None)
  let a = clear_training(SessionA).unwrap()
  let b = clear_training(SessionB).unwrap()
  let first_patch = a.fresh.plan.clear_stimulus.unwrap()
  let second_patch = b.fresh.plan.clear_stimulus.unwrap()
  assert_true(a.fresh.plan.target == First)
  assert_true(b.fresh.plan.target == Second)
  assert_eq(first_patch.first_contrast, second_patch.second_contrast)
  assert_eq(first_patch.second_contrast, second_patch.first_contrast)
  assert_true((first_patch.first_contrast - 0.64).abs() < 2.0e-16)
  assert_eq(first_patch.second_contrast, 0.25)
  assert_true(clear_plan(science, 1, second, 0.5, 1.0) is Some(_))
  let paint_free = trial_transition(a.fresh, Begin(Some(1), false, 1))
  assert_true(paint_free.active is None)
  assert_true(paint_free.attempts.is_empty())
  assert_false(
    checkpoint_plan(a.storage, {
      ..a.fresh.plan,
      clear_stimulus: Some(second_patch),
    }),
  )
  assert_false(
    checkpoint_plan(
      single_training(SessionA, single_legacy_build).storage,
      a.fresh.plan,
    ),
  )
  assert_false(
    checkpoint_plan(
      a.storage,
      single_training(SessionA, single_legacy_build).fresh.plan,
    ),
  )
}

///|
test "clear demo applies the linear bounds and resets the third correct streak" {
  guard clear_science() is Some(science) else { return }
  let seed = try! @two_interval.State::new(1L)
  for
    (increment, streak, correct, expected, step) in [
      (0.04, 2, true, 0.04, -0.1),
      (1.0, 0, false, 1.0, 0.1),
      (0.6, 2, true, 0.5, -0.1),
      (0.5, 0, false, 0.6, 0.1),
    ] {
    let plan = clear_plan(science, 1, seed, clear_reference, increment).unwrap()
    let result = clear_advance(
      science,
      plan,
      {
        cursor: seed.value,
        streak,
        contrast: increment,
        spacing_lambda: None,
        session: None,
      },
      correct,
    )
    let (after, request, next) = (result.state, result.step, result.next)
    assert_eq(after.streak, 0)
    assert_eq(after.contrast, expected)
    assert_eq(request, step)
    assert_eq(next.unwrap().contrast, expected)
  }
}

///|
test "combined checkpoint replay keeps five conditions distinct and rejects clear tampering" {
  guard clear_training(SessionA) is Some(clear) else { return }
  let build = clear.storage.build
  let others = [
    single_storage(SessionA, build),
    triplet_storage(CenterContrast, SessionA, build~),
    triplet_storage(FlankerSpacing, SessionA, build~),
    triplet_storage(UnflankedControl, SessionA, build~),
  ]
  let active = history_open(clear)
  let raw = history_record(clear.storage, active)
  assert_true(
    restore_trial(clear.storage, raw).unwrap().attempts[0].outcome ==
    Invalid(PageRestart),
  )
  for storage in others {
    assert_true(storage.key() != clear.storage.key())
    assert_true(restore_trial(storage, raw) is None)
  }
  let answered = trial_transition(
    finish_intervals(active, 1),
    Respond(1, First, false, false, 1320),
    advance=clear.advance,
  )
  assert_true(
    restore_trial(clear.storage, history_record(clear.storage, answered))
    is Some(_),
  )
  let first = answered.attempts[0]
  let forged = { ..answered, attempts: [{ ..first, step: Some(0.1), }], }
  assert_true(
    restore_trial(clear.storage, history_record(clear.storage, forged)) is None,
  )
}
