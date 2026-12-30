///|
/// Derived contrast sensitivity for the two protocols whose threshold is a
/// valid Michelson detection contrast: single-target detection and the matched
/// unflanked control. The conversion always calls the published Science
/// photometry API; this module never recomputes 1/C itself.
priv struct ContrastSensitivityResult {
  applicable : Bool
  value : Double?
  reason : String
}

///|
fn contrast_sensitivity_source() -> String {
  match compiled_science {
    Some({ artifact: Some(artifact), .. }) =>
      "pu-007/gaborsight-science@\{artifact.version}/photometry.contrast_sensitivity"
    _ => "pu-007/gaborsight-science/photometry.contrast_sensitivity"
  }
}

///|
fn contrast_sensitivity_unit() -> String {
  "contrast_sensitivity"
}

///|
fn contrast_sensitivity_protocol_applicable(trial : Trial) -> Bool {
  if trial.plan.moving is Some(_) ||
    trial.plan.crowding is Some(_) ||
    trial.plan.clear_stimulus is Some(_) {
    return false
  }
  if trial_threshold_unit(trial) != "michelson_ratio" {
    return false
  }
  match trial.plan.triplet {
    Some(condition) =>
      condition.protocol == UnflankedControl ||
      condition.protocol == UnflankedControlFull
    None => true
  }
}

///|
fn contrast_sensitivity_from_threshold(
  threshold : Double,
) -> ContrastSensitivityResult {
  let value = @photometry.contrast_sensitivity(threshold~) catch {
    @photometry.InvalidContrast =>
      return { applicable: true, value: None, reason: "invalid_threshold", }
    @photometry.OutOfRange =>
      return { applicable: true, value: None, reason: "out_of_range", }
    _ => return { applicable: true, value: None, reason: "conversion_error", }
  }
  { applicable: true, value: Some(value), reason: "estimated", }
}

///|
fn contrast_sensitivity_for_trial(trial : Trial) -> ContrastSensitivityResult {
  if !contrast_sensitivity_protocol_applicable(trial) {
    return {
      applicable: false,
      value: None,
      reason: "not_applicable_protocol",
    }
  }
  match session_estimate(trial) {
    Some(estimate) =>
      match estimate.threshold {
        Some(threshold) => contrast_sensitivity_from_threshold(threshold)
        None => { applicable: true, value: None, reason: "threshold_missing", }
      }
    None => { applicable: true, value: None, reason: "threshold_missing", }
  }
}

///|
fn contrast_sensitivity_reason_text(reason : String) -> String {
  match reason {
    "estimated" => "已由有效 Michelson 检测阈值换算"
    "not_applicable_protocol" => "该协议不提供检测对比度阈值换算"
    "threshold_missing" => "阈值缺失或尚未估计，未换算"
    "invalid_threshold" => "阈值不在 (0, 1] 内或非有限，未换算"
    "out_of_range" => "倒数超出可表示范围，未换算"
    "conversion_error" => "Science 换算失败，未提供数值"
    _ => "未提供（\{reason}）"
  }
}

///|
fn contrast_sensitivity_result_sentence(
  result : ContrastSensitivityResult,
) -> String {
  match result.value {
    Some(value) =>
      "对比敏感度（1/C）：" +
      history_fmt(value) +
      "（由 Michelson 检测阈值换算；不表示视力或临床结果）。"
    None =>
      "对比敏感度（1/C）：未提供（" +
      contrast_sensitivity_reason_text(result.reason) +
      "；不表示视力或临床结果）。"
  }
}

///|
fn contrast_sensitivity_history_text(session : HistorySession) -> String {
  let result = contrast_sensitivity_for_trial(session.trial)
  match result.value {
    Some(value) =>
      history_fmt(value) +
      "（由检测阈值换算；不表示视力或临床结果）"
    None =>
      "未提供：" +
      contrast_sensitivity_reason_text(result.reason) +
      "（" +
      result.reason +
      "）"
  }
}
