///|
let moving_protocol_id = "moving_gabor_direction_1afc_v1"

///|
fn moving_direction_name(direction : MovingDirection) -> String {
  match direction {
    Left => "left"
    Right => "right"
    Up => "up"
    Down => "down"
  }
}

///|
let moving_plan_count = 4

///|
let moving_min_deg = 0.2

///|
let moving_max_deg = 1.5

///|
fn moving_session_config_record() -> SessionConfigRecord {
  default_config_for(Moving, SessionA).staircase_record()
}

///|
fn moving_science_direction(
  direction : MovingDirection,
) -> @moving_gabor.Direction {
  match direction {
    Left => @moving_gabor.Left
    Right => @moving_gabor.Right
    Up => @moving_gabor.Up
    Down => @moving_gabor.Down
  }
}

///|
fn moving_direction_from_science(
  direction : @moving_gabor.Direction,
) -> MovingDirection {
  if direction == @moving_gabor.Left {
    Left
  } else if direction == @moving_gabor.Right {
    Right
  } else if direction == @moving_gabor.Up {
    Up
  } else {
    Down
  }
}

///|
fn moving_direction_for(id : Int32) -> MovingDirection {
  moving_direction_from_science(@moving_gabor.direction_for_trial(trial_id=id))
}

///|
fn moving_correct_interval(direction : MovingDirection) -> Interval {
  let interval = moving_science_direction(direction).target_interval()
  if interval == @two_interval.First {
    First
  } else {
    Second
  }
}

///|
fn moving_condition_with(
  direction : MovingDirection,
  shift_deg : Double,
  config : ExperimentConfig,
) -> MovingCondition {
  let science = moving_science_direction(direction)
  let horizontal = science.axis() == @moving_gabor.Horizontal
  let stimulus = config.stimulus
  {
    direction,
    shift_deg,
    gap_deg: stimulus.gap_deg,
    frequency_cpd: stimulus.frequency_cpd,
    sigma_u_deg: stimulus.sigma_u_deg,
    sigma_v_deg: stimulus.sigma_v_deg,
    contrast: stimulus.target_contrast,
    phase_deg: stimulus.phase_deg,
    support_radius_deg: stimulus.support_radius_deg,
    axis: if horizontal {
      "horizontal"
    } else {
      "vertical"
    },
    flank_arrangement: if horizontal {
      "vertical"
    } else {
      "horizontal"
    },
    carrier_direction_deg: science.carrier_direction_deg(),
    key_mapping: "left_down_to_left_key;right_up_to_right_key",
    background_linear: stimulus.background_linear,
    quantization: "nearest",
  }
}

///|
fn moving_condition(
  direction : MovingDirection,
  shift_deg : Double,
) -> MovingCondition {
  moving_condition_with(
    direction,
    shift_deg,
    default_config_for(Moving, SessionA),
  )
}

///|
fn moving_plan(
  id : Int32,
  cursor : @two_interval.State,
  shift_deg : Double,
  build~ : ScienceBuild = science_040_build,
  config? : ExperimentConfig,
) -> TrialPlan {
  let config = match config {
    Some(config) => config
    None => default_config_for(Moving, SessionA)
  }
  let draw = cursor.plan()
  let direction = moving_direction_for(id)
  let target = moving_correct_interval(direction)
  apply_plan_timing(
    {
      ..synthetic_plan(target~),
      id,
      contrast: shift_deg,
      gap_ms: 0.0,
      moving: Some(
        if config == default_config_for(Moving, SessionA) {
          moving_condition(direction, shift_deg)
        } else {
          moving_condition_with(direction, shift_deg, config)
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
fn moving_initial(
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(Moving, slot)
  }
  {
    cursor: config.initial_seed(slot, 2147483646L, 1L),
    streak: 0,
    contrast: config.staircase.start_level,
    spacing_lambda: None,
    session: None,
  }
}

///|
fn moving_session_initial(
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(Moving, slot)
  }
  let base = moving_initial(slot, config~)
  {
    ..base,
    contrast: config.staircase.start_level,
    session: Some(new_session_record(config.staircase_record())),
  }
}

///|
fn moving_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  let (streak, direction) = response_direction(before.streak, correct)
  let (_, cursor) = plan.source.random_states.unwrap()
  let step = direction * 0.1
  let shift = (@double.round((before.contrast + step) * 10) / 10)
    .max(moving_min_deg)
    .min(moving_max_deg)
  let after : StaircaseState = { ..before, cursor, streak, contrast: shift, }
  let next = if plan.id < moving_plan_count {
    Some(
      moving_plan(
        plan.id + 1,
        try! @two_interval.State::new(cursor),
        shift,
        build=plan.source.build(),
      ),
    )
  } else {
    None
  }
  StaircaseAdvanceResult::fixed(after, step, next)
}

///|
fn moving_session_advance_with(config : ExperimentConfig) -> StaircaseAdvance {
  (plan, before, correct) => {
    session_advance_with(plan, before, correct, config.staircase_record(), (
      id,
      cursor,
      shift,
    ) => {
      Some(moving_plan(id, cursor, shift, build=plan.source.build(), config~))
    })
  }
}

///|
fn moving_session_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  moving_session_advance_with(default_config_for(Moving, SessionA))(
    plan, before, correct,
  )
}

///|
fn moving_storage(slot : SessionSlot, build : ScienceBuild) -> TrialStorage {
  storage_for_config(Moving, slot, build, default_config_for(Moving, slot))
}

///|
fn moving_training(
  slot : SessionSlot,
  build : ScienceBuild,
  config? : ExperimentConfig,
) -> Training {
  let config = match config {
    Some(config) => config
    None => default_config_for(Moving, slot)
  }
  let storage = storage_for_config(Moving, slot, build, config)
  let frequency_cpd = storage.frequency_cpd.unwrap()
  let session_build = supports_adaptive_sessions(build)
  let initial = if session_build {
    moving_session_initial(slot, config~)
  } else {
    moving_initial(slot, config~)
  }
  let practice_at : (Int32) -> TrialPlan = index => {
    let seed_value = config.practice_seed + (index - 1).to_int64()
    let seed = try! @two_interval.State::new(seed_value)
    moving_plan(1, seed, config.practice_level(0.8), build~, config~)
  }
  let practice = practice_at(1)
  let fresh = trial_with_config_snapshot(
    trial_state(
      moving_plan(
        1,
        try! @two_interval.State::new(initial.cursor),
        initial.contrast,
        build~,
        config~,
      ),
      staircase=initial,
      frequency_cpd~,
    ),
    config,
    slot,
  )
  {
    storage,
    fresh,
    practice,
    practice_at,
    practice_count: config.practice_trials,
    renderer: moving_renderer(),
    advance: if session_build {
      if config == default_config_for(Moving, slot) {
        moving_session_advance
      } else {
        moving_session_advance_with(config)
      }
    } else {
      moving_advance
    },
    config: Some(config),
  }
}
