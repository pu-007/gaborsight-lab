///|
fn history_play_with_cal(
  state : Trial,
  responses : Array[Bool],
  advance : StaircaseAdvance,
  cal : AttemptCalibration,
) -> Trial {
  let mut trial = state
  let mut epoch = 1
  for correct in responses {
    let begun = trial_transition(trial, Begin(Some(epoch), true, 100))
    let active = begun.active.unwrap()
    let started = {
      ..begun,
      active: Some({ ..active, calibration: Some(cal), }),
    }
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
    epoch += 1
  }
  trial
}

///|
fn history_single_record(
  slot : SessionSlot,
  responses : Array[Bool],
) -> (TrialStorage, Trial, String) {
  let training = single_training(slot, science_061_build)
  let trial = history_play_with_cal(
    training.fresh,
    responses,
    single_session_advance,
    history_cal,
  )
  let raw = history_record(training.storage, trial)
  (training.storage, trial, raw)
}

///|
fn history_triplet_full_trial(
  protocol : TripletProtocol,
  responses : Array[Bool],
) -> Trial {
  let build = science_061_build
  let initial = triplet_session_initial(protocol, SessionA)
  let plan = triplet_plan(protocol, 1, initial, build~)
  let fresh = trial_state(plan, staircase=initial, frequency_cpd=6)
  history_play_with_cal(fresh, responses, triplet_session_advance, history_cal)
}

///|
test "history projects completed single session threshold, reversals and markers" {
  let storage : TrialStorage = single_storage(SessionA, science_061_build)
  let (_, trial, raw) = history_single_record(SessionA, [
    true, true, true, false, true, true, true,
  ])
  let source = history_source_for_storage(storage)
  let session = history_session_from_trial(
    source,
    "h1",
    "archive",
    raw,
    trial,
    Some(1_700_000_000_000.0),
    Some(1_700_000_600_000.0),
    Some(1_700_001_000_000.0),
  )
  assert_eq(session.status.key(), "completed")
  assert_true(session.kind == FullKind)
  assert_false(session.legacy)
  assert_eq(session.valid_count, 7)
  assert_eq(session.invalid_count, 0)
  assert_eq(session.correct_count, 6)
  assert_eq(session.incorrect_count, 1)
  assert_eq(session.reversal_count, 2)
  assert_eq(session.threshold_reason, "estimated")
  match session.threshold {
    Some(value) => assert_true((value - 0.282842712474619).abs() <= 1.0e-12)
    None => fail("expected threshold")
  }
  match session.log10_sd {
    Some(value) => assert_true((value - 0.21286035127455802).abs() <= 1.0e-12)
    None => fail("expected log10_sd")
  }
  assert_eq(session.threshold_unit, "michelson_ratio")
  let data = history_staircase_data(session)
  assert_eq(data.markers.length(), 7)
  assert_eq(data.reversal_count, 2)
  assert_true(data.log_supported)
  assert_true(data.threshold is Some(_))
  assert_true(data.markers[0].trial_class == ClassCorrect)
  assert_true(data.markers[3].trial_class == ClassIncorrect)
  assert_true(data.markers[3].reversal)
  assert_eq(data.markers[3].level, 0.2)
  assert_eq(data.markers[3].after_level, Some(0.4))
  assert_true(data.markers[6].reversal)
  assert_true(session.condition_signature.contains("single_target_2ifc"))
  assert_eq(session.calibration_signature == "missing", false)
}

///|
test "history keeps invalid attempts and does not advance the staircase" {
  let training = single_training(SessionA, science_061_build)
  let storage = training.storage
  let begun = trial_transition(training.fresh, Begin(Some(1), true, 100))
  let with_cal = {
    ..begun,
    active: Some({ ..begun.active.unwrap(), calibration: Some(history_cal), }),
  }
  let answer = finish_intervals(with_cal, 1)
  let target = answer.plan.target
  let after_first = trial_transition(
    answer,
    Respond(1, target, false, false, 1320),
    advance=single_session_advance,
  )
  let second_started = trial_transition(after_first, Begin(Some(2), true, 2000))
  let second_cal = {
    ..second_started,
    active: Some({
      ..second_started.active.unwrap(),
      calibration: Some({ ..history_cal, distance_mm: 550, }),
    }),
  }
  let interrupted = trial_transition(second_cal, Interrupt(FocusLost, 2100))
  let third_started = trial_transition(interrupted, Begin(Some(3), true, 3000))
  let third_cal = {
    ..third_started,
    active: Some({
      ..third_started.active.unwrap(),
      calibration: Some({ ..history_cal, distance_mm: 550, }),
    }),
  }
  let third_id = third_cal.active.unwrap().id
  let third_answer = finish_intervals(third_cal, third_id)
  let third_target = third_answer.plan.target
  let third_at = third_answer.active.unwrap().response_started_at.unwrap() + 5.0
  let after_third = trial_transition(
    third_answer,
    Respond(third_id, third_target, false, false, third_at),
    advance=single_session_advance,
  )
  let stopped = after_third.stop()
  assert_true(stopped.stopped == Some(true))
  let raw = history_record(storage, stopped)
  let source = history_source_for_storage(storage)
  assert_true(history_decode_source(source, raw).0 is Some(_))
  let session = history_session_from_trial(
    source,
    "h2",
    "archive",
    raw,
    stopped,
    Some(1000.0),
    Some(5000.0),
    Some(5000.0),
  )
  assert_eq(session.status.key(), "user_stopped")
  assert_eq(session.valid_count, 2)
  assert_eq(session.invalid_count, 1)
  assert_eq(session.threshold, None)
  assert_eq(session.threshold_reason, "not_stopped")
  let data = history_staircase_data(session)
  assert_true(data.has_invalid)
  assert_eq(data.threshold, None)
  assert_eq(data.markers.length(), 3)
  assert_true(data.markers[1].trial_class == ClassInvalid)
  assert_eq(data.markers[1].invalid_reason, "FocusLost")
  assert_eq(data.markers[1].after_level, None)
  assert_eq(data.markers[1].level, data.markers[0].level)
  assert_eq(data.markers[2].level, data.markers[1].level)
  assert_true(session.calibration_signature.contains("|"))
  assert_true(session.calibration_label.contains("会话内校准变化"))
}

///|
test "history marks missing thresholds explicitly without inventing values" {
  let training = single_training(SessionB, science_061_build)
  let begun = trial_transition(training.fresh, Begin(Some(1), true, 100))
  let with_cal = {
    ..begun,
    active: Some({ ..begun.active.unwrap(), calibration: Some(history_cal), }),
  }
  let interrupted = trial_transition(with_cal, Interrupt(FullscreenExit, 200))
  let stopped = interrupted.stop()
  let raw = history_record(training.storage, stopped)
  let source = history_source_for_storage(training.storage)
  let session = history_session_from_trial(
    source,
    "h3",
    "archive",
    raw,
    stopped,
    None,
    None,
    Some(500.0),
  )
  assert_eq(session.status.key(), "user_stopped")
  assert_eq(session.valid_count, 0)
  assert_eq(session.invalid_count, 1)
  assert_eq(session.threshold, None)
  assert_eq(session.threshold_reason, "no_valid_responses")
  assert_true(session.threshold_reason_text.contains("没有有效作答"))
  let data = history_staircase_data(session)
  assert_eq(data.threshold, None)
  assert_true(data.threshold_label.contains("无有效阈值"))
  assert_eq(session.log10_sd, None)
}

///|
test "history distinguishes legacy demo records and archives snapshots compatibly" {
  let training = single_training(SessionA, science_020_build)
  let trial = history_play_with_cal(
    training.fresh,
    [true, true, true, false],
    single_advance,
    history_cal,
  )
  let raw = history_record(training.storage, trial)
  let source = history_source_for_storage(training.storage)
  assert_true(source.kind == DemoKind)
  assert_true(source.legacy)
  assert_true(source.key.contains(":registry:303d302d"))
  let session = history_session_from_trial(
    source,
    "h4",
    "archive",
    raw,
    trial,
    Some(1000.0),
    Some(2000.0),
    Some(2000.0),
  )
  assert_true(session.kind == DemoKind)
  assert_true(session.legacy)
  assert_eq(session.threshold, None)
  assert_eq(session.threshold_reason, "estimator_unavailable")
  let empty_index : HistoryIndexFile = { schema_version: 1, entries: [], }
  let (index, record) = history_archive_plan(
    empty_index,
    source,
    raw,
    trial,
    1_700_000_000_000.0,
    true,
    None,
    None,
  )
  assert_eq(record.schema_version, 1)
  assert_eq(record.mode, "single")
  assert_eq(record.protocol, "single_target_2ifc")
  assert_eq(record.kind, "demo")
  assert_eq(record.started_at_ms, Some(1_700_000_000_000.0))
  assert_eq(record.ended_at_ms, Some(1_700_000_000_000.0))
  assert_eq(record.raw, raw)
  assert_eq(index.entries.length(), 1)
  let parsed : HistoryArchiveRecord = @json.from_json(
    @json.parse(@json.to_json(record).stringify()),
  )
  assert_eq(parsed.id, record.id)
  let rebuilt = history_storage_from_record(parsed).unwrap()
  assert_eq(rebuilt.key(), source.key)
  let decoded = history_decode_source(
    history_source_for_storage(rebuilt),
    parsed.raw,
  )
  assert_true(decoded.0 is Some(_))
  let entry = index.entries[0]
  assert_eq(entry.has_threshold, false)
  assert_eq(entry.threshold_unit, "michelson_ratio")
}

///|
test "history comparability refuses mixed modes protocols frequencies units and calibrations" {
  let (storage_a, trial_a, raw_a) = history_single_record(SessionA, [
    true, true, true, false, true, true, true,
  ])
  let (_, trial_b, _) = history_single_record(SessionB, [
    true, true, true, false, true, true, true,
  ])
  let source_a = history_source_for_storage(storage_a)
  let source_b = history_source_for_storage(
    single_storage(SessionB, science_061_build),
  )
  let session_a = history_session_from_trial(
    source_a,
    "ha",
    "archive",
    raw_a,
    trial_a,
    Some(1000.0),
    Some(2000.0),
    Some(2000.0),
  )
  let session_b = history_session_from_trial(
    source_b,
    "hb",
    "archive",
    raw_a,
    trial_b,
    Some(1000.0),
    Some(2000.0),
    Some(2000.0),
  )
  let differences = history_comparison_differences(session_a, session_b)
  assert_true(differences.contains("空间频率不同"))
  assert_true(
    history_comparability_key(session_a) != history_comparability_key(session_b),
  )
  let session_a2 = { ..session_a, id: "ha2", }
  assert_eq(history_comparison_differences(session_a, session_a2), [])
  assert_eq(
    history_comparability_key(session_a),
    history_comparability_key(session_a2),
  )
  let changed_cal = {
    ..session_a,
    id: "hc",
    calibration_signature: "other",
    calibration_label: "other",
  }
  assert_true(
    history_comparison_differences(session_a, changed_cal).contains(
      "校准条件不同",
    ),
  )
  let contrast = history_triplet_full_trial(CenterContrastFull, [
    true, true, true, false, true, true, true,
  ])
  let spacing = history_triplet_full_trial(FlankerSpacingFull, [
    true, true, true, false, true, true, true,
  ])
  let contrast_source = history_source_for_storage(
    triplet_storage(CenterContrastFull, SessionA, build=science_061_build),
  )
  let spacing_source = history_source_for_storage(
    triplet_storage(FlankerSpacingFull, SessionA, build=science_061_build),
  )
  let contrast_session = history_session_from_trial(
    contrast_source,
    "hc1",
    "archive",
    "",
    contrast,
    Some(1000.0),
    Some(2000.0),
    Some(2000.0),
  )
  let spacing_session = history_session_from_trial(
    spacing_source,
    "hs1",
    "archive",
    "",
    spacing,
    Some(1000.0),
    Some(2000.0),
    Some(2000.0),
  )
  let spacing_differences = history_comparison_differences(
    contrast_session, spacing_session,
  )
  assert_true(spacing_differences.contains("实验协议不同"))
  assert_true(spacing_differences.contains("阈值单位不同"))
  assert_eq(contrast_session.threshold_unit, "michelson_ratio")
  assert_eq(spacing_session.threshold_unit, "lambda")
  assert_true(spacing_session.exploratory)
  let demo_session = {
    ..contrast_session,
    id: "hd1",
    kind: DemoKind,
    protocol_id: CenterContrast.id(),
  }
  assert_true(
    history_comparison_differences(contrast_session, demo_session).contains(
      "演示协议与完整实验协议不同",
    ),
  )
  assert_eq(history_task_family(session_a), "2ifc")
  let moving_source = history_source_for_storage(
    moving_storage(SessionA, science_061_build),
  )
  let moving_trial = moving_training(SessionA, science_061_build).fresh
  let moving_session = history_session_from_trial(
    moving_source,
    "hm1",
    "archive",
    "",
    moving_trial,
    None,
    None,
    Some(2000.0),
  )
  assert_eq(history_task_family(moving_session), "direction_1afc")
  assert_eq(moving_session.threshold_unit, "deg")
}

///|
test "history trend groups only comparable thresholds and lists missing reasons" {
  let (storage_a, trial_a, raw_a) = history_single_record(SessionA, [
    true, true, true, false, true, true, true,
  ])
  let (_, _, raw_b) = history_single_record(SessionA, [
    true, true, true, false, true, true, true,
  ])
  let source = history_source_for_storage(storage_a)
  let first = history_session_from_trial(
    source,
    "t1",
    "archive",
    raw_a,
    trial_a,
    Some(1_700_000_000_000.0),
    Some(1_700_000_600_000.0),
    Some(1_700_001_000_000.0),
  )
  let second = history_session_from_trial(
    source,
    "t2",
    "archive",
    raw_b,
    trial_a,
    Some(1_700_100_000_000.0),
    Some(1_700_100_600_000.0),
    Some(1_700_101_000_000.0),
  )
  let training_b = single_training(SessionB, science_061_build)
  let trial_b = history_play_with_cal(
    training_b.fresh,
    [true, true, true, false, true, true, true],
    single_session_advance,
    history_cal,
  )
  let source_b = history_source_for_storage(training_b.storage)
  let other_freq = history_session_from_trial(
    source_b,
    "t3",
    "archive",
    "",
    trial_b,
    Some(1_700_000_000_000.0),
    Some(1_700_000_600_000.0),
    Some(1_700_001_000_000.0),
  )
  let missing = {
    ..second,
    id: "t4",
    threshold: None,
    threshold_reason: "insufficient_evidence",
  }
  let report = history_trend_report([second, first, other_freq, missing])
  assert_eq(report.groups.length(), 2)
  assert_eq(report.excluded.length(), 1)
  assert_eq(report.excluded[0].session_id, "t4")
  let mut group_a : TrendGroup? = None
  for group in report.groups {
    if group.points.any(point => point.session_id == "t1") {
      group_a = Some(group)
    }
  }
  match group_a {
    Some(group) => {
      assert_eq(group.points.length(), 2)
      assert_eq(group.points[0].session_id, "t1")
      assert_eq(group.points[1].session_id, "t2")
      assert_true(group.points.every(point => point.session_id != "t3"))
    }
    None => fail("missing group")
  }
  assert_true(report.rules.length() >= 5)
}

///|
test "history condition comparison allows only shared unit/task/calibration conditions" {
  let contrast = history_triplet_full_trial(CenterContrastFull, [
    true, true, true, false, true, true, true,
  ])
  let control = history_triplet_full_trial(UnflankedControlFull, [
    true, true, true, false, true, true, true,
  ])
  let spacing = history_triplet_full_trial(FlankerSpacingFull, [
    true, true, true, false, true, true, true,
  ])
  let mk = (protocol, trial, id, time) => {
    let source = history_source_for_storage(
      triplet_storage(protocol, SessionA, build=science_061_build),
    )
    history_session_from_trial(
      source,
      id,
      "archive",
      "",
      trial,
      Some(time),
      Some(time + 1000.0),
      Some(time + 1000.0),
    )
  }
  let sessions = [
    mk(CenterContrastFull, contrast, "c1", 1_700_000_000_000.0),
    mk(UnflankedControlFull, control, "c2", 1_700_100_000_000.0),
    mk(FlankerSpacingFull, spacing, "c3", 1_700_200_000_000.0),
  ]
  let report = history_comparison_report(sessions)
  assert_eq(report.groups.length(), 1)
  let group = report.groups[0]
  assert_eq(group.items.length(), 2)
  assert_true(group.caveat.contains("不同协议"))
  assert_true(group.items.every(item => item.unit == "michelson_ratio"))
}

///|
test "history filters, date range, sorting and state updates are deterministic" {
  assert_eq(history_date_text(0.0), "1970-01-01")
  assert_eq(history_date_text(86_400_000.0), "1970-01-02")
  assert_eq(history_datetime_text(3_661_000.0), "1970-01-01 01:01 UTC")
  let base : HistorySession = {
    id: "a",
    origin: "archive",
    source_key: "k",
    mode_id: "single",
    mode_label: "单图训练",
    protocol_id: "single_target_2ifc",
    protocol_label: "单图训练",
    protocol_version: None,
    kind: FullKind,
    legacy: false,
    slot: "a",
    build_label: "b",
    build_source: "b",
    started_at_ms: None,
    ended_at_ms: None,
    archived_at_ms: Some(0.0),
    status: CompletedStatus,
    stop_reason: "reversal_target",
    valid_count: 7,
    invalid_count: 0,
    open_count: 0,
    correct_count: 6,
    incorrect_count: 1,
    threshold: Some(0.28),
    threshold_unit: "michelson_ratio",
    threshold_reason: "estimated",
    threshold_reason_text: "阈值已估计",
    log10_sd: Some(0.2),
    reversal_count: 2,
    used_reversal_count: Some(2),
    bound_hit_count: Some(0),
    frequency_cpd: Some(2.0),
    condition_summary: "2 cpd",
    calibration_signature: "cal",
    calibration_label: "cal",
    config_signature: "cfg",
    config_label: "cfg",
    condition_signature: "cond",
    exploratory: false,
    raw: "",
    trial: trial_state(synthetic_plan(target=First)),
  }
  let second = {
    ..base,
    id: "b",
    archived_at_ms: Some(86_400_000.0),
    status: UserStoppedStatus,
    kind: DemoKind,
    threshold: None,
  }
  let third = {
    ..base,
    id: "c",
    mode_id: "triplet",
    protocol_id: "triplet_center_contrast_2ifc_full_v1",
    legacy: true,
  }
  let sessions = [base, third, second]
  let initial = history_initial_filters(sessions)
  assert_eq(initial.selected_id, "b")
  let filtered = history_filter_sessions(sessions, initial)
  assert_eq(filtered.map(item => item.id), ["b", "a", "c"])
  let demo = history_update_filters(initial, FilterKind("demo"), sessions)
  assert_eq(demo.kind_filter, "demo")
  assert_eq(demo.selected_id, "b")
  let status = history_filter_sessions(sessions, {
    ..initial,
    status_filter: "user_stopped",
  })
  assert_eq(status.map(item => item.id), ["b"])
  let date_range = history_filter_sessions(sessions, {
    ..initial,
    from_date: "1970-01-02",
    to_date: "1970-01-02",
  })
  assert_eq(date_range.map(item => item.id), ["b"])
  let invalid_range = history_filter_sessions(sessions, {
    ..initial,
    from_date: "1970-01-03",
    to_date: "1970-01-02",
  })
  assert_eq(invalid_range.length(), 0)
  let earliest = history_filter_sessions(sessions, {
    ..initial,
    sort_desc: false,
  })
  assert_eq(earliest.map(item => item.id), ["a", "c", "b"])
  let toggled = history_update_filters(initial, ToggleScale, sessions)
  assert_eq(toggled.log_scale, true)
  let cleared = history_update_filters(
    { ..initial, mode_id: "single", from_date: "1970-01-01", },
    ClearFilters,
    sessions,
  )
  assert_eq(cleared.mode_id, "")
  assert_eq(cleared.from_date, "")
  assert_eq(cleared.selected_id, "b")
}

///|
test "history detects corrupted checkpoints explicitly and axis scales are monotonic" {
  let source = history_source_for_storage(
    single_storage(SessionA, science_061_build),
  )
  let (bad, reason) = history_decode_source(source, "{not json")
  assert_true(bad is None)
  assert_true(reason.contains("JSON"))
  let (_, _, valid) = history_single_record(SessionA, [true, true, true])
  let parsed = @json.parse(valid)
  let saved : SavedTrial = @json.from_json(parsed)
  let forged = { ..saved, trial: { ..saved.trial, accepted_responses: 99, }, }
  let (rejected, validation_reason) = history_decode_source(
    source,
    @json.to_json(forged).stringify(),
  )
  assert_true(rejected is None)
  assert_true(validation_reason.contains("重放校验"))
  let axis = history_axis([0.2, 0.4], false)
  assert_true(axis.ticks.length() >= 2)
  assert_true(axis.ticks[0] <= 0.2)
  assert_true(axis.ticks[axis.ticks.length() - 1] >= 0.4)
  let log_axis = history_axis([0.2, 0.4], true)
  assert_true(log_axis.log)
  assert_true(history_axis_fraction(log_axis, 0.4) > 0.5)
  assert_eq(history_axis([0.0, 0.4], true).log, false)
}

///|
test "trend table keeps group caption and scroll hint outside the scroll area" {
  let group : TrendGroup = {
    key: "g",
    label: "单图训练 · 完整实验 · 2 cpd · Michelson 对比度 · 校准 4 mm",
    caveat: "同协议、同配置、同单位、同频率与同校准条件可比；缺失阈值的记录不绘制。",
    points: [
      {
        session_id: "single-a",
        effective_time_ms: Some(1_700_000_000_000.0),
        time_note: "实验结束时间（UTC）",
        threshold: 0.282843,
        unit: "michelson_ratio",
        log10_sd: Some(0.21286),
        status: CompletedStatus,
        protocol_label: "单图训练",
        condition_summary: "2 cpd",
      },
    ],
  }
  let html = history_trend_table(group).render_to_string()
  assert_true(html.contains("id=\"trend-table-caption\""))
  assert_true(html.contains("校准 4 mm"))
  assert_true(html.contains("id=\"trend-table-hint\""))
  assert_true(html.contains("横向滚动"))
  assert_true(html.contains("Home / End"))
  assert_true(html.contains("history-table-wrap history-table-wrap-scroll"))
  assert_true(html.contains("tabindex=\"0\""))
  assert_true(html.contains("role=\"group\""))
  assert_true(html.contains("aria-describedby=\"trend-table-hint\""))
  assert_true(html.contains("aria-labelledby=\"trend-table-caption\""))
  assert_true(html.contains("history-trend-table"))
  assert_true(html.contains("history-table-num"))
  assert_true(html.contains("history-table-id"))
  assert_false(html.contains("<caption"))
}
