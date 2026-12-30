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
let crowding_min_contrast = 0.1

///|
let crowding_max_contrast = 0.9

///|
fn crowding_session_config_record() -> SessionConfigRecord {
  default_config_for(Crowding, SessionA).staircase_record()
}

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
fn crowding_condition_with(
  opening : CrowdingOpening,
  contrast : Double,
  config : ExperimentConfig,
) -> CrowdingCondition {
  let stimulus = config.stimulus
  let science = try! @crowding.Condition::new(
    opening=crowding_science_opening(opening),
    letter_size_deg=stimulus.letter_size_deg,
    gap_ratio=stimulus.gap_ratio,
    grid_n=stimulus.grid_n,
    contrast~,
  )
  {
    opening,
    letter_size_deg: stimulus.letter_size_deg,
    gap_ratio: stimulus.gap_ratio,
    center_spacing_deg: science.center_spacing_deg(),
    edge_gap_deg: science.edge_gap_deg(),
    grid_n: stimulus.grid_n,
    contrast,
    background_linear: stimulus.background_linear,
    quantization: "nearest",
  }
}

///|
fn crowding_condition(
  opening : CrowdingOpening,
  contrast : Double,
) -> CrowdingCondition {
  crowding_condition_with(
    opening,
    contrast,
    default_config_for(Crowding, SessionA),
  )
}

///|
fn crowding_plan(
  id : Int32,
  cursor : @two_interval.State,
  contrast : Double,
  build~ : ScienceBuild = science_040_build,
  config? : ExperimentConfig,
) -> TrialPlan {
  let config = match config {
    Some(config) => config
    None => default_config_for(Crowding, SessionA)
  }
  let draw = cursor.plan()
  let (first, _) = draw.target_flags()
  let target = if first { First } else { Second }
  let condition = if config == default_config_for(Crowding, SessionA) {
    crowding_condition(crowding_opening_for(id), contrast)
  } else {
    crowding_condition_with(crowding_opening_for(id), contrast, config)
  }
  apply_plan_timing(
    {
      ..synthetic_plan(target~),
      id,
      contrast,
      crowding: Some(condition),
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
fn crowding_initial(
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(Crowding, slot)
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
fn crowding_session_initial(
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(Crowding, slot)
  }
  let base = crowding_initial(slot, config~)
  {
    ..base,
    contrast: config.staircase.start_level,
    session: Some(new_session_record(config.staircase_record())),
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
fn crowding_session_advance_with(config : ExperimentConfig) -> StaircaseAdvance {
  (plan, before, correct) => {
    session_advance_with(plan, before, correct, config.staircase_record(), (
      id,
      cursor,
      contrast,
    ) => {
      Some(
        crowding_plan(id, cursor, contrast, build=plan.source.build(), config~),
      )
    })
  }
}

///|
fn crowding_session_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  crowding_session_advance_with(default_config_for(Crowding, SessionA))(
    plan, before, correct,
  )
}

///|
fn crowding_storage(slot : SessionSlot, build : ScienceBuild) -> TrialStorage {
  storage_for_config(Crowding, slot, build, default_config_for(Crowding, slot))
}

///|
fn crowding_training(
  slot : SessionSlot,
  build : ScienceBuild,
  config? : ExperimentConfig,
) -> Training {
  let config = match config {
    Some(config) => config
    None => default_config_for(Crowding, slot)
  }
  let storage = storage_for_config(Crowding, slot, build, config)
  let session_build = supports_adaptive_sessions(build)
  let initial = if session_build {
    crowding_session_initial(slot, config~)
  } else {
    crowding_initial(slot, config~)
  }
  let practice_at : (Int32) -> TrialPlan = index => {
    let seed_value = config.practice_seed + (index - 1).to_int64()
    let seed = try! @two_interval.State::new(seed_value)
    crowding_plan(1, seed, config.practice_level(0.5), build~, config~)
  }
  let practice = practice_at(1)
  let fresh = trial_with_config_snapshot(
    trial_state(
      crowding_plan(
        1,
        try! @two_interval.State::new(initial.cursor),
        initial.contrast,
        build~,
        config~,
      ),
      staircase=initial,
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
    renderer: crowding_renderer(),
    advance: if session_build {
      if config == default_config_for(Crowding, slot) {
        crowding_session_advance
      } else {
        crowding_session_advance_with(config)
      }
    } else {
      crowding_advance
    },
    config: Some(config),
  }
}

///|
let crowding_direction_protocol_id = "crowding_opening_direction_4afc_v1"

///|
let crowding_direction_key_mapping = "right:ArrowRight_or_1;down:ArrowDown_or_2;left:ArrowLeft_or_3;up:ArrowUp_or_4"

///|
fn crowding_direction_plan(
  id : Int32,
  cursor : @two_interval.State,
  contrast : Double,
  build~ : ScienceBuild = science_050_build,
  config? : ExperimentConfig,
) -> TrialPlan {
  let config = match config {
    Some(config) => config
    None => default_config_for(CrowdingDirection, SessionA)
  }
  let draw = cursor.plan()
  let (first, _) = draw.target_flags()
  let target = if first { First } else { Second }
  let condition = if config == default_config_for(CrowdingDirection, SessionA) {
    crowding_condition(crowding_opening_for(id), contrast)
  } else {
    crowding_condition_with(crowding_opening_for(id), contrast, config)
  }
  apply_plan_timing(
    {
      ..synthetic_plan(target~),
      id,
      contrast,
      crowding: Some(condition),
      crowding_direction: Some(true),
      gap_ms: 0.0,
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
fn crowding_direction_initial(
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(CrowdingDirection, slot)
  }
  let base = crowding_initial(slot, config~)
  {
    ..base,
    contrast: config.staircase.start_level,
    session: Some(new_session_record(config.staircase_record())),
  }
}

///|
fn crowding_direction_advance_with(
  config : ExperimentConfig,
) -> StaircaseAdvance {
  (plan, before, correct) => {
    session_advance_with(plan, before, correct, config.staircase_record(), (
      id,
      cursor,
      contrast,
    ) => {
      Some(
        crowding_direction_plan(
          id,
          cursor,
          contrast,
          build=plan.source.build(),
          config~,
        ),
      )
    })
  }
}

///|
fn crowding_direction_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  crowding_direction_advance_with(
    default_config_for(CrowdingDirection, SessionA),
  )(plan, before, correct)
}

///|
fn crowding_direction_storage(
  slot : SessionSlot,
  build : ScienceBuild,
) -> TrialStorage {
  storage_for_config(
    CrowdingDirection,
    slot,
    build,
    default_config_for(CrowdingDirection, slot),
  )
}

///|
fn crowding_direction_renderer() -> TrialRenderer {
  let mut target = First
  let prepare = (inputs : Inputs, display : Display, plan : TrialPlan) => {
    let cal = attempt_calibration(inputs, display)
    guard cal.width_buffer_px >= 512 && cal.height_buffer_px >= 512 else {
      return Err(
        minimum_buffer_notice(cal.width_buffer_px, cal.height_buffer_px),
      )
    }
    try {
      let frames = crowding_frames(cal, plan)
      let output = frames.window
      guard single_prepare_pixels(
        b"",
        frames.present,
        frames.background_gray8.to_int(),
        cal.width_buffer_px,
        cal.height_buffer_px,
        output.left_px,
        output.top_px,
        output.width_px,
        output.height_px,
      ) else {
        return Err("画布缓冲不可用，未开始。")
      }
      target = First
      Ok(None)
    } catch {
      @crowding.Clipped =>
        Err(
          "刺激会被画布边缘截断，未开始。请复核校准和显示范围。",
        )
      @crowding.PixelLimit(..) =>
        Err("拥挤阵列超过单帧像素上限，未开始。")
      @crowding.InvalidLetterSize
      | @crowding.InvalidGapRatio
      | @crowding.InvalidGridSize
      | @crowding.InvalidContrast =>
        Err("拥挤条件无效，未开始。请重新开始会话。")
      _ => Err("Science 渲染器无法准备拥挤刺激，未开始。")
    }
  }
  let paint = (interval : Interval?) => {
    let label = match interval {
      Some(First) => "first"
      Some(Second) => "second"
      None => "gap"
    }
    single_paint_pixels(interval == Some(target), label)
  }
  (prepare, paint, single_clear_pixels, _ => ())
}

///|
fn crowding_direction_training(
  slot : SessionSlot,
  build : ScienceBuild,
  config? : ExperimentConfig,
) -> Training {
  let config = match config {
    Some(config) => config
    None => default_config_for(CrowdingDirection, slot)
  }
  let initial = crowding_direction_initial(slot, config~)
  let practice_at : (Int32) -> TrialPlan = index => {
    let seed_value = config.practice_seed + (index - 1).to_int64()
    let seed = try! @two_interval.State::new(seed_value)
    crowding_direction_plan(
      1,
      seed,
      config.practice_level(initial.contrast),
      build~,
      config~,
    )
  }
  let practice = practice_at(1)
  let fresh = trial_with_config_snapshot(
    trial_state(
      crowding_direction_plan(
        1,
        try! @two_interval.State::new(initial.cursor),
        initial.contrast,
        build~,
        config~,
      ),
      staircase=initial,
    ),
    config,
    slot,
  )
  {
    storage: if config == default_config_for(CrowdingDirection, slot) {
      crowding_direction_storage(slot, build)
    } else {
      storage_for_config(CrowdingDirection, slot, build, config)
    },
    fresh,
    practice,
    practice_at,
    practice_count: config.practice_trials,
    renderer: crowding_direction_renderer(),
    advance: if config == default_config_for(CrowdingDirection, slot) {
      crowding_direction_advance
    } else {
      crowding_direction_advance_with(config)
    },
    config: Some(config),
  }
}
