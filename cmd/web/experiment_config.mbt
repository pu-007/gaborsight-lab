///|
/// Version of the Lab experiment configuration schema. The schema describes
/// user-selectable protocol parameters; Science owns the measurement rules.
let experiment_config_version = "lab-config-v1"

///|
let experiment_config_schema_version = 1

///|
/// Formal session protocols that can be configured. Four-trial teaching demos
/// keep their fixed protocol definitions and are not part of this model.
#derive(Eq, ToJson, FromJson)
priv enum ExperimentKind {
  Single
  TripletCenterContrast
  TripletFlankerSpacing
  TripletUnflankedControl
  ClearFull
  Moving
  Crowding
  CrowdingDirection
}

///|
/// Named starting points. QuickDemo is for flow and teaching demonstrations;
/// StandardPractice reproduces the previously fixed Lab configuration; FullFlow
/// mirrors the longer linear configuration evaluated by Science's deterministic
/// simulated-observer robustness example; Custom is user-edited.
#derive(Eq, ToJson, FromJson)
priv enum ConfigPreset {
  QuickDemo
  StandardPractice
  FullFlow
  Custom
}

///|
/// Explicit staircase step domain. Ratios are dimensionless multipliers;
/// linear steps use the same unit as the session levels.
#derive(Eq, ToJson, FromJson)
priv enum ConfigStepDomain {
  Geometric(Double, Double)
  Linear(Double, Double)
}

///|
/// Unit of a fixed flanker spacing outside a spacing staircase.
#derive(Eq, ToJson, FromJson)
priv enum ConfigSpacingUnit {
  Sigma
  Lambda
}

///|
/// Staircase configuration recorded with a new experiment.
#derive(Eq, ToJson, FromJson)
priv struct StaircaseConfig {
  start_level : Double
  min_level : Double
  max_level : Double
  step_domain : ConfigStepDomain
  target_reversals : Int32
  max_valid_trials : Int32
  discard_initial_reversals : Int32
  min_used_reversals : Int32
}

///|
/// Stimulus geometry and fixed contrast parameters. Only fields marked
/// applicable by `ExperimentKind` are read for a given mode; the rest keep
/// neutral defaults so every snapshot has one uniform, typed shape.
#derive(Eq, ToJson, FromJson)
priv struct StimulusConfig {
  frequency_cpd : Double
  direction_deg : Double
  phase_deg : Double
  sigma_u_deg : Double
  sigma_v_deg : Double
  support_radius_deg : Double
  spacing_value : Double
  spacing_unit : ConfigSpacingUnit
  target_contrast : Double
  flank_contrast : Double
  reference_contrast : Double
  gap_deg : Double
  letter_size_deg : Double
  gap_ratio : Double
  grid_n : Int32
  background_linear : Double
}

///|
/// Software scheduling intervals in milliseconds. `gap_ms` is zero for
/// protocols that present a single interval.
#derive(Eq, ToJson, FromJson)
priv struct TimingConfig {
  stimulus_ms : Double
  gap_ms : Double
  response_ms : Double
  max_frame_ms : Double
  max_lateness_ms : Double
}

///|
/// Complete, validated configuration snapshot stored with a new experiment.
#derive(Eq, ToJson, FromJson)
priv struct ExperimentConfig {
  schema_version : Int32
  config_version : String
  protocol_id : String
  protocol_version : Int32
  kind : ExperimentKind
  preset : ConfigPreset
  staircase : StaircaseConfig
  stimulus : StimulusConfig
  timing : TimingConfig
  practice_trials : Int32
  session_seed : Int64?
  practice_seed : Int64
}

///|
/// One user-readable configuration problem. `field` matches a form field key
/// so both the configuration page and validation tests can point at it.
priv struct ConfigIssue {
  field : String
  message : String
}

///|
fn ExperimentKind::key(self : ExperimentKind) -> String {
  match self {
    Single => "single"
    TripletCenterContrast => "triplet_center_contrast"
    TripletFlankerSpacing => "triplet_flanker_spacing"
    TripletUnflankedControl => "triplet_unflanked_control"
    ClearFull => "clear_full"
    Moving => "moving"
    Crowding => "crowding"
    CrowdingDirection => "crowding_direction"
  }
}

///|
fn ExperimentKind::protocol_id(self : ExperimentKind) -> String {
  match self {
    Single => "single_target_2ifc"
    TripletCenterContrast => "triplet_center_contrast_2ifc_full_v1"
    TripletFlankerSpacing => "triplet_flanker_spacing_2ifc_full_v1"
    TripletUnflankedControl => "triplet_unflanked_control_2ifc_full_v1"
    ClearFull => "clear_image_2ifc_full_v1"
    Moving => "moving_gabor_direction_1afc_v1"
    Crowding => "crowding_letter_array_2ifc_v1"
    CrowdingDirection => "crowding_opening_direction_4afc_v1"
  }
}

///|
fn ExperimentKind::label(self : ExperimentKind) -> String {
  match self {
    Single => "单图检测"
    TripletCenterContrast => "三图实验 · 固定间距测中心对比度"
    TripletFlankerSpacing => "三图实验 · 固定对比度调间距"
    TripletUnflankedControl => "单图实验 · 三图匹配对照"
    ClearFull => "清晰图像实验"
    Moving => "移图训练"
    Crowding => "拥挤训练（中心存在性）"
    CrowdingDirection => "拥挤方向识别"
  }
}

///|
fn ExperimentKind::threshold_unit_label(self : ExperimentKind) -> String {
  match self {
    TripletFlankerSpacing => "λ（侧翼中心距）"
    ClearFull => "相对增量 Δ"
    Moving => "度（°）"
    _ => "Michelson 对比度"
  }
}

///|
fn ExperimentKind::level_unit_label(self : ExperimentKind) -> String {
  match self {
    TripletFlankerSpacing => "λ"
    ClearFull => "Δ"
    Moving => "°"
    _ => "Michelson 对比度"
  }
}

///|
fn ExperimentKind::href(self : ExperimentKind, slot : SessionSlot) -> String {
  let suffix = "&session=" + slot.name()
  match self {
    Single => "?mode=single" + suffix
    TripletCenterContrast => "?mode=triplet&protocol=contrast-full" + suffix
    TripletFlankerSpacing => "?mode=triplet&protocol=spacing-full" + suffix
    TripletUnflankedControl => "?mode=triplet&protocol=control-full" + suffix
    ClearFull => "?mode=clear-full" + suffix
    Moving => "?mode=moving" + suffix
    Crowding => "?mode=crowding" + suffix
    CrowdingDirection => "?mode=crowding-direction" + suffix
  }
}

///|
fn ExperimentKind::config_href(
  self : ExperimentKind,
  slot : SessionSlot,
) -> String {
  self.href(slot) + "&configure=1"
}

///|
fn ExperimentKind::from_query(
  mode : String,
  protocol : String,
) -> ExperimentKind? {
  match mode {
    "single" => Some(Single)
    "clear-full" => Some(ClearFull)
    "moving" => Some(Moving)
    "crowding" => Some(Crowding)
    "crowding-direction" => Some(CrowdingDirection)
    "triplet" =>
      match protocol {
        "contrast-full" | "" => Some(TripletCenterContrast)
        "spacing-full" => Some(TripletFlankerSpacing)
        "control-full" => Some(TripletUnflankedControl)
        _ => None
      }
    _ => None
  }
}

///|
fn ExperimentKind::training_mode(self : ExperimentKind) -> TrainingMode {
  match self {
    Single => SingleTarget
    TripletCenterContrast => Triplet(CenterContrastFull)
    TripletFlankerSpacing => Triplet(FlankerSpacingFull)
    TripletUnflankedControl => Triplet(UnflankedControlFull)
    ClearFull => ClearFullImage
    Moving => MovingGabor
    Crowding => Crowding
    CrowdingDirection => CrowdingDirection
  }
}

///|
fn ExperimentKind::has_gap(self : ExperimentKind) -> Bool {
  match self {
    Moving | CrowdingDirection => false
    _ => true
  }
}

///|
fn ExperimentKind::uses_frequency(self : ExperimentKind) -> Bool {
  match self {
    Crowding | CrowdingDirection => false
    _ => true
  }
}

///|
fn ExperimentKind::supports_orientation(self : ExperimentKind) -> Bool {
  match self {
    Single
    | TripletCenterContrast
    | TripletFlankerSpacing
    | TripletUnflankedControl
    | ClearFull => true
    Moving | Crowding | CrowdingDirection => false
  }
}

///|
fn ExperimentKind::supports_phase(self : ExperimentKind) -> Bool {
  match self {
    Crowding | CrowdingDirection => false
    _ => true
  }
}

///|
fn ExperimentKind::supports_support_radius(self : ExperimentKind) -> Bool {
  match self {
    TripletCenterContrast
    | TripletFlankerSpacing
    | TripletUnflankedControl
    | Moving => true
    _ => false
  }
}

///|
fn ExperimentKind::supports_spacing_setting(self : ExperimentKind) -> Bool {
  self == TripletCenterContrast
}

///|
fn ExperimentKind::supports_flank_contrast(self : ExperimentKind) -> Bool {
  self == TripletCenterContrast || self == TripletFlankerSpacing
}

///|
fn ExperimentKind::supports_fixed_contrast(self : ExperimentKind) -> Bool {
  self == TripletFlankerSpacing || self == Moving
}

///|
fn ExperimentKind::supports_reference_contrast(self : ExperimentKind) -> Bool {
  self == ClearFull
}

///|
fn ExperimentKind::supports_moving_gap(self : ExperimentKind) -> Bool {
  self == Moving
}

///|
fn ExperimentKind::supports_letter_geometry(self : ExperimentKind) -> Bool {
  self == Crowding || self == CrowdingDirection
}

///|
fn ExperimentKind::uses_contrast_levels(self : ExperimentKind) -> Bool {
  match self {
    Single
    | TripletCenterContrast
    | TripletUnflankedControl
    | Crowding
    | CrowdingDirection => true
    _ => false
  }
}

///|
fn ConfigPreset::label(self : ConfigPreset) -> String {
  match self {
    QuickDemo => "快速演示"
    StandardPractice => "标准练习"
    FullFlow => "完整流程"
    Custom => "自定义实验"
  }
}

///|
fn ConfigPreset::description(self : ConfigPreset) -> String {
  match self {
    QuickDemo =>
      "较短试次，用于流程与教学演示；可能不足以得到阈值估计，不用于可靠测量。"
    StandardPractice =>
      "沿用当前稳定的 12 次有效作答、2 次反转配置，适合日常练习与教学复现。"
    FullFlow =>
      "参考 Science 模拟观察者评估的较长线性配置：最多 30 次有效作答、4 次反转并丢弃首次反转；仍不提供置信区间或临床结论。"
    Custom =>
      "自行设置参数；所有数值都按同一套规则校验，不静默裁剪。"
  }
}

///|
fn StaircaseConfig::record(self : StaircaseConfig) -> SessionConfigRecord {
  match self.step_domain {
    Geometric(decrease_ratio, increase_ratio) =>
      {
        start_level: self.start_level,
        min_level: self.min_level,
        max_level: self.max_level,
        step_domain: Some("geometric"),
        decrease_ratio: Some(decrease_ratio),
        increase_ratio: Some(increase_ratio),
        decrease_step: None,
        increase_step: None,
        target_reversals: self.target_reversals,
        max_valid_trials: self.max_valid_trials,
        discard_initial_reversals: self.discard_initial_reversals,
        min_used_reversals: self.min_used_reversals,
      }
    Linear(decrease_step, increase_step) =>
      {
        start_level: self.start_level,
        min_level: self.min_level,
        max_level: self.max_level,
        step_domain: Some("linear"),
        decrease_ratio: None,
        increase_ratio: None,
        decrease_step: Some(decrease_step),
        increase_step: Some(increase_step),
        target_reversals: self.target_reversals,
        max_valid_trials: self.max_valid_trials,
        discard_initial_reversals: self.discard_initial_reversals,
        min_used_reversals: self.min_used_reversals,
      }
  }
}

///|
fn default_stimulus_config(
  kind : ExperimentKind,
  slot : SessionSlot,
) -> StimulusConfig {
  let frequency = if slot == SessionB { 4.0 } else { 2.0 }
  match kind {
    Single =>
      {
        frequency_cpd: frequency,
        direction_deg: 0.0,
        phase_deg: 0.0,
        sigma_u_deg: 0.25,
        sigma_v_deg: 0.5,
        support_radius_deg: 0.0,
        spacing_value: 0.0,
        spacing_unit: Sigma,
        target_contrast: 0.0,
        flank_contrast: 0.0,
        reference_contrast: 0.0,
        gap_deg: 0.0,
        letter_size_deg: 0.0,
        gap_ratio: 0.0,
        grid_n: 0,
        background_linear: 0.5,
      }
    TripletCenterContrast =>
      {
        frequency_cpd: 6.0,
        direction_deg: 0.0,
        phase_deg: 0.0,
        sigma_u_deg: 0.2,
        sigma_v_deg: 0.2,
        support_radius_deg: 0.75,
        spacing_value: 3.0,
        spacing_unit: Sigma,
        target_contrast: 0.4,
        flank_contrast: 0.2,
        reference_contrast: 0.0,
        gap_deg: 0.0,
        letter_size_deg: 0.0,
        gap_ratio: 0.0,
        grid_n: 0,
        background_linear: 0.5,
      }
    TripletFlankerSpacing =>
      {
        frequency_cpd: 6.0,
        direction_deg: 0.0,
        phase_deg: 0.0,
        sigma_u_deg: 0.2,
        sigma_v_deg: 0.2,
        support_radius_deg: 0.75,
        spacing_value: 3.0,
        spacing_unit: Lambda,
        target_contrast: 0.4,
        flank_contrast: 0.2,
        reference_contrast: 0.0,
        gap_deg: 0.0,
        letter_size_deg: 0.0,
        gap_ratio: 0.0,
        grid_n: 0,
        background_linear: 0.5,
      }
    TripletUnflankedControl =>
      {
        frequency_cpd: 6.0,
        direction_deg: 0.0,
        phase_deg: 0.0,
        sigma_u_deg: 0.2,
        sigma_v_deg: 0.2,
        support_radius_deg: 0.75,
        spacing_value: 0.0,
        spacing_unit: Sigma,
        target_contrast: 0.4,
        flank_contrast: 0.0,
        reference_contrast: 0.0,
        gap_deg: 0.0,
        letter_size_deg: 0.0,
        gap_ratio: 0.0,
        grid_n: 0,
        background_linear: 0.5,
      }
    ClearFull =>
      {
        frequency_cpd: frequency,
        direction_deg: 0.0,
        phase_deg: 0.0,
        sigma_u_deg: 0.25,
        sigma_v_deg: 0.5,
        support_radius_deg: 0.0,
        spacing_value: 0.0,
        spacing_unit: Sigma,
        target_contrast: 0.0,
        flank_contrast: 0.0,
        reference_contrast: 0.4,
        gap_deg: 0.0,
        letter_size_deg: 0.0,
        gap_ratio: 0.0,
        grid_n: 0,
        background_linear: 0.5,
      }
    Moving =>
      {
        frequency_cpd: 6.0,
        direction_deg: 0.0,
        phase_deg: 0.0,
        sigma_u_deg: 0.2,
        sigma_v_deg: 0.2,
        support_radius_deg: 0.75,
        spacing_value: 0.0,
        spacing_unit: Sigma,
        target_contrast: 0.4,
        flank_contrast: 0.0,
        reference_contrast: 0.0,
        gap_deg: 0.6,
        letter_size_deg: 0.0,
        gap_ratio: 0.0,
        grid_n: 0,
        background_linear: 0.5,
      }
    Crowding | CrowdingDirection =>
      {
        frequency_cpd: 6.0,
        direction_deg: 0.0,
        phase_deg: 0.0,
        sigma_u_deg: 0.2,
        sigma_v_deg: 0.2,
        support_radius_deg: 0.0,
        spacing_value: 0.0,
        spacing_unit: Sigma,
        target_contrast: 0.0,
        flank_contrast: 0.0,
        reference_contrast: 0.0,
        gap_deg: 0.0,
        letter_size_deg: 0.75,
        gap_ratio: 1.7,
        grid_n: 5,
        background_linear: 0.5,
      }
  }
}

///|
fn default_timing_config(kind : ExperimentKind) -> TimingConfig {
  {
    stimulus_ms: 500.0,
    gap_ms: if kind.has_gap() {
      200.0
    } else {
      0.0
    },
    response_ms: 1500.0,
    max_frame_ms: 80.0,
    max_lateness_ms: 80.0,
  }
}

///|
fn default_staircase_config(kind : ExperimentKind) -> StaircaseConfig {
  match kind {
    Single =>
      {
        start_level: 0.4,
        min_level: 0.1,
        max_level: 0.9,
        step_domain: Geometric(0.5, 2.0),
        target_reversals: 2,
        max_valid_trials: 12,
        discard_initial_reversals: 0,
        min_used_reversals: 2,
      }
    TripletCenterContrast | TripletUnflankedControl =>
      {
        start_level: 0.4,
        min_level: 0.1,
        max_level: 0.9,
        step_domain: Linear(0.1, 0.1),
        target_reversals: 2,
        max_valid_trials: 12,
        discard_initial_reversals: 0,
        min_used_reversals: 2,
      }
    TripletFlankerSpacing =>
      {
        start_level: 3.0,
        min_level: 2.0,
        max_level: 8.0,
        step_domain: Linear(0.5, 0.5),
        target_reversals: 2,
        max_valid_trials: 12,
        discard_initial_reversals: 0,
        min_used_reversals: 2,
      }
    ClearFull =>
      {
        start_level: 0.4,
        min_level: 0.02,
        max_level: 1.0,
        step_domain: Geometric(0.8, 1.25),
        target_reversals: 2,
        max_valid_trials: 12,
        discard_initial_reversals: 0,
        min_used_reversals: 2,
      }
    Moving =>
      {
        start_level: 1.0,
        min_level: 0.2,
        max_level: 1.5,
        step_domain: Linear(0.1, 0.1),
        target_reversals: 2,
        max_valid_trials: 12,
        discard_initial_reversals: 0,
        min_used_reversals: 2,
      }
    Crowding | CrowdingDirection =>
      {
        start_level: 0.5,
        min_level: 0.1,
        max_level: 0.9,
        step_domain: Linear(0.1, 0.1),
        target_reversals: 2,
        max_valid_trials: 12,
        discard_initial_reversals: 0,
        min_used_reversals: 2,
      }
  }
}

///|
fn default_config_for(
  kind : ExperimentKind,
  slot : SessionSlot,
) -> ExperimentConfig {
  {
    schema_version: experiment_config_schema_version,
    config_version: experiment_config_version,
    protocol_id: kind.protocol_id(),
    protocol_version: 1,
    kind,
    preset: StandardPractice,
    staircase: default_staircase_config(kind),
    stimulus: default_stimulus_config(kind, slot),
    timing: default_timing_config(kind),
    practice_trials: 1,
    session_seed: None,
    practice_seed: 23L,
  }
}

///|
/// Build a named preset for a mode and session slot. Presets never change the
/// protocol identity or storage identity of the previous fixed configuration
/// unless a parameter actually differs.
fn preset_config(
  kind : ExperimentKind,
  slot : SessionSlot,
  preset : ConfigPreset,
) -> ExperimentConfig {
  let base = default_config_for(kind, slot)
  match preset {
    QuickDemo => {
      let staircase = {
        ..base.staircase,
        max_valid_trials: 4,
        target_reversals: 2,
        discard_initial_reversals: 0,
        min_used_reversals: 2,
      }
      { ..base, preset: QuickDemo, staircase, }
    }
    StandardPractice => base
    FullFlow => {
      let step = if kind == TripletFlankerSpacing { 0.25 } else { 0.05 }
      let staircase = {
        ..base.staircase,
        step_domain: Linear(step, step),
        target_reversals: 4,
        max_valid_trials: 30,
        discard_initial_reversals: 1,
        min_used_reversals: 3,
      }
      { ..base, preset: FullFlow, staircase, }
    }
    Custom => { ..base, preset: Custom, }
  }
}

///|
fn config_needs_suffix(config : ExperimentConfig, slot : SessionSlot) -> Bool {
  config != default_config_for(config.kind, slot)
}

///|
/// New default-standard sessions keep the historical checkpoint JSON shape
/// (the fixed configuration is implied by the protocol and storage key).
/// Changed configurations persist their full snapshot in the checkpoint.
fn trial_with_config_snapshot(
  trial : Trial,
  config : ExperimentConfig,
  slot : SessionSlot,
) -> Trial {
  if config_needs_suffix(config, slot) {
    { ..trial, config_snapshot: Some(config), }
  } else {
    trial
  }
}

///|
fn ExperimentConfig::fingerprint(self : ExperimentConfig) -> String {
  let canonical = @json.to_json(self).stringify()
  let text = canonical.to_string()
  let mut h1 : Int64 = 5381L
  let mut h2 : Int64 = 52711L
  for index in 0..<text.length() {
    let unit = text[index].to_int().to_int64()
    h1 = (h1 * 33L + unit) % 2147483647L
    h2 = (h2 * 131L + unit) % 2147483629L
  }
  "\{h1}-\{h2}"
}

///|
fn ExperimentConfig::staircase_record(
  self : ExperimentConfig,
) -> SessionConfigRecord {
  self.staircase.record()
}

///|
fn ExperimentConfig::level_label(
  self : ExperimentConfig,
  value : Double,
) -> String {
  match self.kind {
    TripletFlankerSpacing => value.to_string() + "λ"
    ClearFull => value.to_string() + "Δ"
    Moving => value.to_string() + "°"
    _ => value.to_string()
  }
}

///|
fn ExperimentConfig::practice_level(
  self : ExperimentConfig,
  preferred : Double,
) -> Double {
  if preferred >= self.staircase.min_level &&
    preferred <= self.staircase.max_level {
    preferred
  } else {
    self.staircase.start_level
  }
}

///|
fn ExperimentConfig::initial_seed(
  self : ExperimentConfig,
  slot : SessionSlot,
  default_a : Int64,
  default_b : Int64,
) -> Int64 {
  match self.session_seed {
    Some(seed) => seed
    None => if slot == SessionB { default_b } else { default_a }
  }
}

///|
fn validate_config(config : ExperimentConfig) -> Array[ConfigIssue] {
  let issues : Array[ConfigIssue] = []
  let push = fn(field : String, message : String) {
    issues.push({ field, message, })
  }
  if config.schema_version != experiment_config_schema_version {
    push(
      "schema_version",
      "不支持的配置架构版本：需要 " +
      experiment_config_schema_version.to_string() +
      "。",
    )
  }
  if config.config_version != experiment_config_version {
    push(
      "config_version",
      "不支持的配置版本：需要 " + experiment_config_version + "。",
    )
  }
  if config.protocol_id != config.kind.protocol_id() {
    push("protocol_id", "协议标识与当前模式不一致。")
  }
  if config.protocol_version != 1 {
    push("protocol_version", "不支持的协议版本：需要 1。")
  }

  // Staircase configuration is validated by the published Science API and by
  // Lab rules for the physical level domain and usable step sizes.
  let staircase = config.staircase
  let staircase_error : @staircase.StaircaseError? = try {
    ignore(
      @staircase.SessionConfig::new(
        start_level=staircase.start_level,
        min_level=staircase.min_level,
        max_level=staircase.max_level,
        step_domain=match staircase.step_domain {
          Geometric(decrease_ratio, increase_ratio) =>
            @staircase.Geometric(decrease_ratio~, increase_ratio~)
          Linear(decrease_step, increase_step) =>
            @staircase.Linear(decrease_step~, increase_step~)
        },
        target_reversals=staircase.target_reversals,
        max_valid_trials=staircase.max_valid_trials,
        discard_initial_reversals=staircase.discard_initial_reversals,
        min_used_reversals=staircase.min_used_reversals,
      ),
    )
    None
  } catch {
    err => Some(err)
  }
  match staircase_error {
    Some(InvalidStartLevel) =>
      push(
        "start_level", "起始难度必须为有限正数，并位于范围内。",
      )
    Some(InvalidMinLevel) =>
      push("min_level", "最小值必须为有限正数。")
    Some(InvalidMaxLevel) =>
      push("max_level", "最大值必须为有限正数。")
    Some(InvalidBounds) =>
      push("min_level", "最小值必须严格小于最大值。")
    Some(StartOutsideBounds) =>
      push(
        "start_level", "起始难度必须位于最小值与最大值之间。",
      )
    Some(InvalidDecreaseRatio) =>
      push(
        "decrease", "下降乘数必须为有限数且满足 0 < 乘数 < 1。",
      )
    Some(InvalidIncreaseRatio) =>
      push("increase", "上升乘数必须为有限数且大于 1。")
    Some(InvalidDecreaseStep) =>
      push("decrease", "下降步长必须为有限正数。")
    Some(InvalidIncreaseStep) =>
      push("increase", "上升步长必须为有限正数。")
    Some(InvalidTargetReversals) =>
      push("target_reversals", "反转停止条件至少为 1 次反转。")
    Some(InvalidMaxValidTrial) =>
      push("max_valid_trials", "最大有效试次至少为 1。")
    Some(InvalidDiscardReversals) =>
      push(
        "discard_initial_reversals", "丢弃的初始反转数不能为负。",
      )
    Some(InvalidMinUsedReversals) =>
      push("min_used_reversals", "最少使用反转数至少为 1。")
    Some(IncompatibleReversalCounts) =>
      push(
        "min_used_reversals", "丢弃的初始反转数与最少使用反转数之和不能超过目标反转数。",
      )
    None => ()
  }
  if staircase.target_reversals > staircase.max_valid_trials {
    push("target_reversals", "目标反转数不能超过最大有效试次。")
  }
  if staircase.start_level.is_finite() &&
    staircase.min_level.is_finite() &&
    staircase.max_level.is_finite() &&
    staircase.min_level < staircase.max_level &&
    staircase.start_level >= staircase.min_level &&
    staircase.start_level <= staircase.max_level {
    let width = staircase.max_level - staircase.min_level
    match staircase.step_domain {
      Linear(decrease_step, increase_step) => {
        if decrease_step.is_finite() && decrease_step >= width {
          push(
            "decrease", "下降步长必须小于取值范围宽度，否则无法改变水平。",
          )
        }
        if increase_step.is_finite() && increase_step >= width {
          push(
            "increase", "上升步长必须小于取值范围宽度，否则无法改变水平。",
          )
        }
        if decrease_step.is_finite() &&
          increase_step.is_finite() &&
          decrease_step > 0 &&
          increase_step > 0 {
          let low = (staircase.start_level - decrease_step)
            .max(staircase.min_level)
            .min(staircase.max_level)
          let high = (staircase.start_level + increase_step)
            .max(staircase.min_level)
            .min(staircase.max_level)
          if low == staircase.start_level && high == staircase.start_level {
            push(
              "increase", "当前步长在起始难度下两个方向都不能改变水平。",
            )
          }
        }
      }
      Geometric(decrease_ratio, increase_ratio) =>
        if decrease_ratio.is_finite() &&
          increase_ratio.is_finite() &&
          decrease_ratio > 0 &&
          decrease_ratio < 1 &&
          increase_ratio > 1 {
          let low = (staircase.start_level * decrease_ratio)
            .max(staircase.min_level)
            .min(staircase.max_level)
          let high = (staircase.start_level * increase_ratio)
            .max(staircase.min_level)
            .min(staircase.max_level)
          if low == staircase.start_level && high == staircase.start_level {
            push(
              "increase", "当前乘数在起始难度下两个方向都不能改变水平。",
            )
          }
        }
    }
  }
  match config.kind {
    TripletFlankerSpacing =>
      for
        (field, value) in [
          ("start_level", staircase.start_level),
          ("min_level", staircase.min_level),
          ("max_level", staircase.max_level),
        ] {
        let error = try {
          ignore(
            @science.Wavelengths(value).degrees(
              frequency_cpd=config.stimulus.frequency_cpd,
              sigma_deg=config.stimulus.sigma_u_deg,
            ),
          )
          None
        } catch {
          _ =>
            Some(
              "间隔水平必须能以当前空间频率和 σ 换算为有限正度数。",
            )
        }
        match error {
          Some(message) => push(field, message)
          None => ()
        }
      }
    ClearFull =>
      for
        (field, value) in [
          ("start_level", staircase.start_level),
          ("min_level", staircase.min_level),
          ("max_level", staircase.max_level),
        ] {
        let error = try {
          ignore(
            @photometry.ContrastPair::new(
              reference=config.stimulus.reference_contrast,
              relative_increment=value,
            ),
          )
          None
        } catch {
          @photometry.InvalidReference =>
            Some(
              ("reference_contrast", "参考对比度必须在 (0, 1] 内。"),
            )
          @photometry.InvalidRelativeIncrement =>
            Some((field, "相对增量必须为有限正数。"))
          @photometry.HighContrastOutOfRange =>
            Some(
              (
                field, "参考对比度乘以 (1 + 相对增量) 不得超过对比度上限 1。",
              ),
            )
          @photometry.UnrepresentablePair =>
            Some(
              (
                field, "参考对比度与相对增量无法生成合法的高低对比度组合。",
              ),
            )
        }
        match error {
          Some((issue_field, message)) => push(issue_field, message)
          None => ()
        }
      }
    _ if config.kind.uses_contrast_levels() => {
      if staircase.max_level.is_finite() && staircase.max_level > 1.0 {
        push(
          "max_level", "Michelson 对比度最大值不能超过 1（物理定义域为 0–1）。",
        )
      }
      if staircase.start_level.is_finite() && staircase.start_level > 1.0 {
        push("start_level", "Michelson 对比度起始值不能超过 1。")
      }
      if staircase.min_level.is_finite() && staircase.min_level > 1.0 {
        push("min_level", "Michelson 对比度最小值不能超过 1。")
      }
    }
    _ => ()
  }

  // Stimulus validation uses the same public Science constructors that render
  // the conditions, so Lab and Science cannot disagree about unit domains.
  let stimulus = config.stimulus
  let background_valid = try {
    ignore(@photometry.LinearLight::new(stimulus.background_linear))
    true
  } catch {
    _ => false
  }
  if !background_valid {
    push("background_linear", "背景线性光必须在 [0, 1] 内。")
  }
  if config.kind.uses_frequency() {
    if !(stimulus.frequency_cpd.is_finite() && stimulus.frequency_cpd > 0) {
      push("frequency_cpd", "空间频率必须为有限正数（cpd）。")
    }
  }
  if config.kind.supports_orientation() {
    if !stimulus.direction_deg.is_finite() {
      push("direction_deg", "目标方向必须为有限度数。")
    }
  }
  if config.kind.supports_phase() && !stimulus.phase_deg.is_finite() {
    push("phase_deg", "载波相位必须为有限度数。")
  }
  let gabor_kind = match config.kind {
    Single
    | TripletCenterContrast
    | TripletFlankerSpacing
    | TripletUnflankedControl
    | ClearFull
    | Moving => true
    _ => false
  }
  if gabor_kind {
    if !(stimulus.sigma_u_deg.is_finite() && stimulus.sigma_u_deg > 0) {
      push("sigma_u_deg", "Gabor 包络 σu 必须为有限正数（度）。")
    }
    if !(stimulus.sigma_v_deg.is_finite() && stimulus.sigma_v_deg > 0) {
      push("sigma_v_deg", "Gabor 包络 σv 必须为有限正数（度）。")
    }
    if background_valid &&
      stimulus.frequency_cpd.is_finite() &&
      stimulus.frequency_cpd > 0 &&
      stimulus.sigma_u_deg.is_finite() &&
      stimulus.sigma_u_deg > 0 &&
      stimulus.sigma_v_deg.is_finite() &&
      stimulus.sigma_v_deg > 0 &&
      stimulus.direction_deg.is_finite() &&
      stimulus.phase_deg.is_finite() {
      let gabor_error = try {
        let light = @photometry.LinearLight::new(stimulus.background_linear) catch {
          _ => @photometry.LinearLight::new(0.5) catch { _ => panic() }
        }
        ignore(
          @gabor.Gabor::new(
            frequency_cpd=stimulus.frequency_cpd,
            sigma_u_deg=stimulus.sigma_u_deg,
            sigma_v_deg=stimulus.sigma_v_deg,
            direction_deg=stimulus.direction_deg,
            phase_deg=stimulus.phase_deg,
            background=light,
            contrast=0.5,
          ),
        )
        None
      } catch {
        InvalidFrequency => Some(("frequency_cpd", "空间频率无效。"))
        InvalidSigmaU => Some(("sigma_u_deg", "包络 σu 无效。"))
        InvalidSigmaV => Some(("sigma_v_deg", "包络 σv 无效。"))
        InvalidDirection => Some(("direction_deg", "方向无效。"))
        InvalidPhase => Some(("phase_deg", "相位无效。"))
        _ => Some(("stimulus", "Gabor 参数无效。"))
      }
      match gabor_error {
        Some((field, message)) => push(field, message)
        None => ()
      }
    }
  }
  if config.kind.supports_support_radius() {
    if !(stimulus.support_radius_deg.is_finite() &&
      stimulus.support_radius_deg > 0 &&
      stimulus.support_radius_deg < 90) {
      push("support_radius_deg", "支撑半径必须位于 (0, 90) 度内。")
    }
  }
  if config.kind.supports_spacing_setting() {
    if !(stimulus.spacing_value.is_finite() && stimulus.spacing_value > 0) {
      push("spacing_value", "侧翼间距必须为有限正数。")
    } else {
      let spacing_ok = try {
        let input = match stimulus.spacing_unit {
          Sigma => @science.Sigmas(stimulus.spacing_value)
          Lambda => @science.Wavelengths(stimulus.spacing_value)
        }
        ignore(
          input.degrees(
            frequency_cpd=stimulus.frequency_cpd,
            sigma_deg=stimulus.sigma_u_deg,
          ),
        )
        true
      } catch {
        _ => false
      }
      if !spacing_ok {
        push(
          "spacing_value", "侧翼间距无法用当前频率与 σ 换算为有限度数。",
        )
      }
    }
  }
  if config.kind.supports_flank_contrast() {
    if !(stimulus.flank_contrast.is_finite() &&
      stimulus.flank_contrast >= 0 &&
      stimulus.flank_contrast <= 1) {
      push("flank_contrast", "侧翼对比度必须在 [0, 1] 内。")
    }
  }
  if config.kind.supports_fixed_contrast() {
    if !(stimulus.target_contrast.is_finite() &&
      stimulus.target_contrast >= 0 &&
      stimulus.target_contrast <= 1) {
      push("target_contrast", "目标对比度必须在 [0, 1] 内。")
    }
  }
  if config.kind.supports_reference_contrast() {
    if !(stimulus.reference_contrast.is_finite() &&
      stimulus.reference_contrast > 0 &&
      stimulus.reference_contrast <= 1) {
      push("reference_contrast", "参考对比度必须在 (0, 1] 内。")
    }
  }
  if config.kind.supports_moving_gap() {
    if !(stimulus.gap_deg.is_finite() &&
      stimulus.gap_deg > 0 &&
      stimulus.gap_deg < 90) {
      push("gap_deg", "参考视标间隔必须位于 (0, 90) 度内。")
    }
  }
  if config.kind.supports_letter_geometry() {
    if !(stimulus.letter_size_deg.is_finite() && stimulus.letter_size_deg > 0) {
      push("letter_size_deg", "E 视标边长必须为有限正数（度）。")
    }
    if !(stimulus.gap_ratio.is_finite() && stimulus.gap_ratio > 1) {
      push("gap_ratio", "间隔比必须为大于 1 的有限数。")
    }
    if !(stimulus.grid_n >= 1 &&
      stimulus.grid_n % 2 == 1 &&
      stimulus.grid_n <= 15) {
      push("grid_n", "阵列格数必须为 1–15 的奇数。")
    }
  }
  match config.kind {
    Moving => {
      if staircase.start_level.is_finite() &&
        staircase.min_level.is_finite() &&
        staircase.max_level.is_finite() &&
        stimulus.gap_deg.is_finite() &&
        stimulus.support_radius_deg.is_finite() &&
        stimulus.frequency_cpd.is_finite() &&
        stimulus.sigma_u_deg.is_finite() &&
        stimulus.sigma_v_deg.is_finite() &&
        stimulus.target_contrast.is_finite() &&
        stimulus.phase_deg.is_finite() {
        let moving_error = try {
          ignore(
            @moving_gabor.Condition::new(
              direction=Left,
              shift_deg=staircase.start_level,
              gap_deg=stimulus.gap_deg,
              support_radius_deg=stimulus.support_radius_deg,
              frequency_cpd=stimulus.frequency_cpd,
              sigma_u_deg=stimulus.sigma_u_deg,
              sigma_v_deg=stimulus.sigma_v_deg,
              contrast=stimulus.target_contrast,
              phase_deg=stimulus.phase_deg,
            ),
          )
          None
        } catch {
          InvalidShift =>
            Some(("start_level", "偏移幅值必须位于 (0, 90) 度内。"))
          InvalidGap =>
            Some(
              ("gap_deg", "参考视标间隔必须位于 (0, 90) 度内。"),
            )
          InvalidSupportRadius =>
            Some(
              (
                "support_radius_deg", "支撑半径必须位于 (0, 90) 度内。",
              ),
            )
          InvalidFrequency => Some(("frequency_cpd", "空间频率无效。"))
          InvalidSigmaU => Some(("sigma_u_deg", "包络 σu 无效。"))
          InvalidSigmaV => Some(("sigma_v_deg", "包络 σv 无效。"))
          InvalidContrast =>
            Some(("target_contrast", "目标对比度必须在 [0, 1] 内。"))
          InvalidPhase => Some(("phase_deg", "载波相位无效。"))
          _ => Some(("stimulus", "移图条件无效。"))
        }
        match moving_error {
          Some((field, message)) => push(field, message)
          None => ()
        }
      }
      if (
          staircase.min_level.is_finite() &&
          (staircase.min_level <= 0 || staircase.min_level >= 90)
        ) ||
        (
          staircase.max_level.is_finite() &&
          (staircase.max_level <= 0 || staircase.max_level >= 90)
        ) {
        push("max_level", "偏移幅值范围必须位于 (0, 90) 度内。")
      }
    }
    Crowding | CrowdingDirection =>
      if stimulus.letter_size_deg.is_finite() &&
        stimulus.gap_ratio.is_finite() &&
        stimulus.grid_n >= 1 &&
        staircase.start_level.is_finite() {
        let crowding_error = try {
          ignore(
            @crowding.Condition::new(
              opening=@tumbling_e.Right,
              letter_size_deg=stimulus.letter_size_deg,
              gap_ratio=stimulus.gap_ratio,
              grid_n=stimulus.grid_n,
              contrast=staircase.start_level,
            ),
          )
          None
        } catch {
          InvalidLetterSize =>
            Some(("letter_size_deg", "E 视标边长必须为有限正数。"))
          InvalidGapRatio => Some(("gap_ratio", "间隔比必须大于 1。"))
          InvalidGridSize =>
            Some(("grid_n", "阵列格数必须为正奇数。"))
          InvalidContrast =>
            Some(("start_level", "中心对比度必须在 [0, 1] 内。"))
          _ => Some(("stimulus", "拥挤条件无效。"))
        }
        match crowding_error {
          Some((field, message)) => push(field, message)
          None => ()
        }
      }
    _ => ()
  }

  // Timing and practice constraints are Lab scheduling rules in milliseconds.
  let timing = config.timing
  if !(timing.stimulus_ms.is_finite() &&
    timing.stimulus_ms >= 50 &&
    timing.stimulus_ms <= 5000) {
    push("stimulus_ms", "刺激呈现时长必须在 50–5000 ms 内。")
  }
  if config.kind.has_gap() {
    if !(timing.gap_ms.is_finite() &&
      timing.gap_ms >= 1 &&
      timing.gap_ms <= 5000) {
      push("gap_ms", "时段间隔必须在 1–5000 ms 内。")
    }
  } else if !(timing.gap_ms.is_finite() && timing.gap_ms == 0) {
    push("gap_ms", "单时段协议不使用时段间隔，必须为 0。")
  }
  if !(timing.response_ms.is_finite() &&
    timing.response_ms >= 200 &&
    timing.response_ms <= 10000) {
    push("response_ms", "作答超时必须在 200–10000 ms 内。")
  }
  if !(timing.max_frame_ms.is_finite() &&
    timing.max_frame_ms >= 0 &&
    timing.max_frame_ms <= 2000) {
    push("max_frame_ms", "绘制迟帧上限必须在 0–2000 ms 内。")
  }
  if !(timing.max_lateness_ms.is_finite() &&
    timing.max_lateness_ms >= 0 &&
    timing.max_lateness_ms <= 2000) {
    push(
      "max_lateness_ms", "计时边界迟到上限必须在 0–2000 ms 内。",
    )
  }
  if !(config.practice_trials >= 0 && config.practice_trials <= 5) {
    push("practice_trials", "练习题数必须在 0–5 之间。")
  }
  match config.session_seed {
    Some(seed) =>
      if !(seed >= 1L && seed <= 2147483646L) {
        push(
          "session_seed", "会话种子必须在 1–2147483646 之间（含端点）。",
        )
      }
    None => ()
  }
  if !(config.practice_seed >= 1L && config.practice_seed <= 2147483646L) {
    push(
      "practice_seed", "练习种子必须在 1–2147483646 之间（含端点）。",
    )
  }
  issues
}

///|
fn config_summary_lines(config : ExperimentConfig) -> Array[String] {
  let staircase = config.staircase
  let step_text = match staircase.step_domain {
    Geometric(decrease_ratio, increase_ratio) =>
      "下降乘数 " +
      decrease_ratio.to_string() +
      "，上升乘数 " +
      increase_ratio.to_string()
    Linear(decrease_step, increase_step) =>
      "下降步长 " +
      decrease_step.to_string() +
      "，上升步长 " +
      increase_step.to_string()
  }
  let unit = config.kind.level_unit_label()
  let stimulus = config.stimulus
  let stimulus_parts : Array[String] = []
  if config.kind.uses_frequency() {
    stimulus_parts.push(
      "空间频率 " + stimulus.frequency_cpd.to_string() + " cpd",
    )
  }
  if config.kind.supports_orientation() {
    stimulus_parts.push("方向 " + stimulus.direction_deg.to_string() + "°")
  }
  if config.kind.supports_phase() {
    stimulus_parts.push("相位 " + stimulus.phase_deg.to_string() + "°")
  }
  if config.kind.supports_support_radius() {
    stimulus_parts.push(
      "包络 σu/σv " +
      stimulus.sigma_u_deg.to_string() +
      "/" +
      stimulus.sigma_v_deg.to_string() +
      "°，支撑半径 " +
      stimulus.support_radius_deg.to_string() +
      "°",
    )
  } else if config.kind != Crowding && config.kind != CrowdingDirection {
    stimulus_parts.push(
      "包络 σu/σv " +
      stimulus.sigma_u_deg.to_string() +
      "/" +
      stimulus.sigma_v_deg.to_string() +
      "°",
    )
  }
  if config.kind.supports_spacing_setting() {
    let spacing_unit = if stimulus.spacing_unit == Lambda { "λ" } else { "σ" }
    stimulus_parts.push(
      "固定侧翼间距 " + stimulus.spacing_value.to_string() + spacing_unit,
    )
  }
  if config.kind.supports_flank_contrast() {
    stimulus_parts.push(
      "侧翼对比度 " + stimulus.flank_contrast.to_string(),
    )
  }
  if config.kind.supports_fixed_contrast() {
    stimulus_parts.push(
      "固定目标对比度 " + stimulus.target_contrast.to_string(),
    )
  }
  if config.kind.supports_reference_contrast() {
    stimulus_parts.push(
      "参考对比度 " + stimulus.reference_contrast.to_string(),
    )
  }
  if config.kind.supports_moving_gap() {
    stimulus_parts.push("参考间隔 " + stimulus.gap_deg.to_string() + "°")
  }
  if config.kind.supports_letter_geometry() {
    stimulus_parts.push(
      "E 边长 " +
      stimulus.letter_size_deg.to_string() +
      "°，间隔比 " +
      stimulus.gap_ratio.to_string() +
      "，阵列 " +
      stimulus.grid_n.to_string() +
      "×" +
      stimulus.grid_n.to_string(),
    )
  }
  let timing = config.timing
  let timing_text = if config.kind.has_gap() {
    "刺激 " +
    timing.stimulus_ms.to_string() +
    " ms，间隔 " +
    timing.gap_ms.to_string() +
    " ms，作答超时 " +
    timing.response_ms.to_string() +
    " ms"
  } else {
    "刺激 " +
    timing.stimulus_ms.to_string() +
    " ms，单时段无间隔，作答超时 " +
    timing.response_ms.to_string() +
    " ms"
  }
  let seed_text = match config.session_seed {
    Some(seed) => seed.to_string()
    None => "按会话槽位默认"
  }
  let lines = [
    "模式：" +
    config.kind.label() +
    "（协议 " +
    config.protocol_id +
    " · v" +
    config.protocol_version.to_string() +
    "）",
    "预设：" + config.preset.label() + " · " + config.preset.description(),
    "配置版本：" +
    config.config_version +
    "（架构 v" +
    config.schema_version.to_string() +
    "）",
    "难度与停止：" +
    "起始 " +
    config.level_label(staircase.start_level) +
    "，范围 " +
    config.level_label(staircase.min_level) +
    "–" +
    config.level_label(staircase.max_level) +
    "（" +
    unit +
    "），" +
    step_text +
    "；最多 " +
    staircase.max_valid_trials.to_string() +
    " 次有效作答或达到 " +
    staircase.target_reversals.to_string() +
    " 次反转停止；丢弃前 " +
    staircase.discard_initial_reversals.to_string() +
    " 次反转，至少使用 " +
    staircase.min_used_reversals.to_string() +
    " 次反转",
    "阈值单位：" + config.kind.threshold_unit_label(),
  ]
  if !stimulus_parts.is_empty() {
    lines.push(
      "刺激：" +
      stimulus_parts.join("，") +
      "；背景线性光 " +
      stimulus.background_linear.to_string(),
    )
  }
  lines.push(
    timing_text +
    "；迟帧上限 " +
    timing.max_frame_ms.to_string() +
    " ms，计时迟到上限 " +
    timing.max_lateness_ms.to_string() +
    " ms",
  )
  lines.push(
    "练习与随机：" +
    config.practice_trials.to_string() +
    " 题练习；会话种子 " +
    seed_text +
    "，练习种子 " +
    config.practice_seed.to_string() +
    "；随机抽取与重放状态写入每题计划来源",
  )
  match config.preset {
    QuickDemo =>
      lines.push(
        "提示：快速演示配置试次较短，可能无法得到阈值估计；只用于流程和教学演示，不用于可靠测量。",
      )
    FullFlow =>
      lines.push(
        "提示：完整流程参考 Science 模拟观察者的较长线性配置评估；仍不提供置信区间、临床结论或临床认可。",
      )
    _ => ()
  }
  lines.push(
    "提示：本应用与配置不提供医学诊断或疗效保证。",
  )
  lines
}

///|
fn config_issue_text(issues : Array[ConfigIssue]) -> String {
  issues.map(issue => issue.message).join("；")
}

///|
/// A small, purely factual first-trial preview using the same Science
/// two-interval draw at the configured seed. It is a numeric configuration
/// preview, not a stimulus rendering and never replaces calibration.
fn config_first_target_preview(
  config : ExperimentConfig,
  slot : SessionSlot,
) -> String {
  let default_a = match config.kind {
    Single | ClearFull => 1L
    _ => 2147483646L
  }
  let default_b = match config.kind {
    Single | ClearFull => 30000L
    _ => 1L
  }
  let seed = config.initial_seed(slot, default_a, default_b)
  let state = @two_interval.State::new(seed) catch {
    _ => return "首题无法使用当前种子抽题。"
  }
  let plan = state.plan()
  if plan.target_interval == @two_interval.First {
    "首题按种子 " +
    seed.to_string() +
    " 抽到时段 01（数字预览，非刺激呈现）。"
  } else {
    "首题按种子 " +
    seed.to_string() +
    " 抽到时段 02（数字预览，非刺激呈现）。"
  }
}

///|
/// Draft storage key for one mode and session slot.
fn config_draft_key(kind : ExperimentKind, slot : SessionSlot) -> String {
  "gabor-sight:config:draft:v1:" + kind.key() + ":" + slot.name()
}

///|
extern "js" fn remove_storage_item(key : String) -> Bool =
  #| key => { try { if (typeof localStorage !== 'undefined') localStorage.removeItem(key); return true } catch (_) { return false } }

///|
priv enum ConfigDraftLoad {
  NoDraft
  Accepted(ExperimentConfig)
  Rejected(String)
}

///|
fn load_config_draft(
  kind : ExperimentKind,
  slot : SessionSlot,
) -> ConfigDraftLoad {
  let raw = read_trial_checkpoint(config_draft_key(kind, slot))
  if raw.is_empty() || raw == "null" {
    return NoDraft
  }
  let parsed : ExperimentConfig = @json.from_json(@json.parse(raw)) catch {
    _ => return Rejected("配置草稿不是可读取的配置记录。")
  }
  let issues = validate_config(parsed)
  if !issues.is_empty() {
    return Rejected("配置草稿无效：" + config_issue_text(issues))
  }
  if parsed.kind != kind {
    return Rejected("配置草稿的协议模式与当前页面不一致。")
  }
  Accepted(parsed)
}

///|
fn save_config_draft(
  kind : ExperimentKind,
  slot : SessionSlot,
  config : ExperimentConfig,
) -> Bool {
  let issues = validate_config(config)
  if !issues.is_empty() {
    return false
  }
  if !config_needs_suffix(config, slot) {
    return remove_storage_item(config_draft_key(kind, slot))
  }
  let text = @json.to_json(config).stringify()
  write_trial_checkpoint(config_draft_key(kind, slot), text)
}

///|
fn clear_config_draft(kind : ExperimentKind, slot : SessionSlot) -> Bool {
  remove_storage_item(config_draft_key(kind, slot))
}

///|
/// Resolve the configuration a training page should use for a mode and slot.
/// An unreadable draft is reported explicitly rather than silently hidden; the
/// default standard configuration is used only after showing that notice.
fn resolve_config_for_training(
  kind : ExperimentKind,
  slot : SessionSlot,
) -> (ExperimentConfig, String?) {
  match load_config_draft(kind, slot) {
    NoDraft => (default_config_for(kind, slot), None)
    Accepted(config) => (config, None)
    Rejected(message) => (default_config_for(kind, slot), Some(message))
  }
}

///|
/// Re-check configuration against a real confirmed calibration before a trial
/// starts. This uses public Science geometry/API validation only; calibration
/// values are never used to silently rewrite configuration.
fn config_display_issues(
  config : ExperimentConfig,
  inputs : Inputs,
  display : Display,
) -> Array[ConfigIssue] {
  let issues : Array[ConfigIssue] = []
  let push = fn(field : String, message : String) {
    issues.push({ field, message, })
  }
  let cal = attempt_calibration(inputs, display)
  let geometry = Some(
    @geometry.Display::new(
      reference_mm=cal.card_mm,
      reference_px=cal.card_buffer_px,
      distance_mm=cal.distance_mm,
    ),
  ) catch {
    _ => None
  }
  guard geometry is Some(geometry) else {
    push(
      "display", "当前校准无法建立显示几何，不能开始实验。",
    )
    return issues
  }
  let width = cal.width_buffer_px
  let height = cal.height_buffer_px
  if width <= 0 || height <= 0 {
    push("display", "绘图缓冲尺寸无效，请重新校准。")
    return issues
  }
  let check_axis = fn(
    min_px : Double,
    max_px : Double,
    frequency : Double,
    label : String,
  ) {
    let error = try {
      ignore(geometry.check_sampling(min_px~, max_px~, frequency_cpd=frequency))
      None
    } catch {
      @geometry.Undersampled(pixels_per_cycle~) =>
        Some(
          label +
          "采样不足：当前只有 " +
          (@double.round(pixels_per_cycle * 100) / 100).to_string() +
          " 像素/周期，请提高分辨率或降低空间频率。",
        )
      _ => Some(label + "显示几何或采样检查失败。")
    }
    match error {
      Some(message) => push("display", message)
      None => ()
    }
  }
  let check_limit = fn(window : TrialWindow) {
    let pixels = window.width_px.to_int64() * window.height_px.to_int64()
    if pixels > @frame.pixel_limit().to_int64() {
      push(
        "display", "当前校准下刺激局部窗口超过单帧像素上限。",
      )
    }
  }
  match config.kind {
    Single | ClearFull =>
      if width < 512 || height < 512 {
        push(
          "display", "绘图缓冲宽高均需至少 512 像素，请放大视口后重新校准。",
        )
      } else {
        let direction = config.stimulus.direction_deg.mod(180).abs()
        if direction != 90 {
          check_axis(
            -256.0,
            256.0,
            config.stimulus.frequency_cpd,
            "水平方向",
          )
        }
        if direction != 0 {
          check_axis(
            -256.0,
            256.0,
            config.stimulus.frequency_cpd,
            "垂直方向",
          )
        }
      }
    TripletCenterContrast | TripletFlankerSpacing | TripletUnflankedControl => {
      let protocol = match config.kind {
        TripletCenterContrast => CenterContrastFull
        TripletFlankerSpacing => FlankerSpacingFull
        _ => UnflankedControlFull
      }
      let spacing_input = if config.kind == TripletFlankerSpacing {
        Some(config.staircase.start_level)
      } else {
        None
      }
      let condition = triplet_condition_with(protocol, spacing_input, config)
      let layout = Some(triplet_layout(cal, condition)) catch {
        _ => {
          push(
            "display", "当前校准和视口下三图布局会被画布边缘截断或无法采样。",
          )
          None
        }
      }
      match layout {
        Some(layout) => {
          check_limit(layout.output)
          let left = layout.output.left_px.to_double() - width.to_double() / 2
          let right = left + layout.output.width_px.to_double()
          let direction = condition.direction_deg.mod(180).abs()
          if direction != 90 {
            check_axis(left, right, condition.frequency_cpd, "水平方向")
          }
          if direction != 0 {
            let top = layout.output.top_px.to_double() - height.to_double() / 2
            let bottom = top + layout.output.height_px.to_double()
            check_axis(top, bottom, condition.frequency_cpd, "垂直方向")
          }
        }
        None => ()
      }
    }
    Moving => {
      let condition = try! moving_science_condition(
        moving_condition_with(Left, config.staircase.start_level, config),
      )
      let layout = Some(
        @moving_gabor.layout(
          display=geometry,
          canvas_width_px=width,
          canvas_height_px=height,
          condition~,
        ),
      ) catch {
        @moving_gabor.Clipped => {
          push(
            "display", "当前校准和视口下移图布局会被画布边缘截断。",
          )
          None
        }
        _ => {
          push("display", "当前校准下移图条件无法呈现。")
          None
        }
      }
      match layout {
        Some(layout) => {
          check_limit({
            left_px: layout.window.left_px,
            top_px: layout.window.top_px,
            width_px: layout.window.width_px,
            height_px: layout.window.height_px,
          })
          let left = layout.window.left_px.to_double() - width.to_double() / 2
          let right = left + layout.window.width_px.to_double()
          check_axis(left, right, condition.frequency_cpd, "水平方向")
          let top = layout.window.top_px.to_double() - height.to_double() / 2
          let bottom = top + layout.window.height_px.to_double()
          check_axis(top, bottom, condition.frequency_cpd, "垂直方向")
        }
        None => ()
      }
    }
    Crowding | CrowdingDirection => {
      let condition = try! crowding_science_condition(
        crowding_condition_with(Right, config.staircase.start_level, config),
      )
      let window = Some(
        @crowding.window(
          display=geometry,
          canvas_width_px=width,
          canvas_height_px=height,
          condition~,
        ),
      ) catch {
        @crowding.Clipped => {
          push(
            "display", "当前校准和视口下拥挤阵列会被画布边缘截断。",
          )
          None
        }
        _ => {
          push("display", "当前校准下拥挤阵列无法呈现。")
          None
        }
      }
      match window {
        Some(window) => {
          let pixels = window.width_px.to_int64() * window.height_px.to_int64()
          if pixels > @frame.pixel_limit().to_int64() {
            push(
              "display", "拥挤阵列窗口超过 Science 单帧像素上限。",
            )
          }
        }
        None => ()
      }
    }
  }
  issues
}

///|
fn config_display_notice(
  config : ExperimentConfig,
  inputs : Inputs,
  display : Display,
) -> String? {
  let issues = config_display_issues(config, inputs, display)
  if issues.is_empty() {
    None
  } else {
    Some(issues[0].message)
  }
}

///|
fn apply_plan_timing(plan : TrialPlan, config : ExperimentConfig) -> TrialPlan {
  {
    ..plan,
    stimulus_ms: config.timing.stimulus_ms,
    gap_ms: config.timing.gap_ms,
    response_ms: config.timing.response_ms,
    max_frame_ms: config.timing.max_frame_ms,
    max_lateness_ms: config.timing.max_lateness_ms,
  }
}

///|
fn config_field_help() -> Map[String, String] {
  // Field help strings used by the configuration page. Only applicable fields
  // are rendered, but keeping one table makes every unit explicit.
  {
    "preset": "选择预设会重写下面全部参数；任何手动修改会转为「自定义实验」。",
    "start_level": "起始难度，必须位于最小值与最大值之间；单位见当前模式。",
    "min_level": "范围下界（含）。步长不可静默裁剪非法输入。",
    "max_level": "范围上界（含）。对比度模式不得超过物理上限 1。",
    "step_domain": "几何步长使用无量纲乘数；线性步长与水平同单位。",
    "decrease": "连续答对三次后降低难度所用的步长或乘数。",
    "increase": "答错一次后提高难度所用的步长或乘数。",
    "target_reversals": "达到这么多次实际反转即停止；不能超过最大有效试次。",
    "max_valid_trials": "最多接受这么多次有效作答；无效尝试不计数。",
    "discard_initial_reversals": "估计阈值前丢弃最早的反转数。",
    "min_used_reversals": "估计阈值至少需要的可用反转数；与丢弃数之和不超过目标反转数。",
    "frequency_cpd": "空间频率，单位 cycles/degree（cpd），必须为有限正数。",
    "direction_deg": "Gabor 载波频率向量方向（度，逆时针）；预览和正式呈现使用同一值。",
    "phase_deg": "载波相位（度）。",
    "sigma_u_deg": "沿载波变化方向的 Gabor 包络标准差（度）。",
    "sigma_v_deg": "沿条纹方向的 Gabor 包络标准差（度）。",
    "support_radius_deg": "每个视标支撑窗口的角半宽（度），位于 (0, 90)。",
    "spacing_value": "固定侧翼间距；可用 σ 或 λ 表示，须能换算为有限正度数。",
    "spacing_unit": "σ = sigma 倍数；λ = 1/频率 的波长倍数。",
    "target_contrast": "固定目标/中心对比度（Michelson，0–1）。",
    "flank_contrast": "侧翼对比度（Michelson，0–1）。",
    "reference_contrast": "清晰图像参考对比度（0, 1]；高低对比度由参考与 Δ 共同决定。",
    "gap_deg": "移图两侧参考视标到中心的角间隔（度），位于 (0, 90)。",
    "letter_size_deg": "Tumbling E 视标边长（度），有限正数。",
    "gap_ratio": "阵列中心距与视标边长之比，必须大于 1。",
    "grid_n": "阵列每边格数，1–15 的正奇数。",
    "stimulus_ms": "软件计时设定的刺激呈现时长（ms，50–5000）。",
    "gap_ms": "两时段之间的灰色间隔（ms，1–5000）；单时段协议固定为 0。",
    "response_ms": "作答窗时长（ms，200–10000）；超时记为无效尝试。",
    "max_frame_ms": "请求绘制到回调的迟帧上限（ms，0–2000）。",
    "max_lateness_ms": "计时边界回调迟到上限（ms，0–2000）。",
    "practice_trials": "正式实验前的练习题数（0–5）；练习不写入正式记录。",
    "session_seed": "可选随机种子（1–2147483646）；留空则按会话槽位默认种子。",
    "practice_seed": "练习抽题种子（1–2147483646）。",
  }
}
