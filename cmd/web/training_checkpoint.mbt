///|
fn training_checkpoint(storage : TrialStorage, trial : Trial) -> Bool {
  match storage_config_state(storage, trial.config_snapshot) {
    ConfigInvalid => false
    ConfigAbsent => training_checkpoint_with(storage, trial, None)
    ConfigValid(config) =>
      training_checkpoint_with(storage, trial, Some(config))
  }
}

///|
/// Start at the slot's seed. Each valid attempt advances once. Invalid
/// attempts retain the expected draw, stimulus and staircase.
fn training_checkpoint_with(
  storage : TrialStorage,
  trial : Trial,
  config : ExperimentConfig?,
) -> Bool {
  let (initial, plan_at, advance) : (
    StaircaseState,
    (Int32, StaircaseState) -> TrialPlan?,
    StaircaseAdvance,
  ) = match storage.mode {
    ClearImage => {
      guard clear_build_supported(storage.build) else { return false }
      let science = clear_science_for(storage.build)
      (
        clear_initial(storage.slot),
        (id, state) => {
          clear_plan(
            science,
            id,
            try! @two_interval.State::new(state.cursor),
            clear_reference,
            state.contrast,
          )
        },
        (plan, state, correct) => clear_advance(science, plan, state, correct),
      )
    }
    ClearFullImage => {
      guard supports_adaptive_sessions(storage.build) else { return false }
      let cfg = match config {
        Some(config) => config
        None => default_config_for(ClearFull, storage.slot)
      }
      let science = clear_science_for(storage.build)
      (
        clear_full_session_initial(storage.slot, config=cfg),
        (id, state) => {
          clear_full_plan(
            science,
            id,
            try! @two_interval.State::new(state.cursor),
            cfg.stimulus.reference_contrast,
            state.contrast,
            config=cfg,
          )
        },
        (plan, state, correct) => {
          clear_full_advance(science, plan, state, correct, config=cfg)
        },
      )
    }
    MovingGabor =>
      if storage.build == science_040_build ||
        supports_adaptive_sessions(storage.build) {
        let cfg = match config {
          Some(config) => config
          None => default_config_for(Moving, storage.slot)
        }
        let session = supports_adaptive_sessions(storage.build)
        (
          if session {
            moving_session_initial(storage.slot, config=cfg)
          } else {
            moving_initial(storage.slot, config=cfg)
          },
          (id, state) => {
            Some(
              moving_plan(
                id,
                try! @two_interval.State::new(state.cursor),
                state.contrast,
                build=storage.build,
                config=cfg,
              ),
            )
          },
          if session {
            moving_session_advance_with(cfg)
          } else {
            moving_advance
          },
        )
      } else {
        return false
      }
    Crowding =>
      if storage.build == science_040_build ||
        supports_adaptive_sessions(storage.build) {
        let cfg = match config {
          Some(config) => config
          None => default_config_for(Crowding, storage.slot)
        }
        let session = supports_adaptive_sessions(storage.build)
        (
          if session {
            crowding_session_initial(storage.slot, config=cfg)
          } else {
            crowding_initial(storage.slot, config=cfg)
          },
          (id, state) => {
            Some(
              crowding_plan(
                id,
                try! @two_interval.State::new(state.cursor),
                state.contrast,
                build=storage.build,
                config=cfg,
              ),
            )
          },
          if session {
            crowding_session_advance_with(cfg)
          } else {
            crowding_advance
          },
        )
      } else {
        return false
      }
    CrowdingDirection => {
      guard supports_adaptive_sessions(storage.build) else { return false }
      let cfg = match config {
        Some(config) => config
        None => default_config_for(CrowdingDirection, storage.slot)
      }
      (
        crowding_direction_initial(storage.slot, config=cfg),
        (id, state) => {
          Some(
            crowding_direction_plan(
              id,
              try! @two_interval.State::new(state.cursor),
              state.contrast,
              build=storage.build,
              config=cfg,
            ),
          )
        },
        crowding_direction_advance_with(cfg),
      )
    }
    Triplet(protocol) => {
      let cfg = match config {
        Some(config) => config
        None =>
          default_config_for(triplet_protocol_kind(protocol), storage.slot)
      }
      (
        if protocol.is_full() {
          triplet_session_initial(protocol, storage.slot, config=cfg)
        } else {
          triplet_initial(protocol, storage.slot, config=cfg)
        },
        (id, state) => {
          Some(
            triplet_plan(protocol, id, state, build=storage.build, config=cfg),
          )
        },
        if protocol.is_full() {
          triplet_session_advance_with(cfg)
        } else {
          triplet_advance
        },
      )
    }
    SingleTarget => {
      let cfg = match config {
        Some(config) => config
        None => default_config_for(Single, storage.slot)
      }
      if uses_science_session(storage.build) {
        let initial = single_session_initial(storage.slot, config=cfg)
        // The original 0.3/0.4 single-target serializer had no step_domain.
        // Start the replay in that exact shape so every before/after snapshot
        // still has to match, including the original geometric multipliers.
        let initial = if (
            storage.build == science_030_build ||
            storage.build == science_040_build
          ) &&
          trial_session_config(trial) is Some({ step_domain: None, .. }) {
          let geometric = { ..cfg.staircase_record(), step_domain: None, }
          { ..initial, session: Some(new_session_record(geometric)), }
        } else {
          initial
        }
        (
          initial,
          (id, state) => {
            Some(
              single_plan(
                id,
                try! @two_interval.State::new(state.cursor),
                state.contrast,
                build=storage.build,
                config=cfg,
              ),
            )
          },
          single_session_advance_with(cfg),
        )
      } else {
        (
          single_initial(storage.slot),
          (id, state) => {
            Some(
              single_plan(
                id,
                try! @two_interval.State::new(state.cursor),
                state.contrast,
                build=storage.build,
                config=cfg,
              ),
            )
          },
          single_advance,
        )
      }
    }
  }
  let mut state = initial
  let mut pending = plan_at(1, state)
  for attempt in trial.attempts {
    guard pending is Some(plan) &&
      attempt.plan_snapshot == Some(plan) &&
      attempt.staircase_before == Some(state) else {
      return false
    }
    match attempt.outcome {
      Valid(selected) => {
        guard plan.crowding_direction != Some(true) else { return false }
        let result = advance(plan, state, selected == plan.target)
        guard attempt.staircase_after == Some(result.state) &&
          attempt.step == Some(result.step) &&
          attempt.session_step == result.session_step &&
          attempt.session_moved == result.session_moved &&
          attempt.session_reversal == result.session_reversal else {
          return false
        }
        state = result.state
        pending = result.next
      }
      ValidOpening(opening) => {
        guard plan.crowding_direction == Some(true) &&
          plan.crowding is Some(condition) else {
          return false
        }
        let result = advance(plan, state, opening == condition.opening)
        guard attempt.staircase_after == Some(result.state) &&
          attempt.step == Some(result.step) &&
          attempt.session_step == result.session_step &&
          attempt.session_moved == result.session_moved &&
          attempt.session_reversal == result.session_reversal else {
          return false
        }
        state = result.state
        pending = result.next
      }
      _ => {
        guard attempt.session_step is None &&
          attempt.session_moved is None &&
          attempt.session_reversal is None else {
          return false
        }
      }
    }
  }
  trial.staircase == Some(state) &&
  (if trial.stage == Complete { trial.next_plan } else { Some(trial.plan) }) ==
  pending
}
