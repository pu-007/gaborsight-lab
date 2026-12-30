///|
priv struct ChartAxis {
  min : Double
  max : Double
  log : Bool
  ticks : Array[Double]
}

///|
priv struct HistorySummary {
  total : Int32
  mut with_threshold : Int32
  mut missing_threshold : Int32
  mut completed : Int32
  mut user_stopped : Int32
  mut interrupted : Int32
  mut demo : Int32
  mut full : Int32
  mut legacy : Int32
}

///|
priv struct CompareBuilder {
  key : String
  label : String
  items : Array[ComparisonItem]
  mut exploratory : Bool
  calibration_missing : Bool
  calibration_varied : Bool
}

///|
fn history_staircase_data(session : HistorySession) -> StaircaseData {
  let flags = history_reversal_flags(session.trial)
  let markers : Array[StaircaseMarker] = []
  let mut min_value = @double.infinity
  let mut max_value = @double.neg_infinity
  let mut has_invalid = false
  let mut reversal_count = 0
  for index, attempt in session.trial.attempts {
    let level = history_attempt_before_level(attempt)
    let after = history_attempt_after_level(attempt)
    let trial_class = history_attempt_class(attempt)
    if trial_class == ClassInvalid || trial_class == ClassOpen {
      has_invalid = true
    }
    let reversal = if index < flags.length() { flags[index] } else { false }
    if reversal {
      reversal_count += 1
    }
    if level.is_finite() {
      min_value = min_value.min(level)
      max_value = max_value.max(level)
    }
    if after is Some(value) && value.is_finite() {
      min_value = min_value.min(value)
      max_value = max_value.max(value)
    }
    markers.push({
      attempt_id: attempt.id,
      plan_id: attempt.plan_id,
      x_index: index + 1,
      level,
      after_level: after,
      trial_class,
      invalid_reason: history_attempt_reason(attempt),
      reversal,
      calibration_epoch: attempt.calibration_epoch,
      answer_text: history_attempt_answer_text(attempt),
      step_text: history_attempt_step_text(attempt),
    })
  }
  let threshold = session.threshold
  match threshold {
    Some(value) => {
      min_value = min_value.min(value)
      max_value = max_value.max(value)
    }
    None => ()
  }
  if !min_value.is_finite() || !max_value.is_finite() {
    min_value = 0.0
    max_value = 1.0
  }
  let log_supported = markers.every(marker => marker.level > 0.0) &&
    markers.every(marker => {
      match marker.after_level {
        Some(value) => value > 0.0
        None => true
      }
    }) &&
    (match threshold {
      Some(value) => value > 0.0
      None => true
    })
  let threshold_label = match threshold {
    Some(value) =>
      "有效阈值 " +
      history_fmt(value) +
      " " +
      history_unit_short(session.threshold_unit)
    None => "无有效阈值：" + session.threshold_reason_text
  }
  {
    markers,
    unit: session.threshold_unit,
    threshold,
    threshold_label,
    reversal_count,
    has_invalid,
    log_supported,
    y_min: min_value,
    y_max: max_value,
  }
}

///|
fn history_algorithm_name(session : HistorySession) -> String {
  match session.trial.staircase {
    Some({ session: Some(record), .. }) => record.algorithm_version
    _ => "no-session"
  }
}

///|
fn history_comparability_key(session : HistorySession) -> String {
  let frequency = match session.frequency_cpd {
    Some(value) => history_fmt(value)
    None => "none"
  }
  let version = match session.protocol_version {
    Some(value) => value.to_string()
    None => "-"
  }
  [
    "kind=" + session.kind.key(),
    "mode=" + session.mode_id,
    "protocol=" + session.protocol_id,
    "version=" + version,
    "unit=" + session.threshold_unit,
    "freq=" + frequency,
    "cal=" + session.calibration_signature,
    "cfg=" + session.config_signature,
    "cond=" + session.condition_signature,
    "algo=" + history_algorithm_name(session),
  ].join(" ‖ ")
}

///|
fn history_calibration_short(session : HistorySession) -> String {
  let mut first : AttemptCalibration? = None
  for attempt in session.trial.attempts {
    if attempt.calibration is Some(_) {
      first = attempt.calibration
      break
    }
  }
  match first {
    Some(cal) => {
      let count : Map[String, Bool] = Map([])
      for attempt in session.trial.attempts {
        match attempt.calibration {
          Some(item) => {
            let key = [
              history_fmt(item.card_buffer_px),
              history_fmt(item.distance_mm),
              history_fmt(item.width_buffer_px.to_double()),
              history_fmt(item.height_buffer_px.to_double()),
            ].join("/")
            count[key] = true
          }
          None => ()
        }
      }
      let suffix = if count.length() > 1 {
        " 等 " + count.length().to_string() + " 组"
      } else {
        ""
      }
      history_fmt(cal.card_buffer_px) +
      " px / " +
      history_fmt(cal.distance_mm) +
      " mm" +
      suffix
    }
    None => "未记录"
  }
}

///|
fn history_task_family(session : HistorySession) -> String {
  if session.mode_id == "moving" {
    "direction_1afc"
  } else if session.mode_id == "crowding_direction" {
    "opening_4afc"
  } else {
    "2ifc"
  }
}

///|
fn history_task_family_label(family : String) -> String {
  match family {
    "direction_1afc" => "方向 1AFC"
    "opening_4afc" => "开口 4AFC"
    _ => "两时段 2IFC"
  }
}

///|
fn history_group_label(session : HistorySession) -> String {
  let freq = match session.frequency_cpd {
    Some(value) => history_fmt(value) + " cpd · "
    None => ""
  }
  session.protocol_label +
  " · " +
  session.kind.label() +
  " · " +
  freq +
  history_unit_label(session.threshold_unit) +
  " · 校准 " +
  history_calibration_short(session)
}

///|
fn history_group_caveat(session : HistorySession) -> String {
  let parts : Array[String] = []
  if session.exploratory {
    parts.push(
      triplet_spacing_experimental_note +
      " 此趋势仅作探索性参考，不构成临床指标。",
    )
  }
  if session.calibration_signature == "missing" {
    parts.push(
      "缺少校准记录，不能与已有校准条件的记录合并。",
    )
  } else if session.calibration_signature.contains("|") {
    parts.push(
      "会话内存在多次校准变化，按完整校准条件集合单独成组。",
    )
  }
  if session.legacy {
    parts.push(
      "包含旧版来源记录；仅在同协议、同配置、同单位与同校准条件下分组。",
    )
  }
  parts.push(
    "同协议、同配置、同单位、同频率与同校准条件可比；缺失阈值的记录不绘制。",
  )
  parts.join(" ")
}

///|
fn history_comparison_differences(
  a : HistorySession,
  b : HistorySession,
) -> Array[String] {
  let reasons : Array[String] = []
  if a.kind != b.kind {
    reasons.push("演示协议与完整实验协议不同")
  }
  if a.protocol_id != b.protocol_id {
    reasons.push("实验协议不同")
  }
  if a.protocol_version != b.protocol_version {
    reasons.push("协议版本不同")
  }
  if a.threshold_unit != b.threshold_unit {
    reasons.push("阈值单位不同")
  }
  if a.frequency_cpd != b.frequency_cpd {
    reasons.push("空间频率不同")
  }
  if a.calibration_signature != b.calibration_signature {
    reasons.push("校准条件不同")
  }
  if a.config_signature != b.config_signature {
    reasons.push("阶梯配置不同")
  }
  if a.condition_signature != b.condition_signature {
    reasons.push("刺激条件不同")
  }
  if history_algorithm_name(a) != history_algorithm_name(b) {
    reasons.push("阶梯算法版本不同")
  }
  reasons
}

///|
fn history_effective_sort_time(session : HistorySession) -> Double {
  match history_effective_time(session) {
    (Some(ms), _) => ms
    _ => 0.0
  }
}

///|
fn history_find_string(values : Array[String], needle : String) -> Int32? {
  for index, value in values {
    if value == needle {
      return Some(index)
    }
  }
  None
}

///|
fn history_trend_report(sessions : Array[HistorySession]) -> TrendReport {
  let excluded : Array[TrendExcluded] = []
  let group_keys : Array[String] = []
  let group_points : Array[Array[TrendPoint]] = []
  let group_labels : Array[String] = []
  let group_caveats : Array[String] = []
  let group_representatives : Array[HistorySession] = []
  let ordered = sessions.copy()
  ordered.sort_by((a, b) => {
    let ta = history_effective_sort_time(a)
    let tb = history_effective_sort_time(b)
    let c = ta.compare(tb)
    if c == 0 {
      a.id.compare(b.id)
    } else {
      c
    }
  })
  for session in ordered {
    match session.threshold {
      None => {
        let reason = "无有效阈值：" + session.threshold_reason_text
        excluded.push({
          session_id: session.id,
          label: history_group_label(session),
          reason,
        })
      }
      Some(value) =>
        match history_effective_time(session) {
          (None, _) =>
            excluded.push({
              session_id: session.id,
              label: history_group_label(session),
              reason: "缺少时间，不能绘制时间趋势",
            })
          (Some(ms), note) => {
            let key = history_comparability_key(session)
            let index = match history_find_string(group_keys, key) {
              Some(index) => index
              None => {
                group_keys.push(key)
                group_points.push([])
                group_labels.push(history_group_label(session))
                group_caveats.push(history_group_caveat(session))
                group_representatives.push(session)
                group_keys.length() - 1
              }
            }
            let differences = history_comparison_differences(
              group_representatives[index],
              session,
            )
            if !differences.is_empty() {
              group_caveats[index] = group_caveats[index] +
                " 组内差异（请复核）：" +
                differences.join("、")
            }
            group_points[index].push({
              session_id: session.id,
              effective_time_ms: Some(ms),
              time_note: note,
              threshold: value,
              unit: session.threshold_unit,
              log10_sd: session.log10_sd,
              status: session.status,
              protocol_label: session.protocol_label,
              condition_summary: session.condition_summary,
            })
          }
        }
    }
  }
  let groups : Array[TrendGroup] = []
  for index, key in group_keys {
    let points = group_points[index]
    points.sort_by((a, b) => {
      match (a.effective_time_ms, b.effective_time_ms) {
        (Some(ta), Some(tb)) => {
          let c = ta.compare(tb)
          if c == 0 {
            a.session_id.compare(b.session_id)
          } else {
            c
          }
        }
        _ => a.session_id.compare(b.session_id)
      }
    })
    groups.push({
      key,
      label: group_labels[index],
      caveat: group_caveats[index],
      points,
    })
  }
  groups.sort_by((a, b) => a.label.compare(b.label))
  {
    groups,
    excluded,
    rules: [
      "只有同模式、同协议及版本、同阈值单位、同空间频率、同阶梯配置、同刺激条件与同校准条件的记录进入同一趋势组。",
      "Michelson 对比度、对比敏感度 1/C、relative_increment、λ 距离与视角度数分别成组，不能换算后混为一条趋势线。",
      "不同猜测率/任务类型（两时段 2IFC、方向 1AFC、开口 4AFC）不混合。",
      "演示协议与完整实验协议不混合；缺失阈值不绘制、不补零，仅在未纳入清单列出原因。",
      "三图自适应侧翼间距为探索性估计，不得解释为标准临床指标；历史趋势也不构成疾病改善或治疗效果结论。",
    ],
  }
}

///|
fn history_comparison_report(
  sessions : Array[HistorySession],
) -> ComparisonReport {
  let builders : Array[CompareBuilder] = []
  let refused : Array[String] = []
  for session in sessions {
    match session.threshold {
      None => {
        let text = "未纳入对照：" +
          session.protocol_label +
          " · " +
          session.threshold_reason_text
        if !refused.contains(text) {
          refused.push(text)
        }
      }
      Some(value) => {
        let family = history_task_family(session)
        let base_key = [
          session.kind.key(),
          session.threshold_unit,
          session.calibration_signature,
          family,
        ].join(" ‖ ")
        let condition_key = [
          session.protocol_id,
          match session.frequency_cpd {
            Some(freq) => history_fmt(freq)
            None => "none"
          },
          session.condition_signature,
        ].join(" ‖ ")
        let time = history_effective_time(session).0
        let label = session.protocol_label +
          (match session.frequency_cpd {
            Some(freq) => " · " + history_fmt(freq) + " cpd"
            None => ""
          })
        let item : ComparisonItem = {
          session_id: session.id,
          condition_key,
          condition_label: label,
          threshold: value,
          unit: session.threshold_unit,
          time_ms: time,
          protocol_label: session.protocol_label,
        }
        let mut builder_index : Int32? = None
        for index, builder in builders {
          if builder.key == base_key {
            builder_index = Some(index)
            break
          }
        }
        let builder_index = match builder_index {
          Some(index) => index
          None => {
            builders.push({
              key: base_key,
              label: session.kind.label() +
              " · " +
              history_unit_label(session.threshold_unit) +
              " · " +
              history_task_family_label(family) +
              " · 校准 " +
              history_calibration_short(session),
              items: [],
              exploratory: session.exploratory,
              calibration_missing: session.calibration_signature == "missing",
              calibration_varied: session.calibration_signature.contains("|"),
            })
            builders.length() - 1
          }
        }
        let builder = builders[builder_index]
        if session.exploratory {
          builder.exploratory = true
        }
        let mut existing_index : Int32? = None
        for index, existing in builder.items {
          if existing.condition_key == condition_key {
            existing_index = Some(index)
            break
          }
        }
        match existing_index {
          Some(index) =>
            match (builder.items[index].time_ms, time) {
              (Some(old_time), Some(new_time)) if new_time < old_time => ()
              (Some(_), None) => ()
              _ => builder.items[index] = item
            }
          None => builder.items.push(item)
        }
      }
    }
  }
  let groups : Array[ComparisonGroup] = []
  for builder in builders {
    if builder.items.length() >= 2 {
      let protocols : Map[String, Bool] = Map([])
      let frequencies : Map[String, Bool] = Map([])
      for item in builder.items {
        protocols[item.protocol_label] = true
        let parts = item.condition_key.split(" ‖ ").collect()
        if parts.length() >= 2 {
          frequencies[parts[1].to_owned()] = true
        }
      }
      let parts : Array[String] = [
        "并列对照：共享同记录类型、同单位、同任务类型与同校准条件；不同协议或条件不合并为同一条趋势线。",
      ]
      if protocols.length() > 1 {
        parts.push("各柱代表不同协议。")
      }
      if frequencies.length() > 1 {
        parts.push("各柱代表不同空间频率。")
      }
      if builder.exploratory {
        parts.push(triplet_spacing_experimental_note)
      }
      if builder.calibration_missing {
        parts.push("缺少校准记录，对照仅供参考。")
      }
      if builder.calibration_varied {
        parts.push("会话内校准变化按完整集合区分。")
      }
      builder.items.sort_by((a, b) => {
        a.condition_label.compare(b.condition_label)
      })
      groups.push({
        key: builder.key,
        label: builder.label,
        items: builder.items,
        caveat: parts.join(" "),
      })
    }
  }
  groups.sort_by((a, b) => a.label.compare(b.label))
  { groups, refused, }
}

///|
fn history_summary(
  sessions : Array[HistorySession],
  _problems : Array[HistoryProblem],
) -> HistorySummary {
  let summary : HistorySummary = {
    total: sessions.length(),
    with_threshold: 0,
    missing_threshold: 0,
    completed: 0,
    user_stopped: 0,
    interrupted: 0,
    demo: 0,
    full: 0,
    legacy: 0,
  }
  for session in sessions {
    if session.threshold is Some(_) {
      summary.with_threshold += 1
    } else {
      summary.missing_threshold += 1
    }
    match session.status {
      CompletedStatus => summary.completed += 1
      UserStoppedStatus => summary.user_stopped += 1
      InterruptedStatus => summary.interrupted += 1
      _ => ()
    }
    if session.kind == DemoKind {
      summary.demo += 1
    } else {
      summary.full += 1
    }
    if session.legacy {
      summary.legacy += 1
    }
  }
  summary
}

///|
fn history_date_in_range(
  date : String,
  from_date : String,
  to_date : String,
) -> Bool {
  if from_date.is_empty() && to_date.is_empty() {
    return true
  }
  if date.is_empty() {
    return false
  }
  let after_from = from_date.is_empty() || date >= from_date
  let before_to = to_date.is_empty() || date <= to_date
  after_from && before_to
}

///|
fn history_filter_sessions(
  sessions : Array[HistorySession],
  filters : HistoryFilters,
) -> Array[HistorySession] {
  let matched : Array[HistorySession] = []
  for session in sessions {
    if !filters.mode_id.is_empty() && session.mode_id != filters.mode_id {
      continue
    }
    if !filters.protocol_id.is_empty() &&
      session.protocol_id != filters.protocol_id {
      continue
    }
    let kind_ok = match filters.kind_filter {
      "" => true
      "full" => session.kind == FullKind
      "demo" => session.kind == DemoKind
      "legacy" => session.legacy
      _ => true
    }
    if !kind_ok {
      continue
    }
    let status_ok = filters.status_filter.is_empty() ||
      session.status.key() == filters.status_filter
    if !status_ok {
      continue
    }
    let date = history_effective_date(session)
    if !history_date_in_range(date, filters.from_date, filters.to_date) {
      continue
    }
    matched.push(session)
  }
  matched.sort_by((a, b) => {
    let ta = history_effective_time(a).0
    let tb = history_effective_time(b).0
    match (ta, tb) {
      (None, None) => a.id.compare(b.id)
      (None, Some(_)) => 1
      (Some(_), None) => -1
      (Some(va), Some(vb)) => {
        let c = va.compare(vb)
        if c == 0 {
          a.id.compare(b.id)
        } else if filters.sort_desc {
          -c
        } else {
          c
        }
      }
    }
  })
  matched
}

///|
fn history_nice_step(raw : Double) -> Double {
  if !raw.is_finite() || raw <= 0.0 {
    return 1.0
  }
  let exponent = @double.floor(@math.log10(raw))
  let magnitude = @math.pow(10.0, exponent)
  let normalized = raw / magnitude
  let nice = if normalized <= 1.0 {
    1.0
  } else if normalized <= 2.0 {
    2.0
  } else if normalized <= 5.0 {
    5.0
  } else {
    10.0
  }
  nice * magnitude
}

///|
fn history_axis(values : Array[Double], want_log : Bool) -> ChartAxis {
  let finite : Array[Double] = []
  for value in values {
    if value.is_finite() {
      finite.push(value)
    }
  }
  if finite.is_empty() {
    return { min: 0.0, max: 1.0, log: false, ticks: [0.0, 0.5, 1.0], }
  }
  let mut use_log = want_log
  if use_log {
    for value in finite {
      if value <= 0.0 {
        use_log = false
        break
      }
    }
  }
  let transformed : Array[Double] = []
  for value in finite {
    transformed.push(if use_log { @math.log10(value) } else { value })
  }
  let mut lo = transformed[0]
  let mut hi = transformed[0]
  let mut clamp_zero = false
  for value in transformed {
    lo = lo.min(value)
    hi = hi.max(value)
    if value == 0.0 {
      clamp_zero = true
    }
  }
  if lo == hi {
    let pad = if use_log {
      0.3
    } else if lo == 0.0 {
      0.5
    } else {
      (lo.abs() * 0.15).max(0.05)
    }
    lo = lo - pad
    hi = hi + pad
  } else {
    let pad = (hi - lo) * 0.08
    lo = lo - pad
    hi = hi + pad
  }
  let step = history_nice_step((hi - lo) / 4.0)
  let raw_min = @double.floor(lo / step) * step
  let nice_min = if clamp_zero && raw_min < 0.0 { 0.0 } else { raw_min }
  let nice_max = @double.ceil(hi / step) * step
  let ticks : Array[Double] = []
  let count = ((nice_max - nice_min) / step).round().to_int()
  let tick_count = count.max(1).min(20)
  for index in 0..<=tick_count {
    let raw = nice_min + step * index.to_double()
    let value = if use_log { @math.pow(10.0, raw) } else { raw }
    ticks.push(value)
  }
  if use_log {
    {
      min: @math.pow(10.0, nice_min),
      max: @math.pow(10.0, nice_max),
      log: true,
      ticks,
    }
  } else {
    { min: nice_min, max: nice_max, log: false, ticks, }
  }
}

///|
fn history_axis_fraction(axis : ChartAxis, value : Double) -> Double {
  let lo = if axis.log { @math.log10(axis.min) } else { axis.min }
  let hi = if axis.log { @math.log10(axis.max) } else { axis.max }
  let transformed = if axis.log { @math.log10(value) } else { value }
  if hi == lo {
    return 0.5
  }
  ((transformed - lo) / (hi - lo)).clamp(min=0.0, max=1.0)
}

///|
fn history_axis_value_text(value : Double) -> String {
  history_fmt(value)
}
