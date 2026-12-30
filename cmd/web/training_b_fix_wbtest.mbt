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

///|
test "training switch groups protocols with short labels and preserved destinations" {
  let sections = training_switch_sections(SessionA)
  assert_eq(sections.length(), 8)
  let titles = [
    "入口", "单图检测", "清晰图像", "中心对比度", "侧翼间距（探索性）",
    "无侧翼对照", "移图实验", "拥挤实验",
  ]
  for index, title in titles {
    assert_eq(sections[index].title, title)
  }
  let center = sections[3]
  assert_eq(center.items.map(item => item.label), [
    "演示 4 题", "完整实验", "实验配置",
  ])
  assert_eq(center.items[0].aria_label, CenterContrast.label())
  assert_eq(center.items[0].href, CenterContrast.href(SessionA))
  assert_eq(center.items[1].aria_label, CenterContrastFull.label())
  assert_eq(center.items[1].href, CenterContrastFull.href(SessionA))
  assert_eq(
    center.items[2].href,
    ExperimentKind::TripletCenterContrast.config_href(SessionA),
  )
  let rendered = training_links(
    slot=SessionA,
    current=TrainingMode::Triplet(CenterContrast),
  ).render_to_string()
  for
    needle in [
      "入口", "中心对比度", "侧翼间距（探索性）", "无侧翼对照",
      "演示 4 题",
    ] {
    assert_true(rendered.contains(needle))
  }
  assert_true(
    rendered.contains(
      "aria-label=\"三图 · 固定间距测中心对比度 · 当前\"",
    ),
  )
}

///|
test "training task info derives demo and full stop rules plus spacing caveat" {
  let slot = SessionA
  let demo_initial = triplet_initial(CenterContrast, slot)
  let demo_plan = triplet_plan(CenterContrast, 1, demo_initial)
  let demo_trial = trial_state(
    demo_plan,
    staircase=demo_initial,
    frequency_cpd=6,
  )
  let demo = training_task_info(
    CenterContrast.label(),
    slot,
    demo_trial,
    None,
    None,
  )
  assert_eq(demo.stop_text, "演示协议 · 最多 4 题")
  assert_true(demo.demo)
  assert_true(demo.caveat.is_empty())
  let demo_copy = demo.settings.join("\n")
  assert_true(demo_copy.contains("3σ（0.6°）"))
  assert_true(!demo_copy.contains("0.6000000000000001"))

  let full_cfg = default_config_for(TripletCenterContrast, slot)
  let full_initial = triplet_session_initial(
    CenterContrastFull,
    slot,
    config=full_cfg,
  )
  let full_plan = triplet_plan(
    CenterContrastFull,
    1,
    full_initial,
    config=full_cfg,
  )
  let full_trial = trial_state(
    full_plan,
    staircase=full_initial,
    frequency_cpd=full_cfg.stimulus.frequency_cpd,
  )
  let full = training_task_info(
    CenterContrastFull.label(),
    slot,
    full_trial,
    None,
    None,
  )
  assert_true(
    full.stop_text.contains(
      "完整协议 · 每个会话最多 12 次有效作答或达到 2 次反转",
    ),
  )
  assert_false(full.demo)
  assert_true(full.caveat.is_empty())

  let spacing_cfg = default_config_for(TripletFlankerSpacing, slot)
  let spacing_initial = triplet_session_initial(
    FlankerSpacingFull,
    slot,
    config=spacing_cfg,
  )
  let spacing_plan = triplet_plan(
    FlankerSpacingFull,
    1,
    spacing_initial,
    config=spacing_cfg,
  )
  let spacing_trial = trial_state(
    spacing_plan,
    staircase=spacing_initial,
    frequency_cpd=spacing_cfg.stimulus.frequency_cpd,
  )
  let spacing = training_task_info(
    FlankerSpacingFull.label(),
    slot,
    spacing_trial,
    None,
    None,
  )
  assert_true(spacing.stop_text.contains("完整协议"))
  assert_true(spacing.caveat.contains("探索性"))
  assert_true(spacing.caveat.contains("2–4λ"))

  let emit = @cmd.Emit(fn(_ : CalibrationMsg) { @cmd.none })
  let demo_card = training_task_card(
    CenterContrast.label(),
    slot,
    demo_trial,
    AwaitingCalibration,
    protocol_answer_for_triplet(CenterContrast),
    emit,
  ).render_to_string()
  assert_true(demo_card.contains("演示协议 · 最多 4 题"))
  assert_true(demo_card.contains("本次设置"))
  assert_true(demo_card.contains("3σ（0.6°）"))
  assert_true(!demo_card.contains("0.6000000000000001"))

  let spacing_card = training_task_card(
    FlankerSpacingFull.label(),
    slot,
    spacing_trial,
    AwaitingCalibration,
    protocol_answer_for_triplet(FlankerSpacingFull),
    emit,
  ).render_to_string()
  assert_true(spacing_card.contains("training-task-caveat"))
  assert_true(spacing_card.contains("探索性"))
  assert_true(spacing_card.contains("2–4λ"))

  let panel = training_config_panel(
    default_config_for(TripletCenterContrast, slot),
    slot,
  ).render_to_string()
  assert_true(panel.contains("3σ（0.6°）"))
  assert_true(panel.contains("training-config-edit"))
  let spacing_panel = training_config_panel(
    default_config_for(TripletFlankerSpacing, slot),
    slot,
  ).render_to_string()
  assert_true(spacing_panel.contains(triplet_spacing_experimental_note))
}
