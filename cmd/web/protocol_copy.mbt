///|
/// Display copy derived from the same protocol configuration that drives the
/// staircase, so wording and stopping rules cannot drift apart.
priv struct ProtocolCopy {
  answer : String
  instructions : String
}

///|
fn practice_intro(count : Int32, first_person~ : Bool = false) -> String {
  if count == 0 {
    "本配置不做练习。"
  } else if count == 1 {
    if first_person {
      "首次作答先做一题练习。"
    } else {
      "先做一题练习。"
    }
  } else if first_person {
    "首次作答先做 " + count.to_string() + " 题练习。"
  } else {
    "先做 " + count.to_string() + " 题练习。"
  }
}

///|
fn protocol_answer_practice(count : Int32) -> String {
  if count == 0 {
    ""
  } else if count == 1 {
    "先练习 1 题。"
  } else {
    "先练习 " + count.to_string() + " 题。"
  }
}

///|
/// Display-only rounding for calibration geometry: scientific records and
/// exports keep the original double, while copy avoids binary tail noise such
/// as 0.6000000000000001°.
fn protocol_number_text(value : Double) -> String {
  if !value.is_finite() {
    return value.to_string()
  }
  (@double.round(value * 1000000.0) / 1000000.0).to_string()
}

///|
fn stimulus_geometry_text(config : ExperimentConfig) -> String {
  let stimulus = config.stimulus
  if !config.kind.supports_phase() {
    return ""
  }
  let parts : Array[String] = []
  if config.kind.uses_frequency() {
    parts.push("空间频率 " + stimulus.frequency_cpd.to_string() + " cpd")
  }
  parts.push(
    "包络 σu/σv " +
    stimulus.sigma_u_deg.to_string() +
    "/" +
    stimulus.sigma_v_deg.to_string() +
    "°",
  )
  if config.kind.supports_orientation() {
    parts.push("方向 " + stimulus.direction_deg.to_string() + "°")
  }
  parts.push("相位 " + stimulus.phase_deg.to_string() + "°")
  "空间几何：" + parts.join("，") + "。"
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
fn single_protocol_copy(config? : ExperimentConfig) -> ProtocolCopy {
  let cfg = match config {
    Some(config) => config
    None => default_config_for(Single, SessionA)
  }
  let record = cfg.staircase_record()
  {
    answer: protocol_answer_practice(cfg.practice_trials) +
    "两个时段结束后，用 1 或 2 选择有目标的时段。",
    instructions: practice_intro(cfg.practice_trials, first_person=true) +
    "等两个时段结束，再按 1 或 2 选择出现目标的时段。" +
    protocol_limit_text(record) +
    "。" +
    protocol_level_text(record, "对比度（Michelson）") +
    "。" +
    stimulus_geometry_text(cfg),
  }
}

///|
fn moving_protocol_copy(config? : ExperimentConfig) -> ProtocolCopy {
  let cfg = match config {
    Some(config) => config
    None => default_config_for(Moving, SessionA)
  }
  let record = cfg.staircase_record()
  {
    answer: protocol_answer_practice(cfg.practice_trials) +
    "单时段显示三个 Gabor：左／下按 ← 或 1，右／上按 → 或 2。",
    instructions: practice_intro(cfg.practice_trials) +
    "单时段显示三个 Gabor：两侧参考保持固定，中间视标发生水平或垂直偏移。左／下按 ← 或 1，右／上按 → 或 2。" +
    protocol_limit_text(record) +
    "。" +
    protocol_level_text(record, "偏移幅值（°）") +
    "。" +
    "参考间隔 " +
    cfg.stimulus.gap_deg.to_string() +
    "°，" +
    stimulus_geometry_text(cfg),
  }
}

///|
fn crowding_protocol_copy(config? : ExperimentConfig) -> ProtocolCopy {
  let cfg = match config {
    Some(config) => config
    None => default_config_for(Crowding, SessionA)
  }
  let record = cfg.staircase_record()
  let stimulus = cfg.stimulus
  {
    answer: protocol_answer_practice(cfg.practice_trials) +
    "两段各显示 " +
    stimulus.grid_n.to_string() +
    "×" +
    stimulus.grid_n.to_string() +
    " Tumbling E 阵列；等两段结束后，按 1 选择中心格有 E 的时段 01，按 2 选择时段 02。",
    instructions: practice_intro(cfg.practice_trials) +
    "两个时段各显示 " +
    stimulus.grid_n.to_string() +
    "×" +
    stimulus.grid_n.to_string() +
    " Tumbling E 阵列，外围 E 保持不变，只有中心格可能多出一个 E。等两段结束后按 1 或 2 选择中心格有 E 的时段。" +
    protocol_limit_text(record) +
    "。" +
    protocol_level_text(record, "中心对比度（Michelson）") +
    "。" +
    "E 边长 " +
    stimulus.letter_size_deg.to_string() +
    "°，间隔比 " +
    stimulus.gap_ratio.to_string() +
    "。",
  }
}

///|
fn crowding_direction_protocol_copy(config? : ExperimentConfig) -> ProtocolCopy {
  let cfg = match config {
    Some(config) => config
    None => default_config_for(CrowdingDirection, SessionA)
  }
  let record = cfg.staircase_record()
  let stimulus = cfg.stimulus
  {
    answer: protocol_answer_practice(cfg.practice_trials) +
    "单时段显示 " +
    stimulus.grid_n.to_string() +
    "×" +
    stimulus.grid_n.to_string() +
    " Tumbling E 阵列，所有 E 开口同向；等画面结束后按 1/2/3/4 或 →/↓/←/↑ 判断中心 E 开口。",
    instructions: practice_intro(cfg.practice_trials) +
    "单时段显示 " +
    stimulus.grid_n.to_string() +
    "×" +
    stimulus.grid_n.to_string() +
    " Tumbling E 阵列，所有 E 的开口同向。等画面结束后选择中心 E 的开口方向：右按 → 或 1，下按 ↓ 或 2，左按 ← 或 3，上按 ↑ 或 4。" +
    protocol_limit_text(record) +
    "。" +
    protocol_level_text(record, "中心对比度（Michelson）") +
    "。" +
    "E 边长 " +
    stimulus.letter_size_deg.to_string() +
    "°，间隔比 " +
    stimulus.gap_ratio.to_string() +
    "。",
  }
}

///|
fn clear_demo_protocol_copy() -> ProtocolCopy {
  {
    answer: "先练习一题。等两段结束后，用方向键或鼠标选择条纹对比度更高的一段。",
    instructions: "两段各呈现一个中心条纹视标。等两段结束后，用方向键或鼠标选择条纹对比度更高的一段。先练习一题，再做最多 " +
    single_plan_count.to_string() +
    " 次有效作答（演示协议）。固定参考 " +
    clear_reference.to_string() +
    "，Δ 以 0.1 为线性步长。",
  }
}

///|
fn clear_full_protocol_copy(config? : ExperimentConfig) -> ProtocolCopy {
  let cfg = match config {
    Some(config) => config
    None => default_config_for(ClearFull, SessionA)
  }
  let record = cfg.staircase_record()
  {
    answer: protocol_answer_practice(cfg.practice_trials) +
    "两段各呈现一个中心条纹视标；等两段结束后，用方向键或鼠标选择条纹对比度更高的一段。",
    instructions: "两段各呈现一个中心条纹视标。等两段结束后，用方向键或鼠标选择条纹对比度更高的一段。" +
    practice_intro(cfg.practice_trials) +
    protocol_limit_text(record) +
    "。" +
    protocol_level_text(record, "相对对比度增量 Δ") +
    "。固定参考 " +
    cfg.stimulus.reference_contrast.to_string() +
    "（来源 " +
    clear_full_reference_source +
    "）。" +
    stimulus_geometry_text(cfg),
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
  experiment? : ExperimentConfig,
) -> String {
  let cfg = match experiment {
    Some(config) => config
    None => default_config_for(triplet_protocol_kind(protocol), SessionA)
  }
  let spacing_input = if protocol.is_spacing() {
    Some(config.start_level)
  } else {
    None
  }
  let condition = triplet_condition_with(protocol, spacing_input, cfg)
  let geometry = stimulus_geometry_text(cfg)
  match (protocol, condition.spacing) {
    (CenterContrast | CenterContrastFull, Some(spacing)) => {
      let unit = if spacing.unit == "lambda" { "λ" } else { "σ" }
      "两段都有同一对侧翼，中心到单翼为 " +
      spacing.value.to_string() +
      unit +
      "（" +
      protocol_number_text(spacing.center_to_flanker_deg) +
      "°）。" +
      geometry
    }
    (FlankerSpacing | FlankerSpacingFull, Some(_)) =>
      "两段都有同一对侧翼，中心对比度 " +
      cfg.stimulus.target_contrast.to_string() +
      "，侧翼各为 " +
      condition.flank_contrast
      .unwrap_or(cfg.stimulus.flank_contrast)
      .to_string() +
      "。" +
      geometry
    (UnflankedControl | UnflankedControlFull, _) =>
      "单独呈现与固定间距协议匹配的中心目标。" + geometry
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
let triplet_spacing_experimental_note = "实验性估计（探索性参考）：2–4λ 的支持重叠和 0.5λ 步长带来的载波相位变化会混淆间距难度，不能当作标准心理物理阈值。"

///|
fn triplet_protocol_copy(
  protocol : TripletProtocol,
  config? : ExperimentConfig,
) -> ProtocolCopy {
  let full = protocol.is_full()
  let experiment = match config {
    Some(config) => config
    None => default_config_for(triplet_protocol_kind(protocol), SessionA)
  }
  let record = if full {
    experiment.staircase_record()
  } else {
    triplet_demo_config_record(protocol)
  }
  let limit = if full {
    protocol_limit_text(record) + "。"
  } else {
    "每个会话最多 " +
    record.max_valid_trials.to_string() +
    " 次有效作答（演示协议）。"
  }
  let caveat = if protocol.is_spacing() {
    triplet_spacing_experimental_note
  } else {
    ""
  }
  let intro = if full { practice_intro(experiment.practice_trials) } else { "" }
  let answer_practice = if full {
    protocol_answer_practice(experiment.practice_trials)
  } else {
    ""
  }
  let answer_task = match protocol {
    CenterContrast | CenterContrastFull =>
      "两段都有同一对侧翼；等两段结束后，用 1 或 2 选择中心目标出现的时段。"
    FlankerSpacing | FlankerSpacingFull =>
      "两段都有同一对侧翼，中心对比度固定；等两段结束后，用 1 或 2 选择中心目标出现的时段。"
    UnflankedControl | UnflankedControlFull =>
      "单独呈现中心目标；等两段结束后，用 1 或 2 选择目标出现的时段。"
  }
  {
    answer: answer_practice + answer_task,
    instructions: intro +
    triplet_condition_copy(protocol, record, experiment~) +
    limit +
    triplet_level_copy(protocol, record) +
    "。每次调整后重新计连对。" +
    caveat,
  }
}

///|
fn full_triplet_protocol_for_kind(kind : ExperimentKind) -> TripletProtocol? {
  match kind {
    TripletCenterContrast => Some(CenterContrastFull)
    TripletFlankerSpacing => Some(FlankerSpacingFull)
    TripletUnflankedControl => Some(UnflankedControlFull)
    _ => None
  }
}

///|
fn protocol_stop_summary(record : SessionConfigRecord, demo~ : Bool) -> String {
  if demo {
    "演示协议 · 最多 " + record.max_valid_trials.to_string() + " 题"
  } else {
    "完整协议 · " + protocol_limit_text(record)
  }
}

///|
/// Protocol-condition copy for the training settings panel. Values come from
/// the same configuration record that drives the staircase, while display
/// rounding never changes exported geometry.
fn config_protocol_detail_lines(config : ExperimentConfig) -> Array[String] {
  match full_triplet_protocol_for_kind(config.kind) {
    Some(protocol) => {
      let lines = [
        triplet_condition_copy(
          protocol,
          config.staircase_record(),
          experiment=config,
        ),
      ]
      if protocol.is_spacing() {
        lines.push(triplet_spacing_experimental_note)
      }
      lines
    }
    None => []
  }
}

///|
#warnings("-unused_value")
fn protocol_answer_for_config(config : ExperimentConfig) -> String {
  protocol_copy_for_config(config).answer
}

///|
#warnings("-unused_value")
fn protocol_answer_for_triplet(protocol : TripletProtocol) -> String {
  triplet_protocol_copy(protocol).answer
}

///|
fn protocol_copy_for_config(config : ExperimentConfig) -> ProtocolCopy {
  match config.kind {
    Single => single_protocol_copy(config~)
    TripletCenterContrast => triplet_protocol_copy(CenterContrastFull, config~)
    TripletFlankerSpacing => triplet_protocol_copy(FlankerSpacingFull, config~)
    TripletUnflankedControl =>
      triplet_protocol_copy(UnflankedControlFull, config~)
    ClearFull => clear_full_protocol_copy(config~)
    Moving => moving_protocol_copy(config~)
    Crowding => crowding_protocol_copy(config~)
    CrowdingDirection => crowding_direction_protocol_copy(config~)
  }
}
