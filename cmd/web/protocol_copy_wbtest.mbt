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
    let copy = triplet_demo_protocol_copy(protocol).instructions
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
