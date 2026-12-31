///|
#derive(ToJson, FromJson)
priv struct SavedTrial {
  version : Int32
  slot : SessionSlot
  protocol_version : Int32?
  trial : Trial
}

///|
fn TrialStorage::needs_calibration(self : TrialStorage) -> Bool {
  self.frequency_cpd is Some(_) ||
  self.mode == Crowding ||
  self.mode == CrowdingDirection
}

///|
fn SessionSlot::name(self : SessionSlot) -> String {
  match self {
    SessionA => "a"
    SessionB => "b"
  }
}

///|
fn TrialStorage::key(self : TrialStorage) -> String {
  let base = self.legacy_key()
  let with_build = match self.build.artifact {
    Some(value) => base + ":" + value.kind + ":" + value.sha256
    None if (self.mode == SingleTarget && self.build == triplet_legacy_build) ||
      (
        self.mode != ClearImage &&
        self.mode != ClearFullImage &&
        self.build == training_source_build
      ) => base + ":source:" + self.build.revision.unwrap()
    None => base
  }
  match self.config_fingerprint {
    Some(fingerprint) => with_build + ":cfg:" + fingerprint
    None => with_build
  }
}

///|
/// Canonical storage identity for a mode, slot, build and configuration.
/// Default standard configurations preserve the historical key exactly;
/// changed configurations get a deterministic suffix so old records stay
/// untouched and distinct configurations cannot collide.
fn storage_for_config(
  kind : ExperimentKind,
  slot : SessionSlot,
  build : ScienceBuild,
  config : ExperimentConfig,
) -> TrialStorage {
  {
    slot,
    build,
    algorithm: @two_interval.algorithm_version,
    frequency_cpd: if kind.uses_frequency() {
      Some(config.stimulus.frequency_cpd)
    } else {
      None
    },
    mode: kind.training_mode(),
    config_fingerprint: if config_needs_suffix(config, slot) {
      Some(config.fingerprint())
    } else {
      None
    },
  }
}

///|
fn TrialStorage::legacy_key(self : TrialStorage) -> String {
  if self.mode == ClearImage {
    return "gabor-sight:clear:linear-demo:v1:" + self.slot.name()
  }
  if self.mode == ClearFullImage {
    return "gabor-sight:clear:full:v1:" + self.slot.name()
  }
  if self.mode == MovingGabor {
    return "gabor-sight:moving_gabor:v1:" + self.slot.name()
  }
  if self.mode == Crowding {
    return "gabor-sight:crowding:v1:" + self.slot.name()
  }
  if self.mode == CrowdingDirection {
    return "gabor-sight:crowding-direction:v1:" + self.slot.name()
  }
  if self.mode.triplet() is Some(protocol) {
    return "gabor-sight:" +
      protocol.id() +
      ":v" +
      triplet_protocol_version.to_string() +
      ":" +
      self.slot.name()
  }
  let prefix = if self.frequency_cpd is Some(_) {
    "gabor-sight:single:training:v1:"
  } else {
    "gabor-sight:single:v1:"
  }
  prefix + self.slot.name()
}

///|
extern "js" fn read_trial_checkpoint(key : String) -> String =
  #| key => {
  #|   try {
  #|     if (typeof localStorage === 'undefined') return '';
  #|     const raw = localStorage.getItem(key);
  #|     return raw === null ? '' : (raw || 'null');
  #|   } catch (_) { return 'null'; }
  #| }

///|
extern "js" fn write_trial_checkpoint(key : String, value : String) -> Bool =
  #| (key, value) => { try { localStorage.setItem(key, value); return true } catch (_) { return false } }

///|
priv enum StorageConfigState {
  ConfigAbsent
  ConfigValid(ExperimentConfig)
  ConfigInvalid
}

///|
fn experiment_kind_for_mode(mode : TrainingMode) -> ExperimentKind? {
  match mode {
    SingleTarget => Some(Single)
    ClearFullImage => Some(ClearFull)
    MovingGabor => Some(Moving)
    Crowding => Some(Crowding)
    CrowdingDirection => Some(CrowdingDirection)
    Triplet(protocol) =>
      if protocol.is_full() {
        Some(triplet_protocol_kind(protocol))
      } else {
        None
      }
    ClearImage => None
  }
}

///|
fn storage_config_state(
  storage : TrialStorage,
  snapshot : ExperimentConfig?,
) -> StorageConfigState {
  match experiment_kind_for_mode(storage.mode) {
    None =>
      match snapshot {
        None => ConfigAbsent
        Some(_) => ConfigInvalid
      }
    Some(kind) =>
      match snapshot {
        Some(config) =>
          if !supports_adaptive_sessions(storage.build) ||
            config.kind != kind ||
            config.protocol_id != kind.protocol_id() ||
            config.protocol_version != 1 ||
            !validate_config(config).is_empty() ||
            storage.mode != kind.training_mode() ||
            storage.frequency_cpd !=
            (if kind.uses_frequency() {
              Some(config.stimulus.frequency_cpd)
            } else {
              None
            }) ||
            (if config_needs_suffix(config, storage.slot) {
              storage.config_fingerprint != Some(config.fingerprint())
            } else {
              storage.config_fingerprint is Some(_)
            }) {
            ConfigInvalid
          } else {
            ConfigValid(config)
          }
        None =>
          if storage.config_fingerprint is Some(_) {
            ConfigInvalid
          } else {
            let config = default_config_for(kind, storage.slot)
            let config = match (kind.uses_frequency(), storage.frequency_cpd) {
              (true, Some(frequency)) =>
                {
                  ..config,
                  stimulus: { ..config.stimulus, frequency_cpd: frequency, },
                }
              _ => config
            }
            ConfigValid(config)
          }
      }
  }
}

///|
fn default_storage_config(storage : TrialStorage) -> ExperimentConfig? {
  match storage_config_state(storage, None) {
    ConfigValid(config) => Some(config)
    _ => None
  }
}

///|
fn checkpoint_plan_with(
  storage : TrialStorage,
  plan : TrialPlan,
  config : ExperimentConfig?,
) -> Bool {
  guard plan.triplet.map(condition => condition.protocol) ==
    storage.mode.triplet() &&
    plan.source.build() == storage.build &&
    plan.source.algorithm_version == storage.algorithm else {
    return false
  }
  if storage.mode == ClearImage {
    guard clear_build_supported(storage.build) else { return false }
    guard plan.moving is None && plan.crowding is None else { return false }
    return clear_checkpoint_plan(clear_science_for(storage.build), plan)
  }
  if storage.mode == ClearFullImage {
    guard supports_adaptive_sessions(storage.build) else { return false }
    guard plan.moving is None && plan.crowding is None && plan.triplet is None else {
      return false
    }
    let cfg = match config {
      Some(config) => config
      None => default_config_for(ClearFull, storage.slot)
    }
    return clear_full_checkpoint_plan(
      clear_science_for(storage.build),
      plan,
      config=cfg,
    )
  }
  if storage.mode == MovingGabor {
    let cfg = match config {
      Some(config) => config
      None => default_config_for(Moving, storage.slot)
    }
    guard plan.moving is Some(condition) &&
      plan.triplet is None &&
      plan.clear_stimulus is None &&
      plan.crowding is None &&
      plan.crowding_direction is None &&
      plan.contrast == condition.shift_deg &&
      plan.contrast >= cfg.staircase.min_level &&
      plan.contrast <= cfg.staircase.max_level &&
      plan.gap_ms == 0.0 &&
      plan.id > 0 &&
      plan.id <=
      (if storage.build == science_040_build {
        moving_plan_count
      } else {
        cfg.staircase.max_valid_trials
      }) &&
      plan.source.random_states is Some((cursor, _)) &&
      cursor > 0 &&
      cursor < 2147483647 &&
      plan.stimulus_ms.is_finite() &&
      plan.stimulus_ms > 0 &&
      plan.response_ms.is_finite() &&
      plan.response_ms > 0 &&
      plan.max_frame_ms.is_finite() &&
      plan.max_frame_ms >= 0 &&
      plan.max_lateness_ms.is_finite() &&
      plan.max_lateness_ms >= 0 else {
      return false
    }
    let cursor_state = @two_interval.State::new(cursor) catch {
      _ => return false
    }
    return plan ==
      moving_plan(
        plan.id,
        cursor_state,
        plan.contrast,
        build=storage.build,
        config=cfg,
      )
  }
  if storage.mode == CrowdingDirection {
    let cfg = match config {
      Some(config) => config
      None => default_config_for(CrowdingDirection, storage.slot)
    }
    guard plan.crowding is Some(condition) &&
      plan.crowding_direction == Some(true) &&
      plan.triplet is None &&
      plan.clear_stimulus is None &&
      plan.moving is None &&
      plan.contrast == condition.contrast &&
      plan.contrast >= cfg.staircase.min_level &&
      plan.contrast <= cfg.staircase.max_level &&
      plan.gap_ms == 0.0 &&
      plan.id > 0 &&
      plan.id <= cfg.staircase.max_valid_trials &&
      plan.source.random_states is Some((cursor, _)) &&
      cursor > 0 &&
      cursor < 2147483647 &&
      plan.stimulus_ms.is_finite() &&
      plan.stimulus_ms > 0 &&
      plan.response_ms.is_finite() &&
      plan.response_ms > 0 &&
      plan.max_frame_ms.is_finite() &&
      plan.max_frame_ms >= 0 &&
      plan.max_lateness_ms.is_finite() &&
      plan.max_lateness_ms >= 0 else {
      return false
    }
    let cursor_state = @two_interval.State::new(cursor) catch {
      _ => return false
    }
    return plan ==
      crowding_direction_plan(
        plan.id,
        cursor_state,
        plan.contrast,
        build=storage.build,
        config=cfg,
      )
  }
  if storage.mode == Crowding {
    let cfg = match config {
      Some(config) => config
      None => default_config_for(Crowding, storage.slot)
    }
    guard plan.crowding is Some(condition) &&
      plan.crowding_direction is None &&
      plan.triplet is None &&
      plan.clear_stimulus is None &&
      plan.moving is None &&
      plan.contrast == condition.contrast &&
      plan.contrast >= cfg.staircase.min_level &&
      plan.contrast <= cfg.staircase.max_level &&
      plan.id > 0 &&
      plan.id <=
      (if storage.build == science_040_build {
        crowding_plan_count
      } else {
        cfg.staircase.max_valid_trials
      }) &&
      plan.source.random_states is Some((cursor, _)) &&
      cursor > 0 &&
      cursor < 2147483647 &&
      plan.stimulus_ms.is_finite() &&
      plan.stimulus_ms > 0 &&
      plan.gap_ms.is_finite() &&
      plan.gap_ms > 0 &&
      plan.response_ms.is_finite() &&
      plan.response_ms > 0 &&
      plan.max_frame_ms.is_finite() &&
      plan.max_frame_ms >= 0 &&
      plan.max_lateness_ms.is_finite() &&
      plan.max_lateness_ms >= 0 else {
      return false
    }
    let cursor_state = @two_interval.State::new(cursor) catch {
      _ => return false
    }
    return plan ==
      crowding_plan(
        plan.id,
        cursor_state,
        plan.contrast,
        build=storage.build,
        config=cfg,
      )
  }
  guard plan.clear_stimulus is None &&
    plan.moving is None &&
    plan.crowding is None else {
    return false
  }
  if plan.triplet is Some(condition) {
    guard plan.source.random_states is Some((cursor, _)) &&
      cursor > 0 &&
      cursor < 2147483647 else {
      return false
    }
    let protocol = condition.protocol
    let cfg = match config {
      Some(config) => config
      None => default_config_for(triplet_protocol_kind(protocol), storage.slot)
    }
    let mut spacing_lambda : Double? = None
    let mut id_limit : Int32 = single_plan_count
    if protocol.is_full() {
      id_limit = cfg.staircase.max_valid_trials
      if protocol.is_spacing() {
        guard condition.spacing is Some({ value, .. }) &&
          value >= cfg.staircase.min_level &&
          value <= cfg.staircase.max_level &&
          plan.contrast == cfg.stimulus.target_contrast else {
          return false
        }
        spacing_lambda = Some(value)
      } else {
        guard plan.contrast >= cfg.staircase.min_level &&
          plan.contrast <= cfg.staircase.max_level else {
          return false
        }
      }
    } else if protocol.is_spacing() {
      guard condition.spacing is Some({ value, .. }) &&
        valid_spacing(value) &&
        plan.contrast == 0.4 else {
        return false
      }
      spacing_lambda = Some(value)
    } else {
      guard plan.contrast >= 0.1 && plan.contrast <= 0.6 else { return false }
    }
    return plan.id > 0 &&
      plan.id <= id_limit &&
      plan ==
      triplet_plan(
        protocol,
        plan.id,
        {
          cursor,
          streak: 0,
          contrast: plan.contrast,
          spacing_lambda,
          session: None,
        },
        build=storage.build,
        config=cfg,
      )
  }
  let cfg = match config {
    Some(config) => config
    None => default_config_for(Single, storage.slot)
  }
  let id_ok = if uses_science_session(storage.build) {
    plan.id > 0 && plan.id <= cfg.staircase.max_valid_trials
  } else {
    plan.id > 0
  }
  id_ok &&
  plan.contrast >= cfg.staircase.min_level &&
  plan.contrast <= cfg.staircase.max_level &&
  plan.stimulus_ms.is_finite() &&
  plan.stimulus_ms > 0 &&
  plan.gap_ms.is_finite() &&
  plan.gap_ms > 0 &&
  plan.response_ms.is_finite() &&
  plan.response_ms > 0 &&
  plan.max_frame_ms.is_finite() &&
  plan.max_frame_ms >= 0 &&
  plan.max_lateness_ms.is_finite() &&
  plan.max_lateness_ms >= 0
}

///|
fn checkpoint_plan(storage : TrialStorage, plan : TrialPlan) -> Bool {
  checkpoint_plan_with(storage, plan, default_storage_config(storage))
}

///|
/// 0.3.0 session records are validated against the current fixed Lab config
/// and exact Science replay. A future config change must keep a separate
/// read-only history route instead of admitting mismatched configs here.
fn session_state_valid(
  state : StaircaseState,
  expected : SessionConfigRecord,
) -> Bool {
  match state.session {
    None => true
    Some(record) => {
      guard record.algorithm_version == @staircase.algorithm_version &&
        session_config_same(record.config, expected) &&
        record.responses.length() == record.valid_count &&
        record.valid_count >= 0 &&
        record.reversal_count >= 0 &&
        record.bound_hit_count >= 0 else {
        return false
      }
      guard replay_session(record) is Some(session) else { return false }
      session.level() == state.spacing_lambda.unwrap_or(state.contrast) &&
      session.valid_count() == record.valid_count &&
      session.reversal_count() == record.reversal_count &&
      session.bound_hit_count() == record.bound_hit_count &&
      science_stop_name(session.stop_reason()) == record.stop_reason
    }
  }
}

///|
fn plan_session_config(
  plan : TrialPlan,
  config : ExperimentConfig?,
) -> SessionConfigRecord {
  match config {
    Some(config) => config.staircase_record()
    None =>
      if plan.moving is Some(_) {
        moving_session_config_record()
      } else if plan.crowding is Some(_) {
        crowding_session_config_record()
      } else if plan.triplet is Some(condition) {
        triplet_session_config_record(condition.protocol)
      } else if plan.clear_stimulus is Some(_) {
        clear_session_config_record()
      } else {
        single_session_config_record()
      }
  }
}

///|
fn plan_supports_session(plan : TrialPlan) -> Bool {
  if plan.moving is Some(_) ||
    plan.crowding is Some(_) ||
    plan.clear_stimulus is Some(_) {
    supports_adaptive_sessions(plan.source.build())
  } else if plan.triplet is Some(condition) {
    condition.protocol.is_full() &&
    supports_adaptive_sessions(plan.source.build())
  } else {
    true
  }
}

///|
fn checkpoint_staircase_with(
  plan : TrialPlan,
  state : StaircaseState?,
  committed~ : Bool,
  config : ExperimentConfig?,
) -> Bool {
  match (plan.source.random_states, state) {
    (Some((before, after)), Some(state)) => {
      let contrast_ok = match config {
        Some(cfg) =>
          match plan.triplet {
            Some(condition) if condition.protocol.is_spacing() =>
              state.contrast == cfg.stimulus.target_contrast
            _ =>
              state.contrast >= cfg.staircase.min_level &&
              state.contrast <= cfg.staircase.max_level
          }
        None =>
          state.contrast >= 0 &&
          state.contrast <=
          (if plan.moving is Some(_) { moving_max_deg } else { 1.0 })
      }
      before > 0 &&
      before < 2147483647 &&
      after > 0 &&
      after < 2147483647 &&
      state.cursor == (if committed { after } else { before }) &&
      state.streak >= 0 &&
      state.streak <= 2 &&
      contrast_ok &&
      (committed || state.contrast == plan.contrast) &&
      (match state.session {
        Some(_) =>
          plan_supports_session(plan) &&
          session_state_valid(state, plan_session_config(plan, config))
        None => true
      }) &&
      (match (plan.triplet, state.spacing_lambda) {
        (Some({ protocol, spacing: Some(spacing), .. }), Some(value)) if protocol.is_spacing() => {
          let spacing_ok = match config {
            Some(cfg) =>
              value.is_finite() &&
              value >= cfg.staircase.min_level &&
              value <= cfg.staircase.max_level
            None =>
              if protocol.is_full() {
                valid_full_spacing(value)
              } else {
                valid_spacing(value)
              }
          }
          let target = match config {
            Some(cfg) => cfg.stimulus.target_contrast
            None => 0.4
          }
          spacing_ok &&
          state.contrast == target &&
          (committed || value == spacing.value)
        }
        (Some({ protocol, spacing: Some(_), .. }), _) if protocol.is_spacing() =>
          false
        (_, None) => true
        _ => false
      })
    }
    (None, None) => true
    _ => false
  }
}

///|
fn checkpoint_attempt_with(
  plan : TrialPlan,
  attempt : TrialAttempt,
  config : ExperimentConfig?,
) -> Bool {
  let outcome_matches_plan = match attempt.outcome {
    ValidOpening(_) => plan.crowding_direction == Some(true)
    Valid(_) => plan.crowding_direction != Some(true)
    _ => true
  }
  outcome_matches_plan &&
  attempt.plan_id == plan.id &&
  attempt.target == plan.target &&
  attempt.source == plan.source &&
  attempt.contrast == plan.contrast &&
  (if plan.triplet is Some(condition) {
    attempt.plan_snapshot == Some(plan) &&
    checkpoint_staircase_with(
      plan,
      attempt.staircase_before,
      committed=false,
      config,
    ) &&
    (match attempt.calibration {
      Some(cal) =>
        try attempt.layout == Some(triplet_layout(cal, condition)) catch {
          _ => false
        }
      None => false
    }) &&
    (attempt.outcome is Valid(_) || attempt.step is None)
  } else {
    attempt.layout is None &&
    (attempt.plan_snapshot is None || attempt.plan_snapshot == Some(plan))
  })
}

///|
fn AttemptCalibration::has_confirmable_card_width(
  self : AttemptCalibration,
) -> Bool {
  let scale = self.width_buffer_px.to_double() / self.width_css_px
  let card_css = (self.card_buffer_px / scale).round()
  // The HTML range input and Confirm admit only positive Int32 CSS widths.
  // Recover the nearest candidate, then reproduce the recorded forward
  // calculation to avoid requiring exact equality after a floating-point inverse.
  card_css >= 1 &&
  card_css <= 2147483647.0 &&
  card_css <= self.width_css_px &&
  card_buffer_width(card_css, self.width_css_px, self.width_buffer_px) ==
  self.card_buffer_px
}

///|
fn checkpoint_calibration(
  attempt : TrialAttempt,
  previous : TrialAttempt?,
  triplet~ : Bool,
) -> Bool {
  guard attempt.calibration is Some(calibration) else { return false }
  let minimum = if triplet { 1 } else { 512 }
  guard calibration.card_mm == 85.6 &&
    calibration.card_buffer_px > 0 &&
    calibration.card_buffer_px <= calibration.width_buffer_px.to_double() &&
    calibration.distance_mm.is_finite() &&
    calibration.distance_mm > 0 &&
    calibration.width_css_px.is_finite() &&
    calibration.width_css_px > 0 &&
    calibration.height_css_px.is_finite() &&
    calibration.height_css_px > 0 &&
    calibration.width_buffer_px >= minimum &&
    calibration.height_buffer_px >= minimum &&
    calibration.has_confirmable_card_width() &&
    attempt.calibration_epoch > 0 &&
    attempt.calibration_epoch < 2147483647 else {
    return false
  }
  guard previous is Some(last) else { return true }
  attempt.calibration_epoch > last.calibration_epoch ||
  (
    attempt.calibration_epoch == last.calibration_epoch &&
    attempt.calibration == last.calibration &&
    (last.outcome is Valid(_) || last.outcome is ValidOpening(_))
  )
}

///|
fn valid_checkpoint(storage : TrialStorage, trial : Trial) -> Bool {
  let config : ExperimentConfig? = match
    storage_config_state(storage, trial.config_snapshot) {
    ConfigValid(config) => Some(config)
    ConfigAbsent => None
    ConfigInvalid => return false
  }
  let plan_ok = match config {
    Some(_) => checkpoint_plan_with(storage, trial.plan, config)
    None => checkpoint_plan(storage, trial.plan)
  }
  guard trial.frequency_cpd == storage.frequency_cpd && plan_ok else {
    return false
  }
  let session_expected = match storage.mode {
    SingleTarget => uses_science_session(storage.build)
    MovingGabor | Crowding | CrowdingDirection | ClearFullImage =>
      supports_adaptive_sessions(storage.build)
    Triplet(protocol) =>
      protocol.is_full() && supports_adaptive_sessions(storage.build)
    ClearImage => false
  }
  guard (match trial.staircase {
    Some(state) => (state.session is Some(_)) == session_expected
    None => !session_expected
  }) else {
    return false
  }
  if trial.stopped is Some(_) {
    guard trial.stopped is Some(true) &&
      { ..trial, stopped: None, }.stop() == trial else {
      return false
    }
  }
  let triplet = storage.mode.triplet() is Some(_)
  let replay = triplet ||
    storage.build == single_legacy_build ||
    storage.build == triplet_legacy_build ||
    storage.build == training_source_build ||
    storage.build.artifact is Some(_)
  if replay {
    let replay_ok = match config {
      Some(_) => training_checkpoint_with(storage, trial, config)
      None => training_checkpoint(storage, trial)
    }
    if !replay_ok {
      return false
    }
  }
  let mut accepted = 0
  let mut last_committed = 0
  let mut previous = None
  for index, attempt in trial.attempts {
    guard attempt.id == index + 1 &&
      attempt.plan_id > last_committed &&
      attempt.source.build() == storage.build &&
      attempt.source.algorithm_version == storage.algorithm &&
      (
        !storage.needs_calibration() ||
        checkpoint_calibration(attempt, previous, triplet~)
      ) &&
      (match attempt.plan_snapshot {
        Some(plan) =>
          checkpoint_plan_with(storage, plan, config) &&
          checkpoint_attempt_with(plan, attempt, config)
        None => !replay
      }) else {
      return false
    }
    match attempt.outcome {
      Valid(choice) if attempt.selected == Some(choice) &&
        attempt.selected_opening is None => {
        accepted += 1
        last_committed = attempt.plan_id
      }
      ValidOpening(opening) if attempt.selected_opening == Some(opening) &&
        attempt.selected is None => {
        accepted += 1
        last_committed = attempt.plan_id
      }
      Invalid(_) if attempt.selected is None &&
        attempt.selected_opening is None &&
        attempt.staircase_after is None => ()
      _ => return false
    }
    previous = Some(attempt)
  }
  guard trial.accepted_responses == accepted else { return false }
  let terminal = trial.attempts.last()
  match (trial.stage, trial.active, trial.next_plan) {
    (Rendering(First), Some(open), None) =>
      open.id == trial.attempts.length() + 1 &&
      open.id == trial.next_attempt_id &&
      open.outcome == InProgress &&
      open.selected is None &&
      open.selected_opening is None &&
      open.staircase_after is None &&
      open.staircase_before == trial.staircase &&
      (
        !storage.needs_calibration() ||
        checkpoint_calibration(open, previous, triplet~)
      ) &&
      checkpoint_attempt_with(trial.plan, open, config) &&
      checkpoint_staircase_with(
        trial.plan,
        trial.staircase,
        committed=false,
        config,
      )
    (Retry, None, None) =>
      terminal is Some({ outcome: Invalid(_), .. } as attempt) &&
      trial.next_attempt_id == trial.attempts.length() &&
      attempt.staircase_before == trial.staircase &&
      checkpoint_attempt_with(trial.plan, attempt, config) &&
      checkpoint_staircase_with(
        trial.plan,
        trial.staircase,
        committed=false,
        config,
      )
    (Complete, None, next_plan) =>
      terminal is Some({ outcome: Valid(_) | ValidOpening(_), .. } as attempt) &&
      trial.next_attempt_id == trial.attempts.length() &&
      attempt.staircase_after == trial.staircase &&
      checkpoint_attempt_with(trial.plan, attempt, config) &&
      checkpoint_staircase_with(
        trial.plan,
        trial.staircase,
        committed=true,
        config,
      ) &&
      (match next_plan {
        Some(next) =>
          checkpoint_plan_with(storage, next, config) &&
          next.id > trial.plan.id &&
          checkpoint_staircase_with(
            next,
            trial.staircase,
            committed=false,
            config,
          )
        None => true
      })
    _ => false
  }
}

///|
fn decode_trial(storage : TrialStorage, raw : String) -> SavedTrial? {
  guard !raw.is_empty() && raw != "null" else { return None }
  let record : SavedTrial = @json.from_json(@json.parse(raw)) catch {
    _ => return None
  }
  guard record.version == 1 &&
    record.slot == storage.slot &&
    record.protocol_version ==
    storage.mode.triplet().map(_ => triplet_protocol_version) &&
    valid_checkpoint(storage, record.trial) else {
    return None
  }
  Some(record)
}

///|
fn restore_trial(storage : TrialStorage, raw : String) -> Trial? {
  guard decode_trial(storage, raw) is Some(record) else { return None }
  let trial = record.trial
  let required_calibration_epoch = if storage.needs_calibration() {
    trial.last_calibration_epoch() + 1
  } else {
    1
  }
  let trial = { ..trial, required_calibration_epoch, }
  guard trial.active is Some(open) else { return Some(trial) }
  let attempts = trial.attempts.copy()
  attempts.push({ ..open, outcome: Invalid(PageRestart), })
  Some({
    ..trial,
    stage: Retry,
    active: None,
    attempts,
    notice: "上一次尝试因页面关闭或刷新而中断。请重新校准后重试原计划。",
  })
}

///|
fn save_trial_due(previous : Trial, next : Trial) -> Bool {
  (previous.active is None) != (next.active is None) ||
  previous.stopped != next.stopped
}

///|
fn trial_record_json(storage : TrialStorage, trial : Trial) -> String {
  ignore(save_trial_before_adopting)
  let record : SavedTrial = {
    version: 1,
    slot: storage.slot,
    trial,
    protocol_version: storage.mode.triplet().map(_ => triplet_protocol_version),
  }
  @json.Json::Json(record).stringify()
}

///|
fn save_trial_before_adopting(
  previous : Trial,
  next : Trial,
  storage : TrialStorage?,
  write : (String, String) -> Bool,
) -> Bool {
  guard storage is Some(storage) else { return true }
  guard save_trial_due(previous, next) else { return true }
  write(storage.key(), trial_record_json(storage, next))
}

///|
/// Atomically compare and write one checkpoint. In Chromium and other
/// browsers with Web Locks, requests on the same checkpoint key are
/// serialized across tabs; an older page sees the newer raw value under the
/// lock and reports conflict instead of overwriting it. Without Web Locks the
/// fallback still compares the current raw snapshot, writes, and verifies the
/// read-back, while the page also listens for `storage` events. Status codes:
/// 1 = saved (or idempotent same value), 2 = conflict, 0 = storage error.
extern "js" fn commit_trial_checkpoint(
  key : String,
  expected : String,
  value : String,
  on_saved : () -> Unit,
  done : (Int32, String) -> Unit,
) =
  #| (key, expected, value, on_saved, done) => {
  #|   let finished = false;
  #|   const finish = (code, detail) => {
  #|     if (finished) return;
  #|     finished = true;
  #|     if (code === 1) {
  #|       // Archive inside the same exclusive lock as the checkpoint write so
  #|       // concurrent tabs cannot read and overwrite each other's index update.
  #|       try { on_saved(); } catch (_) {}
  #|     }
  #|     try { done(code, detail || ''); } catch (_) {}
  #|   };
  #|   const attempt = () => {
  #|     try {
  #|       const current = localStorage.getItem(key) ?? '';
  #|       if (current === value) { finish(1, ''); return; }
  #|       if (current !== expected) { finish(2, current); return; }
  #|       localStorage.setItem(key, value);
  #|       const read = localStorage.getItem(key) ?? '';
  #|       if (read === value) finish(1, ''); else finish(2, read);
  #|     } catch (error) {
  #|       finish(0, String(error && error.message || error));
  #|     }
  #|   };
  #|   try {
  #|     if (window.__gaborSightUnloading) { attempt(); return; }
  #|     if (typeof navigator !== 'undefined' && navigator.locks &&
  #|         typeof navigator.locks.request === 'function') {
  #|       navigator.locks.request(
  #|         'gabor-sight:checkpoint',
  #|         { mode: 'exclusive' },
  #|         () => { attempt(); }
  #|       ).catch(error => finish(0, String(error && error.message || error)));
  #|       return;
  #|     }
  #|   } catch (error) {
  #|     finish(0, String(error && error.message || error));
  #|     return;
  #|   }
  #|   attempt();
  #| }

///|
/// Subscribe to cross-tab `storage` events. Returns a cleanup function.
extern "js" fn listen_storage(cb : (String, String) -> Unit) -> () -> Unit =
  #| cb => {
  #|   if (typeof window === 'undefined') return () => {};
  #|   const handler = event => {
  #|     if (event.storageArea && event.storageArea !== localStorage) return;
  #|     if (!event.key) return;
  #|     cb(event.key, event.newValue === null ? '' : event.newValue);
  #|   };
  #|   window.addEventListener('storage', handler);
  #|   return () => window.removeEventListener('storage', handler);
  #| }

///|
extern "js" fn reload_lab_page() = "() => location.reload()"
