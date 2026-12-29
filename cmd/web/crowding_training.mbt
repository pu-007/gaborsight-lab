///|
let crowding_protocol_id = "crowding_letter_array_2ifc_v1"

///|
let crowding_contrast_definition : String = @crowding.contrast_definition +
  "; L0 = 0.5 linear"

///|
fn crowding_opening_name(opening : CrowdingOpening) -> String {
  match opening {
    Right => "right"
    Down => "down"
    Left => "left"
    Up => "up"
  }
}

///|
let crowding_plan_count = 4

///|
let crowding_start_contrast = 0.5

///|
let crowding_min_contrast = 0.1

///|
let crowding_max_contrast = 0.9

///|
let crowding_letter_size_deg = 0.75

///|
let crowding_gap_ratio = 1.7

///|
let crowding_grid_n = 5

///|
fn crowding_science_opening(opening : CrowdingOpening) -> @tumbling_e.Opening {
  match opening {
    Right => @tumbling_e.Right
    Down => @tumbling_e.Down
    Left => @tumbling_e.Left
    Up => @tumbling_e.Up
  }
}

///|
fn crowding_opening_from_science(
  opening : @tumbling_e.Opening,
) -> CrowdingOpening {
  if opening == @tumbling_e.Right {
    Right
  } else if opening == @tumbling_e.Down {
    Down
  } else if opening == @tumbling_e.Left {
    Left
  } else {
    Up
  }
}

///|
fn crowding_opening_for(id : Int32) -> CrowdingOpening {
  crowding_opening_from_science(@crowding.opening_for_trial(trial_id=id))
}

///|
fn crowding_science_condition(
  condition : CrowdingCondition,
) -> @crowding.Condition raise @crowding.CrowdingError {
  @crowding.Condition::new(
    opening=crowding_science_opening(condition.opening),
    letter_size_deg=condition.letter_size_deg,
    gap_ratio=condition.gap_ratio,
    grid_n=condition.grid_n,
    contrast=condition.contrast,
  )
}

///|
fn crowding_condition(
  opening : CrowdingOpening,
  contrast : Double,
) -> CrowdingCondition {
  let science = try! @crowding.Condition::new(
    opening=crowding_science_opening(opening),
    letter_size_deg=crowding_letter_size_deg,
    gap_ratio=crowding_gap_ratio,
    grid_n=crowding_grid_n,
    contrast~,
  )
  {
    opening,
    letter_size_deg: crowding_letter_size_deg,
    gap_ratio: crowding_gap_ratio,
    center_spacing_deg: science.center_spacing_deg(),
    edge_gap_deg: science.edge_gap_deg(),
    grid_n: crowding_grid_n,
    contrast,
    background_linear: 0.5,
    quantization: "nearest",
  }
}

///|
fn crowding_plan(
  id : Int32,
  cursor : @two_interval.State,
  contrast : Double,
  build~ : ScienceBuild = science_040_build,
) -> TrialPlan {
  let draw = cursor.plan()
  let (first, _) = draw.target_flags()
  let target = if first { First } else { Second }
  {
    ..synthetic_plan(target~),
    id,
    contrast,
    crowding: Some(crowding_condition(crowding_opening_for(id), contrast)),
    source: {
      science_revision: build.revision,
      science_package: build.artifact,
      algorithm_version: @two_interval.algorithm_version,
      random_states: Some((draw.state_before.value, draw.state_after.value)),
    },
  }
}

///|
fn crowding_initial(slot : SessionSlot) -> StaircaseState {
  {
    cursor: if slot == SessionB {
      1L
    } else {
      2147483646L
    },
    streak: 0,
    contrast: crowding_start_contrast,
    spacing_lambda: None,
    session: None,
  }
}

///|
fn crowding_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  let (streak, direction) = response_direction(before.streak, correct)
  let (_, cursor) = plan.source.random_states.unwrap()
  let step = direction * 0.1
  let contrast = (@double.round((before.contrast + step) * 10) / 10)
    .max(crowding_min_contrast)
    .min(crowding_max_contrast)
  let after : StaircaseState = { ..before, cursor, streak, contrast, }
  let next = if plan.id < crowding_plan_count {
    Some(
      crowding_plan(
        plan.id + 1,
        try! @two_interval.State::new(cursor),
        contrast,
        build=plan.source.build(),
      ),
    )
  } else {
    None
  }
  StaircaseAdvanceResult::fixed(after, step, next)
}

///|
fn crowding_storage(slot : SessionSlot, build : ScienceBuild) -> TrialStorage {
  {
    slot,
    build,
    algorithm: @two_interval.algorithm_version,
    frequency_cpd: None,
    mode: Crowding,
  }
}

///|
fn crowding_training(slot : SessionSlot, build : ScienceBuild) -> Training {
  let initial = crowding_initial(slot)
  let practice = crowding_plan(
    1,
    try! @two_interval.State::new(23L),
    0.5,
    build~,
  )
  let fresh = trial_state(
    crowding_plan(
      1,
      try! @two_interval.State::new(initial.cursor),
      initial.contrast,
      build~,
    ),
    staircase=initial,
  )
  {
    storage: crowding_storage(slot, build),
    fresh,
    practice,
    renderer: crowding_renderer(),
    advance: crowding_advance,
  }
}
