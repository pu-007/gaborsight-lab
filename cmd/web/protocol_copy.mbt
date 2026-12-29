///|
/// Display copy derived from the same protocol configuration that drives the
/// staircase, so wording and stopping rules cannot drift apart.
priv struct ProtocolCopy {
  instructions : String
}

///|
fn protocol_limit_text(config : SessionConfigRecord) -> String {
  "每个会话最多 " +
  config.max_valid_trials.to_string() +
  " 次有效作答或达到 " +
  config.target_reversals.to_string() +
  " 次反转"
}

///|
fn protocol_step_text(config : SessionConfigRecord) -> String {
  match config_domain_name(config) {
    "linear" =>
      "每步 " +
      config.decrease_step.unwrap_or(0.0).to_string() +
      "（下降）或 " +
      config.increase_step.unwrap_or(0.0).to_string() +
      "（上升）"
    _ =>
      "下降乘数 " +
      config.decrease_ratio.unwrap_or(1.0).to_string() +
      "、上升乘数 " +
      config.increase_ratio.unwrap_or(1.0).to_string()
  }
}

///|
fn protocol_level_text(config : SessionConfigRecord, name : String) -> String {
  name +
  "从 " +
  config.start_level.to_string() +
  " 开始，连续答对三次下降，答错一次上升；" +
  protocol_step_text(config) +
  "，范围 " +
  config.min_level.to_string() +
  "–" +
  config.max_level.to_string()
}

///|
fn single_protocol_copy() -> ProtocolCopy {
  let config = single_session_config_record()
  {
    instructions: "首次作答先做一题练习。等两个时段结束，再按 1 或 2 选择出现目标的时段。" +
    protocol_limit_text(config) +
    "。" +
    protocol_level_text(config, "对比度（Michelson）") +
    "。",
  }
}

///|
fn moving_protocol_copy() -> ProtocolCopy {
  let config = moving_session_config_record()
  {
    instructions: "先做一题练习。单时段显示三个 Gabor：两侧参考保持固定，中间视标发生水平或垂直偏移。左／下按 ← 或 1，右／上按 → 或 2。" +
    protocol_limit_text(config) +
    "。" +
    protocol_level_text(config, "偏移幅值（°）") +
    "。",
  }
}

///|
fn crowding_protocol_copy() -> ProtocolCopy {
  let config = crowding_session_config_record()
  {
    instructions: "先做一题练习。两个时段各显示 5×5 Tumbling E 阵列，外围 E 保持不变，只有中心格可能多出一个 E。等两段结束后按 1 或 2 选择中心格有 E 的时段。" +
    protocol_limit_text(config) +
    "。" +
    protocol_level_text(config, "中心对比度（Michelson）") +
    "。",
  }
}

///|
fn crowding_direction_protocol_copy() -> ProtocolCopy {
  let config = crowding_session_config_record()
  {
    instructions: "先做一题练习。单时段显示 5×5 Tumbling E 阵列，所有 E 的开口同向。等画面结束后选择中心 E 的开口方向：右按 → 或 1，下按 ↓ 或 2，左按 ← 或 3，上按 ↑ 或 4。" +
    protocol_limit_text(config) +
    "。" +
    protocol_level_text(config, "中心对比度（Michelson）") +
    "。",
  }
}

///|
fn clear_demo_protocol_copy() -> ProtocolCopy {
  {
    instructions: "两段各呈现一个中心条纹视标。等两段结束后，用方向键或鼠标选择条纹对比度更高的一段。先练习一题，再做最多 " +
    single_plan_count.to_string() +
    " 次有效作答（演示协议）。固定参考 " +
    clear_reference.to_string() +
    "，Δ 以 0.1 为线性步长。",
  }
}

///|
fn clear_full_protocol_copy() -> ProtocolCopy {
  let config = clear_session_config_record()
  {
    instructions: "两段各呈现一个中心条纹视标。等两段结束后，用方向键或鼠标选择条纹对比度更高的一段。先练习一题。" +
    protocol_limit_text(config) +
    "。" +
    protocol_level_text(config, "相对对比度增量 Δ") +
    "。固定参考 " +
    clear_reference.to_string() +
    "（来源 " +
    clear_full_reference_source +
    "）。",
  }
}

///|
fn triplet_demo_protocol_copy(protocol : TripletProtocol) -> ProtocolCopy {
  let count_text = "每个会话最多 " +
    single_plan_count.to_string() +
    " 次有效作答（演示协议）。"
  {
    instructions: (match protocol {
      CenterContrast | CenterContrastFull =>
        "两段都有同一对侧翼，中心到单翼为 3σ（0.6°）。中心对比度从 0.4 开始，每步 0.1，范围 0.1–0.6。" +
        count_text
      FlankerSpacing | FlankerSpacingFull =>
        "两段都有同一对侧翼，中心对比度 0.4，侧翼各为 0.2。中心到单翼的距离从 3λ（0.5°）开始，每步 0.5λ，范围 2–6λ。" +
        count_text
      UnflankedControl | UnflankedControlFull =>
        "单独呈现与固定间距协议匹配的中心目标。中心对比度从 0.4 开始，每步 0.1，范围 0.1–0.6。" +
        count_text
    }) +
    "连续答对三次降低调节量，答错一次提高调节量。每次调整后重新计连对。",
  }
}

///|
fn triplet_protocol_copy(protocol : TripletProtocol) -> ProtocolCopy {
  guard protocol.is_full() else { return triplet_demo_protocol_copy(protocol) }
  let config = triplet_session_config_record(protocol)
  let condition = match protocol {
    CenterContrast | CenterContrastFull =>
      "两段都有同一对侧翼，中心到单翼为 3σ（0.6°）。"
    FlankerSpacing | FlankerSpacingFull =>
      "两段都有同一对侧翼，中心对比度 0.4，侧翼各为 0.2。"
    UnflankedControl | UnflankedControlFull =>
      "单独呈现与固定间距协议匹配的中心目标。"
  }
  let level_name = if protocol.is_spacing() {
    "侧翼中心距（λ，导出同时给出换算后的度）"
  } else {
    "中心对比度（Michelson）"
  }
  {
    instructions: condition +
    protocol_limit_text(config) +
    "。" +
    protocol_level_text(config, level_name) +
    "。",
  }
}
