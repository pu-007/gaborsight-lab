///|
/// Prepare both intervals, paint an interval or the blank gap, clear the overlay,
/// and receive each terminal attempt once. Frame preparation precedes timing.
type TrialRenderer = (
  (Inputs, Display, TrialPlan) -> Bool,
  (Interval?) -> Bool,
  () -> Unit,
  (TrialAttempt) -> Unit,
)

///|
/// Persist the last attempt atomically in the browser profile. The adapter
/// chooses whether the record is durable, while the host supplies the complete
/// JSON boundary in one call.
extern "js" fn persist_trial_marker(
  plan : Int32,
  attempt : Int32,
  target : String,
  outcome : String,
  selected : String,
  complete : Bool,
) =
  #| (plan,attempt,target,outcome,selected,complete) => {
  #|   try { localStorage.setItem('gabor-sight:last-attempt', JSON.stringify({plan,attempt,target,outcome,selected,complete})) } catch (_) {}
  #| }

///|
extern "js" fn persisted_trial_marker() -> String? =
  #| () => { try { return localStorage.getItem('gabor-sight:last-attempt') } catch (_) { return null } }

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
    let target = if attempt.target == First { "first" } else { "second" }
    let selected = match attempt.selected {
      Some(First) => "first"
      Some(Second) => "second"
      None => ""
    }
    let outcome = match attempt.outcome {
      Valid(_) => "valid"
      Invalid(_) => "invalid"
      InProgress => "active"
    }
    let focus = if next.next_plan is Some(_) {
      @cmd.custom_cmd(kind=AfterRender, _ => focus_control("trial-start"))
    } else {
      @cmd.none
    }
    return @cmd.batch([
      trial_clear(renderer),
      @cmd.custom_cmd(_ => record(attempt)),
      @cmd.custom_cmd(_ => {
        persist_trial_marker(
          attempt.plan_id,
          attempt.id,
          target,
          outcome,
          selected,
          next.stage == Complete,
        )
      }),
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
#derive(Eq)
priv struct LabSession {
  calibration : Calibration
  epoch : Int32
  trial : Trial
}

///|
priv enum SessionMsg {
  Calibrate(CalibrationMsg)
  BeginTrial
  RunTrial(TrialMsg)
}

///|
fn session_subscriptions(
  session : LabSession,
  emit : @cmd.Emit[SessionMsg],
) -> @sub.Sub {
  guard session.calibration.active || session.calibration.pending else {
    return @sub.none
  }
  @sub.on_key_down(
    @cmd.Emit(event => {
      if event.key() == "Escape" && !event.repeat() && !event.is_composing() {
        return emit(Calibrate(Cancel))
      }
      match
        trial_key(
          session.trial,
          event.key(),
          event.repeat(),
          event.is_composing(),
          trial_now(),
        ) {
        Some(msg) => emit(RunTrial(msg))
        None => @cmd.none
      }
    }),
  )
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
) -> (LabSession, @cmd.Cmd) {
  let cal_emit = emit.map(fn(msg) { Calibrate(msg) })
  let trial_emit = emit.map(fn(msg) { RunTrial(msg) })
  match event {
    Calibrate(msg) => {
      let (next_calibration, effect) = calibration_update(
        state.calibration,
        msg,
        cal_emit,
      )
      let epoch = if msg is Confirm(_, _) &&
        next_calibration.confirmed is Some(_) &&
        state.trial.active is None {
        state.epoch + 1
      } else {
        state.epoch
      }
      let next = { ..state, calibration: next_calibration, epoch, }
      if renderer is Some(renderer) &&
        state.trial.active is Some(_) &&
        calibration_interruption(next_calibration, msg) is Some(reason) {
        let trial = trial_transition(
          state.trial,
          Interrupt(reason, trial_now()),
        )
        (
          { ..next, trial, },
          @cmd.batch([
            trial_effect(state.trial, trial, renderer, trial_emit),
            effect,
          ]),
        )
      } else {
        (next, effect)
      }
    }
    BeginTrial => {
      guard state.trial.pending_plan() is Some(plan) &&
        !state.calibration.pending &&
        root_is_fullscreen() &&
        trial_has_focus() &&
        renderer is Some(renderer) &&
        state.calibration.confirmed is Some(inputs) &&
        state.calibration.display is Some(display) &&
        state.epoch >= state.trial.required_calibration_epoch else {
        return (state, @cmd.none)
      }
      let (prepare, _, _, _) = renderer
      let prepared = prepare(inputs, display, plan)
      let next = trial_transition(
        state.trial,
        Begin(Some(state.epoch), prepared, trial_now()),
      )
      (
        { ..state, trial: next, },
        trial_effect(state.trial, next, renderer, trial_emit),
      )
    }
    RunTrial(msg) => {
      guard renderer is Some(renderer) && state.trial.active is Some(attempt) else {
        return (state, @cmd.none)
      }
      match msg {
        FramePresented(id, _, _, _, _)
        | Boundary(id, _, _, _)
        | Respond(id, _, _, _, _) if id != attempt.id =>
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
      let next = trial_transition(state.trial, msg, advance?)
      let effect = trial_effect(state.trial, next, renderer, trial_emit)
      if state.trial.stage != Retry &&
        next.stage == Retry &&
        state.calibration.confirmed is Some(_) {
        let (next_cal, reset) = calibration_update(
          state.calibration,
          Restart,
          cal_emit,
        )
        (
          { ..state, calibration: next_cal, trial: next, },
          @cmd.batch([effect, reset]),
        )
      } else {
        ({ ..state, trial: next, }, effect)
      }
    }
  }
}

///|
fn trial_controls(
  session : LabSession,
  emit : @cmd.Emit[SessionMsg],
) -> @rabbita.Html {
  let state = session.trial
  let label = match state.stage {
    Ready => state.notice
    Retry => state.notice
    Rendering(First) | Showing(First) => "时段 01"
    Gap => "间隔"
    Rendering(Second) | Showing(Second) => "时段 02"
    Answer => "按 1 选择时段 01，按 2 选择时段 02。"
    Complete =>
      match state.attempts.last() {
        Some({ id, plan_id, outcome: Valid(selected), step, .. }) => {
          let interval = if selected == First { "01" } else { "02" }
          let result = "已记录一次选择。第 \{id} 次尝试，选择时段 \{interval}。"
          match step {
            None => result
            Some(step) => {
              let change = if step == 0 {
                "保持"
              } else if step > 0 {
                "提高"
              } else {
                "降低"
              }
              if state.next_plan is None {
                "\{result} 第 \{plan_id} 题，对比度\{change}。序列已完成。"
              } else {
                "\{result} 第 \{plan_id} 题，下题对比度\{change}。"
              }
            }
          }
        }
        _ => "已记录一次选择。"
      }
  }
  let controls = if state.pending_plan() is Some(_) {
    let can_start = session.calibration.confirmed is Some(_) &&
      session.epoch >= state.required_calibration_epoch
    [
      @html.button(
        id="trial-start",
        disabled=!can_start,
        on_click=emit(BeginTrial),
        match state.stage {
          Retry => "重试同一计划"
          Complete => "下一题"
          _ => "开始单图预演"
        },
      ),
    ]
  } else {
    []
  }
  @html.div(
    [
      @html.div(
        id="trial-status",
        attrs=@html.Attrs::build().role("status"),
        label,
      ),
      ..controls,
    ],
  )
}
