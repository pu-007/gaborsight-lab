///|
test "session protocol copy matches its configured stop rule" {
  let single = single_protocol_copy().instructions
  assert_true(single.contains("12 次有效作答"))
  assert_true(single.contains("2 次反转"))
  assert_true(!single.contains("四道"))
  assert_true(!single.contains("最多 4 次"))
  let single_config = single_session_config_record()
  assert_eq(single_config.max_valid_trials, 12)
  assert_eq(single_config.target_reversals, 2)
  assert_eq(
    protocol_limit_text(single_config),
    "每个会话最多 12 次有效作答或达到 2 次反转",
  )

  let moving = moving_protocol_copy().instructions
  assert_true(moving.contains("12 次有效作答"))
  assert_true(moving.contains("2 次反转"))
  assert_true(!moving.contains("四道"))
  let moving_config = moving_session_config_record()
  assert_eq(moving_config.max_valid_trials, 12)
  assert_eq(moving_config.target_reversals, 2)
  assert_true(moving.contains(protocol_limit_text(moving_config)))

  let crowding = crowding_protocol_copy().instructions
  assert_true(crowding.contains("12 次有效作答"))
  assert_true(crowding.contains("2 次反转"))
  assert_true(
    crowding.contains(protocol_limit_text(crowding_session_config_record())),
  )
  let direction = crowding_direction_protocol_copy().instructions
  assert_true(direction.contains("12 次有效作答"))
  assert_true(direction.contains("2 次反转"))
  assert_true(
    direction.contains(protocol_limit_text(crowding_session_config_record())),
  )
}

///|
test "fixed demonstration protocols keep their four-trial copy" {
  let clear = clear_demo_protocol_copy().instructions
  assert_true(clear.contains("最多 4 次有效作答（演示协议）"))
  assert_true(clear.contains("固定参考 0.4"))
  for protocol in [CenterContrast, FlankerSpacing, UnflankedControl] {
    let copy = triplet_protocol_copy(protocol).instructions
    assert_true(copy.contains("最多 4 次有效作答（演示协议）"))
    assert_true(copy.contains("连续答对三次降低调节量"))
  }
}

///|
test "protocol copy derives limits and step wording from a config" {
  let base = single_session_config_record()
  let custom : SessionConfigRecord = {
    ..base,
    max_valid_trials: 7,
    target_reversals: 3,
  }
  assert_eq(
    protocol_limit_text(custom),
    "每个会话最多 7 次有效作答或达到 3 次反转",
  )
  assert_true(protocol_step_text(custom).contains("下降乘数 0.5"))
  assert_true(protocol_step_text(custom).contains("上升乘数 2"))
  let linear = moving_session_config_record()
  assert_true(protocol_step_text(linear).contains("每步 0.1"))
  let text = protocol_level_text(linear, "偏移幅值（°）")
  assert_true(text.contains("从 1 开始"))
  assert_true(text.contains("范围 0.2–1.5"))
}

///|
test "triplet copy derives ranges from demo and full protocol configs" {
  let cases = [
    (
      CenterContrast,
      "0.1–0.6",
      "每步 0.1",
      "4 次有效作答（演示协议）",
    ),
    (
      CenterContrastFull,
      "0.1–0.9",
      "每步 0.1",
      "12 次有效作答或达到 2 次反转",
    ),
    (
      FlankerSpacing,
      "2λ–6λ",
      "每步 0.5λ",
      "4 次有效作答（演示协议）",
    ),
    (
      FlankerSpacingFull,
      "2λ–8λ",
      "每步 0.5λ",
      "12 次有效作答或达到 2 次反转",
    ),
    (
      UnflankedControl,
      "0.1–0.6",
      "每步 0.1",
      "4 次有效作答（演示协议）",
    ),
    (
      UnflankedControlFull,
      "0.1–0.9",
      "每步 0.1",
      "12 次有效作答或达到 2 次反转",
    ),
  ]
  for (protocol, range, step, limit) in cases {
    let copy = triplet_protocol_copy(protocol).instructions
    assert_true(copy.contains(range))
    assert_true(copy.contains(step))
    assert_true(copy.contains(limit))
    if protocol.is_full() {
      assert_true(!copy.contains("演示协议"))
      if protocol.is_spacing() {
        assert_true(!copy.contains("2λ–6λ"))
      } else {
        assert_true(!copy.contains("0.1–0.6"))
      }
    } else if protocol.is_spacing() {
      assert_true(!copy.contains("2λ–8λ"))
    } else {
      assert_true(!copy.contains("0.1–0.9"))
    }
    if protocol.is_spacing() {
      assert_true(copy.contains("实验性估计"))
      assert_true(copy.contains("探索性"))
      assert_true(copy.contains("2–4λ"))
      assert_true(copy.contains("载波相位"))
      assert_true(copy.contains(triplet_spacing_experimental_note))
    } else {
      assert_false(copy.contains("实验性估计"))
      assert_false(copy.contains(triplet_spacing_experimental_note))
    }
  }
}

///|
test "configuration condition copy shows rounded display value without changing export precision" {
  let contrast = default_config_for(TripletCenterContrast, SessionA)
  let lines = config_protocol_detail_lines(contrast).join("\n")
  assert_true(lines.contains("3σ（0.6°）"))
  assert_true(!lines.contains("0.6000000000000001"))
  let condition = triplet_condition_with(CenterContrastFull, None, contrast)
  assert_eq(
    condition.spacing.unwrap().center_to_flanker_deg,
    0.6000000000000001,
  )
  let spacing = config_protocol_detail_lines(
    default_config_for(TripletFlankerSpacing, SessionA),
  ).join("\n")
  assert_true(spacing.contains(triplet_spacing_experimental_note))
  assert_true(spacing.contains("探索性"))
  assert_true(
    protocol_stop_summary(triplet_demo_config_record(CenterContrast), demo=true).contains(
      "最多 4 题",
    ),
  )
  let full_record = contrast.staircase_record()
  assert_eq(
    protocol_stop_summary(full_record, demo=false),
    "完整协议 · " + protocol_limit_text(full_record),
  )
}
