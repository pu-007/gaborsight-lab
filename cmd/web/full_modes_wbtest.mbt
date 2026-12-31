///|
fn play_session(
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
fn triplet_attempt_with_calibration(
  trial : Trial,
  correct : Bool,
  attempt_id : Int32,
) -> Trial {
  let started = trial_transition(trial, Begin(Some(1), true, 100))
  let active = started.active.unwrap()
  let plan = started.plan
  let layout = try! triplet_layout(history_cal, plan.triplet.unwrap())
  let with_cal = {
    ..started,
    active: Some({
      ..active,
      calibration: Some(history_cal),
      layout: Some(layout),
    }),
  }
  let answer = finish_intervals(with_cal, attempt_id)
  let target = answer.plan.target
  let choice = if correct {
    target
  } else if target == First {
    Second
  } else {
    First
  }
  let at = answer.active.unwrap().response_started_at.unwrap() + 5.0
  trial_transition(
    answer,
    Respond(attempt_id, choice, false, false, at),
    advance=triplet_session_advance,
  )
}

///|
fn clear_attempt_with_calibration(
  trial : Trial,
  correct : Bool,
  attempt_id : Int32,
) -> Trial {
  let started = trial_transition(trial, Begin(Some(1), true, 100))
  let active = started.active.unwrap()
  let with_cal = {
    ..started,
    active: Some({ ..active, calibration: Some(history_cal), }),
  }
  let answer = finish_intervals(with_cal, attempt_id)
  let target = answer.plan.target
  let choice = if correct {
    target
  } else if target == First {
    Second
  } else {
    First
  }
  let at = answer.active.unwrap().response_started_at.unwrap() + 5.0
  trial_transition(answer, Respond(attempt_id, choice, false, false, at), advance=(
    plan,
    before,
    correct,
  ) => {
    clear_full_advance(
      clear_science_for(plan.source.build()),
      plan,
      before,
      correct,
    )
  })
}

///|
test "triplet full protocols keep independent configs, keys and copy" {
  let build = science_050_build
  let cases = [
    (CenterContrast, CenterContrastFull, Some(3.0), "sigma", false),
    (FlankerSpacing, FlankerSpacingFull, Some(3.0), "lambda", true),
    (UnflankedControl, UnflankedControlFull, None, "", false),
  ]
  for (demo, full, expected_spacing, expected_unit, expect_lambda) in cases {
    assert_true(full.id().contains("_full_v1"))
    assert_true(demo.id() != full.id())
    let demo_storage = triplet_storage(demo, SessionA, build~)
    let full_storage = triplet_storage(full, SessionA, build~)
    assert_true(demo_storage.key() != full_storage.key())
    let config = triplet_session_config_record(full)
    assert_true(science_session_config(config) is Some(_))
    assert_true(full.is_full())
    assert_true(!demo.is_full())
    let full_copy = triplet_protocol_copy(full).instructions
    assert_true(full_copy.contains("12 次有效作答"))
    assert_true(full_copy.contains("2 次反转"))
    assert_true(!full_copy.contains("演示协议"))
    let demo_copy = triplet_protocol_copy(demo).instructions
    assert_true(demo_copy.contains("演示协议"))
    let initial = triplet_session_initial(full, SessionA)
    assert_true(initial.session is Some(_))
    assert_eq(initial.cursor, 2147483646L)
    let plan = triplet_plan(full, 1, initial, build~)
    let condition = plan.triplet.unwrap()
    assert_true(condition.protocol == full)
    match expected_spacing {
      Some(value) => {
        assert_true(condition.spacing.unwrap().value == value)
        assert_eq(condition.spacing.unwrap().unit, expected_unit)
        assert_eq(plan.contrast, 0.4)
        if expect_lambda {
          assert_true(initial.spacing_lambda == Some(value))
        } else {
          assert_true(initial.spacing_lambda is None)
        }
      }
      None => {
        assert_true(condition.spacing is None)
        assert_eq(plan.contrast, 0.4)
        assert_true(initial.spacing_lambda is None)
      }
    }
  }
}

///|
test "triplet full staircase stops at reversals and exports its own unit" {
  let build = science_050_build
  let responses = [true, true, true, false, true, true, true]
  let initial = triplet_session_initial(CenterContrastFull, SessionA)
  let plan = triplet_plan(CenterContrastFull, 1, initial, build~)
  let fresh = trial_state(plan, staircase=initial, frequency_cpd=6)
  let trial = play_session(fresh, responses, triplet_session_advance)
  assert_eq(trial.stop_reason(), "reversal_target")
  assert_true(trial.next_plan is None)
  let estimate = session_estimate(trial).unwrap()
  assert_eq(estimate.reason, @staircase.Estimated)
  match estimate.threshold {
    Some(value) => assert_true((value - 0.34641016151377545).abs() <= 1.0e-12)
    None => fail("expected triplet threshold")
  }
  assert_eq(trial.threshold_reason(), "estimated")
  let json = session_json(SessionA, trial)
  assert_true(json.contains("triplet_center_contrast_2ifc_full_v1"))
  assert_true(json.contains("\"threshold_unit\": \"michelson_ratio\""))
  assert_true(
    json.contains("\"staircase_algorithm_version\": \"staircase-session-v1\""),
  )
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("triplet_center_contrast_2ifc_full_v1"))
  assert_true(csv.contains("staircase-session-v1"))

  let spacing_initial = triplet_session_initial(FlankerSpacingFull, SessionA)
  let spacing_plan = triplet_plan(
    FlankerSpacingFull,
    1,
    spacing_initial,
    build~,
  )
  let spacing_fresh = trial_state(
    spacing_plan,
    staircase=spacing_initial,
    frequency_cpd=6,
  )
  let spacing_trial = play_session(
    spacing_fresh, responses, triplet_session_advance,
  )
  assert_eq(spacing_trial.stop_reason(), "reversal_target")
  let spacing_estimate = session_estimate(spacing_trial).unwrap()
  assert_eq(spacing_estimate.reason, @staircase.Estimated)
  match spacing_estimate.threshold {
    Some(value) => assert_true((value - 2.7386127875258306).abs() <= 1.0e-12)
    None => fail("expected flanker spacing threshold")
  }
  let spacing_state = spacing_trial.staircase.unwrap()
  assert_eq(spacing_state.contrast, 0.4)
  let spacing_json = session_json(SessionA, spacing_trial)
  assert_true(spacing_json.contains("triplet_flanker_spacing_2ifc_full_v1"))
  assert_true(spacing_json.contains("\"threshold_unit\": \"lambda\""))
  assert_true(spacing_json.contains("\"threshold_deg\""))
}

///|
test "triplet full checkpoint replays and rejects other protocols" {
  let build = science_050_build
  let storage = triplet_storage(CenterContrastFull, SessionA, build~)
  let initial = triplet_session_initial(CenterContrastFull, SessionA)
  let plan = triplet_plan(CenterContrastFull, 1, initial, build~)
  let fresh = trial_state(plan, staircase=initial, frequency_cpd=6)
  let answered = triplet_attempt_with_calibration(fresh, true, 1)
  let raw = history_record(storage, answered)
  assert_true(restore_trial(storage, raw) is Some(_))
  assert_true(
    restore_trial(triplet_storage(CenterContrast, SessionA, build~), raw)
    is None,
  )
  assert_true(
    restore_trial(triplet_storage(FlankerSpacingFull, SessionA, build~), raw)
    is None,
  )
  let first = answered.attempts[0]
  let forged = { ..answered, attempts: [{ ..first, step: Some(0.2), }], }
  assert_true(restore_trial(storage, history_record(storage, forged)) is None)
}

///|
test "clear full keeps its own protocol, staircase and exports" {
  guard clear_full_training(SessionA) is Some(training) else { return }
  guard clear_training(SessionA) is Some(demo) else { return }
  let build = training.storage.build
  assert_true(training.storage.key().contains("gabor-sight:clear:full:v1:"))
  assert_true(training.storage.key() != demo.storage.key())
  assert_true(training.fresh.staircase.unwrap().session is Some(_))
  let copy = clear_full_protocol_copy().instructions
  assert_true(copy.contains("12 次有效作答"))
  assert_true(copy.contains("2 次反转"))
  assert_true(!copy.contains("演示协议"))
  assert_true(clear_demo_protocol_copy().instructions.contains("演示协议"))
  let responses = [true, true, true, false, true, true, true]
  let trial = play_session(training.fresh, responses, training.advance)
  assert_eq(trial.stop_reason(), "reversal_target")
  let estimate = session_estimate(trial).unwrap()
  assert_eq(estimate.reason, @staircase.Estimated)
  match estimate.threshold {
    Some(value) => assert_true((value - 0.35777087639996635).abs() <= 1.0e-12)
    None => fail("expected clear threshold")
  }
  let json = session_json(SessionA, trial)
  assert_true(json.contains("clear_image_2ifc_full_v1"))
  assert_true(json.contains("\"threshold_unit\": \"relative_increment\""))
  assert_true(json.contains("\"max_valid_trials\": 12"))
  assert_true(json.contains("\"step_domain\": \"geometric\""))
  let demo_json = session_json(SessionA, demo.fresh)
  assert_true(demo_json.contains("clear_image_2ifc_linear_demo_v1"))
  assert_true(!demo_json.contains("clear_image_2ifc_full_v1"))
  let csv = session_csv(SessionA, trial)
  let header = csv.split("\n").next().unwrap()
  assert_true(header.contains("max_valid_trials"))
  assert_true(!header.contains("linear_increment_step"))
  assert_true(csv.contains("clear_image_2ifc_full_v1"))
  assert_true(csv.contains("staircase-session-v1"))

  let answered = clear_attempt_with_calibration(training.fresh, true, 1)
  let raw = history_record(training.storage, answered)
  assert_true(restore_trial(training.storage, raw) is Some(_))
  assert_true(restore_trial(demo.storage, raw) is None)
  assert_true(
    restore_trial(triplet_storage(CenterContrastFull, SessionA, build~), raw)
    is None,
  )
  let first = answered.attempts[0]
  let forged = { ..answered, attempts: [{ ..first, step: Some(0.2), }], }
  assert_true(
    restore_trial(training.storage, history_record(training.storage, forged))
    is None,
  )
}

///|
test "zero valid attempts leave the clear full threshold missing" {
  guard clear_full_training(SessionB) is Some(training) else { return }
  let started = trial_transition(training.fresh, Begin(Some(1), true, 100))
  let interrupted = trial_transition(started, Interrupt(FullscreenExit, 200))
  let stopped = interrupted.stop()
  assert_eq(stopped.accepted_responses, 0)
  assert_eq(stopped.stop_reason(), "user_stopped")
  let estimate = session_estimate(stopped).unwrap()
  assert_eq(estimate.reason, @staircase.NoValidResponses)
  assert_true(estimate.threshold is None)
  assert_eq(stopped.threshold_reason(), "no_valid_responses")
  let json = session_json(SessionB, stopped)
  assert_true(json.contains("\"threshold\": null"))
}

///|
test "clear full export derives contrasts and keeps provenance out of the checkpoint" {
  guard clear_full_training(SessionA) is Some(training) else { return }
  let trial = play_session(
    training.fresh,
    [true, true, true, false, true, true, true],
    training.advance,
  )
  let parsed : Json = @json.parse(session_json(SessionA, trial))
  guard parsed
    is {
      "protocol": String(protocol),
      "result": {
        "reference_source": String(reference_source),
        "relative_increment_definition": String(definition),
        "staircase_variable": String(variable),
        "max_valid_trials": Number(max_trials, ..),
        "step_domain": String(domain),
        "threshold": Number(threshold, ..),
        "threshold_reason": String(threshold_reason),
        "threshold_unit": String(unit),
        "staircase_algorithm_version": String(algorithm),
        "staircase_stop_reason": String(stop),
        "staircase_config": config_json,
        ..
      },
      "checkpoint": { "trial": { "attempts": Array(attempts), .. }, .. },
      ..
    } else {
    fail("unexpected clear full export shape")
  }
  assert_eq(protocol, "clear_image_2ifc_full_v1")
  assert_eq(reference_source, "fixed_protocol_reference")
  assert_eq(definition, clear_increment_definition)
  assert_eq(variable, "relative_increment")
  assert_eq(max_trials.to_int(), 12)
  assert_eq(domain, "geometric")
  assert_eq(threshold_reason, "estimated")
  assert_eq(unit, "relative_increment")
  assert_eq(algorithm, @staircase.algorithm_version)
  assert_eq(stop, "ReversalTarget")
  assert_true((threshold - 0.128.sqrt()).abs() < 1.0e-12)
  guard config_json
    is {
      "start_level": Number(start, ..),
      "min_level": Number(minimum, ..),
      "max_level": Number(maximum, ..),
      "target_reversals": Number(reversals, ..),
      "max_valid_trials": Number(limit, ..),
      ..
    } else {
    fail("staircase config missing")
  }
  assert_eq(start, 0.4)
  assert_eq(minimum, 0.02)
  assert_eq(maximum, 1.0)
  assert_eq(reversals.to_int(), 2)
  assert_eq(limit.to_int(), 12)
  for attempt in attempts {
    guard attempt
      is {
        "target": String(target),
        "staircase_before": { "contrast": Number(level, ..), .. },
        "plan_snapshot": {
          "contrast": Number(plan_level, ..),
          "clear_stimulus": {
            "reference_contrast": Number(reference, ..),
            "first_contrast": Number(first, ..),
            "second_contrast": Number(second, ..),
            ..
          },
          ..
        },
        ..
      } else {
      fail("attempt snapshot missing clear stimulus")
    }
    assert_eq(reference, 0.4)
    assert_eq(plan_level, level)
    let high = 0.4 * (1.0 + level)
    let low = 0.4 / (1.0 + level)
    if target == "First" {
      assert_true((first - high).abs() < 1.0e-12)
      assert_true((second - low).abs() < 1.0e-12)
    } else {
      assert_true((first - low).abs() < 1.0e-12)
      assert_true((second - high).abs() < 1.0e-12)
    }
  }
  let raw = history_record(training.storage, trial)
  assert_false(raw.contains("reference_source"))
  assert_false(raw.contains("\"threshold\""))
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("fixed_protocol_reference"))
  assert_true(csv.contains("first_contrast"))
  assert_true(csv.contains("second_contrast"))
}

///|
test "spacing full export keeps spacing inputs, unit and degree conversion" {
  let initial = triplet_session_initial(FlankerSpacingFull, SessionA)
  let plan = triplet_plan(
    FlankerSpacingFull,
    1,
    initial,
    build=science_050_build,
  )
  let fresh = trial_state(plan, staircase=initial, frequency_cpd=6)
  let trial = play_session(
    fresh,
    [true, true, true, false, true, true, true],
    triplet_session_advance,
  )
  let parsed : Json = @json.parse(session_json(SessionA, trial))
  guard parsed
    is {
      "protocol": String(protocol),
      "result": {
        "threshold": Number(threshold, ..),
        "threshold_deg": Number(threshold_deg, ..),
        "threshold_unit": String(unit),
        "log10_sd": Number(sd, ..),
        "threshold_reason": String(reason),
        "staircase_config": {
          "start_level": Number(start, ..),
          "max_level": Number(maximum, ..),
          "decrease_step": Number(step, ..),
          ..
        },
        ..
      },
      "checkpoint": { "trial": { "attempts": Array(attempts), .. }, .. },
      ..
    } else {
    fail("unexpected spacing full export shape")
  }
  assert_eq(protocol, "triplet_flanker_spacing_2ifc_full_v1")
  assert_eq(unit, "lambda")
  assert_eq(reason, "estimated")
  assert_close_double(start, 3.0)
  assert_close_double(maximum, 8.0)
  assert_close_double(step, 0.5)
  assert_true((threshold - 2.7386127875258306).abs() < 1.0e-12)
  assert_true((threshold_deg - threshold / 6.0).abs() < 1.0e-12)
  assert_true(sd.is_finite())
  for attempt in attempts {
    guard attempt
      is {
        "staircase_before": { "spacing_lambda": Number(before, ..), .. },
        "staircase_after": { "spacing_lambda": Number(after, ..), .. },
        "plan_snapshot": {
          "contrast": Number(plan_contrast, ..),
          "triplet": {
            "protocol": String(condition_protocol),
            "spacing": {
              "value": Number(value, ..),
              "unit": String(spacing_unit),
              "center_to_flanker_deg": Number(center, ..),
              "flanker_span_deg": Number(span, ..),
              ..
            },
            "flank_contrast": Number(flank, ..),
            ..
          },
          ..
        },
        ..
      } else {
      fail("attempt snapshot missing spacing")
    }
    assert_eq(condition_protocol, "FlankerSpacingFull")
    assert_eq(spacing_unit, "lambda")
    assert_close_double(value, before)
    assert_close_double(center, before / 6.0)
    assert_close_double(span, 2.0 * center)
    assert_close_double(flank, 0.2)
    assert_close_double(plan_contrast, 0.4)
    assert_true(after >= 2.0 && after <= 8.0)
  }
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("spacing_before_lambda"))
  assert_true(csv.contains("threshold_deg") == false)
  assert_true(csv.contains(",2.738612"))
}

///|
test "full mode missing threshold reasons remain explicit" {
  let initial = triplet_session_initial(FlankerSpacingFull, SessionA)
  let plan = triplet_plan(
    FlankerSpacingFull,
    1,
    initial,
    build=science_050_build,
  )
  let fresh = trial_state(plan, staircase=initial, frequency_cpd=6)
  let trial = play_session(
    fresh,
    [true, true, true, true, true, true, true, true, true, true, true, true],
    triplet_session_advance,
  )
  assert_eq(trial.stop_reason(), "valid_trial_limit")
  let estimate = session_estimate(trial).unwrap()
  assert_eq(estimate.reason, @staircase.InsufficientReversals)
  assert_true(estimate.threshold is None)
  assert_eq(trial.threshold_reason(), "insufficient_reversals")
  let json = session_json(SessionA, trial)
  assert_true(json.contains("\"threshold\": null"))
  assert_true(json.contains("insufficient_reversals"))
  assert_true(json.contains("InsufficientReversals"))
  assert_false(json.contains("\"threshold_deg\""))
  let csv = session_csv(SessionA, trial)
  assert_true(csv.contains("insufficient_reversals"))
  assert_false(csv.contains("threshold_deg"))

  let center_initial = triplet_session_initial(CenterContrastFull, SessionA)
  let center_plan = triplet_plan(
    CenterContrastFull,
    1,
    center_initial,
    build=science_050_build,
  )
  let center_fresh = trial_state(
    center_plan,
    staircase=center_initial,
    frequency_cpd=6,
  )
  let started = trial_transition(center_fresh, Begin(Some(1), true, 100))
  let interrupted = trial_transition(started, Interrupt(FullscreenExit, 200))
  let stopped = interrupted.stop()
  assert_eq(stopped.threshold_reason(), "no_valid_responses")
  let zero_json = session_json(SessionA, stopped)
  assert_true(zero_json.contains("\"threshold\": null"))
  assert_true(zero_json.contains("no_valid_responses"))
  assert_true(zero_json.contains("NoValidResponses"))
}

///|
test "session phase labels cover calibration, interruption, recovery and finish" {
  let plan = triplet_plan(
    CenterContrastFull,
    1,
    triplet_session_initial(CenterContrastFull, SessionA),
    build=science_050_build,
  )
  let fresh = trial_state(plan, frequency_cpd=6)
  assert_eq(session_phase(fresh, false, false).label(), "等待校准")
  assert_eq(session_phase(fresh, true, true).label(), "等待练习")
  assert_eq(session_phase(fresh, true, false).label(), "尚未开始")
  let active = trial_transition(fresh, Begin(Some(1), true, 100))
  assert_eq(session_phase(active, true, false).label(), "正式训练中")
  let interrupted = trial_transition(active, Interrupt(FocusLost, 200))
  assert_eq(session_phase(interrupted, true, false).label(), "已中断")
  let restarted = trial_transition(active, Interrupt(PageRestart, 200))
  assert_eq(session_phase(restarted, true, false).label(), "等待恢复")
  let finished = { ..fresh, stopped: Some(true), }
  assert_eq(session_phase(finished, true, false).label(), "已结束")
  assert_eq(
    session_phase(fresh, false, false, read_only=true).label(),
    "历史只读",
  )
}

///|
fn assert_close_double(actual : Double, expected : Double) -> Unit raise {
  assert_true((actual - expected).abs() < 1.0e-12)
}
