///|
/// A single fixed plan. Science owns image generation and measurement rules.
#derive(Eq)
priv enum Interval {
  First
  Second
}

///|
#derive(Eq)
priv enum TrialStage {
  Ready
  Retry
  Rendering(Interval)
  Showing(Interval)
  Gap
  Answer
  Complete
}

///|
#derive(Eq)
priv enum TrialClock {
  FirstEnd
  GapEnd
  SecondEnd
  AnswerEnd
}

///|
#derive(Eq)
priv enum InterruptReason {
  FocusLost
  FullscreenExit
  CalibrationChanged
  LateFrame
  LateBoundary
  RendererUnavailable
  ResponseTimeout
}

///|
#derive(Eq)
priv enum AttemptOutcome {
  InProgress
  Invalid(InterruptReason)
  Valid(Interval)
}

///|
#derive(Eq)
priv struct TrialPlan {
  id : Int32
  target : Interval
  stimulus_ms : Double
  gap_ms : Double
  response_ms : Double
  max_frame_ms : Double
  max_lateness_ms : Double
}

///|
#derive(Eq)
priv struct TrialAttempt {
  id : Int32
  plan_id : Int32
  calibration_epoch : Int32
  target : Interval
  outcome : AttemptOutcome
  first_requested_at : Double
  first_presented_at : Double?
  first_due_at : Double?
  gap_started_at : Double?
  gap_due_at : Double?
  second_requested_at : Double?
  second_presented_at : Double?
  second_due_at : Double?
  response_started_at : Double?
  response_deadline_at : Double?
  interrupted_at : Double?
  responded_at : Double?
  selected : Interval?
}

///|
#derive(Eq)
priv struct Trial {
  plan : TrialPlan
  stage : TrialStage
  required_calibration_epoch : Int32
  attempts : Array[TrialAttempt]
  active : TrialAttempt?
  next_attempt_id : Int32
  accepted_responses : Int32
  notice : String
}

///|
priv enum TrialMsg {
  Begin(Int32?, Bool, Double)
  FramePresented(Int32, Interval, Double, Double, Bool)
  Boundary(Int32, TrialClock, Double, Double)
  Respond(Int32, Interval, Bool, Bool, Double)
  Interrupt(InterruptReason, Double)
}

///|
/// Synthetic test plan. Durations are software scheduling intervals in ms.
declare fn synthetic_plan(target~ : Interval) -> TrialPlan

///|
declare fn trial_state(plan : TrialPlan) -> Trial

///|
/// Stale attempt callbacks and repeated input have no effect.
declare fn trial_transition(state : Trial, msg : TrialMsg) -> Trial

///|
/// Map only interval keys during the response window.
declare fn trial_key(
  state : Trial,
  key : String,
  repeat : Bool,
  composing : Bool,
  at : Double,
) -> TrialMsg?
