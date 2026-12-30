///|
fn Interval::number(self : Interval) -> String {
  if self == First {
    "1"
  } else {
    "2"
  }
}

///|
fn AttemptOutcome::status(self : AttemptOutcome) -> String {
  match self {
    Valid(_) | ValidOpening(_) => "valid"
    Invalid(_) => "invalid"
    InProgress => "open"
  }
}

///|
fn AttemptOutcome::reason(self : AttemptOutcome) -> String {
  match self {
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
/// One explicit public state for the page. Runtime calibration requirements
/// belong to this page; historical attempts keep their recorded epochs.
priv enum SessionPhase {
  SessionNotStarted
  AwaitingCalibration
  AwaitingPractice
  FormalRunning
  Interrupted
  AwaitingRecovery
  Finished
  HistoryReadOnly
}

///|
fn SessionPhase::label(self : SessionPhase) -> String {
  match self {
    SessionNotStarted => "尚未开始"
    AwaitingCalibration => "等待校准"
    AwaitingPractice => "等待练习"
    FormalRunning => "正式训练中"
    Interrupted => "已中断"
    AwaitingRecovery => "等待恢复"
    Finished => "已结束"
    HistoryReadOnly => "历史只读"
  }
}

///|
fn SessionPhase::description(self : SessionPhase) -> String {
  match self {
    SessionNotStarted =>
      "尚未开始：完成校准与练习后开始正式训练。"
    AwaitingCalibration =>
      "等待校准：请完成本次全屏校准后继续。"
    AwaitingPractice =>
      "等待练习：先完成练习题，再开始正式训练。"
    FormalRunning =>
      "正式训练中：已保存的作答保存在本浏览器。"
    Interrupted =>
      "已中断：上一次尝试无效，重新校准后可重试原计划。"
    AwaitingRecovery =>
      "等待恢复：页面关闭或刷新时存在开放尝试，重新校准后可重试原计划。"
    Finished => "已结束：会话已按停止规则结束。"
    HistoryReadOnly =>
      "历史只读：早期来源记录可查阅和导出，不能在本构建续跑。"
  }
}

///|
fn session_phase_waiting_to_start(phase : SessionPhase) -> Bool {
  match phase {
    SessionNotStarted | AwaitingCalibration => true
    _ => false
  }
}

///|
/// Only a brand-new session with no attempt and no active/stopped record gets
/// the compact empty state. In particular invalid-only, interrupted, recovered,
/// stopped-zero-valid, threshold-bearing and unreadable records stay visible.
fn session_compact_empty(
  trial : Trial,
  phase : SessionPhase,
  storage_blocked~ : Bool = false,
) -> Bool {
  !storage_blocked &&
  !(phase is HistoryReadOnly) &&
  session_phase_waiting_to_start(phase) &&
  trial.attempts.is_empty() &&
  trial.active is None &&
  trial.stopped is None
}

///|
fn session_status_label(
  trial : Trial,
  phase : SessionPhase,
  storage_blocked~ : Bool = false,
) -> String {
  if storage_blocked {
    "读取失败"
  } else if session_compact_empty(trial, phase, storage_blocked~) {
    "尚未开始 · 请先全屏校准"
  } else {
    phase.label()
  }
}

///|
fn session_status_short(
  trial : Trial,
  phase : SessionPhase,
  storage_blocked~ : Bool = false,
) -> String {
  if storage_blocked {
    "读取失败"
  } else if session_compact_empty(trial, phase, storage_blocked~) {
    "尚未开始"
  } else {
    phase.label()
  }
}

///|
fn session_phase(
  trial : Trial,
  calibrated : Bool,
  practice_required : Bool,
  read_only~ : Bool = false,
) -> SessionPhase {
  if read_only {
    return HistoryReadOnly
  }
  if trial.active is Some(_) {
    return FormalRunning
  }
  if trial.stopped == Some(true) ||
    (trial.stage == Complete && trial.next_plan is None) {
    return Finished
  }
  if trial.stage == Retry {
    match trial.attempts.last() {
      Some({ outcome: Invalid(PageRestart), .. }) => return AwaitingRecovery
      _ => return Interrupted
    }
  }
  if !calibrated {
    return AwaitingCalibration
  }
  if trial.stage == Ready && practice_required {
    return AwaitingPractice
  }
  if trial.stage == Complete && trial.next_plan is Some(_) {
    return FormalRunning
  }
  SessionNotStarted
}

///|
fn Trial::stop_reason(self : Trial) -> String {
  if self.stopped == Some(true) {
    "user_stopped"
  } else if self.stage == Complete && self.next_plan is None {
    match trial_session_stop_reason(self) {
      Some("ReversalTarget") => "reversal_target"
      Some("ValidTrialLimit") => "valid_trial_limit"
      _ => "plan_exhausted"
    }
  } else {
    ""
  }
}

///|
fn Trial::threshold_reason(self : Trial) -> String {
  match session_estimate(self) {
    Some(estimate) => estimate_reason_text(estimate.reason)
    None =>
      if !self.formal_session() {
        "insufficient_evidence"
      } else if self.accepted_responses == 0 {
        "no_valid_attempts"
      } else {
        "estimator_unavailable"
      }
  }
}

///|
fn stop_control(emit : @cmd.Emit[SessionMsg]) -> @rabbita.Html {
  @html.button(
    id="trial-stop",
    class="danger",
    on_click=emit(StopTrial),
    "结束本会话",
  )
}

///|
fn trial_is_clear_full(trial : Trial) -> Bool {
  trial.plan.clear_stimulus is Some(_) &&
  trial.staircase.map(state => state.session is Some(_)).unwrap_or(false)
}

///|
fn trial_threshold_unit(trial : Trial) -> String {
  match trial.plan.triplet {
    Some(condition) => condition.protocol.unit()
    None =>
      if trial.plan.moving is Some(_) {
        "deg"
      } else if trial.plan.clear_stimulus is Some(_) &&
        trial_is_clear_full(trial) {
        "relative_increment"
      } else {
        "michelson_ratio"
      }
  }
}

///|
fn result_view(
  trial : Trial,
  phase~ : SessionPhase = SessionNotStarted,
  focusable~ : Bool = false,
) -> @rabbita.Html {
  let frequency = trial.frequency_cpd.unwrap_or(0.0)
  let clear = trial.plan.clear_stimulus is Some(_)
  let clear_full = trial_is_clear_full(trial)
  let moving = trial.plan.moving is Some(_)
  let crowding = trial.plan.crowding is Some(_)
  let direction = trial.plan.crowding_direction == Some(true)
  let valid = trial.accepted_responses
  let invalid = trial.attempts.length() - valid
  let stop = match trial.stop_reason() {
    "user_stopped" => "用户结束。"
    "reversal_target" => "已达到反转次数，会话停止。"
    "valid_trial_limit" => "已达到有效试次上限。"
    "plan_exhausted" => "已完成本会话的全部计划。"
    _ => phase.description()
  }
  let estimate = session_estimate(trial)
  let unit = match trial.plan.triplet {
    Some(condition) =>
      if condition.protocol.is_spacing() {
        "λ"
      } else {
        "（Michelson 对比度）"
      }
    None =>
      if moving {
        "°"
      } else if crowding {
        "（Michelson 对比度）"
      } else if clear_full {
        "（相对增量 Δ）"
      } else {
        ""
      }
  }
  let threshold = match estimate {
    Some(estimate) =>
      match estimate.threshold {
        Some(value) => "阈值估计：" + round_six(value) + unit + "。"
        None => estimate_reason_message(estimate.reason)
      }
    None =>
      if valid == 0 {
        "阈值缺失：没有有效作答。"
      } else {
        "阈值缺失：该协议尚未启用估计器。"
      }
  }
  let contrast_sensitivity = contrast_sensitivity_for_trial(trial)
  let mode = if moving {
    "移图"
  } else if direction {
    "拥挤方向"
  } else if crowding {
    "拥挤"
  } else {
    trial.plan.triplet
    .map(condition => condition.protocol.label())
    .unwrap_or(
      if clear {
        if clear_full {
          "清晰图像实验"
        } else {
          "清晰图像演示"
        }
      } else {
        "单图"
      },
    )
  }
  let heading = if moving || crowding {
    "\{mode}结果"
  } else {
    "\{mode}结果 · \{frequency} cpd"
  }
  let missing_threshold = threshold.has_prefix("阈值缺失")
  @html.div(
    id=if focusable { "session-result" } else { "trial-result" },
    class="result-card",
    [
      @html.h2(heading),
      ..if clear {
        [
          @html.p(
            class="result-description",
            if clear_full {
              match trial.config_snapshot {
                Some(cfg) => clear_full_protocol_copy(config=cfg).instructions
                None => clear_full_protocol_copy().instructions
              }
            } else {
              clear_demo_protocol_copy().instructions
            },
          ),
        ]
      } else {
        []
      },
      @html.div(
        class="result-metrics",
        [
          @html.p(
            class="result-metric result-counts",
            "有效 \{valid} 次，无效 \{invalid} 次。",
          ),
          @html.p(class="result-metric result-stop", stop),
          @html.p(
            class=if missing_threshold {
              "result-metric result-threshold missing"
            } else {
              "result-metric result-threshold"
            },
            threshold,
          ),
          ..if contrast_sensitivity.applicable {
            [
              @html.p(
                id="contrast-sensitivity",
                class="result-metric result-sensitivity",
                contrast_sensitivity_result_sentence(contrast_sensitivity),
              ),
            ]
          } else {
            []
          },
          ..if trial.plan.triplet
            .map(condition => condition.protocol == FlankerSpacingFull)
            .unwrap_or(false) {
            [
              @html.p(
                class="warning result-metric result-warning",
                triplet_spacing_experimental_note,
              ),
            ]
          } else {
            []
          },
          ..match estimate {
            Some(estimate) =>
              [
                @html.p(
                  class="result-metric result-staircase",
                  "阶梯 \{@staircase.algorithm_version}：有效 \{estimate.valid_count} 次，反转 \{estimate.reversal_count} 次，使用 \{estimate.used_reversal_count} 次，边界命中 \{estimate.bound_hit_count} 次。",
                ),
              ]
            None => []
          },
        ],
      ),
    ],
    attrs=if focusable {
      @html.Attrs::build().tabindex(-1)
    } else {
      @html.Attrs::build()
    },
  )
}

///|
fn session_json(slot : SessionSlot, trial : Trial) -> String {
  let clear = trial.plan.clear_stimulus is Some(_)
  let clear_full = trial_is_clear_full(trial)
  let moving = trial.plan.moving
  let crowding = trial.plan.crowding
  let protocol = trial.plan.triplet.map(condition => condition.protocol)
  let protocol_version = protocol.map(_ => triplet_protocol_version)
  let record : SavedTrial = { version: 1, slot, trial, protocol_version, }
  let reason = trial.stop_reason()
  let no_reason : String? = None
  let stop_reason : Json = if reason.is_empty() {
    @json.to_json(no_reason)
  } else {
    @json.to_json(reason)
  }
  let threshold : Double? = None
  let result : Map[String, Json] = {
    "stop_reason": stop_reason,
    "threshold": threshold,
    "threshold_reason": trial.threshold_reason(),
  }
  let contrast_sensitivity = contrast_sensitivity_for_trial(trial)
  result["contrast_sensitivity"] = optional_double_json(
    contrast_sensitivity.value,
  )
  result["contrast_sensitivity_unit"] = @json.to_json(
    contrast_sensitivity_unit(),
  )
  result["contrast_sensitivity_source"] = @json.to_json(
    contrast_sensitivity_source(),
  )
  result["contrast_sensitivity_reason"] = @json.to_json(
    contrast_sensitivity.reason,
  )
  match trial.frequency_cpd {
    Some(frequency) => result["frequency_cpd"] = @json.to_json(frequency)
    None => ()
  }
  if trial.formal_session() {
    result["valid_count"] = @json.to_json(trial.accepted_responses)
    result["invalid_count"] = @json.to_json(
      trial.attempts.length() - trial.accepted_responses,
    )
  }
  if protocol is Some(protocol) {
    result["threshold_unit"] = @json.to_json(protocol.unit())
  }
  if clear {
    result["relative_increment_definition"] = @json.to_json(
      clear_increment_definition,
    )
    result["staircase_variable"] = @json.to_json("relative_increment")
    let clear_cfg = match trial.config_snapshot {
      Some(cfg) => cfg
      None => default_config_for(ClearFull, slot)
    }
    if clear_full {
      result["reference_source"] = @json.to_json(clear_full_reference_source)
      result["max_valid_trials"] = @json.to_json(
        clear_cfg.staircase.max_valid_trials,
      )
      result["step_domain"] = @json.to_json(
        config_domain_name(clear_cfg.staircase_record()),
      )
    } else {
      result["reference_source"] = @json.to_json(clear_reference_source)
      result["linear_increment_step"] = @json.to_json(0.1)
      result["max_valid_trials"] = @json.to_json(single_plan_count)
    }
    result["stimulus_geometry"] = if clear_full {
      {
        "sigma_u_deg": clear_cfg.stimulus.sigma_u_deg,
        "sigma_v_deg": clear_cfg.stimulus.sigma_v_deg,
        "direction_deg": clear_cfg.stimulus.direction_deg,
        "phase_deg": clear_cfg.stimulus.phase_deg,
        "background_linear": clear_cfg.stimulus.background_linear,
        "quantization": "Nearest",
        "window_width_buffer_px": 512,
        "window_height_buffer_px": 512,
      }
    } else {
      {
        "sigma_u_deg": 0.25,
        "sigma_v_deg": 0.5,
        "direction_deg": 0,
        "phase_deg": 0,
        "background_linear": 0.5,
        "quantization": "Nearest",
        "window_width_buffer_px": 512,
        "window_height_buffer_px": 512,
      }
    }
  }
  match moving {
    Some(condition) => {
      result["moving_condition"] = @json.to_json(condition)
      result["adjustment_unit"] = @json.to_json("deg")
    }
    None => ()
  }
  match crowding {
    Some(condition) => {
      result["crowding_condition"] = @json.to_json(condition)
      result["adjustment_unit"] = @json.to_json("michelson_ratio")
      result["contrast_definition"] = @json.to_json(
        crowding_contrast_definition,
      )
    }
    None => ()
  }
  if trial.plan.crowding_direction == Some(true) {
    result["opening_key_mapping"] = @json.to_json(
      crowding_direction_key_mapping,
    )
    result["response_definition"] = @json.to_json(
      "selected_opening records the answered centre-letter opening",
    )
  }
  match session_estimate(trial) {
    Some(estimate) => {
      result["threshold"] = optional_double_json(estimate.threshold)
      result["threshold_reason"] = @json.to_json(
        estimate_reason_text(estimate.reason),
      )
      result["estimate_reason"] = @json.to_json(
        estimate_reason_science(estimate.reason),
      )
      result["log10_sd"] = optional_double_json(estimate.log10_sd)
      result["reversal_count"] = @json.to_json(estimate.reversal_count)
      result["used_reversal_count"] = @json.to_json(
        estimate.used_reversal_count,
      )
      result["bound_hit_count"] = @json.to_json(estimate.bound_hit_count)
      result["threshold_unit"] = @json.to_json(trial_threshold_unit(trial))
      match (trial.plan.triplet, estimate.threshold) {
        (Some(condition), Some(limit)) if condition.protocol.is_spacing() =>
          result["threshold_deg"] = @json.to_json(
            try! @science.Wavelengths(limit).degrees(
              frequency_cpd=condition.frequency_cpd,
              sigma_deg=condition.sigma_u_deg,
            ),
          )
        _ => ()
      }
      result["staircase_algorithm_version"] = @json.to_json(
        @staircase.algorithm_version,
      )
      let staircase_stop : String? = trial_session_stop_reason(trial)
      result["staircase_stop_reason"] = optional_string_json(staircase_stop)
      match trial_session_config(trial) {
        Some(config) => result["staircase_config"] = @json.to_json(config)
        None => ()
      }
    }
    None => ()
  }
  let protocol_name = protocol
    .map(TripletProtocol::id)
    .unwrap_or(
      if moving is Some(_) {
        moving_protocol_id
      } else if crowding is Some(_) {
        if trial.plan.crowding_direction == Some(true) {
          crowding_direction_protocol_id
        } else {
          crowding_protocol_id
        }
      } else if clear {
        if clear_full {
          clear_full_protocol_id
        } else {
          clear_protocol_id
        }
      } else {
        "single_target_2ifc"
      },
    )
  match trial.config_snapshot {
    Some(cfg) => {
      result["config_version"] = @json.to_json(cfg.config_version)
      result["config_preset"] = @json.to_json(cfg.preset.key())
      result["config_preset_label"] = @json.to_json(cfg.preset.label())
      result["config_protocol_id"] = @json.to_json(cfg.protocol_id)
      result["config_protocol_version"] = @json.to_json(cfg.protocol_version)
      result["config_fingerprint"] = @json.to_json(cfg.fingerprint())
      result["config_summary"] = @json.to_json(config_summary_lines(cfg))
      result["experiment_config"] = @json.to_json(cfg)
    }
    None => ()
  }
  let value : Json = {
    "export_version": 1,
    "protocol": protocol_name,
    "checkpoint": @json.to_json(record),
    "result": @json.to_json(result),
  }
  value.stringify(indent=2)
}

///|
fn csv_field(value : String) -> String {
  if value.contains(",") ||
    value.contains("\"") ||
    value.contains("\r") ||
    value.contains("\n") {
    "\"" + value.replace_all(old="\"", new="\"\"") + "\""
  } else {
    value
  }
}

///|
fn append_staircase(cells : Array[String], value : StaircaseState?) -> Unit {
  match value {
    Some(state) => {
      cells.push(state.cursor.to_string())
      cells.push(state.streak.to_string())
      cells.push(state.contrast.to_string())
    }
    None => cells.append(["", "", ""])
  }
}

///|
fn append_calibration(
  cells : Array[String],
  value : AttemptCalibration?,
) -> Unit {
  match value {
    Some(cal) =>
      cells.append([
        cal.card_mm.to_string(),
        cal.card_buffer_px.to_string(),
        cal.distance_mm.to_string(),
        cal.width_css_px.to_string(),
        cal.height_css_px.to_string(),
        cal.width_buffer_px.to_string(),
        cal.height_buffer_px.to_string(),
      ])
    None => cells.append(["", "", "", "", "", "", ""])
  }
}

///|
fn session_csv(slot : SessionSlot, trial : Trial) -> String {
  let clear = trial.plan.clear_stimulus is Some(_)
  let clear_full = trial_is_clear_full(trial)
  let moving = trial.plan.moving is Some(_)
  let crowding = trial.plan.crowding is Some(_)
  let clear_cfg = match trial.config_snapshot {
    Some(cfg) => cfg
    None => default_config_for(ClearFull, slot)
  }
  let custom_cfg : ExperimentConfig? = match trial.config_snapshot {
    Some(cfg) if config_needs_suffix(cfg, slot) => Some(cfg)
    _ => None
  }
  let header = [
    "session", "plan", "attempt", "status", "invalid_reason", "target", "selected",
    "science_revision", "algorithm_version", "draw_before", "draw_after", "cursor_before",
    "streak_before", "contrast_before", "cursor_after", "streak_after", "contrast_after",
    "requested_step", "stimulus_contrast", "card_mm", "card_buffer_px", "distance_mm",
    "width_css_px", "height_css_px", "width_buffer_px", "height_buffer_px", "response_ms",
    "stop_reason", "threshold_reason", "calibration_epoch",
  ]
  if trial.frequency_cpd is Some(_) {
    header.push("frequency_cpd")
  }
  let packaged = trial.plan.source.science_package is Some(_)
  if packaged {
    header.append([
      "science_version", "science_source_kind", "science_package_sha256",
    ])
  }
  let protocol = trial.plan.triplet.map(condition => condition.protocol)
  if protocol is Some(_) {
    header.append([
      "protocol", "protocol_version", "adjustment_unit", "spacing_unit", "spacing_input",
      "center_to_flanker_deg", "flanker_span_deg", "spacing_before_lambda", "spacing_after_lambda",
      "first_has_center", "second_has_center", "condition_json", "layout_json", "plan_json",
      "timing_json",
    ])
  }
  if clear {
    header[13] = "relative_increment_before"
    header[16] = "relative_increment_after"
    header[17] = "requested_increment_step"
    header[18] = "relative_increment"
    if clear_full {
      header.append([
        "protocol", "reference_source", "reference_contrast", "first_contrast", "second_contrast",
        "relative_increment_definition", "max_valid_trials",
      ])
    } else {
      header.append([
        "protocol", "reference_source", "reference_contrast", "first_contrast", "second_contrast",
        "relative_increment_definition", "linear_increment_step", "max_valid_trials",
      ])
    }
  }
  if moving {
    header.append([
      "protocol", "moving_direction", "shift_axis", "flank_arrangement", "carrier_direction_deg",
      "gap_deg", "key_mapping",
    ])
  }
  let direction = trial.plan.crowding_direction == Some(true)
  if crowding {
    header.append([
      "protocol", "crowding_opening", "letter_size_deg", "gap_ratio", "center_spacing_deg",
      "edge_gap_deg", "grid_n", "contrast_definition",
    ])
  }
  if direction {
    header.append(["response_opening", "opening_key_mapping"])
  }
  let session_pack = trial.staircase
    .map(fn(state) { state.session is Some(_) })
    .unwrap_or(false)
  if session_pack {
    header[17] = "applied_level_step"
    header.append([
      "staircase_algorithm_version", "session_step", "transition_moved", "transition_reversal",
      "session_valid_count", "session_reversal_count", "session_bound_hit_count",
      "session_stop_reason", "estimate_reason", "threshold", "log10_sd", "used_reversal_count",
      "staircase_config_json",
    ])
  }
  if custom_cfg is Some(_) {
    header.append([
      "config_version", "config_preset", "config_protocol_id", "config_protocol_version",
      "config_fingerprint", "config_snapshot_json",
    ])
  }
  header.append([
    "contrast_sensitivity", "contrast_sensitivity_unit", "contrast_sensitivity_source",
    "contrast_sensitivity_reason",
  ])
  let session_est = session_estimate(trial)
  let contrast_sensitivity = contrast_sensitivity_for_trial(trial)
  let contrast_sensitivity_text = contrast_sensitivity.value
    .map(fn(value) { value.to_string() })
    .unwrap_or("")
  let rows = [header.join(",")]
  for attempt in trial.attempts {
    let (draw_before, draw_after) = match attempt.source.random_states {
      Some((before, after)) => (before.to_string(), after.to_string())
      None => ("", "")
    }
    let response = match (attempt.response_started_at, attempt.responded_at) {
      (Some(start), Some(end)) => (end - start).to_string()
      _ => ""
    }
    let cells = [
      slot.name(),
      attempt.plan_id.to_string(),
      attempt.id.to_string(),
      attempt.outcome.status(),
      attempt.outcome.reason(),
      attempt.target.number(),
      attempt.selected.map(Interval::number).unwrap_or(""),
      attempt.source.science_revision.unwrap_or(""),
      attempt.source.algorithm_version,
      draw_before,
      draw_after,
    ]
    append_staircase(cells, attempt.staircase_before)
    append_staircase(cells, attempt.staircase_after)
    cells.push(attempt.step.map(fn(value) { value.to_string() }).unwrap_or(""))
    cells.push(attempt.contrast.to_string())
    append_calibration(cells, attempt.calibration)
    cells.append([
      response,
      trial.stop_reason(),
      trial.threshold_reason(),
      attempt.calibration_epoch.to_string(),
    ])
    if trial.frequency_cpd is Some(frequency) {
      cells.push(frequency.to_string())
    }
    if packaged {
      match attempt.source.science_package {
        Some(artifact) =>
          cells.append([artifact.version, artifact.kind, artifact.sha256])
        None => cells.append(["", "", ""])
      }
    }
    if protocol is Some(protocol) {
      append_triplet_csv(cells, protocol, attempt)
    }
    if attempt.plan_snapshot is Some({ clear_stimulus: Some(stimulus), .. }) {
      if clear_full {
        cells.append([
          clear_full_protocol_id,
          clear_full_reference_source,
          stimulus.reference_contrast.to_string(),
          stimulus.first_contrast.to_string(),
          stimulus.second_contrast.to_string(),
          clear_increment_definition,
          clear_cfg.staircase.max_valid_trials.to_string(),
        ])
      } else {
        cells.append([
          clear_protocol_id,
          clear_reference_source,
          stimulus.reference_contrast.to_string(),
          stimulus.first_contrast.to_string(),
          stimulus.second_contrast.to_string(),
          clear_increment_definition,
          "0.1",
          single_plan_count.to_string(),
        ])
      }
    }
    match attempt.plan_snapshot {
      Some({ moving: Some(condition), .. }) =>
        cells.append([
          moving_protocol_id,
          moving_direction_name(condition.direction),
          condition.axis,
          condition.flank_arrangement,
          condition.carrier_direction_deg.to_string(),
          condition.gap_deg.to_string(),
          condition.key_mapping,
        ])
      Some({ crowding: Some(condition), .. }) =>
        cells.append([
          if direction {
            crowding_direction_protocol_id
          } else {
            crowding_protocol_id
          },
          crowding_opening_name(condition.opening),
          condition.letter_size_deg.to_string(),
          condition.gap_ratio.to_string(),
          condition.center_spacing_deg.to_string(),
          condition.edge_gap_deg.to_string(),
          condition.grid_n.to_string(),
          crowding_contrast_definition,
        ])
      _ => ()
    }
    if direction {
      let response = match attempt.selected_opening {
        Some(opening) => crowding_opening_name(opening)
        None => ""
      }
      cells.append([response, crowding_direction_key_mapping])
    }
    if session_pack {
      match session_est {
        Some(estimate) => {
          let config = match trial_session_config(trial) {
            Some(config) => config
            None => single_session_config_record()
          }
          let config_json = @json.to_json(config).stringify()
          let threshold_text = estimate.threshold
            .map(fn(value) { value.to_string() })
            .unwrap_or("")
          let sd_text = estimate.log10_sd
            .map(fn(value) { value.to_string() })
            .unwrap_or("")
          cells.append([
            @staircase.algorithm_version,
            attempt.session_step.unwrap_or(""),
            bool_text_opt(attempt.session_moved),
            bool_text_opt(attempt.session_reversal),
            estimate.valid_count.to_string(),
            estimate.reversal_count.to_string(),
            estimate.bound_hit_count.to_string(),
            trial_session_stop_reason(trial).unwrap_or(""),
            estimate_reason_science(estimate.reason),
            threshold_text,
            sd_text,
            estimate.used_reversal_count.to_string(),
            config_json,
          ])
        }
        None =>
          cells.append(["", "", "", "", "", "", "", "", "", "", "", "", ""])
      }
    }
    match custom_cfg {
      Some(cfg) =>
        cells.append([
          cfg.config_version,
          cfg.preset.key(),
          cfg.protocol_id,
          cfg.protocol_version.to_string(),
          cfg.fingerprint(),
          @json.to_json(cfg).stringify(),
        ])
      None => ()
    }
    cells.append([
      contrast_sensitivity_text,
      contrast_sensitivity_unit(),
      contrast_sensitivity_source(),
      contrast_sensitivity.reason,
    ])
    rows.push(cells.map(csv_field).join(","))
  }
  rows.join("\r\n") + "\r\n"
}

///|
fn history_staircase(value : StaircaseState?, strength : String) -> String {
  match value {
    Some({ cursor, streak, contrast, spacing_lambda, session, }) => {
      let spacing = spacing_lambda
        .map(value => "，侧翼中心距 \{value}λ")
        .unwrap_or("")
      let session_text = match session {
        Some({ valid_count, reversal_count, bound_hit_count, .. }) =>
          "，有效 \{valid_count}，反转 \{reversal_count}，边界命中 \{bound_hit_count}"
        None => ""
      }
      "游标 \{cursor}，连中 \{streak}，\{strength} \{contrast}" +
      spacing +
      session_text
    }
    None => "缺少记录"
  }
}

///|
extern "js" fn download_history(
  filename : String,
  mime : String,
  content : String,
) =
  #| (filename, mime, content) => {
  #|   const link = document.createElement('a');
  #|   const url = URL.createObjectURL(new Blob([content], {type:mime}));
  #|   link.href = url;
  #|   link.download = filename;
  #|   document.body.appendChild(link);
  #|   link.click();
  #|   link.remove();
  #|   setTimeout(() => URL.revokeObjectURL(url), 0);
  #| }

///|
fn session_export_panel(
  can_export : Bool,
  emit : @cmd.Emit[SessionMsg],
) -> @rabbita.Html {
  @html.section(
    id="session-export",
    class="session-export-panel",
    attrs=@html.Attrs::build().tabindex(-1),
    [
      @html.h2("结果与导出"),
      @html.div(class="tools history-downloads", [
        @html.button(
          id="export-json",
          class="secondary",
          disabled=!can_export,
          on_click=emit(ExportJson),
          "导出 JSON",
        ),
        @html.button(
          id="export-csv",
          class="secondary",
          disabled=!can_export,
          on_click=emit(ExportCsv),
          "导出 CSV",
        ),
      ]),
      ..if !can_export {
        [
          @html.p(
            id="export-unavailable",
            "尚无已保存的尝试；完成一次尝试后可导出。",
          ),
        ]
      } else {
        []
      },
    ],
  )
}

///|
fn session_history(
  trial : Trial,
  emit : @cmd.Emit[SessionMsg],
  phase~ : SessionPhase = SessionNotStarted,
  storage_blocked~ : Bool = false,
  storage_notice~ : String = "",
  blocked_raw~ : String = "",
) -> @rabbita.Html {
  if session_compact_empty(trial, phase, storage_blocked~) {
    return @html.div(id="session-empty-state", class="session-empty", [
      @html.p(
        id="session-phase-status",
        class="session-phase",
        attrs=@html.Attrs::build().role("status"),
        session_status_label(trial, phase, storage_blocked~),
      ),
    ])
  }
  if storage_blocked {
    return @html.div(
      id="session-history",
      class="session-blocked",
      [
        @html.p(
          id="session-phase-status",
          class="session-phase warning",
          attrs=@html.Attrs::build().role("status"),
          session_status_label(trial, phase, storage_blocked~),
        ),
        @html.p(
          class="warning session-blocked-reason",
          if storage_notice.is_empty() {
            "本地会话记录无法读取或与当前版本不兼容。"
          } else {
            storage_notice
          },
        ),
        ..if !blocked_raw.is_empty() {
          [
            @html.p(
              "原始本地记录仍在浏览器中保留，可原样下载后排查或备份。",
            ),
            @html.button(
              id="export-original",
              class="secondary",
              on_click=emit(ExportOriginal),
              "下载原始检查点",
            ),
          ]
        } else {
          [@html.p("没有可导出的原始检查点。")]
        },
      ],
    )
  }
  let valid = trial.accepted_responses
  let invalid = trial.attempts.length() - valid
  let can_export = trial.active is None && trial.attempts.length() > 0
  let clear = trial.plan.clear_stimulus is Some(_)
  let moving = trial.plan.moving is Some(_)
  let crowding = trial.plan.crowding is Some(_)
  let direction = trial.plan.crowding_direction == Some(true)
  let strength = if clear {
    "相对增量 Δ"
  } else if moving {
    "偏移幅值"
  } else if direction {
    "中心对比度"
  } else if crowding {
    "字母对比度"
  } else {
    "对比度"
  }
  let outcomes = trial.attempts.map(fn(attempt) {
    let target = match attempt.plan_snapshot {
      Some({ moving: Some(condition), .. }) =>
        "方向 " + moving_direction_name(condition.direction)
      Some({ crowding: Some(condition), crowding_direction: Some(true), .. }) =>
        "正确开口 " + crowding_opening_name(condition.opening)
      Some({ crowding: Some(_), .. }) =>
        "中心格时段 " + attempt.target.number()
      _ =>
        (if clear { "高对比度时段 " } else { "目标时段 " }) +
        attempt.target.number()
    }
    let details = match attempt.outcome {
      Valid(choice) =>
        if moving {
          "有效 · " + (if choice == First { "左键" } else { "右键" })
        } else {
          "有效 · 作答时段 " + choice.number()
        }
      ValidOpening(opening) =>
        "有效 · 作答开口 " + crowding_opening_name(opening)
      Invalid(reason) =>
        "无效 · " +
        (match reason {
          FocusLost => "窗口失焦"
          FullscreenExit => "退出全屏"
          CalibrationChanged => "校准变化"
          LateFrame => "绘制迟帧"
          LateBoundary => "计时迟到"
          RendererUnavailable => "刺激绘制失败"
          ResponseTimeout => "应答超时"
          PageRestart => "页面关闭或刷新"
        })
      InProgress => "尚未提交"
    }
    let plan = attempt.plan_id
    let id = attempt.id
    let source = match attempt.source.science_package {
      Some(artifact) =>
        artifact.version + " · " + artifact.kind + " · ZIP " + artifact.sha256
      None => attempt.source.science_revision.unwrap_or("未记录")
    }
    let algorithm = attempt.source.algorithm_version
    let viewing = match attempt.calibration {
      Some({ distance_mm, card_buffer_px, .. }) =>
        "视距 \{distance_mm} mm，卡宽 \{card_buffer_px} 缓冲像素"
      None => "未记录本次校准条件"
    }
    let after = if attempt.outcome is Invalid(_) {
      "未提交"
    } else {
      history_staircase(attempt.staircase_after, strength)
    }
    @html.li([
      @html.details(
        [
          @html.summary(
            "题 \{plan} · 尝试 \{id} · \{target} · \{details}",
          ),
          @html.p(viewing),
          ..if attempt.plan_snapshot
            is Some({ clear_stimulus: Some(stimulus), .. }) {
            let first = @double.round(stimulus.first_contrast * 1000000) /
              1000000
            let second = @double.round(stimulus.second_contrast * 1000000) /
              1000000
            [
              @html.p(
                "固定参考 \{stimulus.reference_contrast}。时段 01 对比度 \{first}，时段 02 对比度 \{second}。",
              ),
            ]
          } else {
            []
          },
          @html.p(
            "应答前 · " +
            history_staircase(attempt.staircase_before, strength),
          ),
          @html.p("应答后 · " + after),
          @html.p("计划算法 \{algorithm} · Science \{source}"),
        ],
      ),
    ])
  })
  @html.div(
    id="session-history",
    [
      @html.p(
        id="session-phase-status",
        class="session-phase",
        attrs=@html.Attrs::build().role("status"),
        session_status_label(trial, phase, storage_blocked~),
      ),
      ..if trial.formal_session() {
        [result_view(trial, phase~, focusable=true)]
      } else {
        []
      },
      session_export_panel(can_export, emit),
      ..match trial.config_snapshot {
        Some(cfg) =>
          [
            @html.div(
              id="session-config-snapshot",
              class="config-summary-block",
              [
                @html.small(
                  "配置快照 · " +
                  cfg.preset.label() +
                  " · " +
                  cfg.config_version +
                  " · " +
                  cfg.protocol_id +
                  " v" +
                  cfg.protocol_version.to_string(),
                ),
                @html.p(
                  "阈值单位 " +
                  cfg.kind.threshold_unit_label() +
                  "；停止条件：最多 " +
                  cfg.staircase.max_valid_trials.to_string() +
                  " 次有效作答或达到 " +
                  cfg.staircase.target_reversals.to_string() +
                  " 次反转；起始 " +
                  cfg.level_label(cfg.staircase.start_level) +
                  "；练习题数 " +
                  cfg.practice_trials.to_string() +
                  "。",
                ),
                @html.details(
                  [
                    @html.summary("完整配置快照与试次生成条件"),
                    ..config_summary_lines(cfg).map(line => @html.p(line)),
                  ],
                ),
              ],
            ),
          ]
        None => []
      },
      @html.section(
        class="session-history-panel",
        [
          @html.h2("会话历史"),
          @html.p(
            "尝试及当时的校准条件保存在本浏览器。退出全屏会清空本次校准表单。",
          ),
          ..if !trial.formal_session() {
            [
              @html.p("有效 \{valid} 次，无效 \{invalid} 次。"),
              @html.p(
                if trial.stop_reason().is_empty() {
                  "序列未完成。"
                } else {
                  "已完成预演的全部计划。"
                },
              ),
              @html.p("有效样本不足，暂不估计阈值。"),
            ]
          } else {
            []
          },
          @html.ol(outcomes),
        ],
      ),
    ],
  )
}
