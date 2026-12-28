///|
let triplet_protocol_version = 1

///|
fn TripletProtocol::id(self : TripletProtocol) -> String {
  match self {
    CenterContrast => "triplet_center_contrast_2ifc"
    FlankerSpacing => "triplet_flanker_spacing_2ifc"
    UnflankedControl => "triplet_unflanked_control_2ifc"
  }
}

///|
fn TripletProtocol::href(self : TripletProtocol, slot : SessionSlot) -> String {
  let query = match self {
    CenterContrast => "contrast"
    FlankerSpacing => "spacing"
    UnflankedControl => "control"
  }
  "?mode=triplet&protocol=\{query}&session=\{slot.name()}"
}

///|
fn TripletProtocol::label(self : TripletProtocol) -> String {
  match self {
    CenterContrast => "三图 · 固定间距测中心对比度"
    FlankerSpacing => "三图 · 固定对比度调间距"
    UnflankedControl => "单图 · 三图匹配对照"
  }
}

///|
fn TripletProtocol::unit(self : TripletProtocol) -> String {
  if self == FlankerSpacing {
    "lambda"
  } else {
    "michelson_ratio"
  }
}

///|
fn TripletProtocol::adjustment_label(self : TripletProtocol) -> String {
  if self == FlankerSpacing {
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
  let frequency_cpd = 6.0
  let sigma_u_deg = 0.2
  let spacing = match protocol {
    UnflankedControl => None
    CenterContrast | FlankerSpacing => {
      let (input, value, unit) = if protocol == CenterContrast {
        (@science.Sigmas(3.0), 3.0, "sigma")
      } else {
        let value = lambda.unwrap()
        (@science.Wavelengths(value), value, "lambda")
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
    sigma_v_deg: 0.2,
    direction_deg: 0,
    phase_deg: 0,
    support_radius_deg: 0.75,
    axis: "horizontal",
    flank_contrast: spacing.map(_ => 0.2),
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
  let spacing_lambda = if protocol == FlankerSpacing { Some(3.0) } else { None }
  { cursor, streak: 0, contrast: 0.4, spacing_lambda, session: None, }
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
fn triplet_training(
  protocol : TripletProtocol,
  slot : SessionSlot,
  renderer : TrialRenderer,
  build : ScienceBuild,
) -> Training {
  let initial = triplet_initial(protocol, slot)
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
    advance: triplet_advance,
  }
}
