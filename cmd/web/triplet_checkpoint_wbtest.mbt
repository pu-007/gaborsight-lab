///|
test "triplet restart retains the same layout and rejects other protocols and altered replay" {
  let protocol = FlankerSpacing
  let storage = triplet_storage(protocol, SessionA)
  let state = triplet_initial(protocol, SessionA)
  let plan = triplet_plan(protocol, 1, state)
  let ready = trial_state(plan, staircase=state, frequency_cpd=6)
  let cal : AttemptCalibration = {
    card_mm: 85.6,
    card_buffer_px: 802,
    distance_mm: 500,
    width_css_px: 1920,
    height_css_px: 1080,
    width_buffer_px: 3840,
    height_buffer_px: 2160,
  }
  let layout = triplet_layout(cal, plan.triplet.unwrap())
  let begun = trial_transition(ready, Begin(Some(1), true, 0))
  let attempt = {
    ..begun.active.unwrap(),
    calibration: Some(cal),
    layout: Some(layout),
  }
  let begun = { ..begun, active: Some(attempt), }
  let mut raw = ""
  assert_true(
    save_trial_before_adopting(ready, begun, Some(storage), (key, value) => {
      guard key == "gabor-sight:triplet_flanker_spacing_2ifc:v1:a" else {
        return false
      }
      raw = value
      true
    }),
  )
  let restored = restore_trial(storage, raw).unwrap()
  assert_true(restored.attempts[0].outcome == Invalid(PageRestart))
  assert_true(restored.attempts[0].layout == Some(layout))
  assert_true(restored.pending_plan() == Some(plan))
  assert_true(restored.staircase == Some(state))
  assert_true(
    restore_trial(triplet_storage(CenterContrast, SessionA), raw) is None,
  )
  let record : SavedTrial = @json.from_json(@json.parse(raw))
  let changed = {
    ..attempt,
    layout: Some({
      ..layout,
      output: { ..layout.output, width_px: layout.output.width_px - 1, },
    }),
  }
  let changed = { ..record, trial: { ..begun, active: Some(changed), }, }
  assert_true(
    restore_trial(storage, @json.to_json(changed).stringify()) is None,
  )
  assert_true(
    restore_trial(
      storage,
      @json.to_json({ ..record, protocol_version: Some(2), }).stringify(),
    )
    is None,
  )
  let retry = trial_transition(restored, Begin(Some(2), true, 100))
  assert_eq(retry.active.unwrap().id, 2)
  let answer = finish_intervals(retry, 2)
  let valid = trial_transition(
    answer,
    Respond(2, Second, false, false, 1320),
    advance=triplet_advance,
  )
  assert_eq(valid.accepted_responses, 1)
  assert_true(
    trial_transition(
      valid,
      Respond(2, First, false, false, 1320),
      advance=triplet_advance,
    ) ==
    valid,
  )
}
