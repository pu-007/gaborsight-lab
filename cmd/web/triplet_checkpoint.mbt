///|
/// Start at the slot's seed. Each valid attempt advances once. Invalid
/// attempts retain the expected draw, stimulus and staircase.
fn triplet_checkpoint(
  protocol : TripletProtocol,
  slot : SessionSlot,
  trial : Trial,
) -> Bool {
  let mut state = triplet_initial(protocol, slot)
  let mut pending = Some(triplet_plan(protocol, 1, state))
  for attempt in trial.attempts {
    guard pending is Some(plan) &&
      attempt.plan_snapshot == Some(plan) &&
      attempt.staircase_before == Some(state) else {
      return false
    }
    if attempt.outcome is Valid(selected) {
      let (after, step, next) = triplet_advance(
        plan,
        state,
        selected == plan.target,
      )
      guard attempt.staircase_after == Some(after) && attempt.step == Some(step) else {
        return false
      }
      state = after
      pending = next
    }
  }
  trial.staircase == Some(state) &&
  (if trial.stage == Complete { trial.next_plan } else { Some(trial.plan) }) ==
  pending
}
