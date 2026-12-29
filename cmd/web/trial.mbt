///|
fn synthetic_plan(target~ : Interval) -> TrialPlan {
  {
    id: 12,
    target,
    source: {
      science_revision: None,
      science_package: None,
      algorithm_version: "fixed",
      random_states: None,
    },
    contrast: 0.4,
    triplet: None,
    clear_stimulus: None,
    moving: None,
    crowding: None,
    crowding_direction: None,
    stimulus_ms: 500,
    gap_ms: 200,
    response_ms: 1500,
    max_frame_ms: 80,
    max_lateness_ms: 80,
  }
}

///|
fn trial_state(
  plan : TrialPlan,
  staircase? : StaircaseState,
  frequency_cpd? : Double,
  config_snapshot? : ExperimentConfig,
) -> Trial {
  {
    frequency_cpd,
    config_snapshot,
    stopped: None,
    plan,
    next_plan: None,
    staircase,
    stage: Ready,
    required_calibration_epoch: 0,
    attempts: [],
    active: None,
    next_attempt_id: 0,
    accepted_responses: 0,
    notice: "",
  }
}

///|
fn Trial::pending_plan(self : Trial) -> TrialPlan? {
  guard self.stopped is None else { return None }
  match self.stage {
    Ready | Retry => Some(self.plan)
    Complete => self.next_plan
    _ => None
  }
}

///|
fn Trial::last_calibration_epoch(self : Trial) -> Int32 {
  match (self.active, self.attempts.last()) {
    (Some(attempt), _) | (None, Some(attempt)) => attempt.calibration_epoch
    (None, None) => 0
  }
}

///|
fn Trial::formal_session(self : Trial) -> Bool {
  self.frequency_cpd is Some(_) ||
  self.plan.crowding is Some(_) ||
  self.plan.moving is Some(_)
}

///|
fn Trial::can_stop(self : Trial) -> Bool {
  self.formal_session() &&
  self.attempts.length() > 0 &&
  self.pending_plan() is Some(_)
}

///|
fn Trial::stop(self : Trial) -> Trial {
  guard self.can_stop() else { return self }
  { ..self, stopped: Some(true), }
}

///|
fn invalid_attempt(
  state : Trial,
  reason : InterruptReason,
  at : Double,
) -> Trial {
  guard at.is_finite() && at >= 0 else { return state }
  guard state.active is Some(attempt) else { return state }
  let attempts = state.attempts.copy()
  attempts.push({
    ..attempt,
    outcome: Invalid(reason),
    interrupted_at: Some(at),
  })
  {
    ..state,
    stage: Retry,
    required_calibration_epoch: attempt.calibration_epoch + 1,
    attempts,
    active: None,
    notice: match reason {
      FocusLost =>
        "窗口失焦，尝试已无效。请重新校准后重试原计划。"
      FullscreenExit =>
        "全屏已退出，尝试已无效。请重新校准后重试原计划。"
      CalibrationChanged =>
        "校准条件已变化，尝试已无效。请重新校准后重试原计划。"
      LateFrame =>
        "绘制帧回调迟到，尝试已无效。请重新校准后重试原计划。"
      LateBoundary =>
        "计时边界回调迟到，尝试已无效。请重新校准后重试原计划。"
      RendererUnavailable => "刺激渲染失败，尝试已无效。"
      ResponseTimeout => "应答窗口已过，尝试已无效。"
      PageRestart => "页面已重启，请重新校准后重试原计划。"
    },
  }
}

///|
fn trial_transition(
  state : Trial,
  msg : TrialMsg,
  advance? : StaircaseAdvance,
) -> Trial {
  match msg {
    Begin(epoch, renderer_ready, requested_at) => {
      guard state.pending_plan() is Some(plan) else { return state }
      guard epoch is Some(value) && value >= state.required_calibration_epoch else {
        return { ..state, notice: "请先完成本次校准。", }
      }
      guard requested_at.is_finite() && requested_at >= 0 else { return state }
      guard renderer_ready else {
        return { ..state, notice: "Science 渲染器不可用，未开始。", }
      }
      let id = state.next_attempt_id + 1
      let attempt : TrialAttempt = {
        id,
        plan_id: plan.id,
        calibration_epoch: epoch.unwrap(),
        target: plan.target,
        source: plan.source,
        plan_snapshot: Some(plan),
        calibration: None,
        layout: None,
        contrast: plan.contrast,
        staircase_before: state.staircase,
        staircase_after: None,
        step: None,
        session_step: None,
        session_moved: None,
        session_reversal: None,
        outcome: InProgress,
        first_requested_at: requested_at,
        first_presented_at: None,
        first_due_at: None,
        gap_started_at: None,
        gap_due_at: None,
        second_requested_at: None,
        second_presented_at: None,
        second_due_at: None,
        response_started_at: None,
        response_deadline_at: None,
        interrupted_at: None,
        responded_at: None,
        selected: None,
        selected_opening: None,
      }
      {
        ..state,
        plan,
        next_plan: None,
        stage: Rendering(First),
        active: Some(attempt),
        next_attempt_id: id,
        notice: "",
      }
    }
    FramePresented(id, interval, requested_at, presented_at, rendered) => {
      guard state.active is Some(attempt) && attempt.id == id else {
        return state
      }
      let expected_request = match interval {
        First => Some(attempt.first_requested_at)
        Second => attempt.second_requested_at
      }
      guard state.stage == Rendering(interval) &&
        expected_request == Some(requested_at) else {
        return state
      }
      if !rendered {
        return invalid_attempt(state, RendererUnavailable, presented_at)
      }
      if !presented_at.is_finite() || presented_at < requested_at {
        return state
      }
      if presented_at - requested_at > state.plan.max_frame_ms {
        return invalid_attempt(state, LateFrame, presented_at)
      }
      match interval {
        First => {
          let attempt = {
            ..attempt,
            first_presented_at: Some(presented_at),
            first_due_at: Some(presented_at + state.plan.stimulus_ms),
          }
          { ..state, stage: Showing(First), active: Some(attempt), }
        }
        Second => {
          let attempt = {
            ..attempt,
            second_presented_at: Some(presented_at),
            second_due_at: Some(presented_at + state.plan.stimulus_ms),
          }
          { ..state, stage: Showing(Second), active: Some(attempt), }
        }
      }
    }
    Boundary(id, clock, due_at, actual_at) => {
      guard state.active is Some(attempt) && attempt.id == id else {
        return state
      }
      let expected = match clock {
        FirstEnd if state.stage == Showing(First) => attempt.first_due_at
        GapEnd if state.stage == Gap => attempt.gap_due_at
        SecondEnd if state.stage == Showing(Second) => attempt.second_due_at
        AnswerEnd if state.stage == Answer => attempt.response_deadline_at
        _ => None
      }
      guard expected == Some(due_at) else { return state }
      guard actual_at.is_finite() && actual_at >= due_at else { return state }
      if clock == AnswerEnd {
        return invalid_attempt(state, ResponseTimeout, actual_at)
      }
      if actual_at - due_at > state.plan.max_lateness_ms {
        return invalid_attempt(state, LateBoundary, actual_at)
      }
      match clock {
        FirstEnd =>
          if state.plan.moving is Some(_) ||
            state.plan.crowding_direction == Some(true) {
            let deadline = actual_at + state.plan.response_ms
            let attempt = {
              ..attempt,
              response_started_at: Some(actual_at),
              response_deadline_at: Some(deadline),
            }
            { ..state, stage: Answer, active: Some(attempt), }
          } else {
            let gap_due_at = actual_at + state.plan.gap_ms
            let attempt = {
              ..attempt,
              gap_started_at: Some(actual_at),
              gap_due_at: Some(gap_due_at),
            }
            { ..state, stage: Gap, active: Some(attempt), }
          }
        GapEnd => {
          let attempt = { ..attempt, second_requested_at: Some(actual_at), }
          { ..state, stage: Rendering(Second), active: Some(attempt), }
        }
        SecondEnd => {
          let deadline = actual_at + state.plan.response_ms
          let attempt = {
            ..attempt,
            response_started_at: Some(actual_at),
            response_deadline_at: Some(deadline),
          }
          { ..state, stage: Answer, active: Some(attempt), }
        }
        AnswerEnd => state
      }
    }
    Respond(id, selected, repeated, composing, responded_at) => {
      guard state.plan.crowding_direction != Some(true) else { return state }
      guard !repeated && !composing && state.stage == Answer else {
        return state
      }
      guard state.active is Some(attempt) && attempt.id == id else {
        return state
      }
      guard responded_at.is_finite() && responded_at >= 0 else { return state }
      let started = attempt.response_started_at.unwrap()
      let deadline = attempt.response_deadline_at.unwrap()
      guard responded_at >= started else { return state }
      if responded_at >= deadline {
        return invalid_attempt(state, ResponseTimeout, responded_at)
      }
      let before_staircase = state.staircase
      let (
        staircase_after,
        step,
        next_plan,
        session_step,
        session_moved,
        session_reversal,
      ) = match (before_staircase, advance) {
        (Some(before), Some(apply)) => {
          let result = apply(state.plan, before, selected == attempt.target)
          (
            Some(result.state),
            Some(result.step),
            result.next,
            result.session_step,
            result.session_moved,
            result.session_reversal,
          )
        }
        (None, _) => (None, None, None, None, None, None)
        (Some(_), None) => return state
      }
      let finished = {
        ..attempt,
        outcome: Valid(selected),
        responded_at: Some(responded_at),
        selected: Some(selected),
        staircase_after,
        step,
        session_step,
        session_moved,
        session_reversal,
      }
      let attempts = state.attempts.copy()
      attempts.push(finished)
      {
        ..state,
        stage: Complete,
        staircase: staircase_after,
        next_plan,
        attempts,
        active: None,
        accepted_responses: state.accepted_responses + 1,
        notice: "",
      }
    }
    RespondOpening(id, opening, repeated, composing, responded_at) => {
      guard state.plan.crowding_direction == Some(true) else { return state }
      guard !repeated && !composing && state.stage == Answer else {
        return state
      }
      guard state.active is Some(attempt) && attempt.id == id else {
        return state
      }
      guard state.plan.crowding is Some(condition) else { return state }
      guard responded_at.is_finite() && responded_at >= 0 else { return state }
      let started = attempt.response_started_at.unwrap()
      let deadline = attempt.response_deadline_at.unwrap()
      guard responded_at >= started else { return state }
      if responded_at >= deadline {
        return invalid_attempt(state, ResponseTimeout, responded_at)
      }
      let before_staircase = state.staircase
      let (
        staircase_after,
        step,
        next_plan,
        session_step,
        session_moved,
        session_reversal,
      ) = match (before_staircase, advance) {
        (Some(before), Some(apply)) => {
          let result = apply(state.plan, before, opening == condition.opening)
          (
            Some(result.state),
            Some(result.step),
            result.next,
            result.session_step,
            result.session_moved,
            result.session_reversal,
          )
        }
        (None, _) => (None, None, None, None, None, None)
        (Some(_), None) => return state
      }
      let finished = {
        ..attempt,
        outcome: ValidOpening(opening),
        responded_at: Some(responded_at),
        selected_opening: Some(opening),
        staircase_after,
        step,
        session_step,
        session_moved,
        session_reversal,
      }
      let attempts = state.attempts.copy()
      attempts.push(finished)
      {
        ..state,
        stage: Complete,
        staircase: staircase_after,
        next_plan,
        attempts,
        active: None,
        accepted_responses: state.accepted_responses + 1,
        notice: "",
      }
    }
    Interrupt(reason, at) if state.active is Some(_) =>
      invalid_attempt(state, reason, at)
    Interrupt(_, _) => state
  }
}

///|
fn trial_key(
  state : Trial,
  key : String,
  repeat : Bool,
  composing : Bool,
  at : Double,
) -> TrialMsg? {
  guard state.stage == Answer && state.active is Some(attempt) else {
    return None
  }
  if state.plan.crowding_direction == Some(true) {
    let opening = match key {
      "ArrowRight" | "1" => CrowdingOpening::Right
      "ArrowDown" | "2" => CrowdingOpening::Down
      "ArrowLeft" | "3" => CrowdingOpening::Left
      "ArrowUp" | "4" => CrowdingOpening::Up
      _ => return None
    }
    return Some(RespondOpening(attempt.id, opening, repeat, composing, at))
  }
  let selected = match key {
    "1" => First
    "2" => Second
    "ArrowLeft" if state.plan.clear_stimulus is Some(_) ||
      state.plan.moving is Some(_) => First
    "ArrowRight" if state.plan.clear_stimulus is Some(_) ||
      state.plan.moving is Some(_) => Second
    _ => return None
  }
  Some(Respond(attempt.id, selected, repeat, composing, at))
}
