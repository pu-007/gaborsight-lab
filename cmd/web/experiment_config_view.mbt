///|
/// Editable text form for the configuration page. Every value is kept as the
/// exact string the user typed so invalid input is shown in place and never
/// silently clipped or replaced.
#derive(Eq)
priv struct ConfigForm {
  preset : ConfigPreset
  geometric : Bool
  spacing_unit : ConfigSpacingUnit
  practice_trials : String
  start_level : String
  min_level : String
  max_level : String
  decrease : String
  increase : String
  target_reversals : String
  max_valid_trials : String
  discard_initial_reversals : String
  min_used_reversals : String
  frequency_cpd : String
  direction_deg : String
  phase_deg : String
  sigma_u_deg : String
  sigma_v_deg : String
  support_radius_deg : String
  spacing_value : String
  target_contrast : String
  flank_contrast : String
  reference_contrast : String
  gap_deg : String
  letter_size_deg : String
  gap_ratio : String
  grid_n : String
  stimulus_ms : String
  gap_ms : String
  response_ms : String
  max_frame_ms : String
  max_lateness_ms : String
  session_seed : String
  practice_seed : String
}

///|
#derive(Eq)
priv struct ConfigPageState {
  form : ConfigForm
  locked : Bool
  locked_config : ExperimentConfig?
  locked_unreadable : Bool
  unlocked_new : Bool
  notice : String
  apply_error : String
}

///|
fn form_of_config(config : ExperimentConfig) -> ConfigForm {
  let staircase = config.staircase
  let (geometric, decrease, increase) = match staircase.step_domain {
    Geometric(decrease_ratio, increase_ratio) =>
      (true, decrease_ratio.to_string(), increase_ratio.to_string())
    Linear(decrease_step, increase_step) =>
      (false, decrease_step.to_string(), increase_step.to_string())
  }
  {
    preset: config.preset,
    geometric,
    spacing_unit: config.stimulus.spacing_unit,
    practice_trials: config.practice_trials.to_string(),
    start_level: staircase.start_level.to_string(),
    min_level: staircase.min_level.to_string(),
    max_level: staircase.max_level.to_string(),
    decrease,
    increase,
    target_reversals: staircase.target_reversals.to_string(),
    max_valid_trials: staircase.max_valid_trials.to_string(),
    discard_initial_reversals: staircase.discard_initial_reversals.to_string(),
    min_used_reversals: staircase.min_used_reversals.to_string(),
    frequency_cpd: config.stimulus.frequency_cpd.to_string(),
    direction_deg: config.stimulus.direction_deg.to_string(),
    phase_deg: config.stimulus.phase_deg.to_string(),
    sigma_u_deg: config.stimulus.sigma_u_deg.to_string(),
    sigma_v_deg: config.stimulus.sigma_v_deg.to_string(),
    support_radius_deg: config.stimulus.support_radius_deg.to_string(),
    spacing_value: config.stimulus.spacing_value.to_string(),
    target_contrast: config.stimulus.target_contrast.to_string(),
    flank_contrast: config.stimulus.flank_contrast.to_string(),
    reference_contrast: config.stimulus.reference_contrast.to_string(),
    gap_deg: config.stimulus.gap_deg.to_string(),
    letter_size_deg: config.stimulus.letter_size_deg.to_string(),
    gap_ratio: config.stimulus.gap_ratio.to_string(),
    grid_n: config.stimulus.grid_n.to_string(),
    stimulus_ms: config.timing.stimulus_ms.to_string(),
    gap_ms: config.timing.gap_ms.to_string(),
    response_ms: config.timing.response_ms.to_string(),
    max_frame_ms: config.timing.max_frame_ms.to_string(),
    max_lateness_ms: config.timing.max_lateness_ms.to_string(),
    session_seed: match config.session_seed {
      Some(seed) => seed.to_string()
      None => ""
    },
    practice_seed: config.practice_seed.to_string(),
  }
}

///|
fn ConfigForm::get(self : ConfigForm, field : String) -> String {
  match field {
    "practice_trials" => self.practice_trials
    "start_level" => self.start_level
    "min_level" => self.min_level
    "max_level" => self.max_level
    "decrease" => self.decrease
    "increase" => self.increase
    "target_reversals" => self.target_reversals
    "max_valid_trials" => self.max_valid_trials
    "discard_initial_reversals" => self.discard_initial_reversals
    "min_used_reversals" => self.min_used_reversals
    "frequency_cpd" => self.frequency_cpd
    "direction_deg" => self.direction_deg
    "phase_deg" => self.phase_deg
    "sigma_u_deg" => self.sigma_u_deg
    "sigma_v_deg" => self.sigma_v_deg
    "support_radius_deg" => self.support_radius_deg
    "spacing_value" => self.spacing_value
    "target_contrast" => self.target_contrast
    "flank_contrast" => self.flank_contrast
    "reference_contrast" => self.reference_contrast
    "gap_deg" => self.gap_deg
    "letter_size_deg" => self.letter_size_deg
    "gap_ratio" => self.gap_ratio
    "grid_n" => self.grid_n
    "stimulus_ms" => self.stimulus_ms
    "gap_ms" => self.gap_ms
    "response_ms" => self.response_ms
    "max_frame_ms" => self.max_frame_ms
    "max_lateness_ms" => self.max_lateness_ms
    "session_seed" => self.session_seed
    "practice_seed" => self.practice_seed
    _ => ""
  }
}

///|
fn ConfigForm::with_field(
  self : ConfigForm,
  field : String,
  value : String,
) -> ConfigForm {
  let base = { ..self, preset: Custom, }
  match field {
    "practice_trials" => { ..base, practice_trials: value, }
    "start_level" => { ..base, start_level: value, }
    "min_level" => { ..base, min_level: value, }
    "max_level" => { ..base, max_level: value, }
    "decrease" => { ..base, decrease: value, }
    "increase" => { ..base, increase: value, }
    "target_reversals" => { ..base, target_reversals: value, }
    "max_valid_trials" => { ..base, max_valid_trials: value, }
    "discard_initial_reversals" => { ..base, discard_initial_reversals: value, }
    "min_used_reversals" => { ..base, min_used_reversals: value, }
    "frequency_cpd" => { ..base, frequency_cpd: value, }
    "direction_deg" => { ..base, direction_deg: value, }
    "phase_deg" => { ..base, phase_deg: value, }
    "sigma_u_deg" => { ..base, sigma_u_deg: value, }
    "sigma_v_deg" => { ..base, sigma_v_deg: value, }
    "support_radius_deg" => { ..base, support_radius_deg: value, }
    "spacing_value" => { ..base, spacing_value: value, }
    "target_contrast" => { ..base, target_contrast: value, }
    "flank_contrast" => { ..base, flank_contrast: value, }
    "reference_contrast" => { ..base, reference_contrast: value, }
    "gap_deg" => { ..base, gap_deg: value, }
    "letter_size_deg" => { ..base, letter_size_deg: value, }
    "gap_ratio" => { ..base, gap_ratio: value, }
    "grid_n" => { ..base, grid_n: value, }
    "stimulus_ms" => { ..base, stimulus_ms: value, }
    "gap_ms" => { ..base, gap_ms: value, }
    "response_ms" => { ..base, response_ms: value, }
    "max_frame_ms" => { ..base, max_frame_ms: value, }
    "max_lateness_ms" => { ..base, max_lateness_ms: value, }
    "session_seed" => { ..base, session_seed: value, }
    "practice_seed" => { ..base, practice_seed: value, }
    _ => base
  }
}

///|
fn parse_form_double(
  issues : Array[ConfigIssue],
  field : String,
  text : String,
) -> Double {
  let trimmed = text.trim()
  if trimmed.is_empty() {
    issues.push({ field, message: "请输入数字。", })
    return 0.0
  }
  if trimmed.contains("_") {
    issues.push({
      field,
      message: "请输入普通十进制数字，不要使用下划线。",
    })
    return 0.0
  }
  @string.parse_double(trimmed) catch {
    _ => {
      issues.push({ field, message: "请输入合法数字。", })
      0.0
    }
  }
}

///|
fn parse_form_int(
  issues : Array[ConfigIssue],
  field : String,
  text : String,
) -> Int32 {
  let trimmed = text.trim()
  if trimmed.is_empty() {
    issues.push({ field, message: "请输入整数。", })
    return 0
  }
  @string.parse_int(trimmed) catch {
    _ => {
      issues.push({
        field,
        message: "请输入整数，不要带小数点或单位。",
      })
      0
    }
  }
}

///|
fn config_of_form(
  kind : ExperimentKind,
  form : ConfigForm,
) -> (ExperimentConfig?, Array[ConfigIssue]) {
  let issues : Array[ConfigIssue] = []
  let start_level = parse_form_double(issues, "start_level", form.start_level)
  let min_level = parse_form_double(issues, "min_level", form.min_level)
  let max_level = parse_form_double(issues, "max_level", form.max_level)
  let decrease = parse_form_double(issues, "decrease", form.decrease)
  let increase = parse_form_double(issues, "increase", form.increase)
  let target_reversals = parse_form_int(
    issues,
    "target_reversals",
    form.target_reversals,
  )
  let max_valid_trials = parse_form_int(
    issues,
    "max_valid_trials",
    form.max_valid_trials,
  )
  let discard = parse_form_int(
    issues,
    "discard_initial_reversals",
    form.discard_initial_reversals,
  )
  let min_used = parse_form_int(
    issues,
    "min_used_reversals",
    form.min_used_reversals,
  )
  let practice_trials = parse_form_int(
    issues,
    "practice_trials",
    form.practice_trials,
  )
  let frequency_cpd = parse_form_double(
    issues,
    "frequency_cpd",
    form.frequency_cpd,
  )
  let direction_deg = parse_form_double(
    issues,
    "direction_deg",
    form.direction_deg,
  )
  let phase_deg = parse_form_double(issues, "phase_deg", form.phase_deg)
  let sigma_u_deg = parse_form_double(issues, "sigma_u_deg", form.sigma_u_deg)
  let sigma_v_deg = parse_form_double(issues, "sigma_v_deg", form.sigma_v_deg)
  let support_radius_deg = parse_form_double(
    issues,
    "support_radius_deg",
    form.support_radius_deg,
  )
  let spacing_value = parse_form_double(
    issues,
    "spacing_value",
    form.spacing_value,
  )
  let target_contrast = parse_form_double(
    issues,
    "target_contrast",
    form.target_contrast,
  )
  let flank_contrast = parse_form_double(
    issues,
    "flank_contrast",
    form.flank_contrast,
  )
  let reference_contrast = parse_form_double(
    issues,
    "reference_contrast",
    form.reference_contrast,
  )
  let gap_deg = parse_form_double(issues, "gap_deg", form.gap_deg)
  let letter_size_deg = parse_form_double(
    issues,
    "letter_size_deg",
    form.letter_size_deg,
  )
  let gap_ratio = parse_form_double(issues, "gap_ratio", form.gap_ratio)
  let grid_n = parse_form_int(issues, "grid_n", form.grid_n)
  let stimulus_ms = parse_form_double(issues, "stimulus_ms", form.stimulus_ms)
  let gap_ms = parse_form_double(issues, "gap_ms", form.gap_ms)
  let response_ms = parse_form_double(issues, "response_ms", form.response_ms)
  let max_frame_ms = parse_form_double(
    issues,
    "max_frame_ms",
    form.max_frame_ms,
  )
  let max_lateness_ms = parse_form_double(
    issues,
    "max_lateness_ms",
    form.max_lateness_ms,
  )
  let practice_seed_int = parse_form_int(
    issues,
    "practice_seed",
    form.practice_seed,
  )
  let session_seed_int : Int32? = if form.session_seed.trim().is_empty() {
    None
  } else {
    Some(parse_form_int(issues, "session_seed", form.session_seed))
  }
  if !issues.is_empty() {
    return (None, issues)
  }
  let session_seed : Int64? = match session_seed_int {
    Some(value) => Some(value.to_int64())
    None => None
  }
  let staircase : StaircaseConfig = {
    start_level,
    min_level,
    max_level,
    step_domain: if form.geometric {
      Geometric(decrease, increase)
    } else {
      Linear(decrease, increase)
    },
    target_reversals,
    max_valid_trials,
    discard_initial_reversals: discard,
    min_used_reversals: min_used,
  }
  let stimulus : StimulusConfig = {
    frequency_cpd,
    direction_deg,
    phase_deg,
    sigma_u_deg,
    sigma_v_deg,
    support_radius_deg,
    spacing_value,
    spacing_unit: form.spacing_unit,
    target_contrast,
    flank_contrast,
    reference_contrast,
    gap_deg,
    letter_size_deg,
    gap_ratio,
    grid_n,
    background_linear: 0.5,
  }
  let timing : TimingConfig = {
    stimulus_ms,
    gap_ms,
    response_ms,
    max_frame_ms,
    max_lateness_ms,
  }
  let config : ExperimentConfig = {
    schema_version: experiment_config_schema_version,
    config_version: experiment_config_version,
    protocol_id: kind.protocol_id(),
    protocol_version: 1,
    kind,
    preset: form.preset,
    staircase,
    stimulus,
    timing,
    practice_trials,
    session_seed,
    practice_seed: practice_seed_int.to_int64(),
  }
  let semantic = validate_config(config)
  if !semantic.is_empty() {
    issues.append(semantic)
  }
  (Some(config), issues)
}

///|
fn ConfigIssue::message_map(issues : Array[ConfigIssue]) -> Map[String, String] {
  let map : Map[String, String] = Map([])
  for issue in issues {
    if !map.contains(issue.field) {
      map[issue.field] = issue.message
    }
  }
  map
}

///|
priv enum ConfigPageMsg {
  ChoosePreset(ConfigPreset)
  EditField(String, String)
  SetGeometric(Bool)
  SetSpacingUnit(ConfigSpacingUnit)
  RestoreDefaults
  SaveAndOpen
  StartNewConfig
}

///|
extern "js" fn navigate_config(url : String) =
  #| url => { location.assign(url) }

///|
extern "js" fn focus_config_control(id : String) =
  #| id => {
  #|   const target = document.getElementById(id);
  #|   if (!target) return;
  #|   const details = target.closest('details');
  #|   if (details && !details.open) details.open = true;
  #|   target.focus();
  #|   target.scrollIntoView({block: 'center', inline: 'nearest'});
  #| }

///|
fn config_page_initial_state(
  kind : ExperimentKind,
  slot : SessionSlot,
  build : ScienceBuild,
) -> ConfigPageState {
  let (config, notice) = resolve_config_for_training(kind, slot)
  let storage = storage_for_config(kind, slot, build, config)
  let raw = read_trial_checkpoint(storage.key())
  if raw.is_empty() || raw == "null" {
    {
      form: form_of_config(config),
      locked: false,
      locked_config: None,
      locked_unreadable: false,
      unlocked_new: false,
      notice: notice.unwrap_or(""),
      apply_error: "",
    }
  } else {
    match decode_trial(storage, raw) {
      Some(record) => {
        let snapshot = match record.trial.config_snapshot {
          Some(config) => config
          None => config
        }
        {
          form: form_of_config(snapshot),
          locked: true,
          locked_config: Some(snapshot),
          locked_unreadable: false,
          unlocked_new: false,
          notice: notice.unwrap_or(""),
          apply_error: "",
        }
      }
      None =>
        {
          form: form_of_config(default_config_for(kind, slot)),
          locked: true,
          locked_config: None,
          locked_unreadable: true,
          unlocked_new: false,
          notice: notice.unwrap_or(""),
          apply_error: "",
        }
    }
  }
}

///|
fn config_page_update(
  state : ConfigPageState,
  msg : ConfigPageMsg,
  kind : ExperimentKind,
  slot : SessionSlot,
  build : ScienceBuild,
) -> (ConfigPageState, @cmd.Cmd) {
  if state.locked &&
    !state.unlocked_new &&
    msg
    is (ChoosePreset(_)
    | EditField(_, _)
    | SetGeometric(_)
    | SetSpacingUnit(_)
    | RestoreDefaults
    | SaveAndOpen) {
    return (state, @cmd.none)
  }
  match msg {
    ChoosePreset(preset) =>
      if preset == Custom {
        (
          { ..state, form: { ..state.form, preset: Custom, }, apply_error: "", },
          @cmd.none,
        )
      } else {
        let config = preset_config(kind, slot, preset)
        ({ ..state, form: form_of_config(config), apply_error: "", }, @cmd.none)
      }
    EditField(field, value) =>
      (
        { ..state, form: state.form.with_field(field, value), apply_error: "", },
        @cmd.none,
      )
    SetGeometric(geometric) =>
      (
        {
          ..state,
          form: { ..state.form, geometric, preset: Custom, },
          apply_error: "",
        },
        @cmd.none,
      )
    SetSpacingUnit(unit) =>
      (
        {
          ..state,
          form: { ..state.form, spacing_unit: unit, preset: Custom, },
          apply_error: "",
        },
        @cmd.none,
      )
    RestoreDefaults => {
      let config = preset_config(kind, slot, StandardPractice)
      ignore(clear_config_draft(kind, slot))
      (
        {
          ..state,
          form: form_of_config(config),
          apply_error: "",
          notice: "已恢复默认的标准练习配置。",
        },
        @cmd.none,
      )
    }
    StartNewConfig => {
      let base = match state.locked_config {
        Some(config) => config
        None => default_config_for(kind, slot)
      }
      (
        {
          ..state,
          form: { ..form_of_config(base), preset: Custom, },
          locked: false,
          unlocked_new: true,
          notice: "旧历史保留。新配置使用独立存储标识，不会覆盖或改变已有会话记录。",
          apply_error: "",
        },
        @cmd.none,
      )
    }
    SaveAndOpen => {
      let (config_opt, issues) = config_of_form(kind, state.form)
      guard issues.is_empty() else {
        let target = config_first_issue_control(kind, issues)
        return (
          {
            ..state,
            apply_error: config_rejection_message(kind, state.form, issues),
          },
          @cmd.custom_cmd(kind=AfterRender, _ => focus_config_control(target)),
        )
      }
      guard config_opt is Some(config) else {
        return (
          { ..state, apply_error: "配置无法读取。", },
          @cmd.custom_cmd(kind=AfterRender, _ => {
            focus_config_control("config-apply-error")
          }),
        )
      }
      let storage = storage_for_config(kind, slot, build, config)
      let raw = read_trial_checkpoint(storage.key())
      if !raw.is_empty() && raw != "null" {
        return (
          {
            ..state,
            apply_error: "该会话槽已有同一配置的记录，不会覆盖已有历史。请修改参数或切换会话槽。",
          },
          @cmd.custom_cmd(kind=AfterRender, _ => {
            focus_config_control("config-apply-error")
          }),
        )
      }
      if !save_config_draft(kind, slot, config) {
        return (
          {
            ..state,
            apply_error: "无法保存配置草稿（本地存储不可用）。",
          },
          @cmd.custom_cmd(kind=AfterRender, _ => {
            focus_config_control("config-apply-error")
          }),
        )
      }
      (
        { ..state, apply_error: "", },
        @cmd.custom_cmd(_ => navigate_config(kind.href(slot))),
      )
    }
  }
}

///|
fn config_field_label(field : String) -> String {
  match field {
    "practice_trials" => "练习题数"
    "start_level" => "起始难度"
    "min_level" => "最小值"
    "max_level" => "最大值"
    "decrease" => "下降步长/乘数"
    "increase" => "上升步长/乘数"
    "target_reversals" => "反转停止条件（次）"
    "max_valid_trials" => "最大有效试次"
    "discard_initial_reversals" => "丢弃初始反转数"
    "min_used_reversals" => "最少使用反转数"
    "frequency_cpd" => "空间频率（cpd）"
    "direction_deg" => "目标方向（°）"
    "phase_deg" => "载波相位（°）"
    "sigma_u_deg" => "包络 σu（°）"
    "sigma_v_deg" => "包络 σv（°）"
    "support_radius_deg" => "支撑半径（°）"
    "spacing_value" => "固定侧翼间距"
    "target_contrast" => "固定目标对比度"
    "flank_contrast" => "侧翼对比度"
    "reference_contrast" => "参考对比度"
    "gap_deg" => "参考视标间隔（°）"
    "letter_size_deg" => "E 视标边长（°）"
    "gap_ratio" => "间隔比"
    "grid_n" => "阵列格数"
    "stimulus_ms" => "刺激呈现时长（ms）"
    "gap_ms" => "时段间隔（ms）"
    "response_ms" => "作答超时（ms）"
    "max_frame_ms" => "绘制迟帧上限（ms）"
    "max_lateness_ms" => "计时迟到上限（ms）"
    "session_seed" => "会话随机种子"
    "practice_seed" => "练习随机种子"
    _ => field
  }
}

///|
fn config_field_range(field : String) -> String {
  match field {
    "practice_trials" => "0–5 题"
    "target_reversals" => "≥ 1 且不超过最大有效试次"
    "max_valid_trials" => "≥ 1，整数"
    "discard_initial_reversals" => "≥ 0，整数"
    "min_used_reversals" =>
      "≥ 1，且丢弃数 + 最少使用数 ≤ 目标反转数"
    "frequency_cpd" => "有限正数 cpd"
    "direction_deg" => "有限度数"
    "phase_deg" => "有限度数"
    "sigma_u_deg" | "sigma_v_deg" => "有限正数（度）"
    "support_radius_deg" | "gap_deg" => "(0, 90) 度"
    "spacing_value" => "有限正数（σ 或 λ）"
    "target_contrast" | "flank_contrast" => "[0, 1]"
    "reference_contrast" => "(0, 1]，且最高对比度 ≤ 1"
    "letter_size_deg" => "有限正数（度）"
    "gap_ratio" => "> 1"
    "grid_n" => "1–15 的奇数"
    "stimulus_ms" => "50–5000 ms"
    "gap_ms" => "1–5000 ms（单时段固定 0）"
    "response_ms" => "200–10000 ms"
    "max_frame_ms" | "max_lateness_ms" => "0–2000 ms"
    "session_seed" => "1–2147483646，留空按槽位默认"
    "practice_seed" => "1–2147483646"
    "start_level" => "有限正数，位于 [最小值, 最大值]"
    "min_level" => "有限正数，且 < 最大值"
    "max_level" => "有限正数，且 > 最小值；对比度 ≤ 1"
    "decrease" =>
      "线性：有限正数且小于范围宽度；几何：0 < 乘数 < 1"
    "increase" =>
      "线性：有限正数且小于范围宽度；几何：乘数 > 1"
    _ => ""
  }
}

///|
fn config_form_double(form : ConfigForm, field : String) -> Double? {
  let text = form.get(field).trim()
  if text.is_empty() {
    return None
  }
  let parsed : Double? = Some(@string.parse_double(text)) catch { _ => None }
  match parsed {
    Some(value) => if value.is_finite() { Some(value) } else { None }
    None => None
  }
}

///|
fn config_field_range_for(
  kind : ExperimentKind,
  form : ConfigForm,
  field : String,
) -> String {
  let min_opt = config_form_double(form, "min_level")
  let max_opt = config_form_double(form, "max_level")
  let contrast_cap = kind.uses_contrast_levels()
  match field {
    "start_level" =>
      match (min_opt, max_opt) {
        (Some(lo), Some(hi)) =>
          if lo > 0.0 && hi > lo {
            let upper = if contrast_cap && hi > 1.0 { 1.0 } else { hi }
            if upper > lo {
              "有限正数，位于 [" +
              lo.to_string() +
              ", " +
              upper.to_string() +
              "]（含端点）"
            } else {
              config_field_range(field)
            }
          } else {
            config_field_range(field)
          }
        (Some(lo), None) =>
          if lo > 0.0 {
            "有限正数，≥ " +
            lo.to_string() +
            (if contrast_cap { " 且 ≤ 1" } else { "" })
          } else {
            config_field_range(field)
          }
        (None, Some(hi)) =>
          if hi > 0.0 {
            let upper = if contrast_cap && hi > 1.0 { 1.0 } else { hi }
            "有限正数，≤ " + upper.to_string()
          } else {
            config_field_range(field)
          }
        (None, None) => config_field_range(field)
      }
    "min_level" =>
      match max_opt {
        Some(hi) =>
          if hi > 0.0 {
            "有限正数，且 < 最大值 " +
            hi.to_string() +
            (if contrast_cap { "；对比度 ≤ 1" } else { "" })
          } else {
            config_field_range(field)
          }
        None => config_field_range(field)
      }
    "max_level" =>
      match min_opt {
        Some(lo) =>
          if lo > 0.0 {
            "有限正数，且 > 最小值 " +
            lo.to_string() +
            (if contrast_cap { "；对比度 ≤ 1" } else { "" })
          } else {
            config_field_range(field)
          }
        None => config_field_range(field)
      }
    "decrease" | "increase" =>
      if form.geometric {
        if field == "decrease" {
          "当前几何步长：0 < 乘数 < 1"
        } else {
          "当前几何步长：乘数 > 1"
        }
      } else {
        let width : Double? = match (min_opt, max_opt) {
          (Some(lo), Some(hi)) => if hi > lo { Some(hi - lo) } else { None }
          _ => None
        }
        let width_text = match width {
          Some(value) => "；当前取值范围宽度 " + value.to_string()
          None => ""
        }
        "当前线性步长：有限正数且 < 取值范围宽度" + width_text
      }
    _ => config_field_range(field)
  }
}

///|
fn config_field_order(kind : ExperimentKind) -> Array[String] {
  let fields = simple_config_fields(kind)
  for field in advanced_config_fields(kind) {
    fields.push(field)
  }
  fields
}

///|
fn config_first_issue(
  kind : ExperimentKind,
  issues : Array[ConfigIssue],
) -> ConfigIssue {
  for field in config_field_order(kind) {
    for issue in issues {
      if issue.field == field {
        return issue
      }
    }
  }
  if issues.is_empty() {
    { field: "", message: "", }
  } else {
    issues[0]
  }
}

///|
fn config_first_issue_control(
  kind : ExperimentKind,
  issues : Array[ConfigIssue],
) -> String {
  let issue = config_first_issue(kind, issues)
  for field in config_field_order(kind) {
    if field == issue.field {
      return "cfg-" + field
    }
  }
  "config-apply-error"
}

///|
fn config_rejection_message(
  kind : ExperimentKind,
  form : ConfigForm,
  issues : Array[ConfigIssue],
) -> String {
  if issues.is_empty() {
    return "配置被拒绝；不会自动裁剪输入。"
  }
  let issue = config_first_issue(kind, issues)
  let range = config_field_range_for(kind, form, issue.field)
  let current = form.get(issue.field).trim().to_owned()
  let shown = if current.is_empty() { "（空）" } else { current }
  let label = if issue.field.is_empty() {
    "配置"
  } else {
    config_field_label(issue.field)
  }
  let extra = if issues.length() > 1 {
    " 另有 " + (issues.length() - 1).to_string() + " 项错误。"
  } else {
    ""
  }
  "配置被拒绝：" +
  label +
  "：" +
  issue.message +
  " 当前允许范围：" +
  range +
  "；当前输入：" +
  shown +
  "。不会自动裁剪输入。" +
  extra
}

///|
fn config_field_unit(kind : ExperimentKind, field : String) -> String {
  match field {
    "start_level" | "min_level" | "max_level" => kind.level_unit_label()
    "spacing_value" => "σ/λ"
    "target_contrast" | "flank_contrast" | "reference_contrast" =>
      "Michelson 对比度"
    "decrease" | "increase" => "线性用当前水平单位；几何无量纲"
    _ => ""
  }
}

///|
fn simple_config_fields(kind : ExperimentKind) -> Array[String] {
  let fields = [
    "practice_trials", "start_level", "max_valid_trials", "target_reversals", "stimulus_ms",
    "response_ms",
  ]
  if kind.uses_frequency() {
    fields.push("frequency_cpd")
  }
  if kind.supports_letter_geometry() {
    fields.push("letter_size_deg")
  }
  if kind.supports_reference_contrast() {
    fields.push("reference_contrast")
  }
  if kind.supports_fixed_contrast() && kind == Moving {
    fields.push("target_contrast")
  }
  fields
}

///|
fn advanced_config_fields(kind : ExperimentKind) -> Array[String] {
  let fields = [
    "min_level", "max_level", "decrease", "increase", "discard_initial_reversals",
    "min_used_reversals",
  ]
  if kind.supports_phase() {
    fields.push("phase_deg")
  }
  if kind.supports_orientation() {
    fields.push("direction_deg")
  }
  if kind.supports_support_radius() {
    fields.push("sigma_u_deg")
    fields.push("sigma_v_deg")
    fields.push("support_radius_deg")
  } else if kind.uses_frequency() && !kind.supports_letter_geometry() {
    fields.push("sigma_u_deg")
    fields.push("sigma_v_deg")
  } else if kind.supports_letter_geometry() {
    fields.push("gap_ratio")
    fields.push("grid_n")
  }
  if kind.supports_spacing_setting() {
    fields.push("spacing_value")
  }
  if kind.supports_fixed_contrast() && kind != Moving {
    fields.push("target_contrast")
  }
  if kind.supports_flank_contrast() {
    fields.push("flank_contrast")
  }
  if kind.supports_moving_gap() {
    fields.push("gap_deg")
  }
  if kind.has_gap() {
    fields.push("gap_ms")
  }
  fields.push("max_frame_ms")
  fields.push("max_lateness_ms")
  fields.push("session_seed")
  fields.push("practice_seed")
  fields
}

///|
fn config_input_row(
  kind : ExperimentKind,
  form : ConfigForm,
  default_form : ConfigForm,
  errors : Map[String, String],
  field : String,
  emit : @cmd.Emit[ConfigPageMsg],
) -> @rabbita.Html {
  let value = form.get(field)
  let default_value = default_form.get(field)
  let error = errors.get(field)
  let help = config_field_help().get(field).unwrap_or("")
  let range = config_field_range_for(kind, form, field)
  let unit = config_field_unit(kind, field)
  let described = "cfg-help-" + field
  let default_text = if default_value.is_empty() {
    "（空）"
  } else {
    default_value
  }
  let meta : Array[@rabbita.Html] = []
  if !range.is_empty() {
    meta.push(
      @html.span(class="config-range", "允许范围：" + range + "。"),
    )
  }
  meta.push(
    @html.span(class="config-default", "默认值：" + default_text + "。"),
  )
  if !help.is_empty() {
    meta.push(@html.span(class="config-note", help))
  }
  @html.div(
    class=if error is Some(_) {
      "config-field has-error"
    } else {
      "config-field"
    },
    attrs=@html.Attrs::build().id("cfg-field-" + field),
    [
      @html.label(for_="cfg-" + field, [
        @html.strong(config_field_label(field)),
        @html.span(if unit.is_empty() { "" } else { unit }),
      ]),
      @html.input(
        id="cfg-" + field,
        auto_complete="off",
        inputmode="decimal",
        value~,
        attrs=@html.Attrs::build()
          .aria_describedby(described)
          .aria_invalid((error is Some(_)).to_string()),
        on_input=emit.map(value => EditField(field, value)),
      ),
      ..match error {
        Some(message) =>
          [
            @html.p(
              id="cfg-error-" + field,
              class="warning config-error",
              message +
              " 当前允许范围：" +
              range +
              "；当前输入：" +
              (if value.trim().is_empty() { "（空）" } else { value }) +
              "。",
            ),
          ]
        None => []
      },
      @html.div(id=described, class="config-help", meta),
    ],
  )
}

///|
fn config_summary_html(lines : Array[String]) -> Array[@rabbita.Html] {
  let rows : Array[@rabbita.Html] = []
  for line in lines {
    match line.split_once("：") {
      Some((label, value)) =>
        rows.push(
          @html.div(class="config-summary-row", [
            @html.span(class="config-summary-label", label.to_owned() + "："),
            @html.span(class="config-summary-value", value.to_owned()),
          ]),
        )
      None =>
        rows.push(@html.p(class="config-summary-row config-summary-note", line))
    }
  }
  [@html.div(class="config-summary-rows", rows)]
}

///|
fn experiment_config_page(
  kind : ExperimentKind,
  slot : SessionSlot,
) -> @rabbita.Val[@rabbita.Html] {
  let build = match installed_science() {
    Some(build) => build
    None => science_060_build
  }
  let initial = config_page_initial_state(kind, slot, build)
  let (state, emit) = @rabbita.create_state(initial, update=(state, msg, _) => {
    let (next, cmd) = config_page_update(state, msg, kind, slot, build)
    (next, cmd)
  })
  let default_form = form_of_config(default_config_for(kind, slot))
  state.view(state => {
    let (config_opt, issues) = config_of_form(kind, state.form)
    let errors = ConfigIssue::message_map(issues)
    let error_count = issues.length()
    let fields_ok = error_count == 0 && config_opt is Some(_)
    let issue_items : Array[@rabbita.Html] = []
    for index, issue in issues {
      let current = state.form.get(issue.field).trim().to_owned()
      issue_items.push(
        @html.li(
          attrs=@html.Attrs::build()
            .id("config-error-item-" + index.to_string())
            .data_set("field", issue.field),
          config_field_label(issue.field) +
          "：" +
          issue.message +
          "（当前允许范围：" +
          config_field_range_for(kind, state.form, issue.field) +
          "；当前输入：" +
          (if current.is_empty() { "（空）" } else { current }) +
          "）",
        ),
      )
    }
    let config_for_summary = match config_opt {
      Some(config) if fields_ok => Some(config)
      _ => None
    }
    @html.main_(
      id="config-page",
      [
        @html.header([
          @html.strong("GaborSight Lab"),
          @html.div(class="tools", [
            @html.a(href=kind.href(slot), escape=true, "返回会话页面"),
            @html.a(
              href=kind.config_href(SessionA),
              escape=true,
              "会话 a 配置",
            ),
            @html.a(
              href=kind.config_href(SessionB),
              escape=true,
              "会话 b 配置",
            ),
          ]),
        ]),
        @html.h1("实验配置 · " + kind.label()),
        @html.p(
          class="config-lead",
          "当前模式：" +
          kind.label() +
          "。协议 " +
          kind.protocol_id() +
          " · v1；阈值单位 " +
          kind.threshold_unit_label() +
          "。当前会话槽：" +
          slot.name() +
          "。配置只影响新实验，已有会话会保存独立快照。",
        ),
        ..if !state.notice.is_empty() {
          [@html.p(id="config-notice", class="notice", state.notice)]
        } else {
          []
        },
        ..if state.locked {
          [
            @html.div(
              id="config-locked",
              class="config-panel config-locked-panel",
              [
                @html.h2("实验已开始，配置已锁定"),
                @html.p(
                  "当前会话的配置快照随记录保存，不能在本页更改其含义；修改草稿不会改变已有历史。",
                ),
                ..match state.locked_config {
                  Some(config) =>
                    [
                      @html.div(
                        id="config-summary",
                        class="config-summary",
                        [
                          @html.h2("已锁定的配置摘要"),
                          ..config_summary_html(config_summary_lines(config)),
                          @html.p(
                            config_first_target_preview(config, slot),
                            class="config-preview",
                          ),
                        ],
                      ),
                    ]
                  None =>
                    [
                      @html.p(
                        id="config-unreadable",
                        class="warning config-alert",
                        "本地已有无法校验的会话记录，配置已锁定；原始记录保持原状。",
                      ),
                    ]
                },
                @html.div(class="tools", [
                  @html.button(
                    id="config-new",
                    class="primary",
                    on_click=emit(StartNewConfig),
                    "新建配置（保留旧历史）",
                  ),
                ]),
              ],
            ),
          ]
        } else {
          [
            ..if state.unlocked_new {
              [
                @html.p(
                  id="config-new-notice",
                  class="notice",
                  "旧历史保留。新配置将使用独立存储标识，保存后从当前槽位进入新会话。",
                ),
              ]
            } else {
              []
            },
            @html.section(id="config-presets", class="config-presets", [
              @html.h2("配置预设"),
              @html.p(
                "选择预设会重写下面的全部参数；任何手动修改会转为「自定义实验」。预设名称不代表临床认可。",
              ),
              @html.div(
                class="config-preset-buttons",
                [
                  ..[QuickDemo, StandardPractice, FullFlow, Custom].map(preset => {
                    @html.button(
                      id="cfg-preset-" + preset.key(),
                      class=if state.form.preset == preset {
                        "preset-option selected"
                      } else {
                        "preset-option"
                      },
                      attrs=@html.Attrs::build().aria_pressed(
                        (state.form.preset == preset).to_string(),
                      ),
                      on_click=emit(ChoosePreset(preset)),
                      [
                        @html.strong(preset.label()),
                        @html.span(class="preset-hint", preset.short_hint()),
                      ],
                    )
                  }),
                ],
              ),
              @html.p(
                class="config-preset-description",
                state.form.preset.label() +
                "：" +
                state.form.preset.description(),
              ),
            ]),
            @html.section(id="config-simple", class="config-form-section", [
              @html.h2("简单配置"),
              @html.p(
                class="config-section-note",
                "常用参数集中在此；修改任意字段会切换为「自定义实验」，错误会直接标在对应字段下方。",
              ),
              @html.div(
                class="config-field-grid",
                simple_config_fields(kind).map(field => {
                  config_input_row(
                    kind,
                    state.form,
                    default_form,
                    errors,
                    field,
                    emit,
                  )
                }),
              ),
            ]),
            @html.div(id="config-advanced", class="config-advanced", [
              @html.details([
                @html.summary(
                  "高级参数（步长、范围、包络、对比度、时序与种子）",
                ),
                @html.div(
                  class="config-advanced-body",
                  [
                    @html.div(class="config-field", [
                      @html.label(for_="cfg-domain-geometric", [
                        @html.strong("步长域"),
                        @html.span("几何或线性"),
                      ]),
                      @html.div(class="config-segment", [
                        @html.button(
                          id="cfg-domain-geometric",
                          class=if state.form.geometric {
                            "selected"
                          } else {
                            ""
                          },
                          attrs=@html.Attrs::build().aria_pressed(
                            state.form.geometric.to_string(),
                          ),
                          on_click=emit(SetGeometric(true)),
                          "几何步长（乘数）",
                        ),
                        @html.button(
                          id="cfg-domain-linear",
                          class=if !state.form.geometric {
                            "selected"
                          } else {
                            ""
                          },
                          attrs=@html.Attrs::build().aria_pressed(
                            (!state.form.geometric).to_string(),
                          ),
                          on_click=emit(SetGeometric(false)),
                          "线性步长",
                        ),
                      ]),
                      @html.p(
                        class="config-help",
                        "几何步长用无量纲乘数；线性步长使用当前水平单位。" +
                        config_field_help().get("step_domain").unwrap_or(""),
                      ),
                    ]),
                    ..if kind.supports_spacing_setting() {
                      [
                        @html.div(class="config-field", [
                          @html.label(for_="cfg-spacing-sigma", [
                            @html.strong("侧翼间距单位"),
                            @html.span("σ 或 λ"),
                          ]),
                          @html.div(class="config-segment", [
                            @html.button(
                              id="cfg-spacing-sigma",
                              class=if state.form.spacing_unit == Sigma {
                                "selected"
                              } else {
                                ""
                              },
                              attrs=@html.Attrs::build().aria_pressed(
                                (state.form.spacing_unit == Sigma).to_string(),
                              ),
                              on_click=emit(SetSpacingUnit(Sigma)),
                              "σ（包络倍数）",
                            ),
                            @html.button(
                              id="cfg-spacing-lambda",
                              class=if state.form.spacing_unit == Lambda {
                                "selected"
                              } else {
                                ""
                              },
                              attrs=@html.Attrs::build().aria_pressed(
                                (state.form.spacing_unit == Lambda).to_string(),
                              ),
                              on_click=emit(SetSpacingUnit(Lambda)),
                              "λ（1/频率）",
                            ),
                          ]),
                        ]),
                      ]
                    } else {
                      []
                    },
                    @html.div(
                      class="config-field-grid",
                      advanced_config_fields(kind).map(field => {
                        config_input_row(
                          kind,
                          state.form,
                          default_form,
                          errors,
                          field,
                          emit,
                        )
                      }),
                    ),
                  ],
                ),
              ]),
            ]),
            ..if error_count > 0 {
              [
                @html.div(
                  id="config-error-summary",
                  class="warning config-alert",
                  attrs=@html.Attrs::build().role("alert"),
                  [
                    @html.p(
                      "当前配置有 " +
                      error_count.to_string() +
                      " 项非法或缺失，已标在对应字段旁；不会自动裁剪。请先修正：",
                    ),
                    @html.ul(issue_items),
                  ],
                ),
              ]
            } else {
              []
            },
            ..match config_for_summary {
              Some(config) =>
                [
                  @html.div(
                    id="config-summary",
                    class="config-summary",
                    [
                      @html.h2("开始前配置摘要"),
                      ..config_summary_html(config_summary_lines(config)),
                      @html.p(
                        config_first_target_preview(config, slot),
                        class="config-preview",
                      ),
                    ],
                  ),
                ]
              None =>
                [
                  @html.div(id="config-summary", class="config-summary", [
                    @html.h2("开始前配置摘要"),
                    @html.p(
                      "配置合法后会在这里生成与真实参数一致的摘要。",
                    ),
                  ]),
                ]
            },
            ..if !state.apply_error.is_empty() {
              [
                @html.p(
                  id="config-apply-error",
                  class="warning config-alert",
                  attrs=@html.Attrs::build()
                    .role("alert")
                    .attribute("tabindex", "-1"),
                  state.apply_error,
                ),
              ]
            } else {
              []
            },
            @html.div(class="tools config-actions", [
              @html.button(
                id="config-restore",
                class="tertiary",
                on_click=emit(RestoreDefaults),
                "恢复默认配置",
              ),
              @html.button(
                id="config-apply",
                class="primary",
                attrs=@html.Attrs::build().aria_disabled(
                  (!fields_ok).to_string(),
                ),
                on_click=emit(SaveAndOpen),
                if state.unlocked_new {
                  "保存新配置并进入训练"
                } else {
                  "保存配置并进入训练"
                },
              ),
            ]),
          ]
        },
        @html.footer(
          "配置保存的是参数选择，不提供医学诊断或疗效保证。显示采样与视口范围在完成全屏校准后再次检查。",
        ),
      ],
    )
  })
}

///|
fn ConfigPreset::key(self : ConfigPreset) -> String {
  match self {
    QuickDemo => "quick"
    StandardPractice => "standard"
    FullFlow => "full"
    Custom => "custom"
  }
}

///|
fn ConfigPreset::short_hint(self : ConfigPreset) -> String {
  match self {
    QuickDemo => "最多 4 次有效 · 熟悉流程"
    StandardPractice => "12 次有效 · 2 次反转"
    FullFlow => "30 次有效 · 4 次反转"
    Custom => "手动设置全部参数"
  }
}
