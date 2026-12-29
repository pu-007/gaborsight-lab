///|
/// Configuration recorded with each single-target staircase session.
/// Levels are Michelson contrast ratios; ratios are geometric multipliers.
fn single_session_config_record() -> SessionConfigRecord {
  {
    start_level: 0.4,
    min_level: 0.1,
    max_level: 0.9,
    step_domain: Some("geometric"),
    decrease_ratio: Some(0.5),
    increase_ratio: Some(2.0),
    decrease_step: None,
    increase_step: None,
    target_reversals: 2,
    max_valid_trials: 12,
    discard_initial_reversals: 0,
    min_used_reversals: 2,
  }
}

///|
fn config_domain_name(config : SessionConfigRecord) -> String {
  match config.step_domain {
    None | Some("geometric") => "geometric"
    Some(other) => other
  }
}

///|
fn session_config_same(
  a : SessionConfigRecord,
  b : SessionConfigRecord,
) -> Bool {
  a.start_level == b.start_level &&
  a.min_level == b.min_level &&
  a.max_level == b.max_level &&
  a.target_reversals == b.target_reversals &&
  a.max_valid_trials == b.max_valid_trials &&
  a.discard_initial_reversals == b.discard_initial_reversals &&
  a.min_used_reversals == b.min_used_reversals &&
  config_domain_name(a) == config_domain_name(b) &&
  (if config_domain_name(a) == "linear" {
    a.decrease_step == b.decrease_step && a.increase_step == b.increase_step
  } else if config_domain_name(a) == "geometric" {
    a.decrease_ratio == b.decrease_ratio && a.increase_ratio == b.increase_ratio
  } else {
    false
  })
}

///|
fn science_session_config(
  config : SessionConfigRecord,
) -> @staircase.SessionConfig? {
  let domain = match config.step_domain {
    None | Some("geometric") =>
      match (config.decrease_ratio, config.increase_ratio) {
        (Some(decrease_ratio), Some(increase_ratio)) =>
          @staircase.Geometric(decrease_ratio~, increase_ratio~)
        _ => return None
      }
    Some("linear") =>
      match (config.decrease_step, config.increase_step) {
        (Some(decrease_step), Some(increase_step)) =>
          @staircase.Linear(decrease_step~, increase_step~)
        _ => return None
      }
    _ => return None
  }
  let validated = @staircase.SessionConfig::new(
    start_level=config.start_level,
    min_level=config.min_level,
    max_level=config.max_level,
    step_domain=domain,
    target_reversals=config.target_reversals,
    max_valid_trials=config.max_valid_trials,
    discard_initial_reversals=config.discard_initial_reversals,
    min_used_reversals=config.min_used_reversals,
  ) catch {
    _ => return None
  }
  Some(validated)
}

///|
fn new_session_record(config : SessionConfigRecord) -> SessionRecord {
  {
    algorithm_version: @staircase.algorithm_version,
    config,
    responses: [],
    valid_count: 0,
    reversal_count: 0,
    bound_hit_count: 0,
    stop_reason: None,
  }
}

///|
fn replay_session(record : SessionRecord) -> @staircase.Session? {
  guard science_session_config(record.config) is Some(config) else {
    return None
  }
  let mut session = @staircase.Session::new(config)
  for response in record.responses {
    let (next, _) = session.respond(correct=response)
    session = next
  }
  Some(session)
}

///|
fn science_stop_name(stop : @staircase.StopReason?) -> String? {
  match stop {
    Some(ReversalTarget) => Some("ReversalTarget")
    Some(ValidTrialLimit) => Some("ValidTrialLimit")
    None => None
  }
}

///|

///|
fn estimate_reason_text(reason : @staircase.EstimateReason) -> String {
  match reason {
    Estimated => "estimated"
    NoValidResponses => "no_valid_responses"
    NotStopped => "not_stopped"
    InsufficientReversals => "insufficient_reversals"
    BoundDominated => "bound_dominated"
    UnrepresentableThreshold => "unrepresentable_threshold"
  }
}

///|
fn estimate_reason_science(reason : @staircase.EstimateReason) -> String {
  match reason {
    Estimated => "Estimated"
    NoValidResponses => "NoValidResponses"
    NotStopped => "NotStopped"
    InsufficientReversals => "InsufficientReversals"
    BoundDominated => "BoundDominated"
    UnrepresentableThreshold => "UnrepresentableThreshold"
  }
}

///|
fn estimate_reason_message(reason : @staircase.EstimateReason) -> String {
  match reason {
    Estimated => "阈值估计"
    NoValidResponses => "阈值缺失：没有有效作答。"
    NotStopped => "阈值缺失：会话尚未由阶梯规则停止。"
    InsufficientReversals => "阈值缺失：可用的反转次数不足。"
    BoundDominated => "阈值缺失：边界命中占据主导。"
    UnrepresentableThreshold => "阈值缺失：还原阈值不可表示。"
  }
}

///|
fn session_estimate(trial : Trial) -> @staircase.Estimate? {
  guard trial.staircase is Some({ session: Some(record), .. }) else {
    return None
  }
  guard replay_session(record) is Some(session) else { return None }
  Some(session.estimate())
}

///|
fn trial_session_config(trial : Trial) -> SessionConfigRecord? {
  match trial.staircase {
    Some({ session: Some(record), .. }) => Some(record.config)
    _ => None
  }
}

///|
fn single_session_initial(
  slot : SessionSlot,
  config? : ExperimentConfig,
) -> StaircaseState {
  let config = match config {
    Some(config) => config
    None => default_config_for(Single, slot)
  }
  let base = single_initial(slot)
  {
    ..base,
    cursor: config.initial_seed(slot, 1L, 30000L),
    contrast: config.staircase.start_level,
    session: Some(new_session_record(config.staircase_record())),
  }
}

///|
fn science_step_name(step : @staircase.Step) -> String {
  match step {
    Hold => "Hold"
    Increase => "Increase"
    Decrease => "Decrease"
  }
}

///|
/// Replay the recorded responses and apply one valid response. Returns the
/// updated session record and Science transition, or `None` when the stored
/// configuration no longer matches the expected protocol configuration.
fn session_record_response(
  before : StaircaseState,
  correct : Bool,
  expected : SessionConfigRecord,
) -> (SessionRecord, @staircase.Transition)? {
  guard before.session is Some(record) else { return None }
  guard session_config_same(record.config, expected) else { return None }
  guard science_session_config(record.config) is Some(config) else {
    return None
  }
  let mut session = @staircase.Session::new(config)
  for response in record.responses {
    let (next, _) = session.respond(correct=response)
    session = next
  }
  let (next_session, transition) = session.respond(correct~)
  let responses = record.responses.copy()
  responses.push(correct)
  let after_session : SessionRecord = {
    algorithm_version: @staircase.algorithm_version,
    config: record.config,
    responses,
    valid_count: next_session.valid_count(),
    reversal_count: next_session.reversal_count(),
    bound_hit_count: next_session.bound_hit_count(),
    stop_reason: science_stop_name(next_session.stop_reason()),
  }
  Some((after_session, transition))
}

///|
/// Apply one valid response to the recorded Science staircase session. The
/// recorded `step` is the applied level change; the requested direction and
/// movement flags come directly from Science `Transition`.
fn session_advance_with(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
  expected : SessionConfigRecord,
  next_plan : (Int32, @two_interval.State, Double) -> TrialPlan?,
) -> StaircaseAdvanceResult {
  guard session_record_response(before, correct, expected)
    is Some((after_session, transition)) else {
    return StaircaseAdvanceResult::fixed(before, 0.0, None)
  }
  let next_streak = match transition.step {
    Hold => before.streak + 1
    _ => 0
  }
  let (_, cursor) = plan.source.random_states.unwrap()
  let after : StaircaseState = {
    ..before,
    cursor,
    streak: next_streak,
    contrast: transition.level_after,
    session: Some(after_session),
  }
  let step = transition.level_after - transition.level_before
  let next = if after_session.stop_reason is None {
    next_plan(
      plan.id + 1,
      try! @two_interval.State::new(cursor),
      transition.level_after,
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
fn single_session_advance_with(config : ExperimentConfig) -> StaircaseAdvance {
  (plan, before, correct) => {
    session_advance_with(plan, before, correct, config.staircase_record(), (
      id,
      cursor,
      contrast,
    ) => {
      Some(
        single_plan(id, cursor, contrast, build=plan.source.build(), config~),
      )
    })
  }
}

///|
fn single_session_advance(
  plan : TrialPlan,
  before : StaircaseState,
  correct : Bool,
) -> StaircaseAdvanceResult {
  single_session_advance_with(default_config_for(Single, SessionA))(
    plan, before, correct,
  )
}

///|
fn trial_session_stop_reason(trial : Trial) -> String? {
  match trial.staircase {
    Some({ session: Some({ stop_reason, .. }), .. }) => stop_reason
    _ => None
  }
}

///|
fn bool_text_opt(value : Bool?) -> String {
  match value {
    Some(true) => "true"
    Some(false) => "false"
    None => ""
  }
}

///|
fn round_six(value : Double) -> String {
  (@double.round(value * 1000000.0) / 1000000.0).to_string()
}

///|
fn optional_double_json(value : Double?) -> Json {
  match value {
    Some(number) => @json.to_json(number)
    None => {
      let none : Double? = None
      @json.to_json(none)
    }
  }
}

///|
fn optional_string_json(value : String?) -> Json {
  match value {
    Some(text) => @json.to_json(text)
    None => {
      let none : String? = None
      @json.to_json(none)
    }
  }
}
