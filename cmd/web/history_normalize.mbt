///|
/// Formatting and normalization helpers for the read-only history projections.
fn history_fmt(value : Double) -> String {
  if !value.is_finite() {
    return value.to_string()
  }
  let abs = value.abs()
  if abs != 0.0 && (abs < 0.000001 || abs >= 1000000.0) {
    return value.to_string()
  }
  let rounded = @double.round(value * 1000000.0) / 1000000.0
  rounded.to_string()
}

///|
fn history_pad2(value : Int32) -> String {
  if value < 10 {
    "0" + value.to_string()
  } else {
    value.to_string()
  }
}

///|
fn history_pad4(value : Int32) -> String {
  if value < 10 {
    "000" + value.to_string()
  } else if value < 100 {
    "00" + value.to_string()
  } else if value < 1000 {
    "0" + value.to_string()
  } else {
    value.to_string()
  }
}

///|
fn history_civil_from_days(days : Int64) -> (Int32, Int32, Int32) {
  let z = days + 719468L
  let era = if z >= 0L { z / 146097L } else { (z - 146096L) / 146097L }
  let doe = z - era * 146097L
  let yoe = (doe - doe / 1460L + doe / 36524L - doe / 146096L) / 365L
  let y = yoe + era * 400L
  let doy = doe - (365L * yoe + yoe / 4L - yoe / 100L)
  let mp = (5L * doy + 2L) / 153L
  let d = doy - (153L * mp + 2L) / 5L + 1L
  let m = mp + (if mp < 10L { 3L } else { -9L })
  let year = y + (if m <= 2L { 1L } else { 0L })
  (year.to_int(), m.to_int(), d.to_int())
}

///|
fn history_date_text(ms : Double) -> String {
  if !ms.is_finite() {
    return ""
  }
  let total_seconds = @double.floor(ms / 1000.0).to_int64()
  let days = total_seconds / 86400L
  let (year, month, day) = history_civil_from_days(days)
  history_pad4(year) + "-" + history_pad2(month) + "-" + history_pad2(day)
}

///|
fn history_datetime_text(ms : Double) -> String {
  if !ms.is_finite() {
    return "未记录"
  }
  let total_seconds = @double.floor(ms / 1000.0).to_int64()
  let days = total_seconds / 86400L
  let seconds = total_seconds % 86400L
  let (year, month, day) = history_civil_from_days(days)
  let hour = (seconds / 3600L).to_int()
  let minute = (seconds % 3600L / 60L).to_int()
  history_pad4(year) +
  "-" +
  history_pad2(month) +
  "-" +
  history_pad2(day) +
  " " +
  history_pad2(hour) +
  ":" +
  history_pad2(minute) +
  " UTC"
}

///|
fn history_unit_label(unit : String) -> String {
  match unit {
    "michelson_ratio" => "Michelson 对比度"
    "contrast_sensitivity" => "对比敏感度 1/C"
    "relative_increment" => "相对增量 Δ"
    "lambda" => "λ（侧翼中心距）"
    "deg" => "视角度数 °"
    _ => unit
  }
}

///|
fn history_unit_short(unit : String) -> String {
  match unit {
    "michelson_ratio" => "Michelson"
    "contrast_sensitivity" => "1/C"
    "relative_increment" => "Δ"
    "lambda" => "λ"
    "deg" => "°"
    _ => unit
  }
}

///|
fn history_state_level(state : StaircaseState) -> Double {
  match state.spacing_lambda {
    Some(value) => value
    None => state.contrast
  }
}

///|
fn history_attempt_before_level(attempt : TrialAttempt) -> Double {
  match attempt.staircase_before {
    Some(state) => history_state_level(state)
    None => attempt.contrast
  }
}

///|
fn history_attempt_after_level(attempt : TrialAttempt) -> Double? {
  match attempt.outcome {
    Valid(_) | ValidOpening(_) =>
      match attempt.staircase_after {
        Some(state) => Some(history_state_level(state))
        None => None
      }
    _ => None
  }
}

///|
fn history_attempt_class(attempt : TrialAttempt) -> TrialClass {
  match attempt.outcome {
    Valid(selected) =>
      if selected == attempt.target {
        ClassCorrect
      } else {
        ClassIncorrect
      }
    ValidOpening(opening) =>
      match attempt.plan_snapshot {
        Some({ crowding: Some(condition), .. }) =>
          if opening == condition.opening {
            ClassCorrect
          } else {
            ClassIncorrect
          }
        _ => ClassUnknown
      }
    Invalid(_) => ClassInvalid
    InProgress => ClassOpen
  }
}

///|
fn history_attempt_reason(attempt : TrialAttempt) -> String {
  match attempt.outcome {
    Invalid(FocusLost) => "FocusLost"
    Invalid(FullscreenExit) => "FullscreenExit"
    Invalid(CalibrationChanged) => "CalibrationChanged"
    Invalid(LateFrame) => "LateFrame"
    Invalid(LateBoundary) => "LateBoundary"
    Invalid(RendererUnavailable) => "RendererUnavailable"
    Invalid(ResponseTimeout) => "ResponseTimeout"
    Invalid(PageRestart) => "PageRestart"
    _ => ""
  }
}

///|
fn history_reason_text(reason : String) -> String {
  match reason {
    "FocusLost" => "窗口失焦"
    "FullscreenExit" => "退出全屏"
    "CalibrationChanged" => "校准变化"
    "LateFrame" => "绘制迟帧"
    "LateBoundary" => "计时迟到"
    "RendererUnavailable" => "刺激绘制失败"
    "ResponseTimeout" => "应答超时"
    "PageRestart" => "页面关闭或刷新"
    _ => reason
  }
}

///|
fn history_attempt_answer_text(attempt : TrialAttempt) -> String {
  match attempt.outcome {
    Valid(selected) =>
      match attempt.plan_snapshot {
        Some({ moving: Some(_), .. }) =>
          if selected == First {
            "左键（时段 1）"
          } else {
            "右键（时段 2）"
          }
        Some({ clear_stimulus: Some(_), .. }) =>
          if selected == First {
            "时段 1（高对比度）"
          } else {
            "时段 2（高对比度）"
          }
        _ =>
          "时段 " +
          (if selected == First { "1" } else { "2" }) +
          (if selected == attempt.target {
            "（正确）"
          } else {
            "（错误）"
          })
      }
    ValidOpening(opening) =>
      "开口 " +
      crowding_opening_name(opening) +
      (if history_attempt_class(attempt) == ClassCorrect {
        "（正确）"
      } else if history_attempt_class(attempt) == ClassIncorrect {
        "（错误）"
      } else {
        ""
      })
    Invalid(_) =>
      "无有效作答 · " +
      history_reason_text(history_attempt_reason(attempt))
    InProgress => "未结算"
  }
}

///|
fn history_attempt_step_text(attempt : TrialAttempt) -> String {
  match attempt.outcome {
    Invalid(_) => "无效，不推进阶梯"
    InProgress => "未结算，不推进阶梯"
    Valid(_) | ValidOpening(_) =>
      match attempt.session_step {
        Some(step) => {
          let moved = bool_text_opt(attempt.session_moved)
          let reversal = bool_text_opt(attempt.session_reversal)
          let delta = match history_attempt_after_level(attempt) {
            Some(value) => {
              let change = value - history_attempt_before_level(attempt)
              if change == 0.0 {
                "水平保持"
              } else if change > 0.0 {
                "提高 +" + history_fmt(change)
              } else {
                "降低 " + history_fmt(change)
              }
            }
            None => ""
          }
          "阶梯 " +
          step +
          " · " +
          delta +
          (if moved.is_empty() { "" } else { " · moved=" + moved }) +
          (if reversal.is_empty() { "" } else { " · reversal=" + reversal })
        }
        None =>
          match history_attempt_after_level(attempt) {
            Some(value) => {
              let change = value - history_attempt_before_level(attempt)
              if change == 0.0 {
                "水平保持"
              } else if change > 0.0 {
                "提高 +" + history_fmt(change)
              } else {
                "降低 " + history_fmt(change)
              }
            }
            None => "未记录"
          }
      }
  }
}

///|
fn history_reversal_flags(trial : Trial) -> Array[Bool] {
  let mut recorded = false
  for attempt in trial.attempts {
    if attempt.session_reversal is Some(_) {
      recorded = true
    }
  }
  let flags : Array[Bool] = []
  if recorded {
    for attempt in trial.attempts {
      flags.push(attempt.session_reversal == Some(true))
    }
    return flags
  }
  let mut last_direction = 0
  for attempt in trial.attempts {
    match history_attempt_after_level(attempt) {
      Some(after) => {
        let before = history_attempt_before_level(attempt)
        let change = after - before
        if change.abs() > 1.0e-12 {
          let direction = if change > 0.0 { 1 } else { -1 }
          if last_direction != 0 && direction != last_direction {
            flags.push(true)
          } else {
            flags.push(false)
          }
          last_direction = direction
        } else {
          flags.push(false)
        }
      }
      None => flags.push(false)
    }
  }
  flags
}

///|
fn history_counts(trial : Trial) -> (Int32, Int32, Int32, Int32, Int32) {
  let mut valid = 0
  let mut invalid = 0
  let mut open = 0
  let mut correct = 0
  let mut incorrect = 0
  for attempt in trial.attempts {
    match attempt.outcome {
      Valid(_) | ValidOpening(_) => {
        valid += 1
        match history_attempt_class(attempt) {
          ClassCorrect => correct += 1
          ClassIncorrect => incorrect += 1
          _ => ()
        }
      }
      Invalid(_) => invalid += 1
      InProgress => open += 1
    }
  }
  (valid, invalid, open, correct, incorrect)
}

///|
fn history_threshold_unit_for(trial : Trial, mode_id : String) -> String {
  if mode_id == "clear" || mode_id == "clear_full" {
    return "relative_increment"
  }
  if mode_id == "moving" {
    return "deg"
  }
  if mode_id == "triplet" {
    match trial.plan.triplet {
      Some(condition) => return condition.protocol.unit()
      None => ()
    }
  }
  "michelson_ratio"
}

///|
fn history_threshold_reason_text(
  trial : Trial,
  estimate : @staircase.Estimate?,
) -> (String, String, Double?, Double?, Int32, Int32?, Int32?) {
  match estimate {
    Some(estimate) => {
      let reason = estimate_reason_text(estimate.reason)
      let text = match estimate.reason {
        Estimated =>
          "阈值已估计（使用 " +
          estimate.used_reversal_count.to_string() +
          " 次反转）"
        NoValidResponses => "没有有效作答"
        NotStopped => "会话尚未由阶梯规则停止"
        InsufficientReversals => "可用反转次数不足"
        BoundDominated => "边界命中占据主导"
        UnrepresentableThreshold => "还原阈值不可表示"
      }
      (
        reason,
        text,
        estimate.threshold,
        estimate.log10_sd,
        estimate.reversal_count,
        Some(estimate.used_reversal_count),
        Some(estimate.bound_hit_count),
      )
    }
    None => {
      let reason = trial.threshold_reason()
      let text = match reason {
        "no_valid_attempts" | "no_valid_responses" => "没有有效作答"
        "insufficient_evidence" =>
          "演示协议或样本不足，未启用阈值估计"
        "estimator_unavailable" | "not_stopped" =>
          "该记录没有可用的阶梯会话估计"
        _ => reason
      }
      (reason, text, None, None, 0, None, None)
    }
  }
}

///|
fn history_condition_summary(
  trial : Trial,
  mode_id : String,
  protocol_id : String,
) -> String {
  let frequency = trial.frequency_cpd
  let freq_text = match frequency {
    Some(value) => history_fmt(value) + " cpd · "
    None => ""
  }
  if mode_id == "triplet" {
    match trial.plan.triplet {
      Some(condition) => {
        let spacing = match condition.spacing {
          Some(distance) =>
            "侧翼中心距 " +
            history_fmt(distance.value) +
            " " +
            distance.unit +
            "（中心到单翼 " +
            history_fmt(distance.center_to_flanker_deg) +
            "°）"
          None => "无侧翼对照"
        }
        let flank = match condition.flank_contrast {
          Some(value) => "侧翼对比度 " + history_fmt(value)
          None => "无侧翼"
        }
        return freq_text +
          "σ " +
          history_fmt(condition.sigma_u_deg) +
          "° · 支撑 " +
          history_fmt(condition.support_radius_deg) +
          "° · " +
          flank +
          " · " +
          spacing
      }
      None => return freq_text + protocol_id
    }
  }
  if mode_id == "clear" || mode_id == "clear_full" {
    match trial.plan.clear_stimulus {
      Some(stimulus) =>
        return "固定参考 " +
          history_fmt(stimulus.reference_contrast) +
          " · " +
          clear_increment_definition +
          " · " +
          freq_text
      None => return freq_text + "相对增量 Δ"
    }
  }
  if mode_id == "moving" {
    match trial.plan.moving {
      Some(condition) =>
        return freq_text +
          "σ " +
          history_fmt(condition.sigma_u_deg) +
          "° · 对比度 " +
          history_fmt(condition.contrast) +
          " · 间隔 " +
          history_fmt(condition.gap_deg) +
          "° · 偏移轴 " +
          condition.axis +
          " / 排列 " +
          condition.flank_arrangement +
          " · 载波方向 " +
          history_fmt(condition.carrier_direction_deg) +
          "°"
      None => return freq_text + "移图方向 1AFC"
    }
  }
  if mode_id == "crowding" || mode_id == "crowding_direction" {
    match trial.plan.crowding {
      Some(condition) =>
        return "5×5 E 阵列 · 视标 " +
          history_fmt(condition.letter_size_deg) +
          "° · 间隙比 " +
          history_fmt(condition.gap_ratio) +
          " · 中心距 " +
          history_fmt(condition.center_spacing_deg) +
          "° · 边缘间隔 " +
          history_fmt(condition.edge_gap_deg) +
          "° · " +
          crowding_contrast_definition
      None => return "5×5 E 阵列 · " + crowding_contrast_definition
    }
  }
  match trial.config_snapshot {
    Some(cfg) =>
      freq_text +
      "Michelson 对比度 · σ " +
      history_fmt(cfg.stimulus.sigma_u_deg) +
      "°/" +
      history_fmt(cfg.stimulus.sigma_v_deg) +
      "° · 方向 " +
      history_fmt(cfg.stimulus.direction_deg) +
      "° · 相位 " +
      history_fmt(cfg.stimulus.phase_deg) +
      "° · 背景 " +
      history_fmt(cfg.stimulus.background_linear) +
      " · 预设 " +
      cfg.preset.label()
    None =>
      freq_text +
      "Michelson 对比度 · σ 0.25°/0.5° · 方向 0° · 相位 0°"
  }
}

///|
fn history_condition_signature(
  trial : Trial,
  mode_id : String,
  protocol_id : String,
) -> String {
  let frequency = match trial.frequency_cpd {
    Some(value) => history_fmt(value)
    None => "none"
  }
  if mode_id == "triplet" {
    match trial.plan.triplet {
      Some(condition) => {
        let spacing = match condition.spacing {
          Some(distance) =>
            history_fmt(distance.value) +
            ":" +
            distance.unit +
            ":" +
            history_fmt(distance.center_to_flanker_deg)
          None => "unflanked"
        }
        let flank = match condition.flank_contrast {
          Some(value) => history_fmt(value)
          None => "none"
        }
        return [
          protocol_id,
          frequency,
          history_fmt(condition.sigma_u_deg),
          history_fmt(condition.sigma_v_deg),
          history_fmt(condition.support_radius_deg),
          flank,
          spacing,
        ].join(";")
      }
      None => ()
    }
  }
  if mode_id == "clear" || mode_id == "clear_full" {
    let reference = match trial.plan.clear_stimulus {
      Some(stimulus) => history_fmt(stimulus.reference_contrast)
      None => "none"
    }
    return [protocol_id, frequency, reference, clear_increment_definition].join(
      ";",
    )
  }
  if mode_id == "moving" {
    match trial.plan.moving {
      Some(condition) =>
        return [
          protocol_id,
          frequency,
          history_fmt(condition.sigma_u_deg),
          history_fmt(condition.contrast),
          history_fmt(condition.gap_deg),
          condition.axis,
          condition.flank_arrangement,
          history_fmt(condition.carrier_direction_deg),
          history_fmt(condition.support_radius_deg),
        ].join(";")
      None => ()
    }
  }
  if mode_id == "crowding" || mode_id == "crowding_direction" {
    match trial.plan.crowding {
      Some(condition) =>
        return [
          protocol_id,
          history_fmt(condition.letter_size_deg),
          history_fmt(condition.gap_ratio),
          history_fmt(condition.center_spacing_deg),
          history_fmt(condition.edge_gap_deg),
          condition.grid_n.to_string(),
          crowding_contrast_definition,
        ].join(";")
      None => ()
    }
  }
  match trial.config_snapshot {
    Some(cfg) => {
      let stimulus = cfg.stimulus
      [
        protocol_id,
        frequency,
        "michelson_ratio",
        "sigma:" +
        history_fmt(stimulus.sigma_u_deg) +
        "," +
        history_fmt(stimulus.sigma_v_deg),
        "dir:" + history_fmt(stimulus.direction_deg),
        "phase:" + history_fmt(stimulus.phase_deg),
        "bg:" + history_fmt(stimulus.background_linear),
        "target:" + history_fmt(stimulus.target_contrast),
        "support:" + history_fmt(stimulus.support_radius_deg),
      ].join(";")
    }
    None =>
      [
        protocol_id, frequency, "michelson_ratio", "sigma:0.25,0.5", "dir:0", "phase:0",
      ].join(";")
  }
}

///|
fn history_calibration_info(trial : Trial) -> (String, String) {
  let keys : Array[String] = []
  let labels : Array[String] = []
  for attempt in trial.attempts {
    match attempt.calibration {
      Some(cal) => {
        let key = [
          history_fmt(cal.card_mm),
          history_fmt(cal.card_buffer_px),
          history_fmt(cal.distance_mm),
          history_fmt(cal.width_css_px),
          history_fmt(cal.height_css_px),
          cal.width_buffer_px.to_string(),
          cal.height_buffer_px.to_string(),
        ].join("/")
        if !keys.contains(key) {
          keys.push(key)
          labels.push(
            "卡宽 " +
            history_fmt(cal.card_buffer_px) +
            " 缓冲像素 · 视距 " +
            history_fmt(cal.distance_mm) +
            " mm · 页面 " +
            history_fmt(cal.width_css_px) +
            "×" +
            history_fmt(cal.height_css_px) +
            " CSS / " +
            cal.width_buffer_px.to_string() +
            "×" +
            cal.height_buffer_px.to_string() +
            " 缓冲",
          )
        }
      }
      None => ()
    }
  }
  if keys.is_empty() {
    return ("missing", "未记录校准条件")
  }
  keys.sort()
  labels.sort()
  let joined_keys = keys.join("|")
  let multiple = if keys.length() > 1 {
    "（会话内校准变化）"
  } else {
    ""
  }
  (joined_keys, labels.join("；") + multiple)
}

///|
fn history_config_info(trial : Trial) -> (String, String) {
  match trial_session_config(trial) {
    Some(config) => {
      let domain = config_domain_name(config)
      let step = if domain == "linear" {
        "下降 " +
        history_fmt(config.decrease_step.unwrap_or(0.0)) +
        " / 上升 " +
        history_fmt(config.increase_step.unwrap_or(0.0))
      } else {
        "下降 ×" +
        history_fmt(config.decrease_ratio.unwrap_or(1.0)) +
        " / 上升 ×" +
        history_fmt(config.increase_ratio.unwrap_or(1.0))
      }
      let label = "起始 " +
        history_fmt(config.start_level) +
        " · 范围 " +
        history_fmt(config.min_level) +
        "–" +
        history_fmt(config.max_level) +
        " · " +
        (if domain == "linear" { "线性步长 " } else { "几何步长 " }) +
        step +
        " · 停止：达到 " +
        config.target_reversals.to_string() +
        " 次反转或 " +
        config.max_valid_trials.to_string() +
        " 次有效作答（可主动结束）" +
        " · 丢弃初始反转 " +
        config.discard_initial_reversals.to_string() +
        " · 至少使用 " +
        config.min_used_reversals.to_string() +
        " 次反转"
      let signature = [
        domain,
        history_fmt(config.start_level),
        history_fmt(config.min_level),
        history_fmt(config.max_level),
        history_fmt(config.decrease_step.unwrap_or(-1.0)),
        history_fmt(config.increase_step.unwrap_or(-1.0)),
        history_fmt(config.decrease_ratio.unwrap_or(-1.0)),
        history_fmt(config.increase_ratio.unwrap_or(-1.0)),
        config.target_reversals.to_string(),
        config.max_valid_trials.to_string(),
        config.discard_initial_reversals.to_string(),
        config.min_used_reversals.to_string(),
      ].join("/")
      match trial.config_snapshot {
        Some(cfg) =>
          (
            signature + "/cfg:" + cfg.fingerprint(),
            label +
            " · 自定义配置 " +
            cfg.preset.label() +
            " · 指纹 " +
            cfg.fingerprint() +
            " · 空间频率 " +
            history_fmt(cfg.stimulus.frequency_cpd) +
            " cpd",
          )
        None => (signature, label)
      }
    }
    None => {
      let demo_config : SessionConfigRecord? = match trial.plan.triplet {
        Some(condition) => Some(triplet_demo_config_record(condition.protocol))
        None =>
          match trial.plan.clear_stimulus {
            Some(_) =>
              Some({
                start_level: clear_initial_increment,
                min_level: clear_min_increment,
                max_level: clear_max_increment,
                step_domain: Some("linear"),
                decrease_ratio: None,
                increase_ratio: None,
                decrease_step: Some(0.1),
                increase_step: Some(0.1),
                target_reversals: 2,
                max_valid_trials: single_plan_count,
                discard_initial_reversals: 0,
                min_used_reversals: 2,
              })
            None =>
              match trial.plan.moving {
                Some(_) =>
                  Some({
                    start_level: default_config_for(Moving, SessionA).staircase.start_level,
                    min_level: moving_min_deg,
                    max_level: moving_max_deg,
                    step_domain: Some("linear"),
                    decrease_ratio: None,
                    increase_ratio: None,
                    decrease_step: Some(0.1),
                    increase_step: Some(0.1),
                    target_reversals: 2,
                    max_valid_trials: moving_plan_count,
                    discard_initial_reversals: 0,
                    min_used_reversals: 2,
                  })
                None =>
                  match trial.plan.crowding {
                    Some(_) =>
                      Some({
                        start_level: default_config_for(Crowding, SessionA).staircase.start_level,
                        min_level: crowding_min_contrast,
                        max_level: crowding_max_contrast,
                        step_domain: Some("linear"),
                        decrease_ratio: None,
                        increase_ratio: None,
                        decrease_step: Some(0.1),
                        increase_step: Some(0.1),
                        target_reversals: 2,
                        max_valid_trials: crowding_plan_count,
                        discard_initial_reversals: 0,
                        min_used_reversals: 2,
                      })
                    None =>
                      Some({
                        start_level: 0.4,
                        min_level: 0.1,
                        max_level: 0.9,
                        step_domain: Some("linear"),
                        decrease_ratio: None,
                        increase_ratio: None,
                        decrease_step: Some(0.1),
                        increase_step: Some(0.1),
                        target_reversals: 2,
                        max_valid_trials: single_plan_count,
                        discard_initial_reversals: 0,
                        min_used_reversals: 2,
                      })
                  }
              }
          }
      }
      match demo_config {
        Some(config) => {
          let label = "演示协议 · 起始 " +
            history_fmt(config.start_level) +
            " · 范围 " +
            history_fmt(config.min_level) +
            "–" +
            history_fmt(config.max_level) +
            " · 线性步长 " +
            history_fmt(config.decrease_step.unwrap_or(0.1)) +
            " · 停止：完成 " +
            config.max_valid_trials.to_string() +
            " 题演示计划（未启用 Science 会话阶梯）"
          (
            [
              "demo",
              history_fmt(config.start_level),
              history_fmt(config.min_level),
              history_fmt(config.max_level),
              history_fmt(config.decrease_step.unwrap_or(0.1)),
              config.max_valid_trials.to_string(),
            ].join("/"),
            label,
          )
        }
        None => ("unknown", "未记录阶梯配置")
      }
    }
  }
}

///|
fn history_status_of(trial : Trial) -> HistoryStatus {
  let stop = trial.stop_reason()
  if stop == "user_stopped" {
    return UserStoppedStatus
  }
  if stop != "" {
    return CompletedStatus
  }
  match trial.stage {
    Retry => InterruptedStatus
    _ =>
      if trial.attempts.is_empty() && trial.active is None {
        NotStartedStatus
      } else {
        InProgressStatus
      }
  }
}

///|
fn history_session_from_trial(
  source : HistorySource,
  id : String,
  origin : String,
  raw : String,
  trial : Trial,
  started_at_ms : Double?,
  ended_at_ms : Double?,
  archived_at_ms : Double?,
) -> HistorySession {
  let (valid, invalid, open, correct, incorrect) = history_counts(trial)
  let estimate = session_estimate(trial)
  let unit = history_threshold_unit_for(trial, source.mode_id)
  let (reason, reason_text, threshold, log10_sd, recorded_reversals, used, bound
  ) = history_threshold_reason_text(trial, estimate)
  let flags = history_reversal_flags(trial)
  let reversal_count = if recorded_reversals > 0 {
    recorded_reversals
  } else {
    let mut count = 0
    for flag in flags {
      if flag {
        count += 1
      }
    }
    count
  }
  let (calibration_signature, calibration_label) = history_calibration_info(
    trial,
  )
  let (config_signature, config_label) = history_config_info(trial)
  let condition_summary = history_condition_summary(
    trial,
    source.mode_id,
    source.protocol_id,
  )
  let condition_signature = history_condition_signature(
    trial,
    source.mode_id,
    source.protocol_id,
  )
  {
    id,
    origin,
    source_key: source.key,
    mode_id: source.mode_id,
    mode_label: source.mode_label,
    protocol_id: source.protocol_id,
    protocol_label: source.protocol_label,
    protocol_version: source.protocol_version,
    kind: source.kind,
    legacy: source.legacy,
    slot: source.slot,
    build_label: source.build_label,
    build_source: source.build_source,
    started_at_ms,
    ended_at_ms,
    archived_at_ms,
    status: history_status_of(trial),
    stop_reason: trial.stop_reason(),
    valid_count: valid,
    invalid_count: invalid,
    open_count: open,
    correct_count: correct,
    incorrect_count: incorrect,
    threshold,
    threshold_unit: unit,
    threshold_reason: reason,
    threshold_reason_text: reason_text,
    log10_sd,
    reversal_count,
    used_reversal_count: used,
    bound_hit_count: bound,
    frequency_cpd: trial.frequency_cpd,
    condition_summary,
    calibration_signature,
    calibration_label,
    config_signature,
    config_label,
    condition_signature,
    exploratory: source.protocol_id == FlankerSpacingFull.id() ||
    source.protocol_id == FlankerSpacing.id(),
    raw,
    trial,
  }
}

///|
fn history_effective_time(session : HistorySession) -> (Double?, String) {
  match (session.ended_at_ms, session.started_at_ms, session.archived_at_ms) {
    (Some(ms), _, _) => (Some(ms), "实验结束时间（UTC）")
    (None, Some(ms), _) => (Some(ms), "实验开始时间（UTC）")
    (None, None, Some(ms)) =>
      (Some(ms), "归档时间（旧记录未含绝对实验时间，UTC）")
    _ => (None, "未记录时间")
  }
}

///|
fn history_effective_date(session : HistorySession) -> String {
  match history_effective_time(session) {
    (Some(ms), _) => history_date_text(ms)
    _ => ""
  }
}
