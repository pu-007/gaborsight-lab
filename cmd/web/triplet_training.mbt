///|
let triplet_protocol_version = 1

///|
/// Fixed stimulus values shared by the three-Gabor conditions. Copy derives
/// its displayed contrast and frequency from these same values.
let triplet_fixed_center_contrast = 0.4

///|
let triplet_flank_contrast = 0.2

///|
let triplet_frequency_cpd = 6.0

///|
let triplet_sigma_deg = 0.2

///|
fn TripletProtocol::id(self : TripletProtocol) -> String {
  match self {
    CenterContrast => "triplet_center_contrast_2ifc"
    FlankerSpacing => "triplet_flanker_spacing_2ifc"
    UnflankedControl => "triplet_unflanked_control_2ifc"
    CenterContrastFull => "triplet_center_contrast_2ifc_full_v1"
    FlankerSpacingFull => "triplet_flanker_spacing_2ifc_full_v1"
    UnflankedControlFull => "triplet_unflanked_control_2ifc_full_v1"
  }
}

///|
fn TripletProtocol::is_full(self : TripletProtocol) -> Bool {
  match self {
    CenterContrastFull | FlankerSpacingFull | UnflankedControlFull => true
    _ => false
  }
}

///|
fn TripletProtocol::is_spacing(self : TripletProtocol) -> Bool {
  self == FlankerSpacing || self == FlankerSpacingFull
}

///|
fn TripletProtocol::is_unflanked(self : TripletProtocol) -> Bool {
  self == UnflankedControl || self == UnflankedControlFull
}

///|
fn TripletProtocol::href(self : TripletProtocol, slot : SessionSlot) -> String {
  let query = match self {
    CenterContrast => "contrast"
    FlankerSpacing => "spacing"
    UnflankedControl => "control"
    CenterContrastFull => "contrast-full"
    FlankerSpacingFull => "spacing-full"
    UnflankedControlFull => "control-full"
  }
  "?mode=triplet&protocol=\{query}&session=\{slot.name()}"
}

///|
fn TripletProtocol::label(self : TripletProtocol) -> String {
  match self {
    CenterContrast => "三图 · 固定间距测中心对比度"
    FlankerSpacing => "三图 · 固定对比度调间距"
    UnflankedControl => "单图 · 三图匹配对照"
    CenterContrastFull => "三图实验 · 固定间距测中心对比度"
    FlankerSpacingFull => "三图实验 · 固定对比度调间距"
    UnflankedControlFull => "单图实验 · 三图匹配对照"
  }
}

///|
fn TripletProtocol::unit(self : TripletProtocol) -> String {
  if self.is_spacing() {
    "lambda"
  } else {
    "michelson_ratio"
  }
}

///|
fn TripletProtocol::adjustment_label(self : TripletProtocol) -> String {
  if self.is_spacing() {
    "侧翼中心距"
  } else {
    "中心对比度"
  }
}

///|
fn triplet_condition(
  protocol : TripletProtocol,
  lambda : Double?,
) -> TripletCondition {
  let frequency_cpd = triplet_frequency_cpd
  let sigma_u_deg = triplet_sigma_deg
  let spacing = match protocol {
    UnflankedControl | UnflankedControlFull => None
    CenterContrast | CenterContrastFull | FlankerSpacing | FlankerSpacingFull => {
      let (input, value, unit) = if protocol.is_spacing() {
        let value = lambda.unwrap()
        (@science.Wavelengths(value), value, "lambda")
      } else {
        (@science.Sigmas(3.0), 3.0, "sigma")
      }
      let center_to_flanker_deg = try! input.degrees(
        frequency_cpd~,
        sigma_deg=sigma_u_deg,
      )
      Some({
        value,
        unit,
        center_to_flanker_deg,
        flanker_span_deg: 2 * center_to_flanker_deg,
      })
    }
  }
  {
    protocol,
    spacing,
    frequency_cpd,
    sigma_u_deg,
    sigma_v_deg: triplet_sigma_deg,
    direction_deg: 0,
    phase_deg: 0,
    support_radius_deg: 0.75,
    axis: "horizontal",
    flank_contrast: spacing.map(_ => triplet_flank_contrast),
    background_linear: 0.5,
    quantization: "nearest",
  }
}

///|
fn triplet_plan(
  protocol : TripletProtocol,
  id : Int32,
  state : StaircaseState,
  build~ : ScienceBuild = triplet_legacy_build,
) -> TrialPlan {
  let draw = (try! @two_interval.State::new(state.cursor)).plan()
  let (first, _) = draw.target_flags()
  let target = if first { First } else { Second }
  {
    ..synthetic_plan(target~),
    id,
    contrast: state.contrast,
    triplet: Some(triplet_condition(protocol, state.spacing_lambda)),
    source: {
      science_revision: build.revision,
      science_package: build.artifact,
      algorithm_version: @two_interval.algorithm_version,
      random_states: Some((draw.state_before.value, draw.state_after.value)),
    },
  }
}

///|
fn triplet_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  let protocol = plan.triplet.unwrap().protocol
  let (streak, direction) = response_direction(before.streak, correct)
  let (_, cursor) = plan.source.random_states.unwrap()
  let (contrast, spacing_lambda, step) = match before.spacing_lambda {
    Some(distance) =>
      (
        before.contrast,
        Some((distance + direction * 0.5).max(2.0).min(6.0)),
        direction * 0.5,
      )
    None =>
      (
        (@double.round(before.contrast * 10) + direction).max(1.0).min(6.0) / 10,
        None,
        direction * 0.1,
      )
  }
  let after : StaircaseState = {
    cursor,
    streak,
    contrast,
    spacing_lambda,
    session: None,
  }
  let next = if plan.id < 4 {
    Some(triplet_plan(protocol, plan.id + 1, after, build=plan.source.build()))
  } else {
    None
  }
  StaircaseAdvanceResult::fixed(after, step, next)
}

///|
fn triplet_initial(
  protocol : TripletProtocol,
  slot : SessionSlot,
) -> StaircaseState {
  let cursor = if slot == SessionA { 2147483646L } else { 1L }
  let spacing_lambda = if protocol.is_spacing() { Some(3.0) } else { None }
  {
    cursor,
    streak: 0,
    contrast: triplet_fixed_center_contrast,
    spacing_lambda,
    session: None,
  }
}

///|
fn triplet_session_config_record(
  protocol : TripletProtocol,
) -> SessionConfigRecord {
  if protocol.is_spacing() {
    {
      start_level: 3.0,
      min_level: 2.0,
      max_level: 8.0,
      step_domain: Some("linear"),
      decrease_ratio: None,
      increase_ratio: None,
      decrease_step: Some(0.5),
      increase_step: Some(0.5),
      target_reversals: 2,
      max_valid_trials: 12,
      discard_initial_reversals: 0,
      min_used_reversals: 2,
    }
  } else {
    {
      start_level: 0.4,
      min_level: 0.1,
      max_level: 0.9,
      step_domain: Some("linear"),
      decrease_ratio: None,
      increase_ratio: None,
      decrease_step: Some(0.1),
      increase_step: Some(0.1),
      target_reversals: 2,
      max_valid_trials: 12,
      discard_initial_reversals: 0,
      min_used_reversals: 2,
    }
  }
}

///|
fn triplet_session_initial(
  protocol : TripletProtocol,
  slot : SessionSlot,
) -> StaircaseState {
  let config = triplet_session_config_record(protocol)
  let base = triplet_initial(protocol, slot)
  if protocol.is_spacing() {
    {
      ..base,
      contrast: triplet_fixed_center_contrast,
      spacing_lambda: Some(config.start_level),
      session: Some(new_session_record(config)),
    }
  } else {
    {
      ..base,
      contrast: config.start_level,
      spacing_lambda: None,
      session: Some(new_session_record(config)),
    }
  }
}

///|
fn triplet_storage(
  protocol : TripletProtocol,
  slot : SessionSlot,
  build~ : ScienceBuild = triplet_legacy_build,
) -> TrialStorage {
  {
    slot,
    build,
    algorithm: @two_interval.algorithm_version,
    frequency_cpd: Some(6),
    mode: Triplet(protocol),
  }
}

///|

///|
fn triplet_session_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  guard plan.triplet is Some(condition) else {
    return StaircaseAdvanceResult::fixed(before, 0.0, None)
  }
  let protocol = condition.protocol
  let expected = triplet_session_config_record(protocol)
  guard session_record_response(before, correct, expected)
    is Some((after_session, transition)) else {
    return StaircaseAdvanceResult::fixed(before, 0.0, None)
  }
  let next_streak = match transition.step {
    Hold => before.streak + 1
    _ => 0
  }
  let (_, cursor) = plan.source.random_states.unwrap()
  let after : StaircaseState = if protocol.is_spacing() {
    {
      cursor,
      streak: next_streak,
      contrast: triplet_fixed_center_contrast,
      spacing_lambda: Some(transition.level_after),
      session: Some(after_session),
    }
  } else {
    {
      cursor,
      streak: next_streak,
      contrast: transition.level_after,
      spacing_lambda: None,
      session: Some(after_session),
    }
  }
  let step = transition.level_after - transition.level_before
  let next = if after_session.stop_reason is None {
    Some(triplet_plan(protocol, plan.id + 1, after, build=plan.source.build()))
  } else {
    None
  }
  {
    state: after,
    step,
    next,
    session_step: Some(science_step_name(transition.step)),
    session_moved: Some(transition.moved),
    session_reversal: Some(transition.reversal),
  }
}

///|
fn triplet_training(
  protocol : TripletProtocol,
  slot : SessionSlot,
  renderer : TrialRenderer,
  build : ScienceBuild,
) -> Training {
  let initial = if protocol.is_full() {
    triplet_session_initial(protocol, slot)
  } else {
    triplet_initial(protocol, slot)
  }
  let practice = triplet_plan(protocol, 1, { ..initial, cursor: 23L, }, build~)
  let fresh = trial_state(
    triplet_plan(protocol, 1, initial, build~),
    staircase=initial,
    frequency_cpd=6,
  )
  {
    storage: triplet_storage(protocol, slot, build~),
    fresh,
    practice,
    renderer,
    advance: if protocol.is_full() {
      triplet_session_advance
    } else {
      triplet_advance
    },
  }
}
