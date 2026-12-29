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
let moving_start_deg = 1.0

///|
let moving_min_deg = 0.2

///|
let moving_max_deg = 1.5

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
fn moving_condition(
  direction : MovingDirection,
  shift_deg : Double,
) -> MovingCondition {
  let science = moving_science_direction(direction)
  let horizontal = science.axis() == @moving_gabor.Horizontal
  {
    direction,
    shift_deg,
    gap_deg: 0.6,
    frequency_cpd: 6.0,
    sigma_u_deg: 0.2,
    sigma_v_deg: 0.2,
    contrast: 0.4,
    phase_deg: 0.0,
    support_radius_deg: 0.75,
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
    background_linear: 0.5,
    quantization: "nearest",
  }
}

///|
fn moving_plan(
  id : Int32,
  cursor : @two_interval.State,
  shift_deg : Double,
  build~ : ScienceBuild = science_040_build,
) -> TrialPlan {
  let draw = cursor.plan()
  let direction = moving_direction_for(id)
  let target = moving_correct_interval(direction)
  {
    ..synthetic_plan(target~),
    id,
    contrast: shift_deg,
    gap_ms: 0.0,
    moving: Some(moving_condition(direction, shift_deg)),
    source: {
      science_revision: build.revision,
      science_package: build.artifact,
      algorithm_version: @two_interval.algorithm_version,
      random_states: Some((draw.state_before.value, draw.state_after.value)),
    },
  }
}

///|
fn moving_initial(slot : SessionSlot) -> StaircaseState {
  {
    cursor: if slot == SessionB {
      1L
    } else {
      2147483646L
    },
    streak: 0,
    contrast: moving_start_deg,
    spacing_lambda: None,
    session: None,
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
fn moving_storage(slot : SessionSlot, build : ScienceBuild) -> TrialStorage {
  {
    slot,
    build,
    algorithm: @two_interval.algorithm_version,
    frequency_cpd: Some(6.0),
    mode: MovingGabor,
  }
}

///|
fn moving_training(slot : SessionSlot, build : ScienceBuild) -> Training {
  let initial = moving_initial(slot)
  let practice = moving_plan(1, try! @two_interval.State::new(23L), 0.8, build~)
  let fresh = trial_state(
    moving_plan(
      1,
      try! @two_interval.State::new(initial.cursor),
      initial.contrast,
      build~,
    ),
    staircase=initial,
    frequency_cpd=6.0,
  )
  {
    storage: moving_storage(slot, build),
    fresh,
    practice,
    renderer: moving_renderer(),
    advance: moving_advance,
  }
}
