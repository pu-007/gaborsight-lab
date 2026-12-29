///|
let config_test_cal : AttemptCalibration = {
  card_mm: 85.6,
  card_buffer_px: 802,
  distance_mm: 500,
  width_css_px: 1920,
  height_css_px: 1080,
  width_buffer_px: 3840,
  height_buffer_px: 2160,
}

///|
fn config_test_display() -> Display {
  {
    width: 1440.0,
    height: 900.0,
    pixels_x: 1440,
    pixels_y: 900,
    available: 1400,
    focused: true,
    conditions: "test",
  }
}

///|
fn config_test_training(
  kind : ExperimentKind,
  slot : SessionSlot,
  config : ExperimentConfig,
) -> Training? {
  let build = science_050_build
  match kind {
    Single => Some(single_training(slot, build, config~))
    ClearFull => clear_full_training(slot, config~)
    TripletCenterContrast =>
      triplet_renderer().map(renderer => {
        triplet_training(CenterContrastFull, slot, renderer, build, config~)
      })
    TripletFlankerSpacing =>
      triplet_renderer().map(renderer => {
        triplet_training(FlankerSpacingFull, slot, renderer, build, config~)
      })
    TripletUnflankedControl =>
      triplet_renderer().map(renderer => {
        triplet_training(UnflankedControlFull, slot, renderer, build, config~)
      })
    Moving => Some(moving_training(slot, build, config~))
    Crowding => Some(crowding_training(slot, build, config~))
    CrowdingDirection => Some(crowding_direction_training(slot, build, config~))
  }
}

///|
fn config_test_custom(
  kind : ExperimentKind,
  slot : SessionSlot,
) -> ExperimentConfig {
  let base = default_config_for(kind, slot)
  let staircase = {
    ..base.staircase,
    target_reversals: 3,
    max_valid_trials: 7,
    discard_initial_reversals: 0,
    min_used_reversals: 2,
  }
  let gabor = match kind {
    Single
    | TripletCenterContrast
    | TripletFlankerSpacing
    | TripletUnflankedControl
    | ClearFull
    | Moving => true
    _ => false
  }
  let stimulus = {
    ..base.stimulus,
    frequency_cpd: if kind.uses_frequency() {
      5.0
    } else {
      base.stimulus.frequency_cpd
    },
    direction_deg: if kind.supports_orientation() {
      15.0
    } else {
      base.stimulus.direction_deg
    },
    phase_deg: if kind.supports_phase() {
      10.0
    } else {
      base.stimulus.phase_deg
    },
    sigma_u_deg: if gabor {
      0.3
    } else {
      base.stimulus.sigma_u_deg
    },
    sigma_v_deg: if gabor {
      0.4
    } else {
      base.stimulus.sigma_v_deg
    },
    support_radius_deg: if kind.supports_support_radius() {
      0.6
    } else {
      base.stimulus.support_radius_deg
    },
    spacing_value: if kind.supports_spacing_setting() {
      4.0
    } else {
      base.stimulus.spacing_value
    },
    spacing_unit: if kind.supports_spacing_setting() {
      Lambda
    } else {
      base.stimulus.spacing_unit
    },
    target_contrast: if kind.supports_fixed_contrast() {
      0.35
    } else {
      base.stimulus.target_contrast
    },
    flank_contrast: if kind.supports_flank_contrast() {
      0.15
    } else {
      base.stimulus.flank_contrast
    },
    reference_contrast: if kind.supports_reference_contrast() {
      0.35
    } else {
      base.stimulus.reference_contrast
    },
    gap_deg: if kind.supports_moving_gap() {
      0.5
    } else {
      base.stimulus.gap_deg
    },
    letter_size_deg: if kind.supports_letter_geometry() {
      0.6
    } else {
      base.stimulus.letter_size_deg
    },
    gap_ratio: if kind.supports_letter_geometry() {
      1.5
    } else {
      base.stimulus.gap_ratio
    },
    grid_n: if kind.supports_letter_geometry() {
      3
    } else {
      base.stimulus.grid_n
    },
  }
  let timing : TimingConfig = {
    stimulus_ms: 420.0,
    gap_ms: if kind.has_gap() {
      130.0
    } else {
      0.0
    },
    response_ms: 1100.0,
    max_frame_ms: 70.0,
    max_lateness_ms: 60.0,
  }
  {
    ..base,
    preset: Custom,
    staircase,
    stimulus,
    timing,
    practice_trials: 2,
    session_seed: Some(777L),
    practice_seed: 31L,
  }
}

///|
fn config_test_play(training : Training, responses : Array[Bool]) -> Trial {
  let mut trial = training.fresh
  for correct in responses {
    let started = trial_transition(trial, Begin(Some(1), true, 100))
    let active = started.active.unwrap()
    let with_cal = {
      ..started,
      active: Some({ ..active, calibration: Some(config_test_cal), }),
    }
    let answered = finish_intervals(with_cal, active.id)
    let target = answered.plan.target
    let choice = if correct {
      target
    } else if target == First {
      Second
    } else {
      First
    }
    let at = answered.active.unwrap().response_started_at.unwrap() + 5.0
    trial = trial_transition(
      answered,
      Respond(active.id, choice, false, false, at),
      advance=training.advance,
    )
  }
  trial
}

///|
fn config_sample_valid_plan(
  kind : ExperimentKind,
  slot : SessionSlot,
  config : ExperimentConfig,
) -> Bool {
  guard config_test_training(kind, slot, config) is Some(training) else {
    return false
  }
  if config_needs_suffix(config, slot) {
    training.storage.key().contains(":cfg:") &&
    training.fresh.config_snapshot == Some(config) &&
    checkpoint_plan_with(training.storage, training.fresh.plan, Some(config))
  } else {
    !training.storage.key().contains(":cfg:") &&
    training.fresh.config_snapshot is None &&
    checkpoint_plan_with(training.storage, training.fresh.plan, Some(config))
  }
}

///|
test "default configs and all named presets are valid for every session mode" {
  let kinds = [
    Single,
    TripletCenterContrast,
    TripletFlankerSpacing,
    TripletUnflankedControl,
    ClearFull,
    Moving,
    Crowding,
    CrowdingDirection,
  ]
  for kind in kinds {
    for slot in [SessionA, SessionB] {
      let base = default_config_for(kind, slot)
      assert_true(validate_config(base).is_empty())
      assert_eq(base.schema_version, 1)
      assert_eq(base.config_version, experiment_config_version)
      assert_eq(base.protocol_id, kind.protocol_id())
      assert_eq(base.protocol_version, 1)
      assert_true(config_sample_valid_plan(kind, slot, base))
      for preset in [QuickDemo, FullFlow, Custom] {
        let config = preset_config(kind, slot, preset)
        let issues = validate_config(config)
        assert_true(issues.is_empty())
        assert_true(config.preset == preset)
        assert_true(config_needs_suffix(config, slot))
        assert_true(config_sample_valid_plan(kind, slot, config))
      }
    }
  }
}

///|
fn check_field(config : ExperimentConfig, field : String) -> Unit raise {
  let issues = validate_config(config)
  assert_true(!issues.is_empty())
  let mut matched = false
  for issue in issues {
    if issue.field == field {
      matched = true
    }
  }
  assert_true(matched)
}

///|
test "validation rejects invalid boundaries, domains, units and counts" {
  let base = default_config_for(Single, SessionA)
  check_field(
    { ..base, staircase: { ..base.staircase, start_level: 0.95, }, },
    "start_level",
  )
  check_field(
    {
      ..base,
      staircase: { ..base.staircase, min_level: 0.5, max_level: 0.4, },
    },
    "min_level",
  )
  check_field(
    {
      ..base,
      staircase: {
        ..base.staircase,
        start_level: 0.4,
        min_level: 0.1,
        max_level: 0.9,
        step_domain: Linear(0.85, 0.85),
      },
    },
    "decrease",
  )
  check_field(
    {
      ..base,
      staircase: { ..base.staircase, step_domain: Geometric(1.0, 2.0), },
    },
    "decrease",
  )
  check_field(
    {
      ..base,
      staircase: { ..base.staircase, step_domain: Geometric(0.5, 1.0), },
    },
    "increase",
  )
  check_field(
    {
      ..base,
      staircase: { ..base.staircase, target_reversals: 5, max_valid_trials: 4, },
    },
    "target_reversals",
  )
  check_field(
    {
      ..base,
      staircase: {
        ..base.staircase,
        target_reversals: 2,
        max_valid_trials: 12,
        discard_initial_reversals: 2,
        min_used_reversals: 2,
      },
    },
    "min_used_reversals",
  )
  check_field(
    { ..base, staircase: { ..base.staircase, max_level: 1.2, }, },
    "max_level",
  )
  check_field(
    { ..base, stimulus: { ..base.stimulus, frequency_cpd: 0.0, }, },
    "frequency_cpd",
  )
  let zero = 0.0
  let infinite = 1.0 / zero
  let not_a_number = zero / zero
  check_field(
    { ..base, stimulus: { ..base.stimulus, frequency_cpd: infinite, }, },
    "frequency_cpd",
  )
  check_field(
    { ..base, stimulus: { ..base.stimulus, sigma_u_deg: -1.0, }, },
    "sigma_u_deg",
  )
  check_field(
    { ..base, stimulus: { ..base.stimulus, direction_deg: not_a_number, }, },
    "direction_deg",
  )
  check_field(
    { ..base, timing: { ..base.timing, stimulus_ms: 20.0, }, },
    "stimulus_ms",
  )
  check_field({ ..base, timing: { ..base.timing, gap_ms: 0.0, }, }, "gap_ms")
  check_field(
    { ..base, timing: { ..base.timing, response_ms: 100000.0, }, },
    "response_ms",
  )
  check_field({ ..base, practice_trials: 6, }, "practice_trials")
  check_field({ ..base, practice_trials: -1, }, "practice_trials")
  check_field({ ..base, session_seed: Some(0L), }, "session_seed")
  check_field({ ..base, session_seed: Some(2147483647L), }, "session_seed")
  check_field({ ..base, practice_seed: 2147483647L, }, "practice_seed")
  check_field({ ..base, protocol_id: "wrong", }, "protocol_id")
  check_field({ ..base, config_version: "lab-config-v0", }, "config_version")

  // Clear-image reference and increment must produce a legal contrast pair.
  let clear = default_config_for(ClearFull, SessionA)
  check_field(
    { ..clear, stimulus: { ..clear.stimulus, reference_contrast: 0.8, }, },
    "start_level",
  )
  check_field(
    { ..clear, stimulus: { ..clear.stimulus, reference_contrast: 0.0, }, },
    "reference_contrast",
  )
  check_field(
    { ..clear, staircase: { ..clear.staircase, max_level: 1.6, }, },
    "max_level",
  )

  // Moving-Gabor condition domain and point geometry.
  let moving = default_config_for(Moving, SessionA)
  check_field(
    { ..moving, stimulus: { ..moving.stimulus, gap_deg: 90.0, }, },
    "gap_deg",
  )
  check_field(
    { ..moving, stimulus: { ..moving.stimulus, support_radius_deg: 0.0, }, },
    "support_radius_deg",
  )
  check_field(
    { ..moving, staircase: { ..moving.staircase, start_level: 100.0, }, },
    "start_level",
  )
  check_field(
    { ..moving, timing: { ..moving.timing, gap_ms: 50.0, }, },
    "gap_ms",
  )

  // Crowding array geometry.
  let crowding = default_config_for(Crowding, SessionA)
  check_field(
    { ..crowding, stimulus: { ..crowding.stimulus, letter_size_deg: 0.0, }, },
    "letter_size_deg",
  )
  check_field(
    { ..crowding, stimulus: { ..crowding.stimulus, gap_ratio: 1.0, }, },
    "gap_ratio",
  )
  check_field(
    { ..crowding, stimulus: { ..crowding.stimulus, grid_n: 4, }, },
    "grid_n",
  )
  check_field(
    { ..crowding, stimulus: { ..crowding.stimulus, grid_n: 17, }, },
    "grid_n",
  )

  // Triplet spacing conversion and fixed contrast domains.
  let spacing = default_config_for(TripletFlankerSpacing, SessionA)
  check_field(
    { ..spacing, stimulus: { ..spacing.stimulus, flank_contrast: 1.2, }, },
    "flank_contrast",
  )
  let center = default_config_for(TripletCenterContrast, SessionA)
  check_field(
    { ..center, stimulus: { ..center.stimulus, spacing_value: 0.0, }, },
    "spacing_value",
  )
}

///|
test "config serialization, fingerprint, summary and form round-trip" {
  let kind = Single
  let slot = SessionA
  let config = config_test_custom(kind, slot)
  assert_true(validate_config(config).is_empty())
  let text = @json.to_json(config).stringify()
  let decoded : ExperimentConfig = @json.from_json(@json.parse(text))
  assert_true(decoded == config)
  assert_true(decoded.fingerprint() == config.fingerprint())
  assert_true(!decoded.fingerprint().is_empty())

  let other = {
    ..config,
    staircase: { ..config.staircase, max_valid_trials: 9, },
  }
  assert_true(other.fingerprint() != config.fingerprint())
  let other_preset = preset_config(kind, slot, QuickDemo)
  assert_true(other_preset.fingerprint() != config.fingerprint())

  let lines = config_summary_lines(config).join("\n")
  assert_true(lines.contains("自定义实验"))
  assert_true(lines.contains("5 cpd"))
  assert_true(lines.contains("420 ms"))
  assert_true(lines.contains("130 ms"))
  assert_true(lines.contains("最多 7 次有效作答"))
  assert_true(lines.contains("3 次反转"))
  assert_true(lines.contains("2 题练习"))
  assert_true(lines.contains("会话种子 777"))
  assert_true(lines.contains("lab-config-v1"))
  assert_true(lines.contains("协议 single_target_2ifc · v1"))
  assert_true(lines.contains("Michelson"))
  let preview = config_first_target_preview(config, slot)
  assert_true(preview.contains("777"))
  assert_true(preview.contains("时段"))

  let form = form_of_config(config)
  let (back, issues) = config_of_form(kind, form)
  assert_true(issues.is_empty())
  assert_true(back == Some(config))

  // Live form edit becomes Custom; non-numeric input is reported on the field
  // and never silently clipped.
  let edited = form.with_field("start_level", "0.55")
  assert_true(edited.preset == Custom)
  let (edited_config, edited_issues) = config_of_form(kind, edited)
  assert_true(edited_issues.is_empty())
  assert_eq(edited_config.unwrap().staircase.start_level, 0.55)
  let bad = form.with_field("start_level", "abc")
  let (bad_config, bad_issues) = config_of_form(kind, bad)
  assert_true(bad_config is None)
  let mut bad_matched = false
  for issue in bad_issues {
    if issue.field == "start_level" {
      bad_matched = true
    }
  }
  assert_true(bad_matched)
  let out_of_range = form.with_field("start_level", "9")
  let (_, range_issues) = config_of_form(kind, out_of_range)
  let mut range_matched = false
  for issue in range_issues {
    if issue.field == "start_level" {
      range_matched = true
    }
  }
  assert_true(range_matched)
  // Invalid input retains the exact typed text.
  assert_eq(out_of_range.start_level, "9")
}

///|
test "protocol copy is derived from the actual configuration and units" {
  let quick = preset_config(Single, SessionA, QuickDemo)
  let quick_copy = protocol_copy_for_config(quick).instructions
  assert_true(quick_copy.contains("最多 4 次有效作答"))
  assert_true(quick_copy.contains("2 次反转"))
  assert_true(quick_copy.contains("一题练习"))
  assert_true(quick_copy.contains("2 cpd"))
  let full_flow = preset_config(Single, SessionA, FullFlow)
  let full_copy = protocol_copy_for_config(full_flow).instructions
  assert_true(full_copy.contains("最多 30 次有效作答"))
  assert_true(full_copy.contains("4 次反转"))
  assert_true(full_copy.contains("每步 0.05（下降）或 0.05（上升）"))

  let custom = config_test_custom(Single, SessionA)
  let custom_copy = protocol_copy_for_config(custom).instructions
  assert_true(custom_copy.contains("5 cpd"))
  assert_true(custom_copy.contains("最多 7 次有效作答"))
  assert_true(custom_copy.contains("3 次反转"))
  assert_true(custom_copy.contains("2 题练习"))
  assert_true(custom_copy.contains("σu/σv 0.3/0.4"))

  let spacing = preset_config(TripletFlankerSpacing, SessionA, FullFlow)
  let spacing_copy = protocol_copy_for_config(spacing).instructions
  assert_true(spacing_copy.contains("λ"))
  assert_true(spacing_copy.contains("每步 0.25λ"))
  assert_true(spacing_copy.contains("2λ–8λ"))
  let clear = preset_config(ClearFull, SessionA, FullFlow)
  let clear_copy = protocol_copy_for_config(clear).instructions
  assert_true(clear_copy.contains("相对对比度增量 Δ"))
  assert_true(clear_copy.contains("参考"))
  let moving = preset_config(Moving, SessionA, StandardPractice)
  let moving_copy = protocol_copy_for_config(moving).instructions
  assert_true(moving_copy.contains("偏移幅值（°）"))
  assert_true(moving_copy.contains("6 cpd"))
  let crowding = preset_config(CrowdingDirection, SessionA, StandardPractice)
  let crowding_copy = protocol_copy_for_config(crowding).instructions
  assert_true(crowding_copy.contains("中心对比度（Michelson）"))
  assert_true(crowding_copy.contains("5×5"))

  let quick_lines = config_summary_lines(quick).join("\n")
  assert_true(quick_lines.contains("不用于可靠测量"))
  let full_lines = config_summary_lines(full_flow).join("\n")
  assert_true(full_lines.contains("不提供置信区间"))
  assert_true(full_lines.contains("不提供医学诊断"))
}

///|
test "custom configuration drives plans, storage keys and snapshots for every mode" {
  let kinds = [
    Single,
    TripletCenterContrast,
    TripletFlankerSpacing,
    TripletUnflankedControl,
    ClearFull,
    Moving,
    Crowding,
    CrowdingDirection,
  ]
  for kind in kinds {
    let config = config_test_custom(kind, SessionA)
    assert_true(validate_config(config).is_empty())
    guard config_test_training(kind, SessionA, config) is Some(training) else {
      fail("missing training")
    }
    assert_true(training.fresh.config_snapshot == Some(config))
    assert_true(training.storage.key().contains(":cfg:"))
    assert_true(
      checkpoint_plan_with(training.storage, training.fresh.plan, Some(config)),
    )
    let plan = training.fresh.plan
    assert_eq(plan.stimulus_ms, 420.0)
    assert_eq(plan.response_ms, 1100.0)
    assert_eq(plan.max_frame_ms, 70.0)
    assert_eq(plan.max_lateness_ms, 60.0)
    assert_eq(plan.gap_ms, if kind.has_gap() { 130.0 } else { 0.0 })
    assert_eq(
      training.storage.frequency_cpd,
      if kind.uses_frequency() {
        Some(5.0)
      } else {
        None
      },
    )
    match kind {
      Single => assert_eq(training.fresh.frequency_cpd, Some(5.0))
      TripletCenterContrast | TripletFlankerSpacing | TripletUnflankedControl => {
        let cond = plan.triplet.unwrap()
        assert_eq(cond.frequency_cpd, 5.0)
        assert_eq(cond.direction_deg, 15.0)
        assert_eq(cond.phase_deg, 10.0)
        assert_eq(cond.sigma_u_deg, 0.3)
        assert_eq(cond.sigma_v_deg, 0.4)
        assert_eq(cond.support_radius_deg, 0.6)
        if kind == TripletCenterContrast {
          let spacing = cond.spacing.unwrap()
          assert_eq(spacing.value, 4.0)
          assert_eq(spacing.unit, "lambda")
          assert_true((spacing.center_to_flanker_deg - 0.8).abs() < 1.0e-12)
          assert_eq(cond.flank_contrast, Some(0.15))
        } else if kind == TripletFlankerSpacing {
          let spacing = cond.spacing.unwrap()
          assert_eq(spacing.unit, "lambda")
          assert_eq(cond.flank_contrast, Some(0.15))
          assert_eq(plan.contrast, 0.35)
        } else {
          assert_true(cond.spacing is None)
          assert_true(cond.flank_contrast is None)
        }
      }
      ClearFull => {
        let stimulus = plan.clear_stimulus.unwrap()
        assert_eq(stimulus.reference_contrast, 0.35)
        assert_eq(training.fresh.frequency_cpd, Some(5.0))
        let expected_high = 0.35 * 1.4
        let high = if plan.target == First {
          stimulus.first_contrast
        } else {
          stimulus.second_contrast
        }
        assert_true((high - expected_high).abs() < 1.0e-12)
      }
      Moving => {
        let cond = plan.moving.unwrap()
        assert_eq(cond.frequency_cpd, 5.0)
        assert_eq(cond.sigma_u_deg, 0.3)
        assert_eq(cond.sigma_v_deg, 0.4)
        assert_eq(cond.support_radius_deg, 0.6)
        assert_eq(cond.gap_deg, 0.5)
        assert_eq(cond.contrast, 0.35)
        assert_eq(cond.phase_deg, 10.0)
        assert_eq(cond.shift_deg, 1.0)
      }
      Crowding | CrowdingDirection => {
        let cond = plan.crowding.unwrap()
        assert_eq(cond.letter_size_deg, 0.6)
        assert_eq(cond.gap_ratio, 1.5)
        assert_eq(cond.grid_n, 3)
        assert_true((cond.center_spacing_deg - 0.9).abs() < 1.0e-12)
        if kind == CrowdingDirection {
          assert_true(plan.crowding_direction == Some(true))
        }
      }
    }
  }
}

///|
test "display preflight rechecks sampling and viewport against real calibration" {
  let display = config_test_display()
  let inputs : Inputs = { card_mm: 85.6, card_pixels: 802, distance_mm: 500, }
  let single = default_config_for(Single, SessionA)
  assert_true(config_display_issues(single, inputs, display).is_empty())
  assert_true(config_display_notice(single, inputs, display) is None)

  let too_high = {
    ..single,
    stimulus: { ..single.stimulus, frequency_cpd: 200.0, },
  }
  assert_true(validate_config(too_high).is_empty())
  let sampling = config_display_issues(too_high, inputs, display)
  assert_true(!sampling.is_empty())
  assert_true(
    config_display_notice(too_high, inputs, display).unwrap().contains("采样"),
  )

  let small = { ..display, pixels_x: 400, pixels_y: 400, }
  let small_issue = config_display_notice(single, inputs, small)
  assert_true(small_issue.unwrap().contains("512"))

  let crowding_base = default_config_for(Crowding, SessionA)
  let crowding = {
    ..crowding_base,
    stimulus: {
      ..crowding_base.stimulus,
      letter_size_deg: 2.0,
      gap_ratio: 1.7,
      grid_n: 15,
    },
  }
  assert_true(validate_config(crowding).is_empty())
  let clipped = config_display_issues(crowding, inputs, display)
  assert_true(!clipped.is_empty())

  let moving = default_config_for(Moving, SessionA)
  let moving_fast = {
    ..moving,
    stimulus: { ..moving.stimulus, frequency_cpd: 250.0, },
  }
  assert_true(validate_config(moving_fast).is_empty())
  assert_true(!config_display_issues(moving_fast, inputs, display).is_empty())
}

///|
test "end-to-end preset paths: quick demo, standard default, full flow" {
  // Quick demo: four valid trials, maximum reached with insufficient reversals.
  let quick_cfg = preset_config(Single, SessionA, QuickDemo)
  let quick_training = single_training(
    SessionA,
    science_050_build,
    config=quick_cfg,
  )
  let quick = config_test_play(quick_training, [true, true, true, false])
  assert_eq(quick.accepted_responses, 4)
  assert_eq(quick.stop_reason(), "valid_trial_limit")
  let quick_estimate = session_estimate(quick).unwrap()
  assert_eq(quick_estimate.reason, @staircase.InsufficientReversals)
  assert_true(quick.next_plan is None)
  assert_true(quick.config_snapshot == Some(quick_cfg))
  let quick_raw = history_record(quick_training.storage, quick)
  assert_true(!quick_raw.is_empty())
  let quick_restored = restore_trial(quick_training.storage, quick_raw).unwrap()
  assert_true(quick_restored.config_snapshot == Some(quick_cfg))
  assert_eq(quick_restored.accepted_responses, 4)
  let quick_json = session_json(SessionA, quick)
  assert_true(quick_json.contains("\"config_version\": \"lab-config-v1\""))
  assert_true(quick_json.contains("\"config_preset\": \"quick\""))
  assert_true(quick_json.contains("\"experiment_config\""))
  assert_true(quick_json.contains("\"config_summary\""))
  let quick_csv = session_csv(SessionA, quick)
  let quick_header = quick_csv.split("\n").next().unwrap()
  assert_true(quick_header.contains("config_version"))
  assert_true(quick_header.contains("config_preset"))
  assert_true(quick_header.contains("config_snapshot_json"))
  assert_true(quick_csv.contains("quick"))

  // Standard practice default keeps the exact legacy key and export shape.
  let standard_training = single_training(SessionA, science_050_build)
  assert_true(standard_training.fresh.config_snapshot is None)
  assert_true(!standard_training.storage.key().contains(":cfg:"))
  let standard = config_test_play(standard_training, [
    true, true, true, false, true, true, true,
  ])
  assert_eq(standard.stop_reason(), "reversal_target")
  let standard_estimate = session_estimate(standard).unwrap()
  assert_eq(standard_estimate.reason, @staircase.Estimated)
  assert_true(
    (standard_estimate.threshold.unwrap() - 0.282842712474619).abs() < 1.0e-12,
  )
  let standard_json = session_json(SessionA, standard)
  assert_true(!standard_json.contains("config_snapshot"))
  assert_true(!standard_json.contains("config_version"))
  let standard_csv = session_csv(SessionA, standard)
  let standard_header = standard_csv.split("\n").next().unwrap()
  assert_true(!standard_header.contains("config_version"))
  let standard_raw = history_record(standard_training.storage, standard)
  assert_true(!standard_raw.contains("config_snapshot"))
  assert_true(restore_trial(standard_training.storage, standard_raw) is Some(_))

  // Full-flow: longer linear configuration stops after four reversals with
  // the initial reversal discarded for estimation.
  let full_cfg = preset_config(Single, SessionA, FullFlow)
  assert_eq(full_cfg.staircase.max_valid_trials, 30)
  assert_eq(full_cfg.staircase.target_reversals, 4)
  assert_eq(full_cfg.staircase.discard_initial_reversals, 1)
  let full_training = single_training(
    SessionA,
    science_050_build,
    config=full_cfg,
  )
  // Every direction change is a reversal; after the initial decrease the
  // alternating pattern reaches four reversals on the 11th valid response.
  let responses = [
    true, true, true, false, true, true, true, false, true, true, true,
  ]
  let full = config_test_play(full_training, responses)
  assert_eq(full.accepted_responses, 11)
  assert_eq(full.stop_reason(), "reversal_target")
  let full_estimate = session_estimate(full).unwrap()
  assert_eq(full_estimate.reason, @staircase.Estimated)
  assert_eq(full_estimate.reversal_count, 4)
  assert_eq(full_estimate.used_reversal_count, 3)
  let full_threshold = full_estimate.threshold.unwrap()
  assert_true(full_threshold > 0.35 && full_threshold < 0.4)
  let full_json = session_json(SessionA, full)
  assert_true(full_json.contains("\"config_preset\": \"full\""))
  assert_true(full_json.contains("\"max_valid_trials\": 30"))
  let full_copy = protocol_copy_for_config(full_cfg).instructions
  assert_true(full_copy.contains("最多 30 次有效作答"))
  assert_true(full_copy.contains("4 次反转"))
}

///|
test "modifying configuration later never changes an existing history snapshot" {
  let original = config_test_custom(Single, SessionA)
  let training = single_training(SessionA, science_050_build, config=original)
  let trial = config_test_play(training, [true])
  assert_true(trial.config_snapshot == Some(original))
  let raw = history_record(training.storage, trial)
  let decoded_before = decode_trial(training.storage, raw).unwrap()
  let changed = {
    ..original,
    staircase: { ..original.staircase, max_valid_trials: 9, },
    stimulus: { ..original.stimulus, frequency_cpd: 7.0, },
  }
  let changed_training = single_training(
    SessionA,
    science_050_build,
    config=changed,
  )
  assert_true(changed_training.storage.key() != training.storage.key())
  // The stored bytes and the restored snapshot retain the original config.
  let restored = restore_trial(training.storage, raw).unwrap()
  assert_true(restored.config_snapshot == Some(original))
  assert_true(restored.config_snapshot == decoded_before.trial.config_snapshot)
  assert_true(restored.attempts == decoded_before.trial.attempts)
  assert_true(decoded_before.trial.config_snapshot == Some(original))
  // Using the changed configuration key cannot load or reinterpret the old record.
  assert_true(restore_trial(changed_training.storage, raw) is None)
  let changed_record = { ..trial, config_snapshot: Some(changed), }
  assert_true(
    restore_trial(
      training.storage,
      history_record(training.storage, changed_record),
    )
    is None,
  )
  let json = session_json(SessionA, restored)
  assert_true(json.contains("\"config_fingerprint\""))
  assert_true(json.contains(original.fingerprint()))
}
