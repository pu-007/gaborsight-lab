///|
test "three-Gabor plans lock the wings and separate sigma from lambda" {
  let state : StaircaseState = {
    cursor: 2147483646L,
    streak: 2,
    contrast: 0.4,
    spacing_lambda: None,
    session: None,
  }
  let contrast = triplet_plan(CenterContrast, 1, state)
  assert_eq(contrast.target == Second, true)
  let fixed = contrast.triplet.unwrap()
  assert_eq(fixed.spacing.unwrap().unit, "sigma")
  assert_true(
    (fixed.spacing.unwrap().center_to_flanker_deg - 0.6).abs() < 0.000000000001,
  )
  let result = triplet_advance(contrast, state, true)
  let (after, next) = (result.state, result.next)
  assert_eq(after.contrast, 0.3)
  assert_true(next.unwrap().triplet == contrast.triplet)
  let spacing_state = { ..state, spacing_lambda: Some(3.0), }
  let spacing = triplet_plan(FlankerSpacing, 1, spacing_state)
  assert_eq(
    spacing.triplet.unwrap().spacing.unwrap().center_to_flanker_deg,
    0.5,
  )
  let result = triplet_advance(spacing, spacing_state, true)
  let (after, step, next) = (result.state, result.step, result.next)
  assert_eq(step, -0.5)
  assert_true(after.spacing_lambda == Some(2.5))
  assert_eq(next.unwrap().contrast, 0.4)
  let control = triplet_plan(UnflankedControl, 1, state)
  assert_true(control.triplet.unwrap().spacing is None)
  assert_eq(control.contrast, contrast.contrast)
  assert_true(control.source == contrast.source)
}

///|
test "three-Gabor increments are bounded in each protocol's own unit" {
  let state : StaircaseState = {
    cursor: 1L,
    streak: 2,
    contrast: 0.1,
    spacing_lambda: None,
    session: None,
  }
  let after = triplet_advance(
      triplet_plan(CenterContrast, 1, state),
      state,
      true,
    ).state
  assert_eq(after.contrast, 0.1)
  let state = { ..state, contrast: 0.6, }
  let result = triplet_advance(
    triplet_plan(CenterContrast, 4, state),
    state,
    false,
  )
  let (after, step, next) = (result.state, result.step, result.next)
  assert_eq(after.contrast, 0.6)
  assert_eq(step, 0.1)
  assert_true(next is None)
  let state = { ..state, contrast: 0.4, spacing_lambda: Some(6), }
  let result = triplet_advance(
    triplet_plan(FlankerSpacing, 1, state),
    state,
    false,
  )
  let (after, step) = (result.state, result.step)
  assert_true(after.spacing_lambda == Some(6))
  assert_eq(step, 0.5)
  let state = { ..state, spacing_lambda: Some(2), }
  let after = triplet_advance(
      triplet_plan(FlankerSpacing, 1, state),
      state,
      true,
    ).state
  assert_true(after.spacing_lambda == Some(2))
}
