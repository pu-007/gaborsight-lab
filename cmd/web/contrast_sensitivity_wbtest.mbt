///|
fn cs_play(
  state : Trial,
  responses : Array[Bool],
  advance : StaircaseAdvance,
) -> Trial {
  let mut trial = state
  for correct in responses {
    let started = trial_transition(trial, Begin(Some(1), true, 100))
    let id = started.active.unwrap().id
    let answer = finish_intervals(started, id)
    let target = answer.plan.target
    let choice = if correct {
      target
    } else if target == First {
      Second
    } else {
      First
    }
    let at = answer.active.unwrap().response_started_at.unwrap() + 5.0
    trial = trial_transition(
      answer,
      Respond(id, choice, false, false, at),
      advance~,
    )
  }
  trial
}

///|
fn cs_full_triplet(
  protocol : TripletProtocol,
  responses : Array[Bool],
) -> Trial {
  let initial = triplet_session_initial(protocol, SessionA)
  let fresh = trial_state(
    triplet_plan(protocol, 1, initial, build=science_061_build),
    staircase=initial,
    frequency_cpd=6,
  )
  if responses.is_empty() {
    fresh
  } else {
    cs_play(fresh, responses, triplet_session_advance)
  }
}

///|
test "contrast sensitivity converts only single and unflanked detection thresholds" {
  let seven = [true, true, true, false, true, true, true]
  let single = single_training(SessionA, science_061_build)
  let single_fresh = contrast_sensitivity_for_trial(single.fresh)
  assert_true(single_fresh.applicable)
  assert_true(single_fresh.value is None)
  assert_eq(single_fresh.reason, "threshold_missing")
  let single_trial = cs_play(single.fresh, seven, single.advance)
  let single_estimate = session_estimate(single_trial).unwrap()
  let threshold = single_estimate.threshold.unwrap()
  let result = contrast_sensitivity_for_trial(single_trial)
  assert_true(result.applicable)
  assert_eq(result.reason, "estimated")
  match result.value {
    Some(value) => assert_true((value - 1.0 / threshold).abs() < 1.0e-12)
    None => fail("expected single contrast sensitivity")
  }

  let control_fresh = cs_full_triplet(UnflankedControlFull, [])
  let control_fresh_result = contrast_sensitivity_for_trial(control_fresh)
  assert_true(control_fresh_result.applicable)
  assert_eq(control_fresh_result.reason, "threshold_missing")
  let control_trial = cs_full_triplet(UnflankedControlFull, seven)
  let control_threshold = session_estimate(control_trial).unwrap().threshold.unwrap()
  let control_result = contrast_sensitivity_for_trial(control_trial)
  assert_true(control_result.applicable)
  assert_eq(control_result.reason, "estimated")
  match control_result.value {
    Some(value) =>
      assert_true((value - 1.0 / control_threshold).abs() < 1.0e-12)
    None => fail("expected control contrast sensitivity")
  }

  let demo_initial = triplet_initial(UnflankedControl, SessionA)
  let demo_trial = trial_state(
    triplet_plan(UnflankedControl, 1, demo_initial, build=science_061_build),
    staircase=demo_initial,
    frequency_cpd=6,
  )
  let demo_result = contrast_sensitivity_for_trial(demo_trial)
  assert_true(demo_result.applicable)
  assert_eq(demo_result.reason, "threshold_missing")

  let center = cs_full_triplet(CenterContrastFull, seven)
  let spacing = cs_full_triplet(FlankerSpacingFull, seven)
  let clear = clear_full_training(SessionA).unwrap()
  let moving = moving_training(SessionA, science_061_build)
  let crowding = crowding_training(SessionA, science_061_build)
  let direction = crowding_direction_training(SessionA, science_061_build)
  let cases : Array[(String, Trial)] = [
    ("center", center),
    ("spacing", spacing),
    ("clear", clear.fresh),
    ("moving", moving.fresh),
    ("crowding", crowding.fresh),
    ("direction", direction.fresh),
  ]
  for (label, trial) in cases {
    let outcome = contrast_sensitivity_for_trial(trial)
    assert_false(outcome.applicable)
    assert_true(outcome.value is None)
    assert_eq(outcome.reason, "not_applicable_protocol")
    ignore(label)
  }
}

///|
test "contrast sensitivity maps invalid and overflowing thresholds explicitly" {
  let valid = contrast_sensitivity_from_threshold(0.5)
  assert_eq(valid.value, Some(2.0))
  assert_eq(valid.reason, "estimated")
  for bad in [0.0, -0.1, 1.0000000000000002] {
    let outcome = contrast_sensitivity_from_threshold(bad)
    assert_true(outcome.applicable)
    assert_true(outcome.value is None)
    assert_eq(outcome.reason, "invalid_threshold")
  }
  let zero = 0.0
  let nan = zero / zero
  let too_big = contrast_sensitivity_from_threshold(nan)
  assert_eq(too_big.reason, "invalid_threshold")
  assert_true(too_big.value is None)
  let tiny = contrast_sensitivity_from_threshold(1.0e-309)
  assert_eq(tiny.reason, "out_of_range")
  assert_true(tiny.value is None)
}

///|
test "contrast sensitivity export preserves source, unit, reasons and threshold" {
  let seven = [true, true, true, false, true, true, true]
  let single = single_training(SessionA, science_061_build)
  let trial = cs_play(single.fresh, seven, single.advance)
  let threshold = session_estimate(trial).unwrap().threshold.unwrap()
  let parsed : Json = @json.parse(session_json(SessionA, trial)) catch {
    _ => panic()
  }
  match parsed {
    {
      "result": {
        "threshold": Number(export_threshold, ..),
        "threshold_unit": String(threshold_unit),
        "contrast_sensitivity": Number(value, ..),
        "contrast_sensitivity_unit": String(unit),
        "contrast_sensitivity_source": String(source),
        "contrast_sensitivity_reason": String(reason),
        ..
      },
      ..
    } => {
      assert_true((export_threshold - threshold).abs() < 1.0e-12)
      assert_eq(threshold_unit, "michelson_ratio")
      assert_true((value - 1.0 / threshold).abs() < 1.0e-12)
      assert_eq(unit, "contrast_sensitivity")
      assert_eq(
        source, "pu-007/gaborsight-science@0.6.1/photometry.contrast_sensitivity",
      )
      assert_eq(reason, "estimated")
    }
    _ => fail("unexpected single export result shape")
  }
  let csv = session_csv(SessionA, trial)
  let lines = csv.split("\r\n").collect()
  assert_true(lines.length() >= 2)
  let header = lines[0].split(",").collect()
  assert_eq(header[header.length() - 4], "contrast_sensitivity")
  assert_eq(header[header.length() - 3], "contrast_sensitivity_unit")
  assert_eq(header[header.length() - 2], "contrast_sensitivity_source")
  assert_eq(header[header.length() - 1], "contrast_sensitivity_reason")
  let cells = lines[1].split(",").collect()
  assert_eq(cells[cells.length() - 3], "contrast_sensitivity")
  assert_eq(
    cells[cells.length() - 2],
    "pu-007/gaborsight-science@0.6.1/photometry.contrast_sensitivity",
  )
  assert_eq(cells[cells.length() - 1], "estimated")
  let csv_value : Double = @string.parse_double(cells[cells.length() - 4][:]) catch {
    _ => fail("invalid CSV contrast sensitivity")
  }
  assert_true((csv_value - 1.0 / threshold).abs() < 1.0e-12)

  let spacing = cs_full_triplet(FlankerSpacingFull, seven)
  let spacing_json = session_json(SessionA, spacing)
  assert_true(spacing_json.contains("\"threshold_unit\": \"lambda\""))
  assert_true(spacing_json.contains("\"contrast_sensitivity\": null"))
  assert_true(
    spacing_json.contains(
      "\"contrast_sensitivity_reason\": \"not_applicable_protocol\"",
    ),
  )
  let spacing_csv = session_csv(SessionA, spacing)
  let spacing_lines = spacing_csv.split("\r\n").collect()
  assert_true(spacing_lines.length() >= 2)
  let spacing_cells = spacing_lines[1].split(",").collect()
  assert_eq(spacing_cells[spacing_cells.length() - 4], "")
  assert_eq(spacing_cells[spacing_cells.length() - 3], "contrast_sensitivity")
  assert_eq(
    spacing_cells[spacing_cells.length() - 2],
    "pu-007/gaborsight-science@0.6.1/photometry.contrast_sensitivity",
  )
  assert_eq(
    spacing_cells[spacing_cells.length() - 1],
    "not_applicable_protocol",
  )
}

///|
test "old Science 0.5.0 records stay read-only and keep their source" {
  let seven = [true, true, true, false, true, true, true]
  let old_training = single_training(SessionA, science_050_build)
  let old_trial = cs_play(old_training.fresh, seven, old_training.advance)
  let old_source = history_source_for_storage(old_training.storage)
  assert_true(old_source.legacy)
  assert_true(old_source.key.contains(":registry:44739b47"))
  assert_true(old_source.build_label.contains("0.5.0"))
  let old_estimate = session_estimate(old_trial).unwrap()
  let old_session = history_session_from_trial(
    old_source,
    "old-050",
    "archive",
    "",
    old_trial,
    None,
    None,
    Some(1000.0),
  )
  assert_true(old_session.legacy)
  assert_eq(old_session.threshold, old_estimate.threshold)
  assert_eq(old_session.threshold_unit, "michelson_ratio")
  let derived = contrast_sensitivity_for_trial(old_trial)
  assert_true(derived.applicable)
  assert_eq(derived.reason, "estimated")
  assert_true(derived.value is Some(_))

  let current_training = single_training(SessionA, science_061_build)
  let current_source = history_source_for_storage(current_training.storage)
  assert_false(current_source.legacy)
  assert_true(current_source.key.contains(":registry:d6a63f90"))
  let mut saw_050 = false
  let mut saw_060 = false
  for source in history_known_sources() {
    if source.key.contains(":registry:44739b47") {
      saw_050 = true
    }
    if source.key.contains(":registry:3d93a390") {
      assert_true(source.legacy)
      saw_060 = true
    }
  }
  assert_true(saw_050)
  assert_true(saw_060)
}
