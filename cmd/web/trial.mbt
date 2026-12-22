///|
fn synthetic_plan(target~ : Interval) -> TrialPlan {
  {
    id: 12,
    target,
    source: {
      science_revision: None,
      algorithm_version: "fixed",
      random_states: None,
    },
    stimulus_ms: 500,
    gap_ms: 200,
    response_ms: 1500,
    max_frame_ms: 80,
    max_lateness_ms: 80,
  }
}

///|
fn trial_state(plan : TrialPlan) -> Trial {
  {
    plan,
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
    },
  }
}

///|
fn trial_transition(state : Trial, msg : TrialMsg) -> Trial {
  match msg {
    Begin(epoch, renderer_ready, requested_at) => {
      guard state.stage == Ready || state.stage == Retry else { return state }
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
        plan_id: state.plan.id,
        calibration_epoch: epoch.unwrap(),
        target: state.plan.target,
        source: state.plan.source,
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
      }
      {
        ..state,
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
        FirstEnd => {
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
      let finished = {
        ..attempt,
        outcome: Valid(selected),
        responded_at: Some(responded_at),
        selected: Some(selected),
      }
      let attempts = state.attempts.copy()
      attempts.push(finished)
      {
        ..state,
        stage: Complete,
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
  let selected = match key {
    "1" => First
    "2" => Second
    _ => return None
  }
  Some(Respond(attempt.id, selected, repeat, composing, at))
}
