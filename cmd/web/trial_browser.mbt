///|
/// Prepare both intervals, paint an interval or the blank gap, clear the overlay,
/// and receive each terminal attempt once. Frame preparation precedes timing.
type TrialRenderer = (
  (Inputs, Display, TrialPlan) -> Result[TripletLayout?, String],
  (Interval?) -> Bool,
  () -> Unit,
  (TrialAttempt) -> Unit,
)

///|
fn attempt_calibration(
  inputs : Inputs,
  display : Display,
) -> AttemptCalibration {
  {
    card_mm: inputs.card_mm,
    card_buffer_px: inputs.card_pixels,
    distance_mm: inputs.distance_mm,
    width_css_px: display.width,
    height_css_px: display.height,
    width_buffer_px: display.pixels_x,
    height_buffer_px: display.pixels_y,
  }
}

///|
extern "js" fn trial_now() -> Double = "() => performance.now()"

///|
extern "js" fn trial_has_focus() -> Bool =
  #| () => !document.hidden && document.hasFocus() && document.activeElement?.tagName !== 'IFRAME'

///|
extern "js" fn trial_frame(id : Int32, f : (Double) -> Unit) =
  #| (id, f) => {
  #|   const surface = document.getElementById('surface');
  #|   if (!surface) return;
  #|   surface.trialAttempt = id;
  #|   requestAnimationFrame(() => {
  #|     if (surface.isConnected && surface.trialAttempt === id) f(performance.now());
  #|   });
  #| }

///|
extern "js" fn release_trial_frame() =
  #| () => {
  #|   const surface = document.getElementById('surface');
  #|   if (surface) delete surface.trialAttempt;
  #| }

///|
extern "js" fn trial_at(due : Double, f : (Double) -> Unit) =
  #| (due, f) => {
  #|   function tick() {
  #|     const actual = performance.now();
  #|     if (actual < due) setTimeout(tick, Math.ceil(due - actual));
  #|     else f(actual);
  #|   }
  #|   setTimeout(tick, Math.max(0, Math.ceil(due - performance.now())));
  #| }

///|
fn trial_clear(renderer : TrialRenderer) -> @cmd.Cmd {
  let (_, _, clear, _) = renderer
  @cmd.custom_cmd(_ => {
    release_trial_frame()
    clear()
  })
}

///|
fn show_trial_interval(
  state : Trial,
  attempt : TrialAttempt,
  interval : Interval,
  requested_at : Double,
  renderer : TrialRenderer,
  emit : @cmd.Emit[TrialMsg],
) -> @cmd.Cmd {
  let (_, paint, _, _) = renderer
  @cmd.custom_cmd(scheduler => {
    trial_frame(attempt.id, at => {
      let msg = if !root_is_fullscreen() {
        Interrupt(FullscreenExit, at)
      } else if !trial_has_focus() {
        Interrupt(FocusLost, at)
      } else if at - requested_at > state.plan.max_frame_ms {
        FramePresented(attempt.id, interval, requested_at, at, true)
      } else {
        let painted = paint(Some(interval))
        FramePresented(attempt.id, interval, requested_at, trial_now(), painted)
      }
      scheduler.add(emit(msg))
    })
  })
}

///|
fn trial_boundary(
  id : Int32,
  clock : TrialClock,
  due : Double,
  emit : @cmd.Emit[TrialMsg],
) -> @cmd.Cmd {
  @cmd.custom_cmd(scheduler => {
    trial_at(due, at => scheduler.add(emit(Boundary(id, clock, due, at))))
  })
}

///|
fn trial_effect(
  previous : Trial,
  next : Trial,
  renderer : TrialRenderer,
  emit : @cmd.Emit[TrialMsg],
) -> @cmd.Cmd {
  guard previous.stage != next.stage else { return @cmd.none }
  guard next.active is Some(attempt) else {
    guard next.attempts.last() is Some(attempt) else {
      return trial_clear(renderer)
    }
    let (_, _, _, record) = renderer
    let focus = if next.formal_session() && next.stop_reason() != "" {
      focus_trial_history()
    } else if next.next_plan is Some(_) {
      @cmd.custom_cmd(kind=AfterRender, _ => focus_control("trial-start"))
    } else {
      @cmd.none
    }
    return @cmd.batch([
      trial_clear(renderer),
      @cmd.custom_cmd(_ => record(attempt)),
      focus,
    ])
  }
  match next.stage {
    Rendering(First) =>
      show_trial_interval(
        next,
        attempt,
        First,
        attempt.first_requested_at,
        renderer,
        emit,
      )
    Rendering(Second) =>
      show_trial_interval(
        next,
        attempt,
        Second,
        attempt.second_requested_at.unwrap(),
        renderer,
        emit,
      )
    Showing(First) =>
      trial_boundary(attempt.id, FirstEnd, attempt.first_due_at.unwrap(), emit)
    Showing(Second) =>
      trial_boundary(
        attempt.id,
        SecondEnd,
        attempt.second_due_at.unwrap(),
        emit,
      )
    Gap => {
      let (_, paint, _, _) = renderer
      @cmd.batch([
        @cmd.custom_cmd(scheduler => {
          if !paint(None) {
            scheduler.add(emit(Interrupt(RendererUnavailable, trial_now())))
          }
        }),
        trial_boundary(attempt.id, GapEnd, attempt.gap_due_at.unwrap(), emit),
      ])
    }
    Answer =>
      @cmd.batch([
        trial_clear(renderer),
        trial_boundary(
          attempt.id,
          AnswerEnd,
          attempt.response_deadline_at.unwrap(),
          emit,
        ),
      ])
    _ => @cmd.none
  }
}

///|
extern "js" fn focus_history_entry() =
  #| () => {
  #|   const target = document.getElementById('session-result') ||
  #|     document.getElementById('trial-history');
  #|   if (!target) return;
  #|   target.focus();
  #|   target.scrollIntoView({block: 'nearest', inline: 'nearest'});
  #| }

///|
fn focus_trial_history() -> @cmd.Cmd {
  @cmd.custom_cmd(kind=AfterRender, _ => focus_history_entry())
}

///|
#derive(Eq)
priv struct LabSession {
  calibration : Calibration
  epoch : Int32
  trial : Trial
  practice : Trial?
  practice_count : Int32
  practice_completed : Int32
  config : ExperimentConfig?
  config_notice : String
  storage : TrialStorage?
  storage_blocked : Bool
  storage_notice : String
  pending_save : Trial?
  base_raw : String
  save_in_flight : Bool
  storage_conflict : Bool
}

///|
priv enum SaveOutcome {
  SaveSucceeded
  SaveConflicted
  SaveFailed
}

///|
priv enum SessionMsg {
  Calibrate(CalibrationMsg)
  BeginTrial
  BeginPractice
  RunTrial(TrialMsg)
  RunPractice(TrialMsg)
  StopTrial
  RetrySave
  ExportJson
  ExportCsv
  ExportOriginal
  ExitToHistory
  ReloadPage
  SaveFinished(Trial, SaveOutcome, String)
  ExternalStorageChange(String, String)
}

///|
priv struct StorageEmitRef {
  mut emit : @cmd.Emit[SessionMsg]
}

///|
priv suberror SessionStorageSub {
  StorageChangedSub(@cmd.Emit[SessionMsg])
}

///|
fn session_storage_subscription(emit : @cmd.Emit[SessionMsg]) -> @sub.Sub {
  @sub.custom_sub("session_storage", @sub.Local, StorageChangedSub(emit), fn(
    payload : Error,
    scheduler : &@cmd.Scheduler,
  ) -> @sub.RunningSub? {
    match payload {
      StorageChangedSub(initial) => {
        let holder : StorageEmitRef = { emit: initial, }
        let cleanup = listen_storage((key, value) => {
          scheduler.add((holder.emit)(ExternalStorageChange(key, value)))
        })
        Some({
          unload: _ => cleanup(),
          update_tagger: next => {
            match next {
              StorageChangedSub(replacement) => holder.emit = replacement
              _ => ()
            }
          },
        })
      }
      _ => None
    }
  })
}

///|
fn LabSession::practice_active(self : LabSession) -> Bool {
  self.practice is Some({ active: Some(_), .. })
}

///|
fn LabSession::can_practice(self : LabSession) -> Bool {
  self.practice is Some(_) && self.trial.stage == Ready && !self.storage_blocked
}

///|
fn LabSession::practice_required(self : LabSession) -> Bool {
  self.can_practice() && self.practice_completed < self.practice_count
}

///|
fn LabSession::calibrated(self : LabSession) -> Bool {
  self.calibration.confirmed is Some(_) &&
  self.epoch >= self.trial.required_calibration_epoch
}

///|
fn LabSession::phase(self : LabSession) -> SessionPhase {
  session_phase(self.trial, self.calibrated(), self.practice_required())
}

///|
fn trial_conflict_notice() -> String {
  "检测到另一个标签页已更新同一会话记录，为避免覆盖冲突，本页已停止写入并冻结训练。请重新加载最新记录后再继续；本页未保存的更改不会写入。"
}

///|
fn save_conflict_state(
  state : LabSession,
  renderer : TrialRenderer?,
) -> (LabSession, @cmd.Cmd) {
  let cmd = match renderer {
    Some(renderer) => trial_clear(renderer)
    None => @cmd.none
  }
  (
    {
      ..state,
      pending_save: None,
      save_in_flight: false,
      storage_blocked: true,
      storage_conflict: true,
      storage_notice: trial_conflict_notice(),
    },
    cmd,
  )
}

///|
fn save_failed_state(
  state : LabSession,
  trial : Trial,
  renderer : TrialRenderer?,
) -> (LabSession, @cmd.Cmd) {
  let stopping = state.trial.stopped != trial.stopped
  let pending_save = if state.trial.active is Some(_) || stopping {
    Some(trial)
  } else {
    None
  }
  let storage_notice = if stopping {
    "未能保存会话的结束状态。请重试保存。"
  } else if pending_save is Some(_) {
    "未能保存这次尝试。请重试保存后继续。"
  } else {
    "未能保存尝试的起点。本题尚未开始，请重试。"
  }
  let cmd = match renderer {
    Some(renderer) => trial_clear(renderer)
    None => @cmd.none
  }
  ({ ..state, pending_save, save_in_flight: false, storage_notice, }, cmd)
}

///|
fn adopt_saved_trial(
  state : LabSession,
  trial : Trial,
  raw : String,
  renderer : TrialRenderer?,
  emit : @cmd.Emit[TrialMsg],
) -> (LabSession, @cmd.Cmd) {
  let previous = state.trial
  // The checkpoint write is asynchronous. Start the frame-latency window only
  // once the write has completed and presentation can actually begin.
  let trial = match trial {
    { active: Some(attempt), stage: Rendering(First), .. } as current =>
      if attempt.first_presented_at is None {
        let attempt = { ..attempt, first_requested_at: trial_now(), }
        { ..current, active: Some(attempt), }
      } else {
        current
      }
    _ => trial
  }
  let next_state = {
    ..state,
    trial,
    pending_save: None,
    save_in_flight: false,
    base_raw: raw,
    storage_notice: "",
    storage_conflict: false,
  }
  let cmd = if previous.stopped != trial.stopped {
    focus_trial_history()
  } else {
    match renderer {
      Some(renderer) => trial_effect(previous, trial, renderer, emit)
      None => @cmd.none
    }
  }
  (next_state, cmd)
}

///|
fn session_trial_update(
  state : LabSession,
  trial : Trial,
  renderer : TrialRenderer,
  emit : @cmd.Emit[TrialMsg],
  session_emit : @cmd.Emit[SessionMsg],
) -> (LabSession, @cmd.Cmd) {
  if !save_trial_due(state.trial, trial) {
    let next_state = {
      ..state,
      trial,
      pending_save: None,
      save_in_flight: false,
      storage_notice: "",
      storage_conflict: false,
    }
    return (next_state, trial_effect(state.trial, trial, renderer, emit))
  }
  guard state.storage is Some(storage) else {
    let next_state = {
      ..state,
      trial,
      pending_save: None,
      save_in_flight: false,
    }
    return (next_state, trial_effect(state.trial, trial, renderer, emit))
  }
  guard !state.storage_blocked &&
    !state.storage_conflict &&
    !state.save_in_flight else {
    return (state, @cmd.none)
  }
  let raw = trial_record_json(storage, trial)
  let key = storage.key()
  let expected = state.base_raw
  let cmd = @cmd.custom_cmd(scheduler => {
    commit_trial_checkpoint(
      key,
      expected,
      raw,
      () => ignore(history_archive_live(key, raw, history_now_ms())),
      (status, _) => {
        let outcome = match status {
          1 => SaveSucceeded
          2 => SaveConflicted
          _ => SaveFailed
        }
        scheduler.add(session_emit(SaveFinished(trial, outcome, raw)))
      },
    )
  })
  (
    {
      ..state,
      pending_save: Some(trial),
      save_in_flight: true,
      storage_notice: "",
    },
    cmd,
  )
}

///|
fn session_subscriptions(
  session : LabSession,
  emit : @cmd.Emit[SessionMsg],
) -> @sub.Sub {
  let key_sub = if session.calibration.active || session.calibration.pending {
    @sub.on_key_down(
      @cmd.Emit(event => {
        if event.key() == "Escape" && !event.repeat() && !event.is_composing() {
          return emit(Calibrate(Cancel))
        }
        let practice = session.practice_active()
        let running = if practice {
          session.practice.unwrap()
        } else {
          session.trial
        }
        match
          trial_key(
            running,
            event.key(),
            event.repeat(),
            event.is_composing(),
            trial_now(),
          ) {
          Some(msg) =>
            emit(if practice { RunPractice(msg) } else { RunTrial(msg) })
          None => @cmd.none
        }
      }),
    )
  } else {
    @sub.none
  }
  @sub.batch([key_sub, session_storage_subscription(emit)])
}

///|
fn clear_mouse_controls(
  session : LabSession,
  emit : @cmd.Emit[SessionMsg],
) -> @html.Attrs {
  let practice = session.practice_active()
  let running = if practice { session.practice.unwrap() } else { session.trial }
  @html.Attrs::build()
  .on_mousedown(event => {
    let key = match event.get_button() {
      0 => "ArrowLeft"
      2 => "ArrowRight"
      _ => return @cmd.none
    }
    match trial_key(running, key, false, false, trial_now()) {
      Some(msg) => {
        event.prevent_default()
        emit(if practice { RunPractice(msg) } else { RunTrial(msg) })
      }
      None => @cmd.none
    }
  })
  .on_contextmenu(event => {
    event.prevent_default()
    @cmd.none
  })
}

///|
fn calibration_interruption(
  calibration : Calibration,
  event : CalibrationMsg,
) -> InterruptReason? {
  match event {
    Left | Cancel | Request(false) => Some(FullscreenExit)
    Observed(d) | BufferChanged(d) if !d.focused => Some(FocusLost)
    _ if calibration.confirmed is None => Some(CalibrationChanged)
    _ => None
  }
}

///|
fn session_update(
  state : LabSession,
  event : SessionMsg,
  emit : @cmd.Emit[SessionMsg],
  renderer : TrialRenderer?,
  advance : StaircaseAdvance?,
  practice_at : ((Int32) -> TrialPlan)?,
) -> (LabSession, @cmd.Cmd) {
  let cal_emit = emit.map(fn(msg) { Calibrate(msg) })
  let trial_emit = emit.map(fn(msg) { RunTrial(msg) })
  let practice_emit = emit.map(fn(msg) { RunPractice(msg) })
  match event {
    Calibrate(msg) => {
      let (next_calibration, effect) = calibration_update(
        state.calibration,
        msg,
        cal_emit,
      )
      let epoch = if msg is Confirm(_, _) &&
        !state.practice_active() &&
        state.calibration.confirmed is None &&
        next_calibration.confirmed is Some(_) &&
        state.trial.active is None {
        state.epoch + 1
      } else {
        state.epoch
      }
      let next = { ..state, calibration: next_calibration, epoch, }
      let effect = if msg is Confirm(_, _) &&
        renderer is Some(_) &&
        next_calibration.confirmed is Some(_) {
        let gate = display_buffer_gate(next_calibration) is Some(_)
        @cmd.batch([
          effect,
          @cmd.custom_cmd(kind=AfterRender, _ => {
            if gate {
              focus_display_gate()
            } else {
              reveal_calibration_next()
            }
          }),
        ])
      } else {
        effect
      }
      if renderer is Some(renderer) &&
        next.practice is Some({ active: Some(_), .. } as practice) &&
        calibration_interruption(next_calibration, msg) is Some(reason) {
        let stopped = trial_transition(practice, Interrupt(reason, trial_now()))
        (
          { ..next, practice: Some(stopped), },
          @cmd.batch([
            trial_effect(
              practice,
              stopped,
              practice_renderer(renderer),
              practice_emit,
            ),
            effect,
          ]),
        )
      } else if renderer is Some(renderer) &&
        state.pending_save is None &&
        state.trial.active is Some(_) &&
        calibration_interruption(next_calibration, msg) is Some(reason) {
        let trial = trial_transition(
          state.trial,
          Interrupt(reason, trial_now()),
        )
        let (next, trial_cmd) = session_trial_update(
          next, trial, renderer, trial_emit, emit,
        )
        (next, @cmd.batch([trial_cmd, effect]))
      } else {
        (next, effect)
      }
    }
    ExitToHistory => {
      let (next_calibration, effect) = calibration_update(
        state.calibration,
        Request(false),
        cal_emit,
      )
      (
        { ..state, calibration: next_calibration, },
        @cmd.batch([
          effect,
          @cmd.custom_cmd(kind=AfterRender, _ => focus_history_after_exit()),
        ]),
      )
    }
    ExportOriginal => {
      let cmd = if state.base_raw.is_empty() {
        @cmd.none
      } else {
        let filename = match state.storage {
          Some(storage) =>
            "gabor-sight-original-" + storage.slot.name() + ".json"
          None => "gabor-sight-original.json"
        }
        @cmd.custom_cmd(_ => {
          download_history(
            filename,
            "application/json;charset=utf-8",
            state.base_raw,
          )
        })
      }
      (state, cmd)
    }
    RetrySave => {
      guard state.pending_save is Some(trial) && renderer is Some(renderer) else {
        return (state, @cmd.none)
      }
      session_trial_update(state, trial, renderer, trial_emit, emit)
    }
    ReloadPage => (state, @cmd.custom_cmd(_ => reload_lab_page()))
    SaveFinished(trial, outcome, raw) => {
      guard state.save_in_flight &&
        state.pending_save == Some(trial) &&
        !state.storage_blocked else {
        return (state, @cmd.none)
      }
      match outcome {
        SaveSucceeded =>
          adopt_saved_trial(state, trial, raw, renderer, trial_emit)
        SaveConflicted => save_conflict_state(state, renderer)
        SaveFailed => save_failed_state(state, trial, renderer)
      }
    }
    ExternalStorageChange(key, value) =>
      match state.storage {
        Some(storage) if key == storage.key() &&
          value != state.base_raw &&
          !state.storage_blocked => save_conflict_state(state, renderer)
        _ => (state, @cmd.none)
      }
    StopTrial => {
      guard state.pending_save is None &&
        !state.storage_blocked &&
        !state.practice_active() &&
        renderer is Some(renderer) else {
        return (state, @cmd.none)
      }
      session_trial_update(
        state,
        state.trial.stop(),
        renderer,
        trial_emit,
        emit,
      )
    }
    ExportJson | ExportCsv => {
      guard state.storage is Some(storage) &&
        !state.storage_blocked &&
        state.pending_save is None &&
        state.trial.active is None &&
        state.trial.attempts.length() > 0 else {
        return (state, @cmd.none)
      }
      let trial = state.trial
      let (format, content, mime) = if event is ExportJson {
        (
          "json",
          session_json(storage.slot, trial),
          "application/json;charset=utf-8",
        )
      } else {
        ("csv", session_csv(storage.slot, trial), "text/csv;charset=utf-8")
      }
      let label = match storage.mode {
        Triplet(protocol) => protocol.id() + "-"
        ClearImage => "clear-demo-"
        ClearFullImage => "clear-full-"
        SingleTarget => ""
        MovingGabor => "moving-"
        Crowding => "crowding-"
        CrowdingDirection => "crowding-direction-"
      }
      let filename = "gabor-sight-" +
        label +
        "session-" +
        storage.slot.name() +
        "." +
        format
      (state, @cmd.custom_cmd(_ => download_history(filename, mime, content)))
    }
    BeginTrial | BeginPractice => {
      let practice = event is BeginPractice
      let display_buffer_blocked = display_buffer_gate(state.calibration)
        is Some(_)
      guard !display_buffer_blocked &&
        !state.practice_active() &&
        (if practice {
          state.can_practice()
        } else {
          !state.practice_required()
        }) &&
        !state.storage_blocked &&
        state.pending_save is None &&
        !state.calibration.pending &&
        root_is_fullscreen() &&
        trial_has_focus() &&
        renderer is Some(renderer) &&
        state.calibration.confirmed is Some(inputs) &&
        state.calibration.display is Some(display) else {
        return (state, @cmd.none)
      }
      let running = if practice {
        let previous = state.practice.unwrap()
        if previous.stage == Complete {
          match practice_at {
            Some(plan_at) => trial_state(plan_at(state.practice_completed + 1))
            None => return (state, @cmd.none)
          }
        } else {
          {
            ..trial_state(previous.plan),
            next_attempt_id: previous.next_attempt_id,
          }
        }
      } else {
        state.trial
      }
      guard running.pending_plan() is Some(plan) &&
        state.epoch >= running.required_calibration_epoch else {
        return (state, @cmd.none)
      }
      if state.config is Some(cfg) {
        match config_display_notice(cfg, inputs, display) {
          Some(notice) => {
            let failed = { ..running, notice, }
            let state = if practice {
              { ..state, practice: Some(failed), }
            } else {
              { ..state, trial: failed, }
            }
            return (state, trial_clear(renderer))
          }
          None => ()
        }
      }
      let (prepare, _, _, _) = renderer
      let layout = match prepare(inputs, display, plan) {
        Ok(layout) => layout
        Err(notice) => {
          let failed = { ..running, notice, }
          let state = if practice {
            { ..state, practice: Some(failed), }
          } else {
            { ..state, trial: failed, }
          }
          return (state, trial_clear(renderer))
        }
      }
      let next = trial_transition(
        running,
        Begin(Some(state.epoch), true, trial_now()),
      )
      if practice {
        return (
          { ..state, practice: Some(next), },
          trial_effect(
            running,
            next,
            practice_renderer(renderer),
            practice_emit,
          ),
        )
      }
      let next = if next.active is Some(attempt) {
        let calibration = attempt_calibration(inputs, display)
        {
          ..next,
          active: Some({ ..attempt, calibration: Some(calibration), layout, }),
        }
      } else {
        next
      }
      session_trial_update(state, next, renderer, trial_emit, emit)
    }
    RunTrial(msg) | RunPractice(msg) => {
      let practice = event is RunPractice(_)
      let running = if practice { state.practice } else { Some(state.trial) }
      guard state.pending_save is None &&
        !state.storage_blocked &&
        renderer is Some(renderer) &&
        running is Some({ active: Some(attempt), .. } as running) else {
        return (state, @cmd.none)
      }
      match msg {
        FramePresented(id, _, _, _, _)
        | Boundary(id, _, _, _)
        | Respond(id, _, _, _, _)
        | RespondOpening(id, _, _, _, _) if id != attempt.id =>
          return (state, @cmd.none)
        _ => ()
      }
      let now = trial_now()
      let msg = if !root_is_fullscreen() {
        Interrupt(FullscreenExit, now)
      } else if !trial_has_focus() {
        Interrupt(FocusLost, now)
      } else {
        msg
      }
      if practice {
        let next = trial_transition(running, msg)
        let effect = trial_effect(
          running,
          next,
          practice_renderer(renderer),
          practice_emit,
        )
        let completed = if running.stage != Complete && next.stage == Complete {
          state.practice_completed + 1
        } else {
          state.practice_completed
        }
        let next_state = {
          ..state,
          practice: Some(next),
          practice_completed: completed,
        }
        return match next.stage {
          Complete =>
            (
              next_state,
              @cmd.batch([
                effect,
                @cmd.custom_cmd(kind=AfterRender, _ => {
                  focus_control("trial-start")
                }),
              ]),
            )
          Retry => {
            let (calibration, reset) = calibration_update(
              state.calibration,
              Restart,
              cal_emit,
            )
            ({ ..next_state, calibration, }, @cmd.batch([effect, reset]))
          }
          _ => (next_state, effect)
        }
      }
      let trial = trial_transition(running, msg, advance?)
      let (next, effect) = session_trial_update(
        state, trial, renderer, trial_emit, emit,
      )
      if state.trial.stage != Retry &&
        trial.stage == Retry &&
        state.calibration.confirmed is Some(_) {
        let (next_cal, reset) = calibration_update(
          state.calibration,
          Restart,
          cal_emit,
        )
        ({ ..next, calibration: next_cal, }, @cmd.batch([effect, reset]))
      } else {
        (next, effect)
      }
    }
  }
}

///|
fn practice_renderer(renderer : TrialRenderer) -> TrialRenderer {
  let (prepare, paint, clear, _) = renderer
  (prepare, paint, clear, _ => ())
}

///|
fn storage_feedback(
  session : LabSession,
  emit : @cmd.Emit[SessionMsg],
) -> Array[@rabbita.Html] {
  guard !session.storage_notice.is_empty() else { return [] }
  let notice = @html.div(
    id="trial-storage-status",
    class="storage-notice",
    attrs=@html.Attrs::build().role("status"),
    session.storage_notice,
  )
  if session.storage_conflict {
    [
      notice,
      @html.button(
        id="trial-reload",
        class="primary",
        on_click=emit(ReloadPage),
        "重新加载最新记录",
      ),
    ]
  } else if session.pending_save is Some(_) && !session.save_in_flight {
    [
      notice,
      @html.button(
        id="trial-save",
        class="primary",
        on_click=emit(RetrySave),
        "重试保存",
      ),
    ]
  } else {
    [notice]
  }
}

///|
fn trial_controls(
  session : LabSession,
  emit : @cmd.Emit[SessionMsg],
) -> @rabbita.Html {
  let formal = session.trial
  let clear = formal.plan.clear_stimulus is Some(_)
  let moving = formal.plan.moving is Some(_)
  let crowding = formal.plan.crowding is Some(_)
  let direction = formal.plan.crowding_direction == Some(true)
  let protocol = formal.plan.triplet.map(condition => condition.protocol)
  let adjustment = protocol
    .map(TripletProtocol::adjustment_label)
    .unwrap_or(
      if clear {
        "相对增量 Δ"
      } else if moving {
        "偏移幅值"
      } else if crowding {
        "中心对比度"
      } else {
        "对比度"
      },
    )
  let task = if clear {
    "清晰图像"
  } else if moving {
    "移图"
  } else if direction {
    "拥挤方向"
  } else if crowding {
    "拥挤"
  } else {
    match protocol {
      Some(protocol) if protocol.is_unflanked() => "单图"
      Some(_) => "三图"
      None => "单图"
    }
  }
  let practice = session.can_practice()
  let phase = session.phase()
  let state = if practice { session.practice.unwrap() } else { formal }
  let confirmed = session.calibration.confirmed is Some(_)
  let display_notice = match
    (session.config, session.calibration.confirmed, session.calibration.display) {
    (Some(cfg), Some(inputs), Some(display)) =>
      config_display_notice(cfg, inputs, display)
    _ => None
  }
  let display_buffer_blocked = display_buffer_gate(session.calibration)
    is Some(_)
  let display_blocked = display_notice is Some(_) || display_buffer_blocked
  let pending_start = match session.pending_save {
    Some(pending) =>
      state.active is None &&
      pending.active is Some(_) &&
      pending.stopped is None
    None => false
  }
  let can_start = confirmed &&
    session.epoch >= state.required_calibration_epoch &&
    (session.pending_save is None || pending_start) &&
    !session.practice_active() &&
    display_notice is None &&
    !display_buffer_blocked
  let label = match state.stage {
    Ready =>
      if display_buffer_blocked {
        ""
      } else if !state.notice.is_empty() {
        state.notice
      } else if display_notice is Some(notice) {
        notice
      } else {
        phase.description()
      }
    Retry if can_start =>
      // Checkpoints saved before recalibration retain the original instruction.
      match state.notice.strip_suffix("请重新校准后重试原计划。") {
        Some(reason) => reason.to_owned() + "可以重试原计划。"
        None => state.notice
      }
    Retry => state.notice
    Rendering(First) | Showing(First) =>
      if moving {
        "移图"
      } else if direction {
        "阵列"
      } else {
        "时段 01"
      }
    Gap => "间隔"
    Rendering(Second) | Showing(Second) => "时段 02"
    Answer =>
      if moving {
        "中间视标偏移方向？左／下按 ← 或 1，右／上按 → 或 2。"
      } else if direction {
        "中心 E 朝哪个方向开口？右按 → 或 1，下按 ↓ 或 2，左按 ← 或 3，上按 ↑ 或 4。"
      } else if crowding {
        "按 1 选择中心格有 E 的时段 01，按 2 选择时段 02。"
      } else if clear {
        "哪段对比度更高？第一段按 ← 或鼠标左键，第二段按 → 或鼠标右键。"
      } else {
        "按 1 选择时段 01，按 2 选择时段 02。"
      }
    Complete =>
      match state.attempts.last() {
        Some({ id, plan_id, outcome, step, .. }) =>
          match outcome {
            Valid(_) | ValidOpening(_) => {
              let choice = outcome_choice_text(state.plan, outcome)
              let correct = match outcome_correct(state.plan, outcome) {
                Some(true) => "正确"
                Some(false) => "错误"
                None => ""
              }
              let result = if formal.formal_session() {
                if practice {
                  "练习完成。选择\{choice}，作答\{correct}。"
                } else if correct.is_empty() {
                  "已记录一次选择。第 \{id} 次尝试，选择\{choice}。"
                } else {
                  "已记录一次选择。第 \{id} 次尝试，选择\{choice}，作答\{correct}。"
                }
              } else {
                "已记录一次选择。第 \{id} 次尝试，选择\{choice}。"
              }
              match step {
                None => result
                Some(step) => {
                  let change = if protocol is Some(_) ||
                    clear ||
                    moving ||
                    crowding {
                    let attempt = state.attempts.last().unwrap()
                    let value = (state : StaircaseState) => {
                      state.spacing_lambda.unwrap_or(state.contrast)
                    }
                    value(attempt.staircase_after.unwrap()) -
                    value(attempt.staircase_before.unwrap())
                  } else {
                    step
                  }
                  let change = if change == 0 {
                    "保持"
                  } else if change > 0 {
                    "提高"
                  } else {
                    "降低"
                  }
                  if state.next_plan is None {
                    "\{result} 第 \{plan_id} 题，\{adjustment}\{change}。序列已完成。"
                  } else {
                    "\{result} 第 \{plan_id} 题，下题\{adjustment}\{change}。"
                  }
                }
              }
            }
            _ => "已记录一次选择。"
          }
        _ => "已记录一次选择。"
      }
  }
  let controls = if practice &&
    session.practice_required() &&
    confirmed &&
    !session.practice_active() {
    [
      @html.button(
        id="trial-practice",
        class="primary",
        disabled=!can_start,
        on_click=emit(BeginPractice),
        if state.stage == Retry {
          "重试练习"
        } else if state.stage == Complete {
          "继续\{task}练习"
        } else {
          "开始\{task}练习"
        },
      ),
    ]
  } else if !session.practice_required() &&
    formal.pending_plan() is Some(_) &&
    !session.storage_blocked &&
    !session.practice_active() {
    [
      @html.button(
        id="trial-start",
        class="primary",
        disabled=!can_start,
        on_click=emit(BeginTrial),
        match formal.stage {
          Retry => "重试同一计划"
          Complete => "下一题"
          _ if formal.formal_session() => "开始正式\{task}"
          _ => "开始单图预演"
        },
      ),
    ]
  } else {
    []
  }
  @html.div(
    [
      @html.small(
        id="trial-phase",
        class="session-phase",
        attrs=@html.Attrs::build().role("status"),
        if display_blocked {
          "无法开始训练"
        } else {
          phase.label()
        },
      ),
      ..if !session.config_notice.is_empty() {
        [
          @html.p(
            id="config-draft-notice",
            class="warning",
            session.config_notice,
          ),
        ]
      } else {
        []
      },
      @html.div(
        id="trial-status",
        class=if clear && state.stage == Answer {
          "clear-answer"
        } else {
          "trial-status"
        },
        attrs=@html.Attrs::build().role("status"),
        if session.save_in_flight {
          "正在保存…"
        } else if session.pending_save is Some(_) {
          ""
        } else {
          label
        },
      ),
      ..controls,
      ..if !session.practice_active() &&
        formal.formal_session() &&
        formal.active is None &&
        formal.stop_reason() != "" {
        [
          result_view(formal, phase~),
          @html.button(
            id="trial-history",
            class="primary",
            on_click=emit(ExitToHistory),
            "退出全屏查看历史与导出",
          ),
        ]
      } else if !session.practice_active() &&
        formal.can_stop() &&
        !session.storage_blocked &&
        session.pending_save is None {
        [stop_control(emit)]
      } else {
        []
      },
      ..storage_feedback(session, emit),
    ],
  )
}

///|
fn outcome_choice_text(plan : TrialPlan, outcome : AttemptOutcome) -> String {
  match outcome {
    Valid(selected) =>
      if plan.moving is Some(_) {
        if selected == First {
          "左键"
        } else {
          "右键"
        }
      } else {
        "时段 " + selected.number()
      }
    ValidOpening(opening) => "开口 " + crowding_opening_name(opening)
    _ => ""
  }
}

///|
fn outcome_correct(plan : TrialPlan, outcome : AttemptOutcome) -> Bool? {
  match outcome {
    Valid(selected) => Some(selected == plan.target)
    ValidOpening(opening) =>
      match plan.crowding {
        Some(condition) => Some(opening == condition.opening)
        None => None
      }
    _ => None
  }
}
