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
    Valid(_) => "valid"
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
fn Trial::stop_reason(self : Trial) -> String {
  if self.stopped == Some(true) {
    "user_stopped"
  } else if self.stage == Complete && self.next_plan is None {
    "plan_exhausted"
  } else {
    ""
  }
}

///|
fn Trial::threshold_reason(self : Trial) -> String {
  if self.frequency_cpd is None {
    "insufficient_evidence"
  } else if self.accepted_responses == 0 {
    "no_valid_attempts"
  } else {
    "estimator_unavailable"
  }
}

///|
fn stop_control(emit : @cmd.Emit[SessionMsg]) -> @rabbita.Html {
  @html.button(id="trial-stop", on_click=emit(StopTrial), "结束本会话")
}

///|
fn result_view(trial : Trial, focusable~ : Bool = false) -> @rabbita.Html {
  let frequency = trial.frequency_cpd.unwrap()
  let clear = trial.plan.clear_stimulus is Some(_)
  let valid = trial.accepted_responses
  let invalid = trial.attempts.length() - valid
  let stop = match trial.stop_reason() {
    "user_stopped" => "用户结束。"
    "plan_exhausted" => "已完成本会话的全部计划。"
    _ => "会话进行中。"
  }
  let threshold = if valid == 0 {
    "阈值缺失：没有有效作答。"
  } else {
    "阈值缺失：当前 Science 版本没有公开估计接口。"
  }
  let mode = trial.plan.triplet
    .map(condition => condition.protocol.label())
    .unwrap_or(if clear { "清晰图像演示" } else { "单图" })
  @html.div(
    id=if focusable { "session-result" } else { "trial-result" },
    [
      @html.h2("\{mode}结果 · \{frequency} cpd"),
      ..if clear {
        [
          @html.p(
            "固定参考对比度 0.4，Δ 以 0.1 为线性步长。每个会话最多四次有效作答。",
          ),
        ]
      } else {
        []
      },
      @html.p("有效 \{valid} 次，无效 \{invalid} 次。"),
      @html.p(stop),
      @html.p(threshold),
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
  if trial.frequency_cpd is Some(frequency) {
    result["frequency_cpd"] = @json.to_json(frequency)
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
    result["reference_source"] = @json.to_json(clear_reference_source)
    result["staircase_variable"] = @json.to_json("relative_increment")
    result["linear_increment_step"] = @json.to_json(0.1)
    result["max_valid_trials"] = @json.to_json(single_plan_count)
    result["stimulus_geometry"] = {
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
  let value : Json = {
    "export_version": 1,
    "protocol": protocol
    .map(TripletProtocol::id)
    .unwrap_or(if clear { clear_protocol_id } else { "single_target_2ifc" }),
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
    header.append([
      "protocol", "reference_source", "reference_contrast", "first_contrast", "second_contrast",
      "relative_increment_definition", "linear_increment_step", "max_valid_trials",
    ])
  }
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
    rows.push(cells.map(csv_field).join(","))
  }
  rows.join("\r\n") + "\r\n"
}

///|
fn history_staircase(value : StaircaseState?, strength : String) -> String {
  match value {
    Some({ cursor, streak, contrast, spacing_lambda, }) => {
      let spacing = spacing_lambda
        .map(value => "，侧翼中心距 \{value}λ")
        .unwrap_or("")
      "游标 \{cursor}，连中 \{streak}，\{strength} \{contrast}" + spacing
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
fn session_history(
  trial : Trial,
  emit : @cmd.Emit[SessionMsg],
) -> @rabbita.Html {
  let valid = trial.accepted_responses
  let invalid = trial.attempts.length() - valid
  let can_export = trial.active is None && trial.attempts.length() > 0
  let clear = trial.plan.clear_stimulus is Some(_)
  let strength = if clear { "相对增量 Δ" } else { "对比度" }
  let outcomes = trial.attempts.map(fn(attempt) {
    let target = (if clear { "高对比度时段 " } else { "目标时段 " }) +
      attempt.target.number()
    let details = match attempt.outcome {
      Valid(choice) => "有效 · 作答时段 " + choice.number()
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
      ..if trial.frequency_cpd is Some(_) {
        [result_view(trial, focusable=true)]
      } else {
        []
      },
      @html.h2("会话历史"),
      @html.p(
        "尝试及当时的校准条件保存在本浏览器。退出全屏会清空本次校准表单。",
      ),
      ..if trial.frequency_cpd is None {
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
      @html.div(class="tools history-downloads", [
        @html.button(
          disabled=!can_export,
          on_click=emit(ExportJson),
          "导出 JSON",
        ),
        @html.button(
          disabled=!can_export,
          on_click=emit(ExportCsv),
          "导出 CSV",
        ),
      ]),
    ],
  )
}
