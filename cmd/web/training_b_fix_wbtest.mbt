///|
test "training switch entries cover every route inside folded navigation" {
  let entries = training_switch_entries(SessionA)
  assert_eq(entries.length(), 23)
  let hrefs = entries.map(entry => entry.1)
  for
    expected in [
      "./#modes", "?view=history", "?mode=backup", "?mode=single&session=a", "?mode=triplet&protocol=contrast&session=a",
      "?mode=triplet&protocol=spacing&session=a", "?mode=triplet&protocol=control&session=a",
      "?mode=triplet&protocol=contrast-full&session=a", "?mode=triplet&protocol=spacing-full&session=a",
      "?mode=triplet&protocol=control-full&session=a", "?mode=clear&session=a", "?mode=clear-full&session=a",
      "?mode=moving&session=a", "?mode=crowding&session=a", "?mode=crowding-direction&session=a",
    ] {
    assert_true(hrefs.contains(expected))
  }
  assert_eq(
    entries.filter(entry => entry.0.contains("实验配置")).length(),
    8,
  )
  let emit = @cmd.Emit(fn(_ : CalibrationMsg) { @cmd.none })
  ignore(training_links(slot=SessionB, current=SingleTarget))
  ignore(
    training_session_bar(SingleTarget, SessionA, legacy=[
      ("查看旧会话", "?mode=single&session=a&history=legacy"),
    ]),
  )
  let plan = synthetic_plan(target=First)
  let fresh = trial_state(plan, frequency_cpd=2.0)
  ignore(
    training_task_card(
      Single.label(),
      SessionA,
      fresh,
      AwaitingCalibration,
      "两个时段结束后，用 1 或 2 选择有目标的时段。",
      emit,
    ),
  )
  ignore(training_config_panel(default_config_for(Single, SessionA), SessionA))
}

///|
test "triplet spacing copy rounds only the displayed sigma degree value" {
  assert_eq(protocol_number_text(0.6000000000000001), "0.6")
  let cfg = default_config_for(TripletCenterContrast, SessionA)
  let record = triplet_demo_config_record(CenterContrast)
  let text = triplet_condition_copy(CenterContrast, record, experiment=cfg)
  assert_true(text.contains("3σ（0.6°）"))
  assert_true(!text.contains("0.6000000000000001"))
  let condition = triplet_condition_with(CenterContrast, None, cfg)
  assert_eq(
    condition.spacing.unwrap().center_to_flanker_deg,
    0.6000000000000001,
  )
  let raw = @json.to_json(condition.spacing.unwrap()).stringify()
  assert_true(raw.contains("0.6000000000000001"))
}

///|
test "how-to-answer copy is short and protocol-specific" {
  let single = protocol_answer_for_config(default_config_for(Single, SessionA))
  assert_eq(
    single, "先练习 1 题。两个时段结束后，用 1 或 2 选择有目标的时段。",
  )
  let triplet = protocol_answer_for_triplet(CenterContrastFull)
  assert_true(triplet.contains("先练习 1 题。"))
  assert_true(
    triplet.contains("用 1 或 2 选择中心目标出现的时段。"),
  )
  assert_true(!triplet.contains("0.6000000000000001"))
  let moving = protocol_answer_for_config(default_config_for(Moving, SessionA))
  assert_true(moving.contains("左／下按 ← 或 1"))
  let crowding = protocol_answer_for_config(
    default_config_for(Crowding, SessionA),
  )
  assert_true(crowding.contains("中心格有 E"))
  let direction = protocol_answer_for_config(
    default_config_for(CrowdingDirection, SessionA),
  )
  assert_true(direction.contains("1/2/3/4"))
  let clear = protocol_answer_for_config(
    default_config_for(ClearFull, SessionA),
  )
  assert_true(clear.contains("条纹对比度更高"))
}

///|
test "only fresh no-attempt sessions use the compact not-started state" {
  let plan = synthetic_plan(target=First)
  let fresh = trial_state(plan, frequency_cpd=2.0)
  let waiting = session_phase(fresh, false, false)
  assert_true(session_compact_empty(fresh, waiting))
  assert_eq(
    session_status_label(fresh, waiting),
    "尚未开始 · 请先全屏校准",
  )
  assert_eq(session_status_short(fresh, waiting), "尚未开始")
  assert_false(session_compact_empty(fresh, waiting, storage_blocked=true))
  assert_eq(
    session_status_label(fresh, waiting, storage_blocked=true),
    "读取失败",
  )
  let read_only = session_phase(fresh, false, false, read_only=true)
  assert_false(session_compact_empty(fresh, read_only))
  assert_eq(session_status_label(fresh, read_only), "历史只读")
  let active = trial_transition(fresh, Begin(Some(1), true, 100))
  let running = session_phase(active, true, false)
  assert_false(session_compact_empty(active, running))
  assert_eq(session_status_label(active, running), "正式训练中")
  let interrupted = trial_transition(active, Interrupt(FocusLost, 200))
  let interrupted_phase = session_phase(interrupted, true, false)
  assert_false(session_compact_empty(interrupted, interrupted_phase))
  assert_eq(session_status_label(interrupted, interrupted_phase), "已中断")
  let recovered = trial_transition(active, Interrupt(PageRestart, 200))
  let recovered_phase = session_phase(recovered, true, false)
  assert_false(session_compact_empty(recovered, recovered_phase))
  assert_eq(session_status_label(recovered, recovered_phase), "等待恢复")
  let stopped = interrupted.stop()
  let stopped_phase = session_phase(stopped, true, false)
  assert_false(session_compact_empty(stopped, stopped_phase))
  assert_eq(session_status_label(stopped, stopped_phase), "已结束")
}
