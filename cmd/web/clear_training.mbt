///|
let clear_protocol_id = "clear_image_2ifc_linear_demo_v1"

///|
let clear_reference = 0.4

///|
let clear_reference_source = "fixed_demo_reference"

///|
let clear_increment_definition = "high = reference * (1 + delta); low = reference / (1 + delta)"

///|
let clear_initial_increment = 0.6

///|
let clear_min_increment = 0.04

///|
let clear_max_increment = 1.0

///|
type ClearScience = (ScienceBuild, (Double, Double) -> (Double, Double)?)

///|
fn clear_plan_with(
  science : ClearScience,
  id : Int32,
  cursor : @two_interval.State,
  reference : Double,
  increment : Double,
  min_increment : Double,
  max_increment : Double,
) -> TrialPlan? {
  let (build, contrast_pair) = science
  guard increment >= min_increment &&
    increment <= max_increment &&
    contrast_pair(reference, increment) is Some((low, high)) else {
    return None
  }
  let plan = single_plan(id, cursor, increment, build~)
  let (first_contrast, second_contrast) = if plan.target == First {
    (high, low)
  } else {
    (low, high)
  }
  Some({
    ..plan,
    clear_stimulus: Some({
      reference_contrast: reference,
      first_contrast,
      second_contrast,
    }),
  })
}

///|
fn clear_plan(
  science : ClearScience,
  id : Int32,
  cursor : @two_interval.State,
  reference : Double,
  increment : Double,
) -> TrialPlan? {
  clear_plan_with(
    science, id, cursor, reference, increment, clear_min_increment, clear_max_increment,
  )
}

///|
fn clear_checkpoint_plan(science : ClearScience, plan : TrialPlan) -> Bool {
  guard plan.id > 0 &&
    plan.id <= single_plan_count &&
    plan.source.random_states is Some((before, _)) else {
    return false
  }
  let cursor = @two_interval.State::new(before) catch { _ => return false }
  clear_plan(science, plan.id, cursor, clear_reference, plan.contrast) ==
  Some(plan)
}

///|
fn clear_advance(
  science : ClearScience,
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  let (streak, direction) = response_direction(before.streak, correct)
  let step = direction * 0.1
  let (_, cursor) = plan.source.random_states.unwrap()
  let increment = (@double.round((before.contrast + step) * 100) / 100)
    .max(clear_min_increment)
    .min(clear_max_increment)
  let after = { ..before, cursor, streak, contrast: increment, }
  // Every increment in these bounds is renderable at the fixed reference.
  let next = if plan.id < single_plan_count {
    Some(
      clear_plan(
        science,
        plan.id + 1,
        try! @two_interval.State::new(cursor),
        clear_reference,
        increment,
      ).unwrap(),
    )
  } else {
    None
  }
  StaircaseAdvanceResult::fixed(after, step, next)
}

///|
fn clear_initial(slot : SessionSlot) -> StaircaseState {
  { ..single_initial(slot), contrast: clear_initial_increment, }
}

///|
fn clear_training(slot : SessionSlot) -> Training? {
  guard clear_science() is Some((build, _) as science) else { return None }
  let storage = { ..single_storage(slot, build), mode: ClearImage, }
  let frequency_cpd = storage.frequency_cpd.unwrap()
  let initial = clear_initial(slot)
  let start = try! @two_interval.State::new(initial.cursor)
  let practice_seed = try! @two_interval.State::new(23L)
  guard clear_plan(science, 1, start, clear_reference, initial.contrast)
    is Some(plan) &&
    clear_plan(science, 1, practice_seed, clear_reference, initial.contrast)
    is Some(practice) else {
    return None
  }
  Some({
    storage,
    fresh: trial_state(plan, staircase=initial, frequency_cpd~),
    practice,
    renderer: single_renderer(frequency_cpd),
    advance: (plan, before, correct) => {
      clear_advance(science, plan, before, correct)
    },
    practice_at: _index => practice,
    practice_count: 1,
    config: None,
  })
}

///|
let clear_full_protocol_id = "clear_image_2ifc_full_v1"

///|
let clear_full_reference_source = "fixed_protocol_reference"

///|
let clear_full_start_increment = 0.4

///|
let clear_full_min_increment = 0.02

///|
let clear_full_max_increment = 1.0

///|
fn clear_session_config_record() -> SessionConfigRecord {
  {
    start_level: clear_full_start_increment,
    min_level: clear_full_min_increment,
    max_level: clear_full_max_increment,
    step_domain: Some("geometric"),
    decrease_ratio: Some(0.8),
    increase_ratio: Some(1.25),
    decrease_step: None,
    increase_step: None,
    target_reversals: 2,
    max_valid_trials: 12,
    discard_initial_reversals: 0,
    min_used_reversals: 2,
  }
}

///|
fn clear_full_plan(
  science : ClearScience,
  id : Int32,
  cursor : @two_interval.State,
  reference : Double,
  increment : Double,
  config? : ExperimentConfig,
) -> TrialPlan? {
  let config = match config {
    Some(config) => config
    None => default_config_for(ClearFull, SessionA)
  }
  let (build, contrast_pair) = science
  guard increment >= config.staircase.min_level &&
    increment <= config.staircase.max_level &&
    contrast_pair(reference, increment) is Some((low, high)) else {
    return None
  }
  let plan = single_plan(id, cursor, increment, build~, config~)
  let (first_contrast, second_contrast) = if plan.target == First {
    (high, low)
  } else {
    (low, high)
  }
  Some({
    ..plan,
    clear_stimulus: Some({
      reference_contrast: reference,
      first_contrast,
      second_contrast,
    }),
  })
}

///|
fn clear_full_checkpoint_plan(
  science : ClearScience,
  plan : TrialPlan,
  config? : ExperimentConfig,
) -> Bool {
  let config = match config {
    Some(config) => config
    None => default_config_for(ClearFull, SessionA)
  }
  guard plan.id > 0 &&
    plan.id <= config.staircase.max_valid_trials &&
    plan.source.random_states is Some((before, _)) else {
    return false
  }
  let cursor = @two_interval.State::new(before) catch { _ => return false }
  clear_full_plan(
    science,
    plan.id,
    cursor,
    config.stimulus.reference_contrast,
    plan.contrast,
    config~,
  ) ==
  Some(plan)
}

///|
fn clear_full_session_initial(
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(ClearFull, slot)
  }
  {
    ..single_initial(slot),
    cursor: config.initial_seed(slot, 1L, 30000L),
    contrast: config.staircase.start_level,
    spacing_lambda: None,
    session: Some(new_session_record(config.staircase_record())),
  }
}

///|
fn clear_full_advance(
  science : ClearScience,
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
  config? : ExperimentConfig,
) -> StaircaseAdvanceResult {
  let config = match config {
    Some(config) => config
    None => default_config_for(ClearFull, SessionA)
  }
  guard session_record_response(before, correct, config.staircase_record())
    is Some((after_session, transition)) else {
    return StaircaseAdvanceResult::fixed(before, 0.0, None)
  }
  let next_streak = match transition.step {
    @staircase.Hold => before.streak + 1
    _ => 0
  }
  let (_, cursor) = plan.source.random_states.unwrap()
  let after : StaircaseState = {
    cursor,
    streak: next_streak,
    contrast: transition.level_after,
    spacing_lambda: None,
    session: Some(after_session),
  }
  let step = transition.level_after - transition.level_before
  let next = if after_session.stop_reason is None {
    clear_full_plan(
      science,
      plan.id + 1,
      try! @two_interval.State::new(cursor),
      config.stimulus.reference_contrast,
      transition.level_after,
      config~,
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
fn clear_full_training(
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> Training? {
  guard clear_science() is Some((build, _) as science) else { return None }
  let config = match config {
    Some(config) => config
    None => default_config_for(ClearFull, slot)
  }
  let storage = storage_for_config(ClearFull, slot, build, config)
  let frequency_cpd = storage.frequency_cpd.unwrap()
  let initial = clear_full_session_initial(slot, config~)
  let start = try! @two_interval.State::new(initial.cursor)
  let practice_seed = try! @two_interval.State::new(config.practice_seed)
  guard clear_full_plan(
      science,
      1,
      start,
      config.stimulus.reference_contrast,
      initial.contrast,
      config~,
    )
    is Some(plan) &&
    clear_full_plan(
      science,
      1,
      practice_seed,
      config.stimulus.reference_contrast,
      initial.contrast,
      config~,
    )
    is Some(practice) else {
    return None
  }
  let practice_at : (Int32) -> TrialPlan = index => {
    let seed_value = config.practice_seed + (index - 1).to_int64()
    let practice_seed = try! @two_interval.State::new(seed_value)
    clear_full_plan(
      science,
      1,
      practice_seed,
      config.stimulus.reference_contrast,
      initial.contrast,
      config~,
    ).unwrap()
  }
  Some({
    storage,
    fresh: trial_with_config_snapshot(
      trial_state(plan, staircase=initial, frequency_cpd~),
      config,
      slot,
    ),
    practice,
    practice_at,
    practice_count: config.practice_trials,
    renderer: single_renderer(frequency_cpd, config~),
    advance: (plan, before, correct) => {
      clear_full_advance(science, plan, before, correct, config~)
    },
    config: Some(config),
  })
}
