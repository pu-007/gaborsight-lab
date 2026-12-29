///|
let triplet_protocol_version = 1

///|
/// Fixed stimulus values shared by the three-Gabor conditions. Copy derives
/// its displayed contrast and frequency from these same values.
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
fn triplet_protocol_kind(protocol : TripletProtocol) -> ExperimentKind {
  match protocol {
    CenterContrast | CenterContrastFull => TripletCenterContrast
    FlankerSpacing | FlankerSpacingFull => TripletFlankerSpacing
    UnflankedControl | UnflankedControlFull => TripletUnflankedControl
  }
}

///|
fn triplet_condition_with(
  protocol : TripletProtocol,
  lambda : Double?,
  config : ExperimentConfig,
) -> TripletCondition {
  let stimulus = config.stimulus
  let frequency_cpd = stimulus.frequency_cpd
  let sigma_u_deg = stimulus.sigma_u_deg
  let spacing = match protocol {
    UnflankedControl | UnflankedControlFull => None
    CenterContrast | CenterContrastFull | FlankerSpacing | FlankerSpacingFull => {
      let (input, value, unit) = if protocol.is_spacing() {
        let value = lambda.unwrap()
        (@science.Wavelengths(value), value, "lambda")
      } else {
        let value = stimulus.spacing_value
        let unit = match stimulus.spacing_unit {
          Sigma => "sigma"
          Lambda => "lambda"
        }
        let input = match stimulus.spacing_unit {
          Sigma => @science.Sigmas(value)
          Lambda => @science.Wavelengths(value)
        }
        (input, value, unit)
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
    sigma_v_deg: stimulus.sigma_v_deg,
    direction_deg: stimulus.direction_deg,
    phase_deg: stimulus.phase_deg,
    support_radius_deg: stimulus.support_radius_deg,
    axis: "horizontal",
    flank_contrast: spacing.map(_ => stimulus.flank_contrast),
    background_linear: stimulus.background_linear,
    quantization: "nearest",
  }
}

///|
fn triplet_condition(
  protocol : TripletProtocol,
  lambda : Double?,
) -> TripletCondition {
  triplet_condition_with(
    protocol,
    lambda,
    default_config_for(triplet_protocol_kind(protocol), SessionA),
  )
}

///|
fn triplet_plan(
  protocol : TripletProtocol,
  id : Int32,
  state : StaircaseState,
  build~ : ScienceBuild = triplet_legacy_build,
  config? : ExperimentConfig,
) -> TrialPlan {
  let config = match config {
    Some(config) => config
    None => default_config_for(triplet_protocol_kind(protocol), SessionA)
  }
  let draw = (try! @two_interval.State::new(state.cursor)).plan()
  let (first, _) = draw.target_flags()
  let target = if first { First } else { Second }
  apply_plan_timing(
    {
      ..synthetic_plan(target~),
      id,
      contrast: state.contrast,
      triplet: Some(
        if config ==
          default_config_for(triplet_protocol_kind(protocol), SessionA) {
          triplet_condition(protocol, state.spacing_lambda)
        } else {
          triplet_condition_with(protocol, state.spacing_lambda, config)
        },
      ),
      source: {
        science_revision: build.revision,
        science_package: build.artifact,
        algorithm_version: @two_interval.algorithm_version,
        random_states: Some((draw.state_before.value, draw.state_after.value)),
      },
    },
    config,
  )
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
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(triplet_protocol_kind(protocol), slot)
  }
  let cursor = config.initial_seed(slot, 2147483646L, 1L)
  let spacing_lambda = if protocol.is_spacing() {
    Some(config.staircase.start_level)
  } else {
    None
  }
  let contrast = if protocol.is_spacing() {
    config.stimulus.target_contrast
  } else {
    config.staircase.start_level
  }
  { cursor, streak: 0, contrast, spacing_lambda, session: None, }
}

///|
fn triplet_session_config_record(
  protocol : TripletProtocol,
  config? : ExperimentConfig,
) -> SessionConfigRecord {
  let config = match config {
    Some(config) => config
    None => default_config_for(triplet_protocol_kind(protocol), SessionA)
  }
  config.staircase_record()
}

///|
fn triplet_session_initial(
  protocol : TripletProtocol,
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(triplet_protocol_kind(protocol), slot)
  }
  let base = triplet_initial(protocol, slot, config~)
  if protocol.is_spacing() {
    {
      ..base,
      contrast: config.stimulus.target_contrast,
      spacing_lambda: Some(config.staircase.start_level),
      session: Some(new_session_record(config.staircase_record())),
    }
  } else {
    {
      ..base,
      contrast: config.staircase.start_level,
      spacing_lambda: None,
      session: Some(new_session_record(config.staircase_record())),
    }
  }
}

///|
fn triplet_storage(
  protocol : TripletProtocol,
  slot : SessionSlot,
  build~ : ScienceBuild = triplet_legacy_build,
  config? : ExperimentConfig,
) -> TrialStorage {
  let config = match config {
    Some(config) => config
    None => default_config_for(triplet_protocol_kind(protocol), slot)
  }
  let base = storage_for_config(
    triplet_protocol_kind(protocol),
    slot,
    build,
    config,
  )
  { ..base, mode: Triplet(protocol), }
}

///|

///|
fn triplet_session_advance_with_config(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
  config : ExperimentConfig,
) -> StaircaseAdvanceResult {
  guard plan.triplet is Some(condition) else {
    return StaircaseAdvanceResult::fixed(before, 0.0, None)
  }
  let protocol = condition.protocol
  guard session_record_response(before, correct, config.staircase_record())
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
      contrast: config.stimulus.target_contrast,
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
    Some(
      triplet_plan(
        protocol,
        plan.id + 1,
        after,
        build=plan.source.build(),
        config~,
      ),
    )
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
fn triplet_session_advance_with(config : ExperimentConfig) -> StaircaseAdvance {
  (plan, before, correct) => {
    triplet_session_advance_with_config(plan, before, correct, config)
  }
}

///|
fn triplet_session_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  let protocol = plan.triplet.unwrap().protocol
  triplet_session_advance_with_config(
    plan,
    before,
    correct,
    default_config_for(triplet_protocol_kind(protocol), SessionA),
  )
}

///|
fn triplet_training(
  protocol : TripletProtocol,
  slot : SessionSlot,
  renderer : TrialRenderer,
  build : ScienceBuild,
  config? : ExperimentConfig,
) -> Training {
  if protocol.is_full() {
    let config = match config {
      Some(config) => config
      None => default_config_for(triplet_protocol_kind(protocol), slot)
    }
    let initial = triplet_session_initial(protocol, slot, config~)
    let practice_at : (Int32) -> TrialPlan = index => {
      let seed_value = config.practice_seed + (index - 1).to_int64()
      triplet_plan(
        protocol,
        1,
        { ..initial, cursor: seed_value, },
        build~,
        config~,
      )
    }
    let practice = practice_at(1)
    let fresh = trial_with_config_snapshot(
      trial_state(
        triplet_plan(protocol, 1, initial, build~, config~),
        staircase=initial,
        frequency_cpd=config.stimulus.frequency_cpd,
      ),
      config,
      slot,
    )
    {
      storage: storage_for_config(
        triplet_protocol_kind(protocol),
        slot,
        build,
        config,
      ),
      fresh,
      practice,
      practice_at,
      practice_count: config.practice_trials,
      renderer,
      advance: if config ==
        default_config_for(triplet_protocol_kind(protocol), slot) {
        triplet_session_advance
      } else {
        triplet_session_advance_with(config)
      },
      config: Some(config),
    }
  } else {
    let initial = triplet_initial(protocol, slot)
    let practice = triplet_plan(
      protocol,
      1,
      { ..initial, cursor: 23L, },
      build~,
    )
    let fresh = trial_state(
      triplet_plan(protocol, 1, initial, build~),
      staircase=initial,
      frequency_cpd=6,
    )
    {
      storage: triplet_storage(protocol, slot, build~),
      fresh,
      practice,
      practice_at: _index => practice,
      practice_count: 1,
      renderer,
      advance: triplet_advance,
      config: None,
    }
  }
}
