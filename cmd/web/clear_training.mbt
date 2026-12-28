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
fn clear_plan(
  science : ClearScience,
  id : Int32,
  cursor : @two_interval.State,
  reference : Double,
  increment : Double,
) -> TrialPlan? {
  let (build, contrast_pair) = science
  guard increment >= clear_min_increment &&
    increment <= clear_max_increment &&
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
  })
}
