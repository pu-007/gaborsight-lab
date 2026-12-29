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
/// Demo configurations keep the four-plan presentation range separate from
/// the full Science session configurations. Both sets of copy derive from
/// these records and the protocol condition builder, so copy cannot drift
/// away from the staircase that is actually run.
fn triplet_demo_config_record(
  protocol : TripletProtocol,
) -> SessionConfigRecord {
  if protocol.is_spacing() {
    {
      start_level: 3.0,
      min_level: 2.0,
      max_level: 6.0,
      step_domain: Some("linear"),
      decrease_ratio: None,
      increase_ratio: None,
      decrease_step: Some(0.5),
      increase_step: Some(0.5),
      target_reversals: 2,
      max_valid_trials: single_plan_count,
      discard_initial_reversals: 0,
      min_used_reversals: 2,
    }
  } else {
    {
      start_level: 0.4,
      min_level: 0.1,
      max_level: 0.6,
      step_domain: Some("linear"),
      decrease_ratio: None,
      increase_ratio: None,
      decrease_step: Some(0.1),
      increase_step: Some(0.1),
      target_reversals: 2,
      max_valid_trials: single_plan_count,
      discard_initial_reversals: 0,
      min_used_reversals: 2,
    }
  }
}

///|
fn triplet_condition_copy(
  protocol : TripletProtocol,
  config : SessionConfigRecord,
) -> String {
  let spacing_input = if protocol.is_spacing() {
    Some(config.start_level)
  } else {
    None
  }
  let condition = triplet_condition(protocol, spacing_input)
  match (protocol, condition.spacing) {
    (CenterContrast | CenterContrastFull, Some(spacing)) =>
      "两段都有同一对侧翼，中心到单翼为 3σ（" +
      spacing.center_to_flanker_deg.to_string() +
      "°）。"
    (FlankerSpacing | FlankerSpacingFull, Some(_)) =>
      "两段都有同一对侧翼，中心对比度 " +
      triplet_fixed_center_contrast.to_string() +
      "，侧翼各为 " +
      condition.flank_contrast.unwrap_or(triplet_flank_contrast).to_string() +
      "。"
    (UnflankedControl | UnflankedControlFull, _) =>
      "单独呈现与固定间距协议匹配的中心目标。"
    _ => "两段都有同一对侧翼。"
  }
}

///|
fn triplet_level_copy(
  protocol : TripletProtocol,
  config : SessionConfigRecord,
) -> String {
  let value = fn(number : Double) {
    if protocol.is_spacing() {
      number.to_string() + "λ"
    } else {
      number.to_string()
    }
  }
  let name = if protocol.is_spacing() {
    "侧翼中心距"
  } else {
    "中心对比度"
  }
  let step = match
    (config_domain_name(config), config.decrease_step, config.increase_step) {
    ("linear", Some(decrease), Some(increase)) if decrease == increase =>
      value(decrease)
    ("linear", Some(decrease), Some(increase)) =>
      value(decrease) + "（下降）或 " + value(increase) + "（上升）"
    _ => protocol_step_text(config)
  }
  name +
  "从 " +
  value(config.start_level) +
  " 开始，连续答对三次降低调节量，答错一次提高调节量；每步 " +
  step +
  "，范围 " +
  value(config.min_level) +
  "–" +
  value(config.max_level)
}

///|
let triplet_spacing_experimental_note = "实验性估计：2–4λ 的支持重叠和 0.5λ 步长带来的载波相位变化会混淆间距难度，不能当作标准心理物理阈值。"

///|
fn triplet_protocol_copy(protocol : TripletProtocol) -> ProtocolCopy {
  let full = protocol.is_full()
  let config = if full {
    triplet_session_config_record(protocol)
  } else {
    triplet_demo_config_record(protocol)
  }
  let limit = if full {
    protocol_limit_text(config) + "。"
  } else {
    "每个会话最多 " +
    config.max_valid_trials.to_string() +
    " 次有效作答（演示协议）。"
  }
  let caveat = if protocol == FlankerSpacingFull {
    triplet_spacing_experimental_note
  } else {
    ""
  }
  {
    instructions: triplet_condition_copy(protocol, config) +
    limit +
    triplet_level_copy(protocol, config) +
    "。每次调整后重新计连对。" +
    caveat,
  }
}
