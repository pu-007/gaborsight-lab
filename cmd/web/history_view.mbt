///|
let history_chart_width : Int32 = 760

///|
let history_chart_height : Int32 = 300

///|
let history_plot_left : Double = 64.0

///|
let history_plot_right : Double = 736.0

///|
let history_plot_top : Double = 28.0

///|
let history_plot_bottom : Double = 250.0

///|
fn history_coord(value : Double) -> String {
  let rounded = @double.round(value * 10.0) / 10.0
  rounded.to_string()
}

///|
extern "js" fn history_install_chart_keyboard() =
  #| () => {
  #|   if (window.__gsHistoryChartKeyboard) return;
  #|   window.__gsHistoryChartKeyboard = true;
  #|   document.addEventListener('keydown', event => {
  #|     const target = event.target;
  #|     const wrap = target && target.closest
  #|       ? target.closest('.history-chart-wrap-scroll, .history-table-wrap-scroll')
  #|       : null;
  #|     if (!wrap) return;
  #|     const step = Math.max(48, Math.round(wrap.clientWidth * 0.8));
  #|     if (event.key === 'ArrowRight') wrap.scrollBy({left: step});
  #|     else if (event.key === 'ArrowLeft') wrap.scrollBy({left: -step});
  #|     else if (event.key === 'End') wrap.scrollTo({left: wrap.scrollWidth});
  #|     else if (event.key === 'Home') wrap.scrollTo({left: 0});
  #|     else return;
  #|     event.preventDefault();
  #|   });
  #| }

///|
fn history_shorten(text : String, max_chars : Int32) -> String {
  if text.char_length() <= max_chars {
    text
  } else {
    text[:max_chars].to_owned() + "…"
  }
}

///|
fn history_class_key(class : TrialClass) -> String {
  match class {
    ClassCorrect => "correct"
    ClassIncorrect => "incorrect"
    ClassInvalid => "invalid"
    ClassOpen => "open"
    ClassUnknown => "unknown"
  }
}

///|
fn history_class_is_valid(class : TrialClass) -> Bool {
  class == ClassCorrect || class == ClassIncorrect || class == ClassUnknown
}

///|
fn history_stop_reason_text(session : HistorySession) -> String {
  match session.stop_reason {
    "reversal_target" => "达到反转次数，阶梯规则停止"
    "valid_trial_limit" => "达到有效试次上限，阶梯规则停止"
    "plan_exhausted" => "完成演示计划"
    "user_stopped" => "用户主动结束"
    _ => session.status.label()
  }
}

///|
fn history_session_time_detail(session : HistorySession) -> String {
  if session.origin == "imported" {
    return match session.archived_at_ms {
      Some(imported) =>
        "导入于 " +
        history_datetime_text(imported) +
        "（导入记录未记录绝对实验时间）"
      None => "导入记录未记录时间"
    }
  }
  match (session.started_at_ms, session.ended_at_ms, session.archived_at_ms) {
    (Some(start), Some(end), _) =>
      "开始 " +
      history_datetime_text(start) +
      "；结束 " +
      history_datetime_text(end)
    (None, Some(end), _) => "结束 " + history_datetime_text(end)
    (Some(start), None, _) => "开始 " + history_datetime_text(start)
    (None, None, Some(archived)) =>
      "归档于 " +
      history_datetime_text(archived) +
      "（旧检查点未记录绝对实验时间）"
    _ => "未记录时间"
  }
}

///|
fn history_threshold_sentence(session : HistorySession) -> String {
  match session.threshold {
    Some(value) =>
      history_fmt(value) + " " + history_unit_label(session.threshold_unit)
    None =>
      "无有效阈值 · " +
      session.threshold_reason_text +
      "（" +
      session.threshold_reason +
      "）"
  }
}

///|
fn history_state_text(state : StaircaseState?) -> String {
  match state {
    Some({ cursor, streak, contrast, spacing_lambda, session, }) => {
      let spacing = match spacing_lambda {
        Some(value) => "，侧翼间距 " + history_fmt(value) + "λ"
        None => ""
      }
      let session_text = match session {
        Some(record) =>
          "，有效 " +
          record.valid_count.to_string() +
          "，反转 " +
          record.reversal_count.to_string() +
          "，边界命中 " +
          record.bound_hit_count.to_string()
        None => ""
      }
      "游标 " +
      cursor.to_string() +
      "，连中 " +
      streak.to_string() +
      "，水平 " +
      history_fmt(contrast) +
      spacing +
      session_text
    }
    None => "未记录"
  }
}

///|
fn history_attempt_presentation_text(
  session : HistorySession,
  attempt : TrialAttempt,
) -> String {
  let plan = attempt.plan_snapshot
  let target = if attempt.target == First { "时段 1" } else { "时段 2" }
  match plan {
    Some(plan) =>
      match (plan.moving, plan.crowding, plan.triplet, plan.clear_stimulus) {
        (Some(condition), _, _, _) =>
          "方向 " +
          moving_direction_name(condition.direction) +
          " · 偏移 " +
          history_fmt(condition.shift_deg) +
          "° · 对比度 " +
          history_fmt(condition.contrast) +
          " · 朝向 " +
          condition.axis
        (_, Some(condition), _, _) =>
          "中心 E 开口 " +
          crowding_opening_name(condition.opening) +
          " · 对比度 " +
          history_fmt(condition.contrast) +
          " · 视标 " +
          history_fmt(condition.letter_size_deg) +
          "° · 中心距 " +
          history_fmt(condition.center_spacing_deg) +
          "° · 目标 " +
          target
        (_, _, Some(condition), _) => {
          let spacing = match condition.spacing {
            Some(distance) =>
              " · 侧翼中心距 " +
              history_fmt(distance.value) +
              " " +
              distance.unit +
              "（" +
              history_fmt(distance.center_to_flanker_deg) +
              "°）"
            None => " · 无侧翼"
          }
          "目标 " +
          target +
          " · 水平 " +
          history_fmt(plan.contrast) +
          spacing +
          " · 协议 " +
          condition.protocol.id()
        }
        (_, _, _, Some(stimulus)) =>
          "固定参考 " +
          history_fmt(stimulus.reference_contrast) +
          " · 时段 1 " +
          history_fmt(stimulus.first_contrast) +
          " · 时段 2 " +
          history_fmt(stimulus.second_contrast) +
          " · Δ " +
          history_fmt(plan.contrast) +
          " · 目标 " +
          target
        _ =>
          "目标 " +
          target +
          " · 水平 " +
          history_fmt(plan.contrast) +
          (match session.frequency_cpd {
            Some(freq) => " · " + history_fmt(freq) + " cpd"
            None => ""
          })
      }
    None =>
      "目标 " +
      target +
      " · 水平 " +
      history_fmt(attempt.contrast) +
      "（旧记录不含完整计划快照）"
  }
}

///|
fn history_calibration_detail(cal : AttemptCalibration) -> String {
  "卡宽 " +
  history_fmt(cal.card_mm) +
  " mm 对应 " +
  history_fmt(cal.card_buffer_px) +
  " 缓冲像素 · 视距 " +
  history_fmt(cal.distance_mm) +
  " mm · 页面 " +
  history_fmt(cal.width_css_px) +
  "×" +
  history_fmt(cal.height_css_px) +
  " CSS px · 缓冲 " +
  cal.width_buffer_px.to_string() +
  "×" +
  cal.height_buffer_px.to_string() +
  " px"
}

///|
fn history_staircase_path(
  markers : Array[StaircaseMarker],
  axis : ChartAxis,
) -> String {
  if markers.is_empty() {
    return ""
  }
  let count = markers.length()
  let spacing = if count > 1 {
    (history_plot_right - history_plot_left) / (count - 1).to_double()
  } else {
    80.0
  }
  let x_at = (index : Int32) => {
    if count <= 1 {
      (history_plot_left + history_plot_right) / 2.0
    } else {
      history_plot_left +
      (history_plot_right - history_plot_left) *
      index.to_double() /
      (count - 1).to_double()
    }
  }
  let y_at = (value : Double) => {
    history_plot_top +
    (1.0 - history_axis_fraction(axis, value)) *
    (history_plot_bottom - history_plot_top)
  }
  let first = markers[0]
  let mut d = "M " +
    history_coord(x_at(0)) +
    " " +
    history_coord(y_at(first.level))
  for index, marker in markers {
    let x = x_at(index)
    let y = y_at(marker.level)
    if index + 1 < count {
      let next_x = x_at(index + 1)
      if history_class_is_valid(marker.trial_class) {
        match marker.after_level {
          Some(after) => {
            let changed = (after - marker.level).abs() > 1.0e-12
            if changed {
              let mid = (x + next_x) / 2.0
              let after_y = y_at(after)
              d = d +
                " L " +
                history_coord(mid) +
                " " +
                history_coord(y) +
                " L " +
                history_coord(mid) +
                " " +
                history_coord(after_y) +
                " L " +
                history_coord(next_x) +
                " " +
                history_coord(after_y)
            } else {
              d = d + " L " + history_coord(next_x) + " " + history_coord(y)
            }
          }
          None => d = d + " L " + history_coord(next_x) + " " + history_coord(y)
        }
      } else {
        d = d + " L " + history_coord(next_x) + " " + history_coord(y)
      }
    } else if history_class_is_valid(marker.trial_class) {
      match marker.after_level {
        Some(after) if (after - marker.level).abs() > 1.0e-12 => {
          let tail = (spacing * 0.35).min(history_plot_right - x)
          if tail > 1.0 {
            let after_y = y_at(after)
            d = d +
              " L " +
              history_coord(x + tail / 2.0) +
              " " +
              history_coord(y) +
              " L " +
              history_coord(x + tail / 2.0) +
              " " +
              history_coord(after_y) +
              " L " +
              history_coord(x + tail) +
              " " +
              history_coord(after_y)
          }
        }
        _ => ()
      }
    }
  }
  d
}

///|
fn history_svg_marker(
  marker : StaircaseMarker,
  x : Double,
  y : Double,
) -> @svg.Svg {
  let cx = @double.round(x).to_int()
  let cy = @double.round(y).to_int()
  let label = "尝试 " +
    marker.attempt_id.to_string() +
    " · 题 " +
    marker.plan_id.to_string() +
    " · " +
    marker.trial_class.label() +
    " · 呈现水平 " +
    history_fmt(marker.level) +
    (match marker.after_level {
      Some(value) => " → " + history_fmt(value)
      None => ""
    }) +
    (if marker.reversal { " · 反转" } else { "" })
  ignore(label)
  let attrs = @svg.Attrs::build()
    .data_set("role", "staircase-point")
    .data_set("attempt", marker.attempt_id.to_string())
    .data_set("plan", marker.plan_id.to_string())
    .data_set("x", marker.x_index.to_string())
    .data_set("level", history_fmt(marker.level))
    .data_set(
      "after",
      match marker.after_level {
        Some(value) => history_fmt(value)
        None => ""
      },
    )
    .data_set("kind", history_class_key(marker.trial_class))
    .data_set("reversal", marker.reversal.to_string())
    .data_set("invalid-reason", marker.invalid_reason)
    .data_set("calibration-epoch", marker.calibration_epoch.to_string())
  let shape : @svg.Svg = match marker.trial_class {
    ClassCorrect =>
      @svg.circle(
        cx~,
        cy~,
        r=5,
        class="history-mark history-mark-correct",
        attrs~,
      )
    ClassIncorrect =>
      @svg.rect(
        x=cx - 5,
        y=cy - 5,
        width=10,
        height=10,
        rx=1,
        class="history-mark history-mark-incorrect",
        attrs~,
      )
    ClassInvalid =>
      @svg.polygon(
        points=[(cx, cy - 7), (cx + 7, cy), (cx, cy + 7), (cx - 7, cy)],
        class="history-mark history-mark-invalid",
        attrs~,
      )
    ClassOpen =>
      @svg.polygon(
        points=[(cx, cy - 7), (cx + 7, cy + 5), (cx - 7, cy + 5)],
        class="history-mark history-mark-open",
        attrs~,
      )
    ClassUnknown =>
      @svg.circle(
        cx~,
        cy~,
        r=5,
        class="history-mark history-mark-unknown",
        attrs~,
      )
  }
  if marker.reversal {
    @svg.g(class="history-reversal-marker", [
      @svg.circle(cx~, cy~, r=9, class="history-reversal-ring"),
      @svg.svg_text(x=cx, y=cy - 13, text="R", class="history-reversal-text"),
      shape,
    ])
  } else {
    shape
  }
}

///|
fn history_staircase_svg(
  session : HistorySession,
  data : StaircaseData,
  log_scale : Bool,
) -> @rabbita.Html {
  let values : Array[Double] = []
  for marker in data.markers {
    values.push(marker.level)
    match marker.after_level {
      Some(value) => values.push(value)
      None => ()
    }
  }
  match data.threshold {
    Some(value) => values.push(value)
    None => ()
  }
  let axis = history_axis(values, log_scale)
  let use_log = axis.log
  let count = data.markers.length()
  let x_at = (index : Int32) => {
    if count <= 1 {
      (history_plot_left + history_plot_right) / 2.0
    } else {
      history_plot_left +
      (history_plot_right - history_plot_left) *
      index.to_double() /
      (count - 1).to_double()
    }
  }
  let y_at = (value : Double) => {
    history_plot_top +
    (1.0 - history_axis_fraction(axis, value)) *
    (history_plot_bottom - history_plot_top)
  }
  let children : Array[@svg.Svg] = []
  for tick in axis.ticks {
    let y = @double.round(y_at(tick)).to_int()
    children.push(
      @svg.line(
        x1=@double.round(history_plot_left).to_int(),
        y1=y,
        x2=@double.round(history_plot_right).to_int(),
        y2=y,
        class="history-grid-line",
      ),
    )
    children.push(
      @svg.svg_text(
        x=@double.round(history_plot_left - 8.0).to_int(),
        y=y + 4,
        text=history_axis_value_text(tick),
        class="history-axis-label",
        attrs=@svg.Attrs::build().text_anchor("end"),
      ),
    )
  }
  children.push(
    @svg.line(
      x1=@double.round(history_plot_left).to_int(),
      y1=@double.round(history_plot_top).to_int(),
      x2=@double.round(history_plot_left).to_int(),
      y2=@double.round(history_plot_bottom).to_int(),
      class="history-axis-line",
    ),
  )
  children.push(
    @svg.line(
      x1=@double.round(history_plot_left).to_int(),
      y1=@double.round(history_plot_bottom).to_int(),
      x2=@double.round(history_plot_right).to_int(),
      y2=@double.round(history_plot_bottom).to_int(),
      class="history-axis-line",
    ),
  )
  children.push(
    @svg.svg_text(
      x=4,
      y=16,
      text="Y：" +
        history_unit_label(data.unit) +
        (if use_log { "（log10）" } else { "（线性）" }),
      class="history-axis-title",
    ),
  )
  children.push(
    @svg.svg_text(
      x=@double.round((history_plot_left + history_plot_right) / 2.0).to_int(),
      y=292,
      text="尝试序号（纵轴为该次尝试呈现的阶梯水平；无效不推进）",
      class="history-axis-title",
      attrs=@svg.Attrs::build().text_anchor("middle"),
    ),
  )
  let step = if count <= 12 { 1 } else { count / 12 + 1 }
  for index, marker in data.markers {
    if index % step == 0 || index + 1 == count {
      let x = @double.round(x_at(index)).to_int()
      children.push(
        @svg.line(
          x1=x,
          y1=@double.round(history_plot_bottom).to_int(),
          x2=x,
          y2=@double.round(history_plot_bottom + 4.0).to_int(),
          class="history-axis-line",
        ),
      )
      children.push(
        @svg.svg_text(
          x~,
          y=@double.round(history_plot_bottom + 18.0).to_int(),
          text=marker.x_index.to_string(),
          class="history-axis-label",
          attrs=@svg.Attrs::build().text_anchor("middle"),
        ),
      )
    }
  }
  match data.threshold {
    Some(value) => {
      let y = @double.round(y_at(value)).to_int()
      children.push(
        @svg.line(
          x1=@double.round(history_plot_left).to_int(),
          y1=y,
          x2=@double.round(history_plot_right).to_int(),
          y2=y,
          class="history-threshold-line",
          attrs=@svg.Attrs::build()
            .data_set("role", "threshold-line")
            .data_set("threshold", history_fmt(value))
            .data_set("unit", data.unit),
        ),
      )
      children.push(
        @svg.svg_text(
          x=@double.round(history_plot_right - 2.0).to_int(),
          y=y - 6,
          text="阈值 " + history_fmt(value),
          class="history-threshold-label",
          attrs=@svg.Attrs::build()
            .text_anchor("end")
            .data_set("role", "threshold-label")
            .data_set("threshold", history_fmt(value)),
        ),
      )
    }
    None => ()
  }
  let path_d = history_staircase_path(data.markers, axis)
  if !path_d.is_empty() {
    children.push(
      @svg.path(
        d=path_d,
        class="history-staircase-path",
        attrs=@svg.Attrs::build()
          .data_set("role", "staircase-path")
          .data_set("scale", if use_log { "log" } else { "linear" })
          .data_set("path", path_d),
      ),
    )
  }
  for index, marker in data.markers {
    let x = x_at(index)
    let y = y_at(marker.level)
    if marker.reversal {
      let xi = @double.round(x).to_int()
      children.push(
        @svg.line(
          x1=xi,
          y1=@double.round(history_plot_top).to_int(),
          x2=xi,
          y2=@double.round(history_plot_bottom).to_int(),
          class="history-reversal-guide",
        ),
      )
    }
    children.push(history_svg_marker(marker, x, y))
  }
  let threshold_note = if data.threshold is Some(_) {
    "含有效阈值参考线。"
  } else {
    "无有效阈值，不绘制阈值线。"
  }
  let aria = "阶梯变化曲线：" +
    session.protocol_label +
    "，共 " +
    count.to_string() +
    " 次尝试，" +
    threshold_note
  @svg.svg(
    id="staircase-chart",
    class="history-chart",
    view_box="0 0 \{history_chart_width} \{history_chart_height}",
    xmlns="http://www.w3.org/2000/svg",
    attrs=@svg.Attrs::build()
      .data_set("session-id", session.id)
      .data_set("scale", if use_log { "log" } else { "linear" })
      .data_set(
        "threshold",
        match data.threshold {
          Some(value) => history_fmt(value)
          None => ""
        },
      )
      .data_set("marker-count", count.to_string()),
    {
      let titled : Array[@svg.Svg] = [@svg.title([@svg.text(aria)])]
      for child in children {
        titled.push(child)
      }
      titled
    },
  )
}

///|
fn history_staircase_table(data : StaircaseData) -> @rabbita.Html {
  let rows : Array[@rabbita.Html] = []
  for marker in data.markers {
    rows.push(
      @html.tr([
        @html.td(marker.attempt_id.to_string()),
        @html.td(marker.plan_id.to_string()),
        @html.td(history_fmt(marker.level)),
        @html.td(
          match marker.after_level {
            Some(value) => history_fmt(value)
            None => "—"
          },
        ),
        @html.td(marker.trial_class.label()),
        @html.td(marker.answer_text),
        @html.td(if marker.reversal { "是" } else { "否" }),
        @html.td(
          if marker.invalid_reason.is_empty() {
            "—"
          } else {
            history_reason_text(marker.invalid_reason)
          },
        ),
        @html.td(marker.calibration_epoch.to_string()),
        @html.td(marker.step_text),
      ]),
    )
  }
  @html.details(id="staircase-data", [
    @html.summary("查看阶梯数据表（可访问文本）"),
    @html.div(class="history-table-wrap", [
      @html.table(id="staircase-table", class="history-table", [
        @html.caption(
          "纵轴为每次尝试呈现的阶梯水平；无效与未结算尝试不推进阶梯。",
        ),
        @html.thead([
          @html.tr([
            @html.th("尝试"),
            @html.th("题号"),
            @html.th("呈现水平"),
            @html.th("有效后水平"),
            @html.th("结果"),
            @html.th("作答"),
            @html.th("反转"),
            @html.th("无效原因"),
            @html.th("校准批次"),
            @html.th("阶梯变化"),
          ]),
        ]),
        @html.tbody(rows),
      ]),
    ]),
  ])
}

///|
fn history_time_tick_label(ms : Double, span_ms : Double) -> String {
  let text = history_datetime_text(ms)
  if text.char_length() < 16 {
    return text
  }
  if span_ms < 7.0 * 86_400_000.0 {
    text[5:16].to_owned()
  } else if span_ms < 180.0 * 86_400_000.0 {
    text[5:10].to_owned()
  } else {
    text[0:10].to_owned()
  }
}

///|
fn history_time_step_ms(span : Double) -> Double {
  let hour = 3_600_000.0
  let day = 86_400_000.0
  let rough = span / 4.0
  let candidates = [
    hour,
    2.0 * hour,
    3.0 * hour,
    6.0 * hour,
    12.0 * hour,
    day,
    2.0 * day,
    7.0 * day,
    14.0 * day,
    30.0 * day,
    90.0 * day,
    180.0 * day,
    365.0 * day,
  ]
  for candidate in candidates {
    if candidate >= rough {
      return candidate
    }
  }
  let years = @double.ceil(rough / (365.0 * day))
  years * 365.0 * day
}

///|
fn history_trend_summary_text(group : TrendGroup) -> String {
  let count = group.points.length()
  if count == 1 {
    let point = group.points[0]
    let ms = point.effective_time_ms.unwrap_or(0.0)
    "单点记录：精确阈值 " +
    history_fmt(point.threshold) +
    " " +
    history_unit_label(point.unit) +
    "（记录 " +
    point.session_id +
    "，时间 " +
    history_datetime_text(ms) +
    "）。图已按容器宽度适宽显示，不连接其他记录、不补缺失点；完整字段见下方「查看趋势数据表」。"
  } else {
    let first = group.points[0]
    let last = group.points[count - 1]
    "该组 " +
    count.to_string() +
    " 个有效阈值点；图表可横向滚动，聚焦图表后按 ← / → 或 Home / End 查看两端。密集点标签自动抽稀以避免重叠，完整数值见下方数据表。首点 " +
    history_fmt(first.threshold) +
    " " +
    history_unit_label(first.unit) +
    "（" +
    first.session_id +
    "），末点 " +
    history_fmt(last.threshold) +
    " " +
    history_unit_label(last.unit) +
    "（" +
    last.session_id +
    "）；完整数值见下方「查看趋势数据表」。"
  }
}

///|
fn history_trend_single_svg(
  group : TrendGroup,
  log_scale : Bool,
) -> @rabbita.Html {
  let point = group.points[0]
  let value = point.threshold
  let axis = history_axis([value], log_scale)
  let use_log = axis.log
  let left = 64.0
  let right = 344.0
  let top = 34.0
  let bottom = 176.0
  let y_at = (value : Double) => {
    top + (1.0 - history_axis_fraction(axis, value)) * (bottom - top)
  }
  let children : Array[@svg.Svg] = []
  for tick in axis.ticks {
    let y = @double.round(y_at(tick)).to_int()
    children.push(
      @svg.line(
        x1=@double.round(left).to_int(),
        y1=y,
        x2=@double.round(right).to_int(),
        y2=y,
        class="history-grid-line",
      ),
    )
    children.push(
      @svg.svg_text(
        x=@double.round(left - 8.0).to_int(),
        y=y + 4,
        text=history_axis_value_text(tick),
        class="history-axis-label",
        attrs=@svg.Attrs::build().text_anchor("end"),
      ),
    )
  }
  let cx = @double.round((left + right) / 2.0).to_int()
  children.push(
    @svg.line(
      x1=cx,
      y1=@double.round(top).to_int(),
      x2=cx,
      y2=@double.round(bottom).to_int(),
      class="history-grid-line",
    ),
  )
  children.push(
    @svg.line(
      x1=cx,
      y1=@double.round(top).to_int(),
      x2=cx,
      y2=@double.round(bottom).to_int(),
      class="history-axis-line",
    ),
  )
  children.push(
    @svg.line(
      x1=@double.round(left).to_int(),
      y1=@double.round(bottom).to_int(),
      x2=@double.round(right).to_int(),
      y2=@double.round(bottom).to_int(),
      class="history-axis-line",
    ),
  )
  children.push(
    @svg.svg_text(
      x=4,
      y=16,
      text="Y：阈值" + (if use_log { "（log10）" } else { "（线性）" }),
      class="history-axis-title",
    ),
  )
  let ms = point.effective_time_ms.unwrap_or(0.0)
  children.push(
    @svg.svg_text(
      x=cx,
      y=@double.round(bottom + 18.0).to_int(),
      text=history_datetime_text(ms),
      class="history-axis-label",
      attrs=@svg.Attrs::build().text_anchor("middle"),
    ),
  )
  children.push(
    @svg.svg_text(
      x=cx,
      y=212,
      text="单点记录 · 时间（UTC）",
      class="history-axis-title",
      attrs=@svg.Attrs::build().text_anchor("middle"),
    ),
  )
  let cy = @double.round(y_at(value)).to_int()
  let point_attrs = @svg.Attrs::build()
    .data_set("role", "trend-point")
    .data_set("session-id", point.session_id)
    .data_set("group", group.key)
    .data_set("time", history_coord(ms))
    .data_set("threshold", history_fmt(value))
    .data_set("unit", point.unit)
    .data_set(
      "log10-sd",
      match point.log10_sd {
        Some(sd) => history_fmt(sd)
        None => ""
      },
    )
  children.push(
    @svg.circle(cx~, cy~, r=6, class="history-trend-point", attrs=point_attrs),
  )
  children.push(
    @svg.svg_text(
      x=cx,
      y=cy - 12,
      text=history_fmt(value) + " " + history_unit_short(point.unit),
      class="history-point-label",
      attrs=@svg.Attrs::build().text_anchor("middle"),
    ),
  )
  let aria = "单点趋势图：" +
    group.label +
    "，共 1 个有效阈值点，阈值 " +
    history_fmt(value) +
    " " +
    history_unit_label(point.unit) +
    "。"
  @svg.svg(
    id="trend-chart",
    class="history-chart history-chart-single",
    view_box="0 0 360 220",
    xmlns="http://www.w3.org/2000/svg",
    attrs=@svg.Attrs::build()
      .data_set("role", "trend-chart")
      .data_set("group", group.key)
      .data_set("scale", if use_log { "log" } else { "linear" })
      .data_set("point-count", "1")
      .data_set("single", "true"),
    {
      let titled : Array[@svg.Svg] = [@svg.title([@svg.text(aria)])]
      for child in children {
        titled.push(child)
      }
      titled
    },
  )
}

///|
fn history_trend_svg(group : TrendGroup, log_scale : Bool) -> @rabbita.Html {
  let values : Array[Double] = []
  let times : Array[Double] = []
  for point in group.points {
    values.push(point.threshold)
    times.push(point.effective_time_ms.unwrap_or(0.0))
  }
  let axis = history_axis(values, log_scale)
  let use_log = axis.log
  let left = 72.0
  let right = history_plot_right
  let top = history_plot_top
  let bottom = history_plot_bottom
  let mut min_t = times[0]
  let mut max_t = times[0]
  for time in times {
    min_t = min_t.min(time)
    max_t = max_t.max(time)
  }
  let span = max_t - min_t
  let pad = if span == 0.0 { 43_200_000.0 } else { span * 0.06 }
  let x_min = min_t - pad
  let x_max = max_t + pad
  let x_at = (ms : Double) => {
    if x_max == x_min {
      (left + right) / 2.0
    } else {
      left + (right - left) * (ms - x_min) / (x_max - x_min)
    }
  }
  let y_at = (value : Double) => {
    top + (1.0 - history_axis_fraction(axis, value)) * (bottom - top)
  }
  let children : Array[@svg.Svg] = []
  for tick in axis.ticks {
    let y = @double.round(y_at(tick)).to_int()
    children.push(
      @svg.line(
        x1=@double.round(left).to_int(),
        y1=y,
        x2=@double.round(right).to_int(),
        y2=y,
        class="history-grid-line",
      ),
    )
    children.push(
      @svg.svg_text(
        x=@double.round(left - 8.0).to_int(),
        y=y + 4,
        text=history_axis_value_text(tick),
        class="history-axis-label",
        attrs=@svg.Attrs::build().text_anchor("end"),
      ),
    )
  }
  let tick_span = if span > 0.0 { span } else { 86_400_000.0 }
  let tick_step = history_time_step_ms(x_max - x_min)
  let mut time_ticks : Array[Double] = []
  let mut tick_value = @double.ceil(x_min / tick_step) * tick_step
  while tick_value <= x_max && time_ticks.length() < 10 {
    time_ticks.push(tick_value)
    tick_value += tick_step
  }
  if time_ticks.length() < 2 {
    time_ticks = [
      x_min + (x_max - x_min) * 0.2,
      x_min + (x_max - x_min) * 0.5,
      x_min + (x_max - x_min) * 0.8,
    ]
  }
  for index, ms in time_ticks {
    let x = @double.round(x_at(ms)).to_int()
    children.push(
      @svg.line(
        x1=x,
        y1=@double.round(top).to_int(),
        x2=x,
        y2=@double.round(bottom).to_int(),
        class="history-grid-line",
      ),
    )
    children.push(
      @svg.line(
        x1=x,
        y1=@double.round(bottom).to_int(),
        x2=x,
        y2=@double.round(bottom + 4.0).to_int(),
        class="history-axis-line",
      ),
    )
    let anchor = if index == 0 {
      "start"
    } else if index + 1 == time_ticks.length() {
      "end"
    } else {
      "middle"
    }
    children.push(
      @svg.svg_text(
        x~,
        y=@double.round(bottom + 18.0).to_int(),
        text=history_time_tick_label(ms, tick_span),
        class="history-axis-label",
        attrs=@svg.Attrs::build().text_anchor(anchor),
      ),
    )
  }
  children.push(
    @svg.line(
      x1=@double.round(left).to_int(),
      y1=@double.round(top).to_int(),
      x2=@double.round(left).to_int(),
      y2=@double.round(bottom).to_int(),
      class="history-axis-line",
    ),
  )
  children.push(
    @svg.line(
      x1=@double.round(left).to_int(),
      y1=@double.round(bottom).to_int(),
      x2=@double.round(right).to_int(),
      y2=@double.round(bottom).to_int(),
      class="history-axis-line",
    ),
  )
  children.push(
    @svg.svg_text(
      x=4,
      y=16,
      text="Y：阈值" + (if use_log { "（log10）" } else { "（线性）" }),
      class="history-axis-title",
    ),
  )
  children.push(
    @svg.svg_text(
      x=@double.round((left + right) / 2.0).to_int(),
      y=292,
      text="时间（UTC；旧记录无实验时间时使用归档时间）",
      class="history-axis-title",
      attrs=@svg.Attrs::build().text_anchor("middle"),
    ),
  )
  if group.points.length() >= 2 {
    let d = StringBuilder()
    let mut first = true
    for point in group.points {
      let ms = point.effective_time_ms.unwrap_or(0.0)
      let x = x_at(ms)
      let y = y_at(point.threshold)
      if first {
        d.write_string("M " + history_coord(x) + " " + history_coord(y))
        first = false
      } else {
        d.write_string(" L " + history_coord(x) + " " + history_coord(y))
      }
    }
    children.push(
      @svg.path(
        d=d.to_string(),
        class="history-trend-line",
        attrs=@svg.Attrs::build()
          .data_set("role", "trend-path")
          .data_set("group", group.key)
          .data_set("scale", if use_log { "log" } else { "linear" }),
      ),
    )
  }
  let placed_label_x : Array[Double] = []
  for point in group.points {
    let ms = point.effective_time_ms.unwrap_or(0.0)
    let x = x_at(ms)
    let y = y_at(point.threshold)
    let cx = @double.round(x).to_int()
    let cy = @double.round(y).to_int()
    let attrs = @svg.Attrs::build()
      .data_set("role", "trend-point")
      .data_set("session-id", point.session_id)
      .data_set("group", group.key)
      .data_set("time", history_coord(ms))
      .data_set("threshold", history_fmt(point.threshold))
      .data_set(
        "log10-sd",
        match point.log10_sd {
          Some(value) => history_fmt(value)
          None => ""
        },
      )
    children.push(
      @svg.circle(cx~, cy~, r=5, class="history-trend-point", attrs~),
    )
    let mut label_allowed = true
    for previous in placed_label_x {
      if (x - previous).abs() < 76.0 {
        label_allowed = false
      }
    }
    if label_allowed {
      placed_label_x.push(x)
      children.push(
        @svg.svg_text(
          x=cx,
          y=cy - 10,
          text=history_fmt(point.threshold),
          class="history-point-label",
          attrs=@svg.Attrs::build().text_anchor("middle"),
        ),
      )
    }
  }
  let aria = "多次实验趋势图：" +
    group.label +
    "，共 " +
    group.points.length().to_string() +
    " 个有效阈值点。"
  @svg.svg(
    id="trend-chart",
    class="history-chart",
    view_box="0 0 \{history_chart_width} \{history_chart_height}",
    xmlns="http://www.w3.org/2000/svg",
    attrs=@svg.Attrs::build()
      .data_set("role", "trend-chart")
      .data_set("group", group.key)
      .data_set("scale", if use_log { "log" } else { "linear" })
      .data_set("point-count", group.points.length().to_string()),
    {
      let titled : Array[@svg.Svg] = [@svg.title([@svg.text(aria)])]
      for child in children {
        titled.push(child)
      }
      titled
    },
  )
}

///|
fn history_trend_table(group : TrendGroup) -> @rabbita.Html {
  let rows : Array[@rabbita.Html] = []
  for point in group.points {
    let ms = point.effective_time_ms.unwrap_or(0.0)
    rows.push(
      @html.tr(title=point.protocol_label + " · " + point.condition_summary, [
        @html.td(class="history-table-id", point.session_id),
        @html.td(class="history-table-time", history_datetime_text(ms)),
        @html.td(class="history-table-num", history_fmt(point.threshold)),
        @html.td(
          class="history-table-status",
          match point.status {
            CompletedStatus => "已完成"
            UserStoppedStatus => "主动停止"
            InterruptedStatus => "已中断"
            InProgressStatus => "进行中"
            _ => "尚未开始"
          },
        ),
        @html.td(
          class="history-table-num",
          match point.log10_sd {
            Some(value) => history_fmt(value)
            None => "—"
          },
        ),
        @html.td(class="history-table-note", point.time_note),
      ]),
    )
  }
  let row_count = group.points.length()
  @html.details(id="trend-data", [
    @html.summary("查看趋势数据表"),
    @html.div(class="history-table-caption-block", [
      @html.strong(
        id="trend-table-caption",
        class="history-table-caption",
        group.label,
      ),
      @html.span(
        class="history-table-caption-meta",
        "趋势数据表 · " + row_count.to_string() + " 行",
      ),
    ]),
    @html.p(
      id="trend-table-hint",
      class="history-table-hint",
      attrs=@html.Attrs::build().data_set("role", "table-scroll-hint"),
      "表格可横向滚动；聚焦表格后按 ← / →、Home / End 查看左右两端，按 ↑ / ↓ 竖向滚动页面。",
    ),
    @html.div(
      class="history-table-wrap history-table-wrap-scroll",
      attrs=@html.Attrs::build()
        .attribute("tabindex", "0")
        .role("group")
        .aria_label(
          "趋势数据表可横向滚动。聚焦后按左右方向键滚动，按 Home 或 End 跳到左右两端。",
        )
        .attribute("aria-describedby", "trend-table-hint"),
      [
        @html.table(
          id="trend-table",
          class="history-table history-trend-table",
          attrs=@html.Attrs::build()
            .attribute("data-group", group.key)
            .attribute("aria-labelledby", "trend-table-caption")
            .attribute("aria-describedby", "trend-table-hint"),
          [
            @html.thead([
              @html.tr([
                @html.th("记录 ID"),
                @html.th("时间（UTC）"),
                @html.th("阈值"),
                @html.th("状态"),
                @html.th("log10_sd"),
                @html.th("时间依据"),
              ]),
            ]),
            @html.tbody(rows),
          ],
        ),
      ],
    ),
  ])
}

///|
fn history_compare_svg(
  group : ComparisonGroup,
  log_scale : Bool,
) -> @rabbita.Html {
  let values : Array[Double] = []
  let mut max_value = 0.0
  for item in group.items {
    values.push(item.threshold)
    max_value = max_value.max(item.threshold)
  }
  let axis = if log_scale && values.every(value => value > 0.0) {
    history_axis(values, true)
  } else {
    history_axis([0.0, max_value * 1.08], false)
  }
  let height = 110 + group.items.length() * 46
  let left = 280.0
  let right = 720.0
  let top = 40.0
  let bottom = (height - 58).to_double()
  let row_height = if group.items.is_empty() {
    40.0
  } else {
    (bottom - top) / group.items.length().to_double()
  }
  let bar_height = (row_height * 0.5).min(24.0).max(10.0)
  let x_at = (value : Double) => {
    left + (right - left) * history_axis_fraction(axis, value)
  }
  let children : Array[@svg.Svg] = []
  for tick in axis.ticks {
    let x = @double.round(x_at(tick)).to_int()
    children.push(
      @svg.line(
        x1=x,
        y1=@double.round(top).to_int(),
        x2=x,
        y2=@double.round(bottom).to_int(),
        class="history-grid-line",
      ),
    )
    children.push(
      @svg.svg_text(
        x~,
        y=@double.round(bottom + 18.0).to_int(),
        text=history_axis_value_text(tick),
        class="history-axis-label",
        attrs=@svg.Attrs::build().text_anchor("middle"),
      ),
    )
  }
  children.push(
    @svg.line(
      x1=@double.round(left).to_int(),
      y1=@double.round(top).to_int(),
      x2=@double.round(left).to_int(),
      y2=@double.round(bottom).to_int(),
      class="history-axis-line",
    ),
  )
  children.push(
    @svg.line(
      x1=@double.round(left).to_int(),
      y1=@double.round(bottom).to_int(),
      x2=@double.round(right).to_int(),
      y2=@double.round(bottom).to_int(),
      class="history-axis-line",
    ),
  )
  let unit_text = if group.items.is_empty() {
    ""
  } else {
    history_unit_label(group.items[0].unit)
  }
  children.push(
    @svg.svg_text(
      x=4,
      y=16,
      text="X：阈值" +
        (if axis.log { "（log10）" } else { "（线性，从 0 起）" }) +
        " · " +
        unit_text,
      class="history-axis-title",
    ),
  )
  for index, item in group.items {
    let center_y = top + row_height * (index.to_double() + 0.5)
    let cy = @double.round(center_y).to_int()
    let value_x = x_at(item.threshold)
    let bar_x = @double.round(left).to_int()
    let bar_width = @double.round(value_x - left).to_int().max(1)
    let bar_y = @double.round(center_y - bar_height / 2.0).to_int()
    children.push(
      @svg.svg_text(
        x=@double.round(left - 10.0).to_int(),
        y=cy + 4,
        text=history_shorten(item.condition_label, 34),
        class="history-bar-label",
        attrs=@svg.Attrs::build().text_anchor("end"),
      ),
    )
    children.push(
      @svg.rect(
        x=bar_x,
        y=bar_y,
        width=bar_width,
        height=@double.round(bar_height).to_int(),
        rx=3,
        class="history-bar history-bar-\{(index % 6).to_string()}",
        attrs=@svg.Attrs::build()
          .data_set("role", "compare-bar")
          .data_set("condition-key", item.condition_key)
          .data_set("session-id", item.session_id)
          .data_set("threshold", history_fmt(item.threshold))
          .data_set("unit", item.unit),
      ),
    )
    children.push(
      @svg.svg_text(
        x=@double.round(value_x + 6.0).to_int(),
        y=cy + 4,
        text=history_fmt(item.threshold),
        class="history-bar-value",
      ),
    )
  }
  @svg.svg(
    id="condition-chart",
    class="history-chart",
    view_box="0 0 \{history_chart_width} \{height}",
    xmlns="http://www.w3.org/2000/svg",
    attrs=@svg.Attrs::build()
      .data_set("role", "compare-chart")
      .data_set("group", group.key)
      .data_set("bar-count", group.items.length().to_string()),
    {
      let titled : Array[@svg.Svg] = [
        @svg.title([@svg.text("不同条件并列对照图：" + group.label)]),
      ]
      for child in children {
        titled.push(child)
      }
      titled
    },
  )
}

///|
fn history_compare_table(group : ComparisonGroup) -> @rabbita.Html {
  let rows : Array[@rabbita.Html] = []
  for item in group.items {
    rows.push(
      @html.tr([
        @html.td(item.condition_label),
        @html.td(class="history-table-num", history_fmt(item.threshold)),
        @html.td(history_unit_label(item.unit)),
        @html.td(item.session_id),
      ]),
    )
  }
  @html.details(id="condition-data", [
    @html.summary("查看条件对照数据表"),
    @html.div(class="history-table-wrap", [
      @html.table(id="condition-table", class="history-table", [
        @html.caption(group.label),
        @html.thead([
          @html.tr([
            @html.th("条件"),
            @html.th("阈值"),
            @html.th("单位"),
            @html.th("记录 ID"),
          ]),
        ]),
        @html.tbody(rows),
      ]),
    ]),
  ])
}

///|
fn history_meta_item(label : String, value : String) -> @rabbita.Html {
  @html.div(class="history-meta-item", [@html.dt(label), @html.dd(value)])
}

///|
fn history_summary_cards(
  summary : HistorySummary,
  filtered_count : Int32,
  problem_count : Int32,
) -> @rabbita.Html {
  @html.section(id="history-summary", class="history-summary", [
    @html.div(class="history-stat", [
      @html.dt("总记录"),
      @html.dd(id="history-summary-total", summary.total.to_string()),
    ]),
    @html.div(class="history-stat", [
      @html.dt("有效阈值"),
      @html.dd(
        id="history-summary-threshold",
        summary.with_threshold.to_string(),
      ),
    ]),
    @html.div(class="history-stat", [
      @html.dt("缺失阈值"),
      @html.dd(
        id="history-summary-missing",
        summary.missing_threshold.to_string(),
      ),
    ]),
    @html.div(class="history-stat", [
      @html.dt("已完成"),
      @html.dd(id="history-summary-completed", summary.completed.to_string()),
    ]),
    @html.div(class="history-stat", [
      @html.dt("主动停止"),
      @html.dd(id="history-summary-stopped", summary.user_stopped.to_string()),
    ]),
    @html.div(class="history-stat", [
      @html.dt("中断"),
      @html.dd(
        id="history-summary-interrupted",
        summary.interrupted.to_string(),
      ),
    ]),
    @html.div(class="history-stat", [
      @html.dt("完整 / 演示"),
      @html.dd(
        id="history-summary-kind",
        summary.full.to_string() + " / " + summary.demo.to_string(),
      ),
    ]),
    @html.div(class="history-stat", [
      @html.dt("旧版只读"),
      @html.dd(id="history-summary-legacy", summary.legacy.to_string()),
    ]),
    @html.div(class="history-stat", [
      @html.dt("当前筛选 / 问题"),
      @html.dd(
        id="history-summary-visible",
        filtered_count.to_string() + " / " + problem_count.to_string(),
      ),
    ]),
  ])
}

///|
fn history_filter_control(
  id : String,
  label : String,
  value : String,
  options : Array[(String, String)],
  emit : @cmd.Emit[HistoryMsg],
  make_msg : (String) -> HistoryMsg,
) -> @rabbita.Html {
  let opts : Array[@rabbita.Html] = []
  for option in options {
    opts.push(
      @html.option(value=option.0, selected=option.0 == value, option.1),
    )
  }
  @html.div(class="history-field", [
    @html.label(for_=id, label),
    @html.select(id~, on_change=emit.map(make_msg), opts),
  ])
}

///|
fn history_filters_view(
  sessions : Array[HistorySession],
  filters : HistoryFilters,
  filtered_count : Int32,
  emit : @cmd.Emit[HistoryMsg],
) -> @rabbita.Html {
  let mode_map : Map[String, String] = Map([])
  let protocol_map : Map[String, String] = Map([])
  for session in sessions {
    if mode_map.get(session.mode_id) is None {
      mode_map[session.mode_id] = session.mode_label
    }
    if protocol_map.get(session.protocol_id) is None {
      protocol_map[session.protocol_id] = session.protocol_label
    }
  }
  let mode_options : Array[(String, String)] = [("", "全部模式")]
  let modes : Array[(String, String)] = []
  for key, value in mode_map {
    modes.push((key, value))
  }
  modes.sort_by((a, b) => a.1.compare(b.1))
  for option in modes {
    mode_options.push(option)
  }
  let protocol_options : Array[(String, String)] = [("", "全部协议")]
  let protocols : Array[(String, String)] = []
  for key, value in protocol_map {
    protocols.push((key, value))
  }
  protocols.sort_by((a, b) => a.1.compare(b.1))
  for option in protocols {
    protocol_options.push(option)
  }
  let kind_options = [
    ("", "全部类型"),
    ("full", "完整实验"),
    ("demo", "演示协议"),
    ("legacy", "旧版只读记录"),
  ]
  let status_options = [
    ("", "全部状态"),
    ("completed", "已完成"),
    ("user_stopped", "主动停止"),
    ("interrupted", "已中断"),
    ("in_progress", "进行中"),
  ]
  let invalid_range = !filters.from_date.is_empty() &&
    !filters.to_date.is_empty() &&
    filters.from_date > filters.to_date
  @html.section(
    id="history-filters",
    class="history-filters",
    [
      @html.div(class="history-filters-grid", [
        history_filter_control(
          "filter-mode",
          "训练模式",
          filters.mode_id,
          mode_options,
          emit,
          value => FilterMode(value),
        ),
        history_filter_control(
          "filter-protocol",
          "实验协议",
          filters.protocol_id,
          protocol_options,
          emit,
          value => FilterProtocol(value),
        ),
        history_filter_control(
          "filter-kind",
          "记录类型",
          filters.kind_filter,
          kind_options,
          emit,
          value => FilterKind(value),
        ),
        history_filter_control(
          "filter-status",
          "状态",
          filters.status_filter,
          status_options,
          emit,
          value => FilterStatus(value),
        ),
        @html.div(class="history-field", [
          @html.label(for_="filter-from", "开始日期（UTC）"),
          @html.input(
            id="filter-from",
            input_type=Date,
            value=filters.from_date,
            on_input=emit.map(value => FilterFrom(value)),
          ),
        ]),
        @html.div(class="history-field", [
          @html.label(for_="filter-to", "结束日期（UTC）"),
          @html.input(
            id="filter-to",
            input_type=Date,
            value=filters.to_date,
            on_input=emit.map(value => FilterTo(value)),
          ),
        ]),
        history_filter_control(
          "filter-sort",
          "时间排序",
          if filters.sort_desc {
            "latest"
          } else {
            "earliest"
          },
          [("latest", "最新优先"), ("earliest", "最早优先")],
          emit,
          value => if value == "earliest" { SortEarliest } else { SortLatest },
        ),
      ]),
      @html.div(class="history-filter-actions", [
        @html.button(
          id="filter-clear",
          on_click=emit(ClearFilters),
          "清除筛选",
        ),
        @html.span(
          id="history-count",
          class="history-filter-note",
          attrs=@html.Attrs::build()
            .data_set("visible", filtered_count.to_string())
            .data_set("total", sessions.length().to_string()),
          "当前显示 " +
          filtered_count.to_string() +
          " / " +
          sessions.length().to_string() +
          " 条 · 日期按 UTC；旧记录无绝对实验时间时使用归档时间。",
        ),
      ]),
      ..if invalid_range {
        [
          @html.p(
            id="filter-date-warning",
            class="warning",
            "开始日期晚于结束日期，当前结果为空。",
          ),
        ]
      } else {
        []
      },
    ],
  )
}

///|
fn history_problem_list(problems : Array[HistoryProblem]) -> @rabbita.Html {
  let items : Array[@rabbita.Html] = []
  for problem in problems {
    items.push(
      @html.li([
        @html.strong(problem.title + " · " + problem.key),
        @html.p(problem.detail),
      ]),
    )
  }
  @html.section(
    id="history-problems",
    class="history-problems",
    attrs=@html.Attrs::build().role("alert"),
    [
      @html.h2("记录提示（" + problems.length().to_string() + "）"),
      @html.p(
        "以下问题来自损坏或缺失的记录/索引；原值均保持原状，未被删除或覆盖。",
      ),
      @html.ul(items),
    ],
  )
}

///|
fn history_session_card(
  session : HistorySession,
  selected : Bool,
  emit : @cmd.Emit[HistoryMsg],
) -> @rabbita.Html {
  let time_text = match history_effective_time(session) {
    (Some(ms), note) => history_datetime_text(ms) + " · " + note
    (None, note) => note
  }
  let badges : Array[@rabbita.Html] = [
    @html.span(class="history-badge", session.kind.label()),
    @html.span(
      class="history-badge history-status-" + session.status.key(),
      session.status.label(),
    ),
  ]
  if session.legacy {
    badges.push(
      @html.span(class="history-badge history-badge-legacy", "旧版只读"),
    )
  }
  if session.exploratory {
    badges.push(
      @html.span(class="history-badge history-badge-caution", "探索性估计"),
    )
  }
  if session.origin == "imported" {
    badges.push(
      @html.span(class="history-badge history-badge-imported", "导入只读"),
    )
  }
  @html.article(
    class=if selected { "history-card selected" } else { "history-card" },
    attrs=@html.Attrs::build()
      .attribute("data-session-id", session.id)
      .attribute("data-protocol", session.protocol_id)
      .attribute("data-status", session.status.key())
      .attribute("data-kind", session.kind.key())
      .attribute(
        "data-threshold",
        match session.threshold {
          Some(value) => history_fmt(value)
          None => ""
        },
      ),
    [
      @html.div(class="history-card-head", [
        @html.h3(session.protocol_label),
        @html.div(class="history-badges", badges),
      ]),
      @html.p(
        class="history-card-mode",
        session.mode_label +
        " · 会话 " +
        session.slot +
        " · " +
        session.build_label,
      ),
      @html.p(class="history-card-time", time_text),
      @html.p(class="history-card-condition", session.condition_summary),
      @html.div(
        class="history-card-stats",
        [
          @html.span("有效 " + session.valid_count.to_string()),
          @html.span("错误 " + session.incorrect_count.to_string()),
          @html.span("无效 " + session.invalid_count.to_string()),
          ..if session.open_count > 0 {
            [@html.span("未结算 " + session.open_count.to_string())]
          } else {
            []
          },
          @html.span(
            match session.threshold {
              Some(value) =>
                "阈值 " +
                history_fmt(value) +
                " " +
                history_unit_short(session.threshold_unit)
              None => "无有效阈值"
            },
          ),
        ],
      ),
      @html.p(
        class=if session.threshold is Some(_) {
          "history-card-threshold"
        } else {
          "history-card-threshold missing"
        },
        history_threshold_sentence(session),
      ),
      @html.div(class="history-card-actions", [
        @html.button(
          class="history-detail-button",
          attrs=@html.Attrs::build()
            .attribute("data-session-id", session.id)
            .aria_pressed(selected.to_string()),
          on_click=emit(SelectSession(session.id)),
          if selected {
            "正在查看详情"
          } else {
            "查看详情"
          },
        ),
      ]),
    ],
  )
}

///|
fn history_detail_view(
  session : HistorySession,
  filters : HistoryFilters,
  emit : @cmd.Emit[HistoryMsg],
) -> @rabbita.Html {
  let data = history_staircase_data(session)
  let log_available = data.log_supported
  let use_log = filters.log_scale && log_available
  let threshold_text = history_threshold_sentence(session)
  let meta_items : Array[@rabbita.Html] = [
    history_meta_item("实验时间", history_session_time_detail(session)),
    history_meta_item(
      "协议与版本",
      session.protocol_label +
      " · ID " +
      session.protocol_id +
      (match session.protocol_version {
        Some(version) => " · v" + version.to_string()
        None => ""
      }),
    ),
    history_meta_item(
      "记录类型 / 状态",
      session.kind.label() +
      " · " +
      session.status.label() +
      (if session.legacy { " · 旧版只读" } else { "" }) +
      " · " +
      history_stop_reason_text(session),
    ),
    history_meta_item("空间频率与条件", session.condition_summary),
    history_meta_item("阶梯配置与停止条件", session.config_label),
    history_meta_item(
      "有效 / 错误 / 无效 / 未结算",
      session.valid_count.to_string() +
      " / " +
      session.correct_count.to_string() +
      " / " +
      session.invalid_count.to_string() +
      " / " +
      session.open_count.to_string(),
    ),
    history_meta_item(
      "实际反转次数",
      session.reversal_count.to_string() +
      (match session.used_reversal_count {
        Some(value) => "（估计使用 " + value.to_string() + " 次）"
        None => ""
      }) +
      (match session.bound_hit_count {
        Some(value) => "，边界命中 " + value.to_string() + " 次"
        None => ""
      }),
    ),
    history_meta_item("阈值与单位", threshold_text),
    history_meta_item(
      "log10_sd",
      match session.log10_sd {
        Some(value) => history_fmt(value)
        None =>
          if session.threshold is Some(_) {
            "未提供"
          } else {
            "缺失 · " + session.threshold_reason_text
          }
      },
    ),
    history_meta_item("校准参数", session.calibration_label),
    history_meta_item("Science 来源", session.build_source),
    history_meta_item("归档来源键", session.source_key),
  ]
  if contrast_sensitivity_protocol_applicable(session.trial) {
    meta_items.push(
      history_meta_item(
        "对比敏感度（1/C）",
        contrast_sensitivity_history_text(session),
      ),
    )
  }
  let calibration_rows : Array[@rabbita.Html] = []
  let seen_cal : Map[String, Bool] = Map([])
  for attempt in session.trial.attempts {
    match attempt.calibration {
      Some(cal) => {
        let key = attempt.calibration_epoch.to_string() +
          "|" +
          history_calibration_detail(cal)
        if seen_cal.get(key) is None {
          seen_cal[key] = true
          calibration_rows.push(
            @html.li(
              "校准批次 " +
              attempt.calibration_epoch.to_string() +
              "（尝试记录的 calibration_epoch）：" +
              history_calibration_detail(cal),
            ),
          )
        }
      }
      None => ()
    }
  }
  let calibration_detail = if calibration_rows.is_empty() {
    @html.p(
      "旧记录没有逐次校准字段；不推断当时的观看条件。",
    )
  } else {
    @html.ul(id="calibration-batches", calibration_rows)
  }
  let trial_items : Array[@rabbita.Html] = []
  for attempt in session.trial.attempts {
    let class = history_attempt_class(attempt)
    let response_ms = match
      (attempt.response_started_at, attempt.responded_at) {
      (Some(start), Some(end)) => history_fmt(end - start) + " ms"
      _ => "未记录"
    }
    let calibration = match attempt.calibration {
      Some(cal) =>
        "校准批次 " +
        attempt.calibration_epoch.to_string() +
        " · " +
        history_calibration_detail(cal)
      None => "未记录本次尝试校准参数"
    }
    let detail_rows : Array[@rabbita.Html] = [
      history_meta_item(
        "结果",
        class.label() +
        (if class == ClassInvalid {
          " · " + history_reason_text(history_attempt_reason(attempt))
        } else {
          ""
        }),
      ),
      history_meta_item(
        "呈现参数",
        history_attempt_presentation_text(session, attempt),
      ),
      history_meta_item("回答", history_attempt_answer_text(attempt)),
      history_meta_item(
        "阶梯前",
        history_state_text(attempt.staircase_before),
      ),
      history_meta_item(
        "阶梯后",
        if class == ClassInvalid || class == ClassOpen {
          "未提交（不推进阶梯）"
        } else {
          history_state_text(attempt.staircase_after)
        },
      ),
      history_meta_item("阶梯变化", history_attempt_step_text(attempt)),
      history_meta_item("校准参数", calibration),
      history_meta_item("应答用时", response_ms),
      history_meta_item(
        "计划来源",
        attempt.source.science_package
        .map(artifact => {
          "Science " +
          artifact.version +
          " · " +
          artifact.kind +
          " · ZIP " +
          artifact.sha256
        })
        .unwrap_or(attempt.source.science_revision.unwrap_or("未记录")) +
        " · 算法 " +
        attempt.source.algorithm_version,
      ),
    ]
    trial_items.push(
      @html.li([
        @html.details([
          @html.summary(
            "题 " +
            attempt.plan_id.to_string() +
            " · 尝试 " +
            attempt.id.to_string() +
            " · " +
            class.label() +
            " · " +
            history_attempt_answer_text(attempt),
          ),
          @html.dl(class="history-meta history-trial-meta", detail_rows),
        ]),
      ]),
    )
  }
  @html.aside(
    id="history-detail",
    class="history-detail",
    attrs=@html.Attrs::build()
      .data_set("session-id", session.id)
      .data_set("protocol", session.protocol_id)
      .data_set(
        "threshold",
        match session.threshold {
          Some(value) => history_fmt(value)
          None => ""
        },
      ),
    [
      @html.div(class="history-detail-head", [
        @html.h2(session.protocol_label),
        @html.p(
          class="history-detail-sub",
          "记录 " +
          session.id +
          " · 来源 " +
          (if session.origin == "archive" {
            "归档快照"
          } else if session.origin == "imported" {
            "导入只读记录 · 原存储键 " + session.source_key
          } else {
            "当前检查点"
          }) +
          " · " +
          session.build_label,
        ),
      ]),
      @html.div(
        class="history-badges",
        [
          @html.span(class="history-badge", session.kind.label()),
          @html.span(
            class="history-badge history-status-" + session.status.key(),
            session.status.label(),
          ),
          ..if session.legacy {
            [
              @html.span(
                class="history-badge history-badge-legacy",
                "旧版只读",
              ),
            ]
          } else {
            []
          },
          ..if session.exploratory {
            [
              @html.span(
                class="history-badge history-badge-caution",
                "探索性估计",
              ),
            ]
          } else {
            []
          },
        ],
      ),
      ..if session.exploratory {
        [
          @html.p(
            id="history-exploratory-note",
            class="history-notice warning-text",
            triplet_spacing_experimental_note,
          ),
        ]
      } else {
        []
      },
      @html.dl(class="history-meta", meta_items),
      @html.details(id="calibration-detail", [
        @html.summary("校准批次详情（历史事实）"),
        calibration_detail,
        @html.p(
          class="history-detail-note",
          "说明：逐题校准批次来自 attempts[].calibration 与 attempts[].calibration_epoch；页面运行时的 required_calibration_epoch 只是当前页启动门槛，未用于推断历史试次校准。",
        ),
      ]),
      @html.section(class="history-chart-section", [
        @html.h3("阶梯变化曲线"),
        @html.div(
          class="history-chart-controls",
          [
            @html.button(
              id="scale-toggle",
              disabled=!log_available,
              on_click=emit(ToggleScale),
              if use_log {
                "坐标：对数 log10"
              } else {
                "坐标：线性"
              },
            ),
            ..if !log_available {
              [
                @html.span(
                  class="history-chart-note",
                  "存在非正水平，仅支持线性坐标。",
                ),
              ]
            } else {
              []
            },
          ],
        ),
        @html.div(class="history-legend", [
          @html.span([
            @html.span(class="history-legend-mark correct", "●"),
            @html.span("正确"),
          ]),
          @html.span([
            @html.span(class="history-legend-mark incorrect", "■"),
            @html.span("错误"),
          ]),
          @html.span([
            @html.span(class="history-legend-mark invalid", "◇"),
            @html.span("无效（不推进阶梯）"),
          ]),
          @html.span([
            @html.span(class="history-legend-mark reversal", "R"),
            @html.span("反转位置"),
          ]),
          @html.span([
            @html.span(class="history-legend-mark threshold", "---"),
            @html.span("有效阈值参考线"),
          ]),
        ]),
        @html.p(
          class="history-chart-summary",
          "反转次数 " +
          data.reversal_count.to_string() +
          "；记录水平范围 " +
          history_fmt(data.y_min) +
          "–" +
          history_fmt(data.y_max) +
          "；" +
          data.threshold_label +
          (if data.has_invalid {
            "；存在无效/未结算尝试，阶梯不前进。"
          } else {
            "。"
          }),
        ),
        @html.div(class="history-chart-wrap", [
          history_staircase_svg(session, data, use_log),
        ]),
        history_staircase_table(data),
      ]),
      @html.section(class="history-trials-section", [
        @html.h3("逐题呈现、回答与阶梯变化"),
        @html.ol(id="trial-list", class="history-trial-list", trial_items),
      ]),
      @html.details(id="raw-record", [
        @html.summary("查看原始检查点 JSON"),
        @html.pre(class="history-raw", session.raw),
      ]),
    ],
  )
}

///|
fn history_find_trend_group(
  groups : Array[TrendGroup],
  key : String,
) -> TrendGroup? {
  for group in groups {
    if group.key == key {
      return Some(group)
    }
  }
  None
}

///|
fn history_find_comparison_group(
  groups : Array[ComparisonGroup],
  key : String,
) -> ComparisonGroup? {
  for group in groups {
    if group.key == key {
      return Some(group)
    }
  }
  None
}

///|
fn history_view(
  snapshot : HistorySnapshot,
  filters : HistoryFilters,
  emit : @cmd.Emit[HistoryMsg],
) -> @rabbita.Html {
  let filtered = history_filter_sessions(snapshot.sessions, filters)
  let summary = history_summary(snapshot.sessions, snapshot.problems)
  let trend = history_trend_report(filtered)
  let comparison = history_comparison_report(filtered)
  let mut selected : HistorySession? = None
  for session in snapshot.sessions {
    if session.id == filters.selected_id {
      selected = Some(session)
      break
    }
  }
  let detail_session : HistorySession? = match selected {
    Some(session) => Some(session)
    None => if filtered.is_empty() { None } else { Some(filtered[0]) }
  }
  let selected_id = match detail_session {
    Some(session) => session.id
    None => ""
  }
  let trend_group : TrendGroup? = if trend.groups.is_empty() {
    None
  } else {
    match history_find_trend_group(trend.groups, filters.trend_group) {
      Some(group) => Some(group)
      None => Some(trend.groups[0])
    }
  }
  let trend_key = match trend_group {
    Some(group) => group.key
    None => ""
  }
  let comparison_group : ComparisonGroup? = if comparison.groups.is_empty() {
    None
  } else {
    match
      history_find_comparison_group(comparison.groups, filters.compare_group) {
      Some(group) => Some(group)
      None => Some(comparison.groups[0])
    }
  }
  let comparison_key = match comparison_group {
    Some(group) => group.key
    None => ""
  }
  let list_nodes : Array[@rabbita.Html] = []
  if filtered.is_empty() {
    list_nodes.push(
      @html.div(
        id="history-filter-empty",
        class="history-empty-filter",
        [
          @html.p(
            if snapshot.sessions.is_empty() {
              "还没有可显示的记录。"
            } else {
              "当前筛选条件下没有记录。"
            },
          ),
          ..if !snapshot.sessions.is_empty() {
            [@html.button(on_click=emit(ClearFilters), "清除筛选")]
          } else {
            []
          },
        ],
      ),
    )
  } else {
    for session in filtered {
      list_nodes.push(
        history_session_card(session, session.id == selected_id, emit),
      )
    }
  }
  let trend_selector : Array[@rabbita.Html] = if trend.groups.is_empty() {
    []
  } else {
    let options : Array[@rabbita.Html] = []
    for group in trend.groups {
      options.push(
        @html.option(
          value=group.key,
          selected=group.key == trend_key,
          group.label + "（" + group.points.length().to_string() + " 点）",
        ),
      )
    }
    [
      @html.div(class="history-field history-group-field", [
        @html.label(for_="trend-group", "趋势分组（可比条件）"),
        @html.select(
          id="trend-group",
          on_change=emit.map(value => SelectTrendGroup(value)),
          options,
        ),
      ]),
    ]
  }
  let comparison_selector : Array[@rabbita.Html] = if comparison.groups.is_empty() {
    []
  } else {
    let options : Array[@rabbita.Html] = []
    for group in comparison.groups {
      options.push(
        @html.option(
          value=group.key,
          selected=group.key == comparison_key,
          group.label,
        ),
      )
    }
    [
      @html.div(class="history-field history-group-field", [
        @html.label(for_="compare-group", "条件对照分组"),
        @html.select(
          id="compare-group",
          on_change=emit.map(value => SelectCompareGroup(value)),
          options,
        ),
      ]),
    ]
  }
  let excluded_nodes : Array[@rabbita.Html] = []
  if !trend.excluded.is_empty() {
    let items : Array[@rabbita.Html] = []
    for excluded in trend.excluded {
      items.push(
        @html.li(
          attrs=@html.Attrs::build()
            .data_set("session-id", excluded.session_id)
            .data_set("reason", excluded.reason),
          [@html.strong(excluded.label), @html.span(" · " + excluded.reason)],
        ),
      )
    }
    excluded_nodes.push(
      @html.details(id="trend-excluded", [
        @html.summary(
          "未纳入趋势（" + trend.excluded.length().to_string() + " 条）",
        ),
        @html.ul(items),
      ]),
    )
  }
  let rules_items : Array[@rabbita.Html] = []
  for rule in trend.rules {
    rules_items.push(@html.li(rule))
  }
  let comparison_nodes : Array[@rabbita.Html] = if comparison.groups.is_empty() {
    [
      @html.p(
        id="comparison-empty",
        "当前筛选结果中没有可并列对照的不同条件（需要至少两个共享同记录类型、同单位、同任务类型与同校准条件且有有效阈值的条件）。",
      ),
    ]
  } else {
    match comparison_group {
      Some(group) =>
        [
          @html.div(class="history-chart-wrap", [
            history_compare_svg(group, filters.log_scale),
          ]),
          @html.p(class="history-chart-summary", group.caveat),
          history_compare_table(group),
          @html.details(id="comparison-refused", [
            @html.summary(
              "其余未纳入对照的记录（" +
              comparison.refused.length().to_string() +
              "）",
            ),
            @html.ul(comparison.refused.map(text => @html.li(text))),
          ]),
        ]
      None => []
    }
  }
  @html.main_(
    class="history-page",
    attrs=@html.Attrs::build().data_set(
      "index-corrupt",
      snapshot.index_corrupt.to_string(),
    ),
    [
      @html.header(class="history-header", [
        @html.div([
          @html.small("GaborSight Lab"),
          @html.h1("历史中心 · 长期训练记录"),
        ]),
        @html.nav(class="tools history-nav", [
          @html.a(href="./", escape=true, "返回训练入口"),
        ]),
      ]),
      @html.p(
        class="history-lead",
        "只读汇总本浏览器中的当前检查点与归档快照。每次实验的阈值、缺失原因、校准批次和逐题阶梯变化都来自已保存记录；不同协议、单位、频率或校准条件不会合并成同一条趋势线。",
      ),
      ..if snapshot.problems.is_empty() {
        []
      } else {
        [history_problem_list(snapshot.problems)]
      },
      ..if summary.legacy > 0 {
        [
          @html.p(
            id="history-legacy-notice",
            class="history-notice",
            "检测到 " +
            summary.legacy.to_string() +
            " 条旧版来源记录（只读显示，原检查点与归档原文均未被修改）。",
          ),
        ]
      } else {
        []
      },
      ..if snapshot.sessions.is_empty() && snapshot.problems.is_empty() {
        [
          @html.section(id="history-empty", class="history-empty", [
            @html.h2("尚无历史记录"),
            @html.p(
              "完成并保存一次训练后，记录会出现在此。已有旧检查点若存在，也会在此只读显示或作为损坏记录提示。",
            ),
          ]),
        ]
      } else {
        [
          history_summary_cards(
            summary,
            filtered.length(),
            snapshot.problems.length(),
          ),
          history_filters_view(
            snapshot.sessions,
            filters,
            filtered.length(),
            emit,
          ),
          @html.div(class="history-layout", [
            @html.section(
              class="history-list-panel",
              [
                @html.h2(
                  "记录列表（" + filtered.length().to_string() + "）",
                ),
                ..if filtered.is_empty() {
                  list_nodes
                } else {
                  [@html.div(class="history-list", list_nodes)]
                },
              ],
            ),
            @html.section(class="history-detail-panel", [
              match detail_session {
                Some(session) => history_detail_view(session, filters, emit)
                None =>
                  @html.div(id="history-detail", [
                    @html.h2("单次实验详情"),
                    @html.p(
                      "选择左侧一条记录查看详情、阶梯曲线与逐题参数。",
                    ),
                  ])
              },
            ]),
          ]),
          @html.section(
            id="history-trend",
            class="history-section",
            [
              @html.h2("多次实验趋势与可比性"),
              @html.p(
                class="history-section-note",
                "趋势基于当前筛选结果；只把可比条件相同的记录连成一条线，其余记录明确列入未纳入清单，不补零、不绘制虚假数值。",
              ),
              @html.div(class="history-group-controls", trend_selector),
              ..match trend_group {
                Some(group) => {
                  let single = group.points.length() == 1
                  let chart = if single {
                    history_trend_single_svg(group, filters.log_scale)
                  } else {
                    history_trend_svg(group, filters.log_scale)
                  }
                  let wrap = if single {
                    @html.div(
                      class="history-chart-wrap history-chart-wrap-single",
                      [chart],
                    )
                  } else {
                    @html.div(
                      class="history-chart-wrap history-chart-wrap-scroll",
                      attrs=@html.Attrs::build()
                        .attribute("tabindex", "0")
                        .attribute("role", "group")
                        .aria_label(
                          "趋势图可横向滚动。聚焦后按左右方向键滚动，按 Home 或 End 跳到左右两端。",
                        ),
                      [chart],
                    )
                  }
                  [
                    @html.p(
                      id="trend-caveat",
                      class="history-caveat",
                      group.caveat,
                    ),
                    ..if !single {
                      [
                        @html.p(
                          id="trend-scroll-hint",
                          class="history-chart-hint",
                          attrs=@html.Attrs::build()
                            .data_set("role", "scroll-hint")
                            .data_set("edge-hint", "left-right"),
                          [
                            @html.span(
                              class="history-chart-edge-mark",
                              attrs=@html.Attrs::build().aria_hidden("true"),
                              "←",
                            ),
                            @html.span(
                              "图表可横向滚动查看完整内容；触屏左右滑动，或聚焦图表后按 ← / →、Home / End 到达最左/最右端。",
                            ),
                            @html.span(
                              class="history-chart-edge-mark",
                              attrs=@html.Attrs::build().aria_hidden("true"),
                              "→",
                            ),
                          ],
                        ),
                      ]
                    } else {
                      []
                    },
                    wrap,
                    @html.p(
                      id="trend-chart-summary",
                      class="history-chart-summary",
                      history_trend_summary_text(group),
                    ),
                    history_trend_table(group),
                  ]
                }
                None =>
                  [
                    @html.p(
                      id="trend-empty",
                      "当前筛选结果中没有可用阈值，趋势图不会绘制任何点。",
                    ),
                  ]
              },
              ..excluded_nodes,
              @html.details(id="comparability-rules", open=true, [
                @html.summary("长期趋势可比性规则"),
                @html.ul(rules_items),
              ]),
            ],
          ),
          @html.section(
            id="history-compare",
            class="history-section",
            [
              @html.h2("不同实验条件并列对照"),
              @html.p(
                class="history-section-note",
                "仅在共享同记录类型、同阈值单位、同任务类型与同校准条件时并列展示；协议或空间频率不同只作并列对照，不合并为一条趋势线。不同猜测率任务与不同单位拒绝混合。",
              ),
              @html.div(class="history-group-controls", comparison_selector),
              ..comparison_nodes,
            ],
          ),
        ]
      },
      @html.footer(
        "记录仅保存在本浏览器；本页不导入或清除数据。历史趋势不构成疾病改善或治疗效果结论，三图自适应侧翼间距为探索性估计。",
      ),
    ],
  )
}
